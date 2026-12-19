"""Compare existing fingerprinted weather publication with official exposures.
No new acquisition, no recalculation of cloud classes or inference of dome state."""
import json
import re
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path
from statistics import median
from operations import dt,iso,interval_partition,require,digest
from radio_review import sidecar

PRODUCTS={"mask":"goes19","height":"goes19-height","optical_depth":"goes19-codf","cloud_phase":"goes19-actpf"}

def read_publication(report,root,repo):
    day=report["report_day"]
    end=dt(day+"T00:00:00+00:00")
    night=root/"nights"/((end-timedelta(days=1)).strftime("%Y-%m-%d")+"_"+end.strftime("%d"))
    md=repo/"reports/daily"/day.replace("-","/")/"weather-observability.md"
    require(md.is_file() and digest(md)==report["weather_report_sha256"],"Weather report missing or fingerprint changed")
    text=md.read_text()
    h=re.findall(r"^SHA256: `([0-9a-f]{64})`$",text,re.M)
    require(len(h)==1,"Missing exact weather publication hash")
    p=night/"reports"/("comparison-"+h[0]+".json")
    require(digest(p)==h[0],"Weather comparison fingerprint mismatch")
    d=json.loads(p.read_text())
    require(d["schema_version"]==1 and d["comparison_version"]=="0.1.0","Unexpected weather comparison schema")
    return d,night,p,h[0]

def nominal(t):
    return t.replace(minute=t.minute//10*10,second=0,microsecond=0)

def check_product(row,key,night):
    v=row[key]
    name=v["source_file"]
    require(Path(name).name==name and name.endswith(".nc"),"Unsafe satellite evidence filename")
    p=night/PRODUCTS[key]/"results"/(name+".json")
    require(p.is_file() and digest(p)==v["result_sha256"],"Satellite result missing or fingerprint mismatch: "+name)
    original=json.loads(p.read_text())
    require(original=={k:x for k,x in v.items() if k!="result_sha256"},"Satellite result payload disagreement")
    return {"path":str(p),"result_sha256":v["result_sha256"],"source_file":name,"source_sha256":v["source_sha256"]}

def source_scan(row,night):
    m=row["mask"]
    a,b=dt(m["start_utc"]),dt(m["end_utc"])
    require(a<b,"Invalid satellite interval")
    require(abs((dt(row["midpoint_utc"])-(a+(b-a)/2)).total_seconds())<0.01,"Scan midpoint mismatch")
    key=(m["satellite"],m["start_utc"],m["end_utc"])
    products={}
    for k in PRODUCTS:
        v=row[k]
        require((v["satellite"],v["start_utc"],v["end_utc"])==key,"Satellite product time mismatch")
        products[k]=check_product(row,k,night)
    return {"scan_start_utc":iso(a),"scan_end_utc":iso(b),"scan_midpoint_utc":row["midpoint_utc"],
            "state":row["combined_state"],"solar_period":row["solar_period"],"solar_altitude_deg":row["solar_altitude_deg"],
            "mask_central_pixel":m["central_pixel"],"height_central_pixel":row["height"]["central_pixel"],
            "mask_regions":m["regions"],"height_regions":row["height"]["regions"],
            "optical_depth":row["optical_depth"],"cloud_phase":row["cloud_phase"],
            "surface_nearest":row.get("surface_nearest"),"products":products}

def compare(ops,scans):
    start,end=map(dt,ops["window_utc"])
    require(start==nominal(start) and end==nominal(end),"Expected ten-minute reporting window boundaries")
    allrows=ops["exposures"]
    science=[r for r in allrows if r["labels"]["img_type"]=="science"]
    frames=ops["sky"]["frames"]
    started=defaultdict(list)
    for r in allrows:
        if r["start_utc"]:
            a=dt(r["start_utc"])
            if start<=a<end:started[nominal(a)].append(r)
    bins=[]; a=start
    while a<end:
        b=a+timedelta(minutes=10)
        scan=scans.get(a)
        rows=started[a]; sci=[r for r in rows if r["labels"]["img_type"]=="science"]
        allsec,_=interval_partition(allrows,a,b)
        scisec,_=interval_partition(science,a,b)
        sky=[f for f in frames if a<=dt(f["capture_utc"])<b]
        near=None
        if scan and frames:
            t=dt(scan["scan_midpoint_utc"])
            f=min(frames,key=lambda x:abs((dt(x["capture_utc"])-t).total_seconds()))
            offset=(dt(f["capture_utc"])-t).total_seconds()
            if abs(offset)<=300:near={"capture_utc":f["capture_utc"],"sha256":f["sha256"],"offset_seconds":offset}
        bins.append({"start_utc":iso(a),"end_utc":iso(b),"weather":scan,
                     "recorded_exposure_seconds":allsec,"recorded_science_exposure_seconds":scisec,
                     "exposure_starts":len(rows),"science_starts":len(sci),"science_visit_ids":[r["visit"] for r in sci],
                     "camera_frames":[{"capture_utc":r["capture_utc"],"sha256":r["sha256"]} for r in sky],
                     "nearest_camera_to_scan":near})
        a=b
    groups=defaultdict(lambda:{"bins":0,"bins_with_recorded_science":0,"science_starts":0,"science_seconds":0.0,"camera_matches":0})
    quality=defaultdict(list)
    index={r["visit"]:r for r in science}
    for x in bins:
        w=x["weather"]
        key=(w["solar_period"],w["state"]) if w else ("UNAVAILABLE","UNAVAILABLE")
        g=groups[key];g["bins"]+=1;g["bins_with_recorded_science"]+=x["recorded_science_exposure_seconds"]>0
        g["science_starts"]+=x["science_starts"];g["science_seconds"]+=x["recorded_science_exposure_seconds"]
        g["camera_matches"]+=x["nearest_camera_to_scan"] is not None
        for vid in x["science_visit_ids"]:
            r=index[vid];quality[(key[0],key[1],r["labels"]["band"] or "unknown",r["labels"]["observation_reason"] or "unknown")].append(r)
    q=[]
    for (period,state,band,reason),rows in sorted(quality.items()):
        m={}
        for k in ("seeingFwhmGeom","skyBrightness","fiveSigmaDepth","eff_time_median","airmass","humidity","wind_speed","moonAlt"):
            values=[r["metrics"][k] for r in rows if r["metrics"][k] is not None]
            m[k]={"available":len(values),"median":median(values) if values else None}
        q.append({"solar_period":period,"state":state,"band":band,"reason":reason,"visits":len(rows),"metrics":m})
    return bins,[{"solar_period":k[0],"state":k[1],**v} for k,v in sorted(groups.items())],q

def assess(report,output,generation,root,repo):
    ops=sidecar(report,output,generation,"rubin_operations")
    raw,night,p,h=read_publication(report,root,repo)
    start,end=map(dt,ops["window_utc"])
    wstart,wend=map(dt,(raw["window_start_utc"],raw["window_end_utc"]))
    require(start<=wstart<wend<=end,"Published weather interval outside briefing window")
    scans={}
    for row in raw["observations"]:
        scan=source_scan(row,night)
        a=nominal(dt(scan["scan_start_utc"]))
        require(wstart<=a<wend and a not in scans,"Unexpected/duplicate nominal satellite slot")
        scans[a]=scan
    require(len(scans)==raw["satellite"]["validated_pairs"],"Satellite population disagreement")
    dmc=[]
    for r in raw["dmc_provider_evidence"]:
        f=Path(r["path"]).resolve()
        require(f.is_relative_to((root/"dmc").resolve()),"DMC path outside evidence root")
        require(digest(f)==r["sha256"],"Surface provider fingerprint mismatch")
        dmc.append(r)
    bins,groups,quality=compare(ops,scans)
    checks={"exact_weather_publication":True,"satellite_result_fingerprints":True,
            "surface_provider_fingerprints":True,
            "official_exposure_union_reconciles":abs(sum(b["recorded_exposure_seconds"] for b in bins)-ops["recorded_exposure_seconds"])<0.001,
            "all_sky_frames_reconcile":sum(len(b["camera_frames"]) for b in bins)==ops["sky"]["verified_unique_frames"]}
    return {"schema":"rubin-weather-calibration/1","status":"PASS" if all(checks.values()) else "REVIEW_REQUIRED",
            "report_day":report["report_day"],"mode":report["mode"],"briefing_generation":generation,
            "weather_publication":str(p),"weather_publication_sha256":h,"weather_report_sha256":report["weather_report_sha256"],
            "operations_sha256":report["rubin_operations"]["sha256"],"dmc_provider_evidence":dmc,
            "published_weather_window_utc":[iso(wstart),iso(wend)],"report_window_utc":[iso(start),iso(end)],
            "expected_bins":len(bins),"weather_bins":sum(b["weather"] is not None for b in bins),
            "unavailable_bins":sum(b["weather"] is None for b in bins),
            "checks":checks,"bins":bins,"state_groups":groups,"quality_strata":quality,
            "limitations":["Nominal ten-minute bins are temporal comparisons, not continuous cloud measurements.",
                           "Satellite result bytes and published weather evidence replayed; original raw NetCDF hashes not replayed by this module.",
                           "Weather publication may intentionally end before full observing window; missing bins are not clear skies.",
                           "Camera images are linked by timestamps, not interpreted for cloud amount.",
                           "State labels are existing meteorological diagnostics, not calibrated cloud truth or telescope decisions.",
                           "Science exposure interval union is not shutter-open time.",
                           "No recorded exposures does not establish inability to observe; exposure-time metrics cannot represent non-exposure times.",
                           "Band, observing purpose, geometry, time and weather are confounded. Descriptive single-night comparisons do not establish causal effects.",
                           "No new acceptance criteria, external acquisition or cloud-motion model."]}
