import json
from pathlib import Path
from weather_calibration import assess,digest

ROOT=Path("/srv/research/data/rubin/meteorology")
REPO=Path.home()/"rubin-fink-astronomy"
def build(report,output,generation):
    try:
        d=assess(report,output,generation,ROOT,REPO)
        dest=output/"weather-calibration"/(report["mode"]+"-"+generation)
        dest.mkdir(parents=True,exist_ok=False)
        p=dest/"calibration-evidence.json"
        p.write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")
        return {k:d[k] for k in ("status","expected_bins","weather_bins","unavailable_bins","published_weather_window_utc","state_groups","checks")} | {
            "evidence":p.relative_to(output).as_posix(),"sha256":digest(p),
            "quality_strata":len(d["quality_strata"])}
    except Exception as e:
        print("Meteorological calibration unavailable:",e)
        return {"status":"UNAVAILABLE","reason":str(e)}

def render(p):
    lines=["","## Independent meteorological calibration","",f"- Validation: {p['status']}"]
    if "evidence" not in p:return lines+[f"- Reason: {p.get('reason','Unavailable')}",""]
    lines += [f"- Evidence: `{p['evidence']}`",f"- SHA256: `{p['sha256']}`",
              f"- Published weather bins: {p['weather_bins']} of {p['expected_bins']}; unavailable: {p['unavailable_bins']}",
              f"- Descriptive band/reason/weather strata: {p['quality_strata']}",
              "","| Solar period / satellite diagnostic | Bins | Bins with recorded science | Science starts | Science interval min | Camera matches |",
              "|---|---:|---:|---:|---:|---:|"]
    for g in p["state_groups"]:
        lines.append(f"| {g['solar_period']} / {g['state']} | {g['bins']} | {g['bins_with_recorded_science']} | {g['science_starts']} | {g['science_seconds']/60:.2f} | {g['camera_matches']} |")
    return lines+["","- Existing weather diagnostics compared with official exposure intervals, not sampled Fink detection counts.",
                  "- Unavailable weather bins are retained, not classified as clear.",
                  "- Camera timestamps are linked; cloud truth and dome state are not inferred.",
                  "- Descriptive comparisons only; no weather-related operational cause is claimed.",""]
