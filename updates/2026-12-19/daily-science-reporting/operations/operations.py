"""Reconcile official Rubin exposure intervals and local camera receipts.
Read only; no status feeds are guessed or queried."""
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import statistics
from observational_selection import digest, number
from radio_review import sidecar

UTC=timezone.utc
FIELDS=("exp_time","shut_time","dark_time","air_temp","pressure","humidity","wind_speed",
        "wind_dir","dimm_seeing","seeingFwhmGeom","seeingFwhmEff","skyBrightness",
        "fiveSigmaDepth","eff_time_median","airmass","cloud","moonAlt","moonAz","moonDistance",
        "moonPhase","sunAlt","sunAz","slewTime","visitTime","overhead","altitude","azimuth")
LABELS=("img_type","band","physical_filter","observation_reason","science_program","target_name",
        "scheduler_note","scheduler_note_opsim","note","can_see_sky","simulated","emulated")
def require(ok, message):
    if not ok: raise ValueError(message)

def safe_child(root,name):
    require(Path(name).name==name,"Unsafe evidence name")
    p=(root/name).resolve()
    require(p.is_relative_to(root.resolve()),"Evidence outside directory")
    return p

def dt(s):
    x=datetime.fromisoformat(s.replace("Z","+00:00"))
    require(x.tzinfo is not None,"Timezone missing")
    return x.astimezone(UTC)

def iso(x): return x.isoformat()
def summary(rows):
    out={}
    for k in FIELDS:
        vals=[r["metrics"][k] for r in rows if r["metrics"][k] is not None]
        out[k]={"available":len(vals),"missing":len(rows)-len(vals)}
        # Azimuths and wind direction are circular; do not calculate linear statistics.
        if k not in ("wind_dir","moonAz","sunAz","azimuth") and vals:
            out[k].update(minimum=min(vals),median=statistics.median(vals),maximum=max(vals))
    return out

def interval_partition(rows,start,end):
    """Union of supplied exposure ranges; complement within requested window."""
    pieces=[]
    for r in rows:
        if r["start_utc"] is None or r["end_utc"] is None: continue
        a,b=dt(r["start_utc"]),dt(r["end_utc"])
        if b<=a:continue
        a,b=max(a,start),min(b,end)
        if a<b: pieces.append((a,b,r["visit"]))
    merged=[]
    for a,b,i in sorted(pieces):
        if not merged or a>merged[-1][1]:
            merged.append([a,b,i,i])
        elif b>merged[-1][1]:
            merged[-1][1]=b;merged[-1][3]=i
    gaps=[]; cursor=start; before=None
    for a,b,first,last in merged:
        if a>cursor: gaps.append((cursor,a,before,first))
        cursor=b;before=last
    if cursor<end:gaps.append((cursor,end,before,None))
    total=sum((b-a).total_seconds() for a,b,_,_ in merged)
    return total,[{"start_utc":iso(a),"end_utc":iso(b),"seconds":(b-a).total_seconds(),
                   "before_visit":before,"after_visit":after,
                   "kind":"INTER_EXPOSURE" if before and after else "WINDOW_BOUNDARY",
                   "cause":"NOT_ESTABLISHED"} for a,b,before,after in gaps]

def sky_inventory(root,start,end):
    frames={}; errors=[]; repeats=0
    day=start.date()
    while day<=end.date():
        d=root/"sky"/day.strftime("%Y/%m/%d")
        for p in sorted(d.glob("receipt-*.json")):
            try:
                obj=json.loads(p.read_text())
                meta=obj["camera_metadata"][0]
                stamp=datetime.strptime(meta["DateTimeOriginal"]+meta["OffsetTimeOriginal"],
                                        "%Y:%m:%d %H:%M:%S%z").astimezone(UTC)
                if not start<=stamp<end:continue
                image=safe_child(d,obj["image"]);h=obj["sha256"]
                require(digest(image)==h,"Image fingerprint mismatch")
                require(image.stat().st_size==obj["bytes"],"Image size mismatch")
                if h in frames:
                    require(frames[h]["capture_utc"]==iso(stamp),"Conflicting timestamp for same image")
                    repeats+=1;continue
                frames[h]={"capture_utc":iso(stamp),"sha256":h,"bytes":obj["bytes"],
                           "receipt":str(p),"receipt_sha256":digest(p),"image":str(image),
                           "retrieved_utc":obj.get("retrieved_utc")}
            except Exception as exc:
                errors.append({"receipt":str(p),"error":str(exc)})
        day+=timedelta(days=1)
    rows=sorted(frames.values(),key=lambda r:r["capture_utc"])
    times=[dt(r["capture_utc"]) for r in rows]
    intervals=[{"start_utc":iso(a),"end_utc":iso(b),"seconds":(b-a).total_seconds()}
               for a,b in zip(times,times[1:])]
    return {"frames":rows,"verified_unique_frames":len(rows),"duplicate_receipts":repeats,
            "invalid_receipts":errors,"median_capture_spacing_seconds":statistics.median([g["seconds"] for g in intervals]) if intervals else None,
            "largest_capture_spacing":max(intervals,key=lambda g:g["seconds"]) if intervals else None,
            "capture_intervals":intervals,"interpretation":"NOT_PERFORMED"}

def collect(report,output,generation,root):
    sel=sidecar(report,output,generation,"observational_selection")
    c=report["context"]["official_visits"]
    require(c["status"]=="VERIFIED","Official context unavailable")
    official=c["report"]; h=official["official_parquet_sha256"]
    require(sel["official_parquet_sha256"]==h and sel["reconciliation_sha256"]==c["reconciliation_sha256"],
            "Official selection evidence disagrees")
    day=datetime.strptime(str(official["day_obs"]),"%Y%m%d").date().isoformat()
    p=safe_child(root/"visits"/day,h+".parquet")
    require(digest(p)==h,"Parquet fingerprint mismatch")
    import pyarrow.parquet as pq
    from astropy.time import Time
    from astropy.utils import iers
    iers.conf.auto_download=False
    raw=pq.read_table(p).to_pylist()
    require(len(raw)==official["official_visits"],"Exposure count mismatch")
    byid={str(v["visit"]):v for v in sel["analysis"]["visits"]}
    rows=[];ids=set()
    def convert(x):
        return str(Time(x,format="mjd",scale="tai").utc.isot)+"Z" if x is not None else None
    for r in raw:
        oid=str(r["visit_id"])
        require(r["day_obs"]==official["day_obs"] and oid not in ids and oid in byid,"Exposure identity mismatch")
        ids.add(oid)
        a,b,mid=[number(r.get(k)) for k in ("obs_start_mjd","obs_end_mjd","exp_midpt_mjd")]
        labels={k:r.get(k) for k in LABELS}
        for k,v in labels.items():
            if isinstance(v,float) and not math.isfinite(v):labels[k]=None
        rows.append({"visit":oid,"start_mjd_tai":a,"end_mjd_tai":b,"mid_mjd_tai":mid,
                     "start_utc":convert(a),"end_utc":convert(b),"mid_utc":convert(mid),
                     "labels":labels,"metrics":{k:number(r.get(k)) for k in FIELDS},
                     "local_detections":byid[oid]["quality"]["detections"]})
    require(ids==set(byid),"Exposure population mismatch")
    rows.sort(key=lambda r:(r["start_mjd_tai"] is None,r["start_mjd_tai"] or 0,r["visit"]))
    start,end=map(dt,report["observation_window_utc"])
    sky=sky_inventory(root,start,end)
    occupied,gaps=interval_partition(rows,start,end)
    invalid_intervals=[r["visit"] for r in rows if r["start_mjd_tai"] is None or r["end_mjd_tai"] is None or r["end_mjd_tai"]<=r["start_mjd_tai"]]
    indexed={r["visit"]:r for r in rows}
    frames=[dt(r["capture_utc"]) for r in sky["frames"]]
    for g in gaps:
        a,b=dt(g["start_utc"]),dt(g["end_utc"])
        g["verified_sky_frames"]=sum(a<=t<b for t in frames)
        for k in ("before","after"):
            r=indexed.get(g[k+"_visit"])
            g[k+"_exposure_context"]={**r["labels"],"metrics":r["metrics"]} if r else None
    hours=[]; a=start
    while a<end:
        b=min(end,a.replace(minute=0,second=0,microsecond=0)+timedelta(hours=1))
        started=[r for r in rows if r["start_utc"] and a<=dt(r["start_utc"])<b]
        sec,_=interval_partition(rows,a,b)
        hours.append({"start_utc":iso(a),"end_utc":iso(b),"exposures_started":len(started),
                      "science_started":sum(r["labels"]["img_type"]=="science" for r in started),
                      "recorded_exposure_seconds":sec,"sky_frames":sum(a<=t<b for t in frames),
                      "exposure_start_metrics":summary(started)})
        a=b
    types=dict(Counter(r["labels"]["img_type"] or "unknown" for r in rows))
    reasons=dict(Counter(r["labels"]["observation_reason"] or "unknown" for r in rows))
    science=[r for r in rows if r["labels"]["img_type"]=="science"]
    checks={"science_count":len(science)==sel["analysis"]["official_science_exposures"],
            "local_detection_count":sum(r["local_detections"] for r in rows)==report["night_count"],
            "window_partition":abs(occupied+sum(g["seconds"] for g in gaps)-(end-start).total_seconds())<0.001,
            "sky_receipt_integrity":not sky["invalid_receipts"]}
    return {"schema":"rubin-operations/1","status":"PASS" if all(checks.values()) else "REVIEW_REQUIRED",
            "report_day":report["report_day"],"mode":report["mode"],"briefing_generation":generation,
            "official_day_obs":official["day_obs"],"official_parquet_sha256":h,"selection_sha256":report["observational_selection"]["sha256"],
            "window_utc":[iso(start),iso(end)],"checks":checks,"exposure_types":types,"observation_reasons":reasons,
            "exposures":rows,"invalid_exposure_intervals":invalid_intervals,"recorded_exposure_seconds":occupied,
            "window_seconds":(end-start).total_seconds(),"gaps":gaps,"hours":hours,"sky":sky,
            "science_metrics":summary(science),"all_exposure_metrics":summary(rows),
            "dome_status":"CONTINUOUS_STATUS_NOT_ACQUIRED","operational_gap_explanations":"NOT_ESTABLISHED",
            "limitations":["Official-day exposure population and clipped report-window interval totals are distinct.",
                           "Exposure interval union is not shutter-open time or telescope duty cycle.",
                           "Gap means no recorded exposure interval; source completeness and gap cause are not established.",
                           "Exposure-associated measurements do not describe unobserved periods.",
                           "Provider labels, notes and native units retained; can_see_sky is not a dome-status time series.",
                           "All-sky receipt coverage is not cloud classification or confirmation of observability.",
                           "No external requests, new acquisitions or modifications."]}
