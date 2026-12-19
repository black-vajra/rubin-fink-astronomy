"""Independent cross-component reconciliation and bounded original-file replay."""
import hashlib
import json
import sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path

COMPONENTS=("population_accounting","observational_selection","recurring_object_investigation",
            "euclid_scientific_evidence","radio_followup","rubin_operations","weather_calibration")
RAW_BUDGET=256*1024*1024
SAMPLE_COUNT=16

def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def stable(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def inside(root,path):
    p=(root/path).resolve()
    if not p.is_relative_to(root.resolve()):raise ValueError("Path escapes evidence root")
    return p

def verified_components(report,output,generation):
    data={}; records={}
    for k in COMPONENTS:
        try:
            item=report[k]
            if item["status"]!="PASS":raise ValueError("Component status: "+item["status"])
            p=inside(output,item["evidence"])
            if digest(p)!=item["sha256"]:raise ValueError("Sidecar fingerprint mismatch")
            d=json.loads(p.read_text())
            for field,val in (("report_day",report["report_day"]),("mode",report["mode"]),("briefing_generation",generation)):
                if d[field]!=val:raise ValueError("Sidecar identity discrepancy: "+field)
            if d.get("accounting_validation" if k=="population_accounting" else "status")!="PASS":
                raise ValueError("Sidecar status not PASS")
            data[k]=d;records[k]={"status":"VERIFIED","path":item["evidence"],"sha256":item["sha256"]}
        except Exception as e:
            records[k]={"status":"REVIEW_REQUIRED","reason":str(e)}
    return data,records

def reconcile(report,data,output):
    checks={}
    def check(name,func):
        try:checks[name]={"status":"PASS" if func() else "REVIEW_REQUIRED"}
        except Exception as e:checks[name]={"status":"REVIEW_REQUIRED","reason":str(e)}
    m=report["measurements"]; n=report["night_count"]
    h=stable(m);p=data["population_accounting"];s=data["observational_selection"]
    r=data["recurring_object_investigation"];e=data["euclid_scientific_evidence"]
    radio=data["radio_followup"];op=data["rubin_operations"];w=data["weather_calibration"]
    c=report["context"]["official_visits"];pub=report["context"]["cumulative_science"]
    check("unique_nightly_membership",lambda:len(m)==len({x["sid"] for x in m})==n)
    check("database_provenance_partition",lambda:sum(x["provenance_ok"] is True for x in m)==report["provenance_consistent"] and sum(x["provenance_ok"] is not True for x in m)==report["provenance_failures"])
    check("population_partitions",lambda:all(sum(p["stats"][k].values())==p["stats"]["canonical"] for k in ("states","ever_origin_partition","selected_origin_partition")))
    check("population_snapshot_bytes",lambda:digest(Path(p["snapshot_path"]))==p["snapshot_sha256"])
    check("population_nightly_accounting",lambda:p["historical_window_reconciliation"]["historical_count"]==n)
    check("stored_payload_replay_membership",lambda:s["membership_sha256"]==r["reference_membership_sha256"]==h and s["replayed"]==r["reference_measurements_replayed"]==n)
    check("stored_payload_replay_checks",lambda:not s["replay_errors"] and all(s["checks"].values()))
    check("official_parquet_identity",lambda:s["official_parquet_sha256"]==r["official_visit_sha256"]==op["official_parquet_sha256"]==c["report"]["official_parquet_sha256"])
    check("official_reconciliation_identity",lambda:s["reconciliation_sha256"]==c["reconciliation_sha256"]==digest(Path(c["reconciliation_path"])))
    check("official_exposure_accounting",lambda:len(op["exposures"])==s["analysis"]["official_exposures"]==c["report"]["official_visits"] and sum(x["local_detections"] for x in op["exposures"])==n)
    check("pinned_candidate_generation",lambda:p["publication"]["generation"]==r["candidate_generation"]==e["rubin_generation"]==radio["rubin_generation"]==pub["generation"])
    check("candidate_publication_fingerprint",lambda:p["publication"]["report_sha256"]==e["rubin_report_sha256"]==pub["report_sha256"])
    check("candidate_population",lambda:e["current_candidate_objects"]==p["publication"]["counts"]["candidate_unique_objects"]==len(e["candidate_evidence"]) and e["current_candidate_groups"]==p["publication"]["counts"]["candidate_object_filter_groups"])
    check("radio_evidence_lineage",lambda:radio["optical_evidence_sha256"]==report["recurring_object_investigation"]["sha256"] and radio["euclid_evidence_sha256"]==report["euclid_scientific_evidence"]["sha256"])
    check("radio_bounded_review",lambda:len(radio["recommendations"])<=3 and all(x["object_id"] in e["candidate_evidence"] and x["object_id"] in r["object_summaries"] for x in radio["recommendations"]))
    check("operations_selection_lineage",lambda:op["selection_sha256"]==report["observational_selection"]["sha256"])
    check("weather_operations_lineage",lambda:w["operations_sha256"]==report["rubin_operations"]["sha256"] and w["weather_report_sha256"]==report["weather_report_sha256"])
    check("weather_interval_partition",lambda:w["weather_bins"]+w["unavailable_bins"]==w["expected_bins"]==len(w["bins"]) and abs(sum(x["recorded_exposure_seconds"] for x in w["bins"])-op["recorded_exposure_seconds"])<0.001)
    check("camera_evidence_reconciliation",lambda:sum(len(x["camera_frames"]) for x in w["bins"])==op["sky"]["verified_unique_frames"] and len(op["sky"]["frames"])==op["sky"]["verified_unique_frames"])
    return checks

def evenly(rows,count):
    if len(rows)<=count:return rows
    return [rows[i*(len(rows)-1)//(count-1)] for i in range(count)]

def raw_check(path,expected,size,budget,roots):
    try:
        p=Path(path).resolve()
        if not any(p.is_relative_to(r.resolve()) for r in roots):
            return "PATH_OUTSIDE_ALLOWED_ROOT",0
        if not p.is_file():return "UNAVAILABLE",0
        n=p.stat().st_size
        if size is not None and n!=size:return "SIZE_MISMATCH",0
        if n>budget:return "BUDGET_DEFERRED",0
        return ("VERIFIED" if digest(p)==expected else "HASH_MISMATCH"),n
    except OSError:return "UNAVAILABLE",0

def optical_sample(report,db,budget,roots):
    rows=evenly(sorted(report["measurements"],key=lambda r:(r["mjd_tai"],r["sid"])),SAMPLE_COUNT)
    result=[];total=0;seen={}
    con=sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True,timeout=15)
    con.execute("PRAGMA query_only=ON");con.execute("BEGIN")
    try:
        for r in rows:
            links=con.execute("""SELECT o.path,o.file_sha,o.kind,f.size,f.sha256
                 FROM origins o LEFT JOIN files f ON f.path=o.path AND f.sha256=o.file_sha
                 WHERE o.sid=? AND o.processed=? AND o.hash=?
                 ORDER BY o.path,o.file_sha""",(r["sid"],r["processed_mjd_tai"],r["payload_sha256"])).fetchall()
            if not links:
                result.append({"sid":r["sid"],"status":"NO_ORIGIN_LINK"});continue
            path,h,kind,size,registered=links[0]
            # One deterministic registered origin per sampled detection; count reused files once.
            key=(path,h)
            if registered!=h:status="UNREGISTERED_ORIGIN"
            elif key in seen:status=seen[key]
            else:
                status,n=raw_check(path,h,size,budget-total,roots);total+=n;seen[key]=status
            result.append({"sid":r["sid"],"path":path,"expected_sha256":h,"kind":kind,"status":status,
                           "origin_links_available":len(links)})
    finally:con.rollback();con.close()
    return result,total

def satellite_sample(weather,budget,roots):
    # Choose the central published scan, one original file per product.
    scans=[b["weather"] for b in weather["bins"] if b["weather"] is not None]
    if not scans:return [],0
    scan=scans[len(scans)//2];out=[];total=0
    for k,r in sorted(scan["products"].items()):
        directory=Path(r["path"]).parent.parent
        name=r["source_file"]
        if Path(name).name!=name:raise ValueError("Invalid raw satellite filename")
        candidates=[p for p in (directory/"raw"/name,directory/name) if p.is_file()]
        if len(candidates)!=1:
            status="UNAVAILABLE" if not candidates else "AMBIGUOUS_PATH"
            path=None
        else:
            path=candidates[0]
            status,n=raw_check(path,r["source_sha256"],None,budget-total,roots);total+=n
        out.append({"product":k,"source_file":name,"expected_sha256":r["source_sha256"],
                    "path":str(path) if path else None,"status":status})
    return out,total

def assess(report,output,generation,db,roots):
    data,records=verified_components(report,output,generation)
    checks={};opt=[];sat=[];bytecount=0;errors=[]
    if len(data)==len(COMPONENTS):
        checks=reconcile(report,data,output)
        try:opt,bytecount=optical_sample(report,db,RAW_BUDGET,roots)
        except Exception as e:errors.append("Optical sample: "+str(e))
        try:sat,n=satellite_sample(data["weather_calibration"],RAW_BUDGET-bytecount,roots);bytecount+=n
        except Exception as e:errors.append("Satellite sample: "+str(e))
    bad={"HASH_MISMATCH","SIZE_MISMATCH","PATH_OUTSIDE_ALLOWED_ROOT","NO_ORIGIN_LINK","UNREGISTERED_ORIGIN","AMBIGUOUS_PATH"}
    ok=len(data)==len(COMPONENTS) and all(x["status"]=="PASS" for x in checks.values()) and not errors and not any(x["status"] in bad for x in opt+sat)
    return {"schema":"rubin-cross-integrity/1","report_day":report["report_day"],"mode":report["mode"],"briefing_generation":generation,
            "status":"PASS" if ok else "REVIEW_REQUIRED","components":records,"checks":checks,"errors":errors,
            "raw_byte_budget":RAW_BUDGET,"raw_bytes_replayed":bytecount,
            "optical_sample":opt,"satellite_sample":sat,"optical_sample_counts":dict(Counter(x["status"] for x in opt)),
            "satellite_sample_counts":dict(Counter(x["status"] for x in sat)),
            "limitations":["A PASS means tested reconciliation and available sampled hashes passed; it is not full archive integrity.",
                           "Original raw Rubin file checks cover up to sixteen time-spaced nightly detections, one origin each, not a statistical sample or packet replay.",
                           "Original GOES file checks cover one published scan per product if raw files remain accessible; archived regional products are not equivalent to original bytes.",
                           "Unavailable and budget-deferred original evidence remain explicit and do not imply corruption or non-detection.",
                           "Receipt timestamps remain unavailable in the canonical schema.",
                           "No repair, database changes or external acquisition."]}
