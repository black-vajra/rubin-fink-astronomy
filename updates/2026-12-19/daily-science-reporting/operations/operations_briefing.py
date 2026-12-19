import json
from pathlib import Path
from operations import collect,digest

ROOT=Path("/srv/research/data/rubin/meteorology/direct-observatory")
def build(report,output,generation):
    try:
        d=collect(report,output,generation,ROOT)
        dest=output/"operations"/(report["mode"]+"-"+generation)
        dest.mkdir(parents=True,exist_ok=False)
        p=dest/"operations-evidence.json"
        p.write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")
        return {"status":d["status"],"evidence":p.relative_to(output).as_posix(),"sha256":digest(p),
                "exposure_types":d["exposure_types"],"observation_reasons":d["observation_reasons"],
                "official_day_obs":d["official_day_obs"],"recorded_exposure_seconds":d["recorded_exposure_seconds"],
                "window_seconds":d["window_seconds"],"invalid_exposure_intervals":len(d["invalid_exposure_intervals"]),
                "largest_internal_gaps":sorted([g for g in d["gaps"] if g["kind"]=="INTER_EXPOSURE"],key=lambda g:-g["seconds"])[:5],
                "hours": [{k:v for k,v in r.items() if k!="exposure_start_metrics"} for r in d["hours"]],
                "sky_frames":d["sky"]["verified_unique_frames"],"sky_invalid":len(d["sky"]["invalid_receipts"]),
                "sky_median_spacing":d["sky"]["median_capture_spacing_seconds"],
                "sky_max_spacing":d["sky"]["largest_capture_spacing"],"dome_status":d["dome_status"],
                "science_metrics":d["science_metrics"],"checks":d["checks"]}
    except Exception as e:
        print("Official operational investigation unavailable:",e)
        return {"status":"UNAVAILABLE","reason":str(e)}

def render(p):
    lines=["","## Official Rubin operational chronology","",f"- Validation: {p['status']}"]
    if "evidence" not in p:return lines+[f"- Reason: {p.get('reason','Unavailable')}",""]
    lines += [f"- Evidence: `{p['evidence']}`",f"- SHA256: `{p['sha256']}`",
              f"- Official day_obs: {p['official_day_obs']}",
              "- Exposure types: "+", ".join(f"{k}={v}" for k,v in sorted(p["exposure_types"].items())),
              f"- Recorded exposure interval union: {p['recorded_exposure_seconds']/3600:.2f} h of {p['window_seconds']/3600:.2f} h reporting window.",
              f"- Invalid or missing intervals: {p['invalid_exposure_intervals']}",
              f"- Verified all-sky images: {p['sky_frames']}; invalid receipts: {p['sky_invalid']}",
              f"- Median camera capture spacing (seconds): {p['sky_median_spacing']}",
              f"- Dome status: {p['dome_status']}","","| UTC hour starting | Recorded exposure min | Science starts | All starts | Sky frames |","|---|---:|---:|---:|---:|"]
    for h in p["hours"]:
        lines.append(f"| {h['start_utc'][0:16]} | {h['recorded_exposure_seconds']/60:.2f} | {h['science_started']} | {h['exposures_started']} | {h['sky_frames']} |")
    lines += ["","| Largest internal gaps (UTC) | Minutes | Sky frames | Cause |","|---|---:|---:|---|"]
    for g in p["largest_internal_gaps"]:
        lines.append(f"| {g['start_utc']} – {g['end_utc']} | {g['seconds']/60:.2f} | {g['verified_sky_frames']} | Unestablished |")
    lines += ["","| Science exposure metric (native units) | Available | Median |","|---|---:|---:|"]
    for k in ("air_temp","pressure","humidity","wind_speed","dimm_seeing","seeingFwhmGeom","skyBrightness","fiveSigmaDepth","airmass","cloud","moonAlt","moonDistance","moonPhase"):
        s=p["science_metrics"][k];lines.append(f"| {k} | {s['available']} | {s.get('median','Unavailable')} |")
    return lines+["","- Interval union is not shutter-open duration or duty cycle.",
                  "- Exposure-time conditions do not establish conditions during gaps.",
                  "- Camera evidence is independently retained; no cloud or dome-state inference performed.",""]
