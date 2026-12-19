#!/usr/bin/env python3
"""Read-only Rubin population accounting. No acquisition or publication changes."""
import argparse
import csv
import gzip
import hashlib
import json
import math
import re
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from itertools import groupby

UTC = timezone.utc
def now():
    return datetime.now(UTC)
def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
def write_json(p, data):
    p.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False)+"\n")
def require(ok, message):
    if not ok:
        raise ValueError(message)
def keyset(path):
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    keys = {(r["object_id"],r["band"]) for r in rows}
    require(len(keys)==len(rows), f"Duplicate object/filter rows: {path}")
    require(all(i.isdecimal() and int(i)>0 and b for i,b in keys), "Invalid group ID")
    return rows, keys
def checked_product(root, manifest, name):
    entry = manifest["inventory"]["files"][name]
    path = root/name
    require(path.is_file() and path.stat().st_size==entry["bytes"], f"Missing/size mismatch: {name}")
    require(digest(path)==entry["sha256"], f"Hash mismatch: {name}")
    return path
def publication(root, generation, expected_report=None, expected_manifest=None):
    require(re.fullmatch(r"\d{8}T\d{12}Z",generation), "Invalid generation")
    path = root/generation
    mp = path/"MANIFEST.json"
    if expected_manifest:
        require(digest(mp)==expected_manifest, "Latest manifest mismatch")
    manifest = json.loads(mp.read_text())
    require(manifest["generation"]==generation, "Manifest generation mismatch")
    def get(name):
        return checked_product(path,manifest,name)
    rep = get("report.json")
    if expected_report:
        require(digest(rep)==expected_report,"Briefing report fingerprint mismatch")
    report=json.loads(rep.read_text())
    result=json.loads(get("extragalactic/results.json").read_text())
    scored, allkeys=keyset(get("extragalactic/all-scored.csv"))
    passing, passkeys=keyset(get("extragalactic/shortlist.csv"))
    require(passkeys <= allkeys,"Passing groups absent from scored set")
    true_values={"true","1","yes"}
    vals={str(r["passes_variability_cut"]).strip().lower() for r in scored}
    require(vals <= true_values|{"false","0","no"}, "Unrecognized selection boolean")
    require(passkeys=={(r["object_id"],r["band"]) for r in scored
                      if str(r["passes_variability_cut"]).strip().lower() in true_values},
            "Shortlist disagrees with scored selection")
    ids={i for i,b in passkeys}
    counts=result["counts"]
    require((len(allkeys),len(passkeys),len(ids))==
            (counts["scored_object_filter_groups"],counts["candidate_object_filter_groups"],counts["candidate_unique_objects"]),
            "Publication count mismatch")
    distant_files=[name for name in manifest["inventory"]["files"]
                   if re.fullmatch(r"distant/reports/[^/]+/report.json",name)]
    require(len(distant_files)==1,"Expected one manifested distant report")
    distant=json.loads(get(distant_files[0]).read_text())
    proposals=distant["proposals"]
    require(len(proposals)==report["distant_proposals"],"Distant proposal mismatch")
    details=distant["latest_analysis"]["detail"]
    return {"generation":generation,"report_sha256":digest(rep),
            "manifest_sha256":digest(mp),"manifest_anchored":bool(expected_manifest or expected_report),
            "population_at_publication":report["total_unique_sources"],
            "parameters":result["parameters"],"counts":counts,
            "quality_accounting":report.get("extragalactic_quality_accounting"),
            "scored_unique_objects":len({i for i,b in allkeys}),
            "passing_groups":sorted(passkeys),"passing_objects":sorted(ids),
            "bands_per_passing_object":dict(Counter(Counter(i for i,b in passkeys).values())),
            "distant":{"eligible":details.get("eligible"),"proposals":len(proposals),
                       "budgets":details.get("budgets"),"analysis_detail":details}}

def classify(payload, conflict):
    src=json.loads(payload)["diaSource"]
    v=src.get("timeWithdrawnMjdTai")
    if v is None:
        withdrawn=False
    else:
        v=float(v)
        require(math.isfinite(v) and v>=0,"Invalid withdrawal epoch")
        withdrawn=v>0
    require(conflict in (0,1),"Unexpected conflict indicator")
    return src, ("conflict" if conflict else "withdrawn" if withdrawn else "active"), withdrawn

def origin_class(kinds):
    if not kinds: return "none"
    if kinds=={"archive-selection"}: return "archive-only"
    if kinds=={"sampled-stream"}: return "stream-only"
    if kinds=={"archive-selection","sampled-stream"}: return "both"
    return "other or mixed"

def collect(db, snapshot, window):
    states=Counter(); flags=Counter(); any_origins=Counter(); exact_origins=Counter()
    active_origins=Counter(); origins_by_state=Counter(); origin_labels=Counter()
    night={}; payload_errors=0; invalid_ids=0
    con=sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True,timeout=20)
    con.execute("PRAGMA query_only=ON")
    con.execute("BEGIN")
    started=now().isoformat()
    try:
        total=con.execute("SELECT count(*) FROM current").fetchone()[0]
        versions=con.execute("SELECT count(*) FROM versions").fetchone()[0]
        origin_links=con.execute("SELECT count(*) FROM origins").fetchone()[0]
        files=con.execute("SELECT count(*) FROM files").fetchone()[0]
        # Merge the sorted origins stream with the sorted current record stream.
        origin_iter=iter(groupby(con.execute("""SELECT sid,processed,hash,kind FROM origins ORDER BY sid"""),
                                 key=lambda r:r[0]))
        next_group=next(origin_iter,None)
        with gzip.open(snapshot,"wt",newline="",compresslevel=3) as f:
            w=csv.writer(f)
            w.writerow(["sid","processed_mjd_tai","mjd_tai","detection_sha256","payload_sha256",
                        "state","withdrawn","ever_origins","selected_origins"])
            for sid,processed,h,payload,mjd,conflict in con.execute(
                    "SELECT sid,processed,hash,payload,mjd,conflict FROM current ORDER BY sid"):
                full=hashlib.sha256(payload.encode()).hexdigest()
                try:
                    src,state,withdrawn=classify(payload,conflict)
                    if str(src.get("diaSourceId")) != sid: invalid_ids+=1
                except (ValueError,TypeError,KeyError):
                    state="invalid"; withdrawn=False; payload_errors+=1
                kinds=set(); selected=set()
                while next_group and next_group[0]<sid:
                    next_group=next(origin_iter,None)
                if next_group and next_group[0]==sid:
                    for _,proc,phash,kind in next_group[1]:
                        kinds.add(kind)
                        if proc==processed and phash==full: selected.add(kind)
                    next_group=next(origin_iter,None)
                origin_labels.update(kinds)
                a,b=origin_class(kinds),origin_class(selected)
                states[state]+=1; flags["withdrawn_including_conflicts"]+=withdrawn
                any_origins[a]+=1; exact_origins[b]+=1
                origins_by_state[(state,b)]+=1
                if state=="active": active_origins[b]+=1
                w.writerow([sid,processed,mjd,h,full,state,int(withdrawn),
                            "|".join(sorted(kinds)),"|".join(sorted(selected))])
                if state=="active" and window[0]<=mjd<window[1]:
                    night[sid]=(h,full,processed,mjd)
        require(sum(states.values())==total==sum(any_origins.values())==sum(exact_origins.values()),
                "Population partition mismatch")
        require(sum(active_origins.values())==states["active"],"Active origin partition mismatch")
        return {"snapshot_started_utc":started,"read_finished_utc":now().isoformat(),
                "canonical":total,"retained_versions":versions,"origin_links":origin_links,
                "registered_files":files,"states":dict(states),"flags":dict(flags),
                "ever_origin_partition":dict(any_origins),"selected_origin_partition":dict(exact_origins),
                "active_selected_origin_partition":dict(active_origins),
                "selected_origin_by_state":[[s,k,v] for (s,k),v in sorted(origins_by_state.items())],
                "origin_labels":dict(origin_labels),"payload_errors":payload_errors,"id_mismatches":invalid_ids},night
    finally:
        con.rollback(); con.close()

def compare_night(evidence,night):
    before={str(r["sid"]):r for r in evidence["measurements"]}
    require(len(before)==evidence["night_count"],"Historical evidence membership count mismatch")
    shared=before.keys() & night.keys()
    return {"historical_count":len(before),"current_active_in_same_window":len(night),
            "added_ids":sorted(night.keys()-before.keys()),"removed_ids":sorted(before.keys()-night.keys()),
            "changed_detection_ids":sorted(k for k in shared if before[k]["detection_sha256"]!=night[k][0]),
            "changed_payload_ids":sorted(k for k in shared if before[k]["payload_sha256"]!=night[k][1]),
            "shared":len(shared)}

def delta(old,new):
    counts=Counter()
    def rows(p):
        with gzip.open(p,"rt",newline="") as f:
            yield from csv.DictReader(f)
    a,b=iter(rows(old)),iter(rows(new))
    x,y=next(a,None),next(b,None)
    while x or y:
        if y is None or (x and x["sid"]<y["sid"]):
            counts["removed_from_current_view"]+=1; x=next(a,None)
        elif x is None or y["sid"]<x["sid"]:
            counts["new_to_current_view"]+=1; y=next(b,None)
        else:
            counts["shared"]+=1
            for key in ("detection_sha256","payload_sha256","processed_mjd_tai","state","ever_origins","selected_origins"):
                if x[key]!=y[key]: counts["changed_"+key]+=1
            x,y=next(a,None),next(b,None)
    return dict(counts)

def candidate_delta(before,after):
    result={}
    for name in ("passing_groups","passing_objects"):
        a={tuple(x) if isinstance(x,list) else x for x in before[name]}
        b={tuple(x) if isinstance(x,list) else x for x in after[name]}
        result[name]={"added":sorted(b-a),"removed":sorted(a-b),"unchanged":len(a&b)}
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,default=Path.home()/"rubin-fink-astronomy")
    p.add_argument("--live",type=Path,default=Path.home()/"rubin-live")
    p.add_argument("--snapshot-root",type=Path,default=Path("/srv/research/data/rubin/population-accounting"))
    p.add_argument("--reference",type=Path,required=True)
    p.add_argument("--reference-sha256",required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    require(digest(a.reference)==a.reference_sha256,"Historical evidence fingerprint mismatch")
    ev=json.loads(a.reference.read_text())
    c=ev["context"]["cumulative_science"]
    require(c["status"]=="VERIFIED","Reference cumulative science not verified")
    runs=a.live/"cumulative/runs"
    start=now(); run=start.strftime("%Y%m%dT%H%M%S%fZ")
    a.snapshot_root.mkdir(parents=True,exist_ok=True)
    run_root=a.snapshot_root/run
    run_root.mkdir()
    a.out.mkdir(parents=True,exist_ok=False)
    historical=publication(runs,c["generation"],expected_report=c["report_sha256"])
    require(historical["population_at_publication"]==ev["cumulative_count"],
            "Reference briefing and cumulative publication population differ")
    # Pin latest generation once; never re-read a mutable pointer mid-comparison.
    pointer=json.loads((runs/"LATEST.json").read_text())
    latest=publication(runs,pointer["generation"],expected_manifest=pointer["manifest_sha256"])
    snap=run_root/"population.csv.gz"
    stats,night=collect(a.live/"cumulative/measurements.sqlite3",snap,ev["observation_window_mjd_tai"])
    historical_delta=compare_night(ev,night)
    previous=None
    for d in sorted(a.snapshot_root.iterdir(),reverse=True):
        if d==run_root or not (d/"COMPLETE.json").is_file(): continue
        meta=json.loads((d/"COMPLETE.json").read_text())
        if not meta.get("passed"): continue
        require(digest(d/"population.csv.gz")==meta["snapshot_sha256"],"Previous snapshot fingerprint mismatch")
        previous={"generation":d.name,"changes":delta(d/"population.csv.gz",snap)}
        break
    # Recover preceding retained same-day briefings only from their named evidence
    # and fingerprints. Never infer receipt-state from the live database.
    predecessors=[]
    for name in ("morning-briefing.md","afternoon-briefing.md"):
        md=a.reference.parent.parent/name
        if not md.is_file():
            predecessors.append({"report":name,"status":"UNAVAILABLE"})
            continue
        try:
            text=md.read_text()
            match=re.search(r"(?m)^- Evidence: `([^`]+)`",text)
            checksum=re.search(r"(?m)^- Evidence SHA256: `?([0-9a-f]{64})",text)
            require(match and checksum,"Missing evidence reference or digest")
            ep=(md.parent/match[1]).resolve()
            require(ep.is_relative_to(md.parent.resolve()),"Evidence path escapes report directory")
            require(digest(ep)==checksum[1],"Preceding briefing evidence hash mismatch")
            old=json.loads(ep.read_text())
            require(old["observation_window_mjd_tai"]==ev["observation_window_mjd_tai"],"Different observing window")
            oc=old["context"]["cumulative_science"]
            require(oc["status"]=="VERIFIED","Unverified predecessor science publication")
            oldpub=publication(runs,oc["generation"],expected_report=oc["report_sha256"])
            oldnight={str(r["sid"]):(r["detection_sha256"],r["payload_sha256"]) for r in old["measurements"]}
            refnight={str(r["sid"]):(r["detection_sha256"],r["payload_sha256"]) for r in ev["measurements"]}
            shared=oldnight.keys() & refnight.keys()
            predecessors.append({"report":name,"status":"VERIFIED",
                "generated_utc":old["generated_utc"],"late_or_retrospective":old["late_or_retrospective"],
                "canonical_before":old["cumulative_count"],"canonical_after":ev["cumulative_count"],
                "night_added":sorted(refnight.keys()-oldnight.keys()),
                "night_removed":sorted(oldnight.keys()-refnight.keys()),
                "night_revised_payload":sorted(k for k in shared if oldnight[k][1]!=refnight[k][1]),
                "candidate_changes":candidate_delta(oldpub,historical)})
        except (OSError,ValueError,KeyError,TypeError) as exc:
            predecessors.append({"report":name,"status":"UNAVAILABLE_OR_INVALID","reason":str(exc)})
    changes=candidate_delta(historical,latest)
    result={"schema_version":1,"run":run,"reference":str(a.reference),
            "reference_sha256":a.reference_sha256,"stats":stats,
            "historical_window_reconciliation":historical_delta,
            "reference_publication":historical,"latest_publication":latest,
            "candidate_changes_between_publications":changes,"previous_population_snapshot":previous,"predecessor_briefings":predecessors,
            "implementation_sha256":digest(Path(__file__)),
            "limitations":["Receipt time not recorded in canonical tables. New-to-view is not a receipt timestamp.",
                "Database snapshot is current, not the state at yesterday's cutoff.",
                "Current archive and pinned cumulative science publication can have different populations.",
                "Selected origins match the complete payload hash and processing epoch; raw files not replayed.",
                "Historical counts are not reconstructed beyond retained membership evidence.",
                "No scientific thresholds or database schema changed."],
            "snapshot_sha256":digest(snap)}
    write_json(a.out/"population-evidence.json",result)
    lines=["# Population accounting — "+run,"","## Current canonical database",""]
    lines += [f"- {k}: {v}" for k,v in stats.items() if k!="selected_origin_by_state"]
    lines += ["","## Historical-window membership reconciliation",""]
    lines += [f"- {k}: {len(v) if isinstance(v,list) else v}" for k,v in historical_delta.items()]
    for label,pub in [("Reference publication",historical),("Pinned latest publication",latest)]:
        lines += ["",f"## {label} — {pub['generation']}","",
                  f"- Canonical at publication: {pub['population_at_publication']}",
                  f"- Scored groups: {pub['counts']['scored_object_filter_groups']}",
                  f"- Passing groups: {len(pub['passing_groups'])}",
                  f"- Passing unique objects: {len(pub['passing_objects'])}",
                  f"- Distant eligible: {pub['distant']['eligible']}",
                  f"- Distant proposals: {pub['distant']['proposals']}"]
        for row in pub["distant"]["budgets"] or []: lines.append("- Distant budget: "+json.dumps(row))
    lines += ["","## Candidate changes since reference publication",""]
    for k,v in changes.items():
        lines.append(f"- {k}: added {len(v['added'])}, removed {len(v['removed'])}, unchanged {v['unchanged']}")
    lines += ["","## Retained preceding briefings",""]
    for pred in predecessors:
        if pred["status"]=="VERIFIED":
            lines.append(f"- {pred['report']}: canonical {pred['canonical_before']} -> {pred['canonical_after']}; "
                         f"added {len(pred['night_added'])}, removed {len(pred['night_removed'])}, "
                         f"revised payload {len(pred['night_revised_payload'])}; retrospective {pred['late_or_retrospective']}")
            for key,val in pred["candidate_changes"].items():
                lines.append(f"  - {key}: added {len(val['added'])}, removed {len(val['removed'])}, unchanged {val['unchanged']}")
        else: lines.append(f"- {pred['report']}: {pred['status']} {pred.get('reason','')}")
    lines += ["","## Previous population snapshot","",str(previous or "Unavailable — baseline established now."),
              "","## Limitations",""]+["- "+s for s in result["limitations"]]
    lines += ["",f"Complete source inventory: {snap}",f"Inventory SHA256: {result['snapshot_sha256']}"]
    valid=not (stats["payload_errors"] or stats["id_mismatches"] or stats["selected_origin_partition"].get("none",0))
    lines += ["", "Accounting validation: "+("PASS" if valid else "REVIEW REQUIRED")]
    (a.out/"population-summary.md").write_text("\n".join(lines)+"\n")
    write_json(run_root/"COMPLETE.json",{"snapshot_sha256":result["snapshot_sha256"],"report":str(a.out),"passed":valid})
    print("\n".join(lines))
    require(valid,"Population accounting requires review; evidence retained")

if __name__=="__main__":
    main()
