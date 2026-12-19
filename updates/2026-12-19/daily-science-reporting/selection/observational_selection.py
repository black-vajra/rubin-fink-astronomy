#!/usr/bin/env python3
"""PSA-002 diagnostics: replay exact briefing membership; join official visits."""
import argparse
import hashlib
import json
import math
import sqlite3
import statistics
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from datetime import datetime, timezone

FLAGS = ("isNegative","isDipole","trail_flag","centroid_flag","psfFlux_flag",
         "pixelFlags_saturated","pixelFlags_cr","pixelFlags_edge","pixelFlags_injected","pixelFlags_streak")
EXTRA = ("pixelFlags_crCenter","trail_flag_edge","pixelFlags_bad","pixelFlags_nodata",
         "pixelFlags_injected_template","glint_trail","pixelFlags_saturatedCenter",
         "pixelFlags_interpolated","pixelFlags_interpolatedCenter","pixelFlags_streakCenter")
METRICS=("seeingFwhmGeom","fiveSigmaDepth","skyBrightness","airmass","eff_time_median",
         "air_temp","humidity","wind_speed","dimm_seeing","moonAlt","moonDistance","moonPhase",
         "cloud","exp_time","visitTime")
def require(ok,message):
    if not ok: raise ValueError(message)
def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()
def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()
def ident(x):
    if x is None: return None
    s=str(x)
    return s if s.isdecimal() and int(s)>0 else None
def number(x):
    if isinstance(x,bool): return None
    try:
        n=float(x)
        return n if math.isfinite(n) else None
    except (ValueError,TypeError): return None
def flag(x):
    if x is True or x==1: return True
    if x is False or x==0: return False
    return None
def stats(values):
    vals=[v for x in values if (v:=number(x)) is not None]
    return {"available":len(vals),"median":statistics.median(vals) if vals else None,
            "min":min(vals) if vals else None,"max":max(vals) if vals else None}
def label(x):
    return str(x) if x is not None and str(x).strip() else "UNAVAILABLE"
def replay(db,evidence):
    """Read exact retained payload versions, not the mutable current view."""
    records=[]; errors=[]
    seen=set()
    con=sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True,timeout=20)
    con.execute("PRAGMA query_only=ON")
    con.execute("BEGIN")
    try:
        for r in evidence["measurements"]:
            sid=str(r["sid"])
            require(sid not in seen,"Duplicate evidence source ID: "+sid)
            seen.add(sid)
            try:
                row=con.execute("SELECT payload FROM versions WHERE sid=? AND processed=? AND hash=?",
                    (sid,r["processed_mjd_tai"],r["payload_sha256"])).fetchone()
                require(row is not None,"Retained version unavailable")
                payload=row[0]
                require(sha(payload)==r["payload_sha256"],"Complete payload hash mismatch")
                packet=json.loads(payload); src=packet["diaSource"]
                require(ident(src["diaSourceId"])==sid,"Source ID mismatch")
                require(abs(float(src["midpointMjdTai"])-float(r["mjd_tai"]))<=1e-9,"Native epoch mismatch")
                require(sha(json.dumps(src,sort_keys=True))==r["detection_sha256"],"Detection hash mismatch")
                records.append({"sid":sid,"src":src,"provenance_ok":r["provenance_ok"],
                                "schema":packet.get("schemaVersion") or packet.get("schema_version")})
            except (ValueError,KeyError,TypeError,OverflowError) as exc:
                errors.append({"sid":sid,"reason":str(exc)})
    finally:
        con.rollback(); con.close()
    require(len(seen)==evidence["night_count"],"Evidence membership count mismatch")
    return records,errors

def count_quality(rows):
    sources=[r["src"] for r in rows]
    f={k:{"set":sum(flag(s.get(k)) is True for s in sources),
          "clear":sum(flag(s.get(k)) is False for s in sources),
          "missing":sum(flag(s.get(k)) is None for s in sources)} for k in FLAGS+EXTRA}
    objects=Counter(ident(s.get("diaObjectId")) for s in sources)
    objects.pop(None,None)
    return {"detections":len(rows),"snr":stats([s.get("snr") for s in sources]),
            "unique_nonzero_objects":len(objects),"visits":len({ident(s.get("visit")) for s in sources}-{None}),
            "flags":f,"all_ten_clear":sum(all(flag(s.get(k)) is False for k in FLAGS) for s in sources),
            "withdrawn":sum((number(s.get("timeWithdrawnMjdTai")) or 0)>0 for s in sources),
            "provenance_linked":sum(r["provenance_ok"] is True for r in rows)}

def summarize(records,official):
    byvisit={}
    for r in official:
        visit=ident(r["visit_id"])
        require(visit is not None and visit not in byvisit,"Missing/duplicate official visit identity")
        byvisit[visit]=r
    groups=defaultdict(list); unmatched=[]; mismatch=[]; midpoint_mismatch=[]; missing_midpoint=[]
    for r in records:
        s=r["src"]; key=ident(s.get("visit"))
        if key not in byvisit:
            unmatched.append(r["sid"]); continue
        v=byvisit[key]
        if label(s.get("band"))!=label(v.get("band")): mismatch.append(r["sid"])
        a,b=number(s.get("midpointMjdTai")),number(v.get("exp_midpt_mjd"))
        if a is None or b is None: missing_midpoint.append(r["sid"])
        elif abs(a-b)*86400>.01: midpoint_mismatch.append(r["sid"])
        groups[key].append(r)
    visits=[]
    for key,r in byvisit.items():
        visits.append({"visit":key,"img_type":label(r.get("img_type")),"band":label(r.get("band")),
                       "reason":label(r.get("observation_reason")),"science_program":label(r.get("science_program")),
                       "target":label(r.get("target_name")),"start_mjd_tai":number(r.get("obs_start_mjd")),
                       "end_mjd_tai":number(r.get("obs_end_mjd")),
                       "metrics":{k:number(r.get(k)) for k in METRICS},
                       "quality":count_quality(groups.get(key,[]))})
    science=[r for r in visits if r["img_type"]=="science"]
    # Compute denominators exclusively from science exposures for selection.
    def partition(keys):
        g=defaultdict(list)
        for v in science:g[tuple(v[k] for k in keys)].append(v)
        out=[]
        for name,rows in sorted(g.items()):
            represented=[r for r in rows if r["quality"]["detections"]]
            out.append({"group":list(name),"science_visits":len(rows),"represented":len(represented),
                        "detections":sum(r["quality"]["detections"] for r in rows)})
        return out
    tables={"+".join(keys):partition(keys) for keys in
            (["band"],["reason"],["science_program"],["target"],["reason","band"],["target","band"])}
    # Independent visit-level environmental contrasts, stratified by band.
    contrasts=[]
    for band in sorted({r["band"] for r in science}):
        for represented in (True,False):
            vs=[r for r in science if r["band"]==band and bool(r["quality"]["detections"])==represented]
            contrasts.append({"band":band,"represented":represented,"visits":len(vs),
                              "metrics":{k:stats([r["metrics"][k] for r in vs]) for k in METRICS}})
    def subset_groups(keyfunc):
        subsets=defaultdict(list)
        for r in records:subsets[keyfunc(r["src"])].append(r)
        return [{"group":key,"quality":count_quality(rows)} for key,rows in sorted(subsets.items())]
    def snr_bin(s):
        x=number(s.get("snr"))
        if x is None:return "unavailable"
        for lo,hi in ((-math.inf,0),(0,5),(5,6),(6,10),(10,20),(20,50),(50,100),(100,500),(500,1000),(1000,math.inf)):
            if lo<=x<hi:return f"{lo:g} to {hi:g}"
        return "unavailable"
    quality_groups={"band":subset_groups(lambda s:label(s.get("band"))),
                    "detector":subset_groups(lambda s:label(s.get("detector"))),
                    "snr":subset_groups(snr_bin),
                    "trail_algorithm":subset_groups(lambda s:label(s.get("trailAlgorithm"))),
                    "template_version":subset_groups(lambda s:label(s.get("templateVersion"))),
                    "reason":subset_groups(lambda s:label(byvisit.get(ident(s.get("visit")),{}).get("observation_reason")))}
    flag_pairs={a+"+"+b:sum(flag(r["src"].get(a)) is True and flag(r["src"].get(b)) is True for r in records)
                for a,b in combinations(FLAGS,2)}
    flags_combination=Counter(",".join(k for k in FLAGS if flag(r["src"].get(k)) is True) or "none set"
                              for r in records)
    # Gaps between actual exposure intervals, independent of alert receipt.
    intervals=sorted((v["start_mjd_tai"],v["end_mjd_tai"],v["visit"])
                     for v in visits if v["start_mjd_tai"] is not None and v["end_mjd_tai"] is not None
                     and v["end_mjd_tai"]>=v["start_mjd_tai"])
    gaps=[]; merged=[]
    for a,b,key in intervals:
        if not merged or a>merged[-1][1]:
            if merged:gaps.append({"start_mjd_tai":merged[-1][1],"end_mjd_tai":a,
                                   "seconds":(a-merged[-1][1])*86400,"before_visit":merged[-1][2],"after_visit":key})
            merged.append([a,b,key])
        elif b>merged[-1][1]:merged[-1][1]=b;merged[-1][2]=key
    return {"official_exposures":len(visits),"official_science_exposures":len(science),
            "exposure_types":dict(Counter(v["img_type"] for v in visits)),
            "represented_visits":len(groups),"represented_science_visits":sum(bool(v["quality"]["detections"]) for v in science),
            "unmatched_source_ids":unmatched,"band_mismatch_source_ids":mismatch,
            "midpoint_mismatch_over_10ms_source_ids":midpoint_mismatch,"missing_midpoint_ids":missing_midpoint,
            "joined_detections":sum(len(rows) for rows in groups.values()),
            "visit_tables":tables,"visits":visits,"visit_quality_contrasts":contrasts,
            "measurement_quality":count_quality(records),"quality_groups":quality_groups,
            "flag_intersections":flag_pairs,"flag_combinations":dict(flags_combination),
            "schema_labels":dict(Counter(label(r["schema"]) for r in records)),
            "template_time_fields":{k:stats([r["src"].get(k) for r in records]) for k in
                                    ("templateMjdMin","templateMjdMean","templateMjdMax")},
            "exposure_interval_count":len(intervals),"exposure_seconds_union":sum((b-a)*86400 for a,b,_ in merged),
            "largest_gaps":sorted(gaps,key=lambda x:x["seconds"],reverse=True)[:10]}

def ranks(values):
    out=[0.0]*len(values)
    order=sorted(range(len(values)),key=values.__getitem__)
    i=0
    while i<len(order):
        j=i+1
        while j<len(order) and values[order[j]]==values[order[i]]:j+=1
        for k in range(i,j):out[order[k]]=(i+j-1)/2+1
        i=j
    return out

def correlations(visits):
    groups=defaultdict(list)
    for v in visits:
        if v["img_type"]=="science" and v["quality"]["detections"]:
            groups[(v["reason"],v["band"])].append(v)
    results=[]
    for (reason,band),rows in sorted(groups.items()):
        for metric in ("seeingFwhmGeom","fiveSigmaDepth","skyBrightness","airmass","moonAlt","eff_time_median"):
            for outcome in ("median_snr","trail_rate","cosmic_ray_rate"):
                pairs=[]
                for v in rows:
                    x=v["metrics"][metric];q=v["quality"]
                    if outcome=="median_snr": y=q["snr"]["median"]
                    else:
                        f=q["flags"]["trail_flag" if outcome=="trail_rate" else "pixelFlags_cr"]
                        den=f["set"]+f["clear"];y=f["set"]/den if den else None
                    if x is not None and y is not None:pairs.append((x,y))
                n=len(pairs);rho=None
                if n>=5 and len({x for x,y in pairs})>1 and len({y for x,y in pairs})>1:
                    rho=statistics.correlation(ranks([x for x,y in pairs]),ranks([y for x,y in pairs]))
                results.append({"reason":reason,"band":band,"metric":metric,"outcome":outcome,"visits":n,"spearman_rho":rho})
    return results

def render(r):
    lines=["# Observational selection and measurement quality","",
           f"- Briefing date: {r['report_day']}",f"- Status: {r['status']}",
           f"- Exact retained measurement versions verified: {r['replayed']:,}",
           f"- Replay failures: {len(r['replay_errors'])}",""]
    x=r["analysis"]
    lines += [f"- Official exposures: {x['official_exposures']}",f"- Official science exposures: {x['official_science_exposures']}",
              f"- Represented science visits: {x['represented_science_visits']}",f"- Joined detections: {x['joined_detections']}",
              f"- Unmatched detections: {len(x['unmatched_source_ids'])}",f"- Band mismatches: {len(x['band_mismatch_source_ids'])}",
              f"- Midpoint mismatches >10 ms: {len(x['midpoint_mismatch_over_10ms_source_ids'])}",""]
    for key in ("band","reason","reason+band","target"):
        lines += ["",f"## Science visit representation by {key}","",
                  "| Group | Official science visits | Represented | Representation % | Detections |","|---|---:|---:|---:|---:|"]
        for a in x["visit_tables"][key]:
            lines.append(f"| {' / '.join(a['group']).replace('|','/')} | {a['science_visits']} | {a['represented']} | {100*a['represented']/a['science_visits']:.2f} | {a['detections']} |")
    q=x["measurement_quality"]
    lines += ["","## Measurement quality","",f"- Median SNR: {q['snr']['median']}",f"- All ten briefing flags clear: {q['all_ten_clear']}",
              "| Flag | Set | Clear | Missing |","|---|---:|---:|---:|"]
    for k,v in q["flags"].items():lines.append(f"| {k} | {v['set']} | {v['clear']} | {v['missing']} |")
    lines += ["","### Quality by SNR interval","","| SNR | Detections | Trail flag set | Cosmic-ray flag set |","|---|---:|---:|---:|"]
    for a in x["quality_groups"]["snr"]:
        y=a["quality"];lines.append(f"| {a['group']} | {y['detections']} | {y['flags']['trail_flag']['set']} | {y['flags']['pixelFlags_cr']['set']} |")
    lines += ["","### Trail measurement by native algorithm code","","| Algorithm code | Detections | Flag set |","|---|---:|---:|"]
    for row in x["quality_groups"]["trail_algorithm"]:
        q=row["quality"];lines.append(f"| {row['group']} | {q['detections']} | {q['flags']['trail_flag']['set']} |")
    lines += ["","### Exposure quality by band and representation","","| Band | Represented | Science visits | Median seeing | Median depth |","|---|---|---:|---:|---:|"]
    for row in x["visit_quality_contrasts"]:
        m=row["metrics"];lines.append(f"| {row['band']} | {row['represented']} | {row['visits']} | {m['seeingFwhmGeom']['median']} | {m['fiveSigmaDepth']['median']} |")
    lines += ["","### Descriptive correlations within reason and band","","| Reason | Band | Metric | Outcome | Visits | Spearman rho |","|---|---|---|---|---:|---:|"]
    for row in x.get("stratified_correlations",[]):
        if row["spearman_rho"] is not None:
            lines.append(f"| {row['reason']} | {row['band']} | {row['metric']} | {row['outcome']} | {row['visits']} | {row['spearman_rho']:.3f} |")
    lines += ["","## Official activity by exposure start hour (UTC)","",
              "| UTC hour | Official exposures | Science exposures | Represented science | Joined detections |","|---|---:|---:|---:|---:|"]
    for h,a in x.get("official_start_hour_utc",{}).items():
        lines.append(f"| {h} | {a['official_exposures']} | {a['science_exposures']} | {a['represented_science']} | {a['detections']} |")
    lines += ["","## Actual exposure timing","",f"- Union of exposure intervals: {x['exposure_seconds_union']:.1f} s",
              "- Largest inter-exposure gaps (UTC timestamps, duration seconds):"]
    for g in x["largest_gaps"][:5]:lines.append(f"- {g.get('start_utc',g['start_mjd_tai'])} to {g.get('end_utc',g['end_mjd_tai'])}: {g['seconds']:.1f} s")
    lines += ["","## Scientific limitations",""]+["- "+s for s in r["limitations"]]
    return "\n".join(lines)+"\n"

def analyze(ev, db, official_root, briefing_sha256=None):
    c=ev["context"]["official_visits"]
    require(c["status"]=="VERIFIED","Official context unavailable")
    official=c["report"]; h=official["official_parquet_sha256"]
    day=datetime.strptime(str(official["day_obs"]),"%Y%m%d").date().isoformat()
    parquet=official_root/day/(h+".parquet")
    require(digest(parquet)==h,"Official dataset fingerprint mismatch")
    reconciliation=Path(c["reconciliation_path"])
    require(digest(reconciliation)==c["reconciliation_sha256"],"Reconciliation fingerprint mismatch")
    import pyarrow.parquet as pq
    raw=pq.read_table(parquet).to_pylist()
    require(all(r["day_obs"]==official["day_obs"] for r in raw),"Official observation date mismatch")
    records,errors=replay(db,ev)
    analysis=summarize(records,raw)
    from astropy.time import Time
    from astropy.utils import iers
    iers.conf.auto_download=False
    hours=defaultdict(lambda:{"official_exposures":0,"science_exposures":0,"represented_science":0,"detections":0})
    for v in analysis["visits"]:
        t=v["start_mjd_tai"]
        if t is None:continue
        v["start_utc"]=str(Time(t,format="mjd",scale="tai").utc.isot)
        if v["end_mjd_tai"] is not None:
            v["end_utc"]=str(Time(v["end_mjd_tai"],format="mjd",scale="tai").utc.isot)
        hour_counts=hours[v["start_utc"][:13]+":00"]
        hour_counts["official_exposures"]+=1
        hour_counts["science_exposures"]+=v["img_type"]=="science"
        hour_counts["represented_science"]+=v["img_type"]=="science" and v["quality"]["detections"]>0
        hour_counts["detections"]+=v["quality"]["detections"]
    analysis["official_start_hour_utc"]=dict(sorted(hours.items()))
    for g in analysis["largest_gaps"]:
        for key in ("start","end"):
            g[key+"_utc"]=str(Time(g[key+"_mjd_tai"],format="mjd",scale="tai").utc.isot)
    analysis["stratified_correlations"]=correlations(analysis["visits"])
    checks={"exact_replay":not errors and len(records)==ev["night_count"],
            "official_exposure_count":analysis["official_exposures"]==official["official_visits"],
            "visit_count":analysis["represented_visits"]==ev["distinct_visits"],
            "all_detections_joined":analysis["joined_detections"]==ev["night_count"],
            "band_agreement":not analysis["band_mismatch_source_ids"],
            "midpoint_agreement":not analysis["midpoint_mismatch_over_10ms_source_ids"] and not analysis["missing_midpoint_ids"],
            "native_flags_reproduced":all(analysis["measurement_quality"]["flags"][k]["set"]==ev["flags"].get(k,0)
                                          and analysis["measurement_quality"]["flags"][k]["missing"]==ev["missing_flags"].get(k,0) for k in FLAGS)}
    result={"schema_version":1,"generated_utc":datetime.now(timezone.utc).isoformat(),"report_day":ev["report_day"],
            "briefing_sha256":briefing_sha256, "membership_sha256":sha(json.dumps(ev["measurements"],sort_keys=True,separators=(",",":"))),"official_parquet_sha256":h,"reconciliation_sha256":c["reconciliation_sha256"],
            "replayed":len(records),"replay_errors":errors,"analysis":analysis,"checks":checks,
            "status":"PASS" if all(checks.values()) else "REVIEW_REQUIRED",
            "limitations":["Visit representation is not alert completeness or sensitivity.",
             "Science visit denominators exclude alignment and engineering exposures. All exposures retained in operational timeline.",
             "Reference-template metadata exists for retained detections only; missing alerts cannot establish template absence.",
             "Sampling, field, observing purpose and filter are confounded; comparisons are descriptive.",
             "Quality flags are measurement diagnostics; no new quality criteria applied.",
             "Published SDM APDB schema describes trail_flag as a failed trail algorithm/fit quality check and pixelFlags_cr as a cosmic-ray footprint flag; exact packet-schema mapping remains to be verified.",
             "Exposure-time measurements cannot establish conditions during gaps. Gap cause is not inferred.",
             "Replayed stored payload hashes do not constitute raw acquisition-file replay.",
             "Spearman coefficients are descriptive within represented science visit strata (reason and filter); repeated visits and small samples limit inference.",
             "No trail algorithm ran for code 0 in the published schema; code 3 denotes trail-model fitting and codes 1/2 moment-based assessment. Packet schema version remains unverified."]}
    return result

def save(result,out):
    out.mkdir(parents=True,exist_ok=False)
    ep=out/"selection-evidence.json"
    ep.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    mp=out/"selection-summary.md";mp.write_text(render(result))
    (out/"MANIFEST.sha256").write_text("".join(digest(p)+"  "+p.name+"\n" for p in (ep,mp)))
    return ep,mp

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence",type=Path,required=True);p.add_argument("--sha256",required=True)
    p.add_argument("--db",type=Path,default=Path.home()/"rubin-live/cumulative/measurements.sqlite3")
    p.add_argument("--official-root",type=Path,default=Path("/srv/research/data/rubin/meteorology/direct-observatory/visits"))
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    require(digest(a.evidence)==a.sha256,"Briefing evidence fingerprint mismatch")
    ev=json.loads(a.evidence.read_text())
    result=analyze(ev,a.db,a.official_root,a.sha256)
    save(result,a.out)
    print(render(result));print("Checks:",result["checks"])
    require(result["status"]=="PASS","Validation requires review; reports retained")
if __name__=="__main__":main()
