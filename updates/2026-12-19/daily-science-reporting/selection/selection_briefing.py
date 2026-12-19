"""Daily summary adapter; detailed evidence stays in per-generation sidecar."""
from pathlib import Path
from observational_selection import analyze, save, digest

def build(report,output,generation):
    try:
        result=analyze(report,Path.home()/"rubin-live/cumulative/measurements.sqlite3",
                       Path("/srv/research/data/rubin/meteorology/direct-observatory/visits"))
        result["briefing_generation"]=generation
        result["mode"]=report["mode"]
        ep,mp=save(result,output/"selection"/(report["mode"]+"-"+generation))
        x=result["analysis"]
        return {"status":result["status"],"evidence":ep.relative_to(output).as_posix(),"sha256":digest(ep),
                "summary":mp.relative_to(output).as_posix(),"summary_sha256":digest(mp),
                "membership_sha256":result["membership_sha256"],"checks":result["checks"],
                "official_science":x["official_science_exposures"],"represented":x["represented_science_visits"],
                "replayed":result["replayed"],"quality":x["measurement_quality"],
                "by_reason_band":x["visit_tables"]["reason+band"],
                "trail_algorithm":x["quality_groups"]["trail_algorithm"],
                "largest_gaps":x["largest_gaps"][:3],
                "correlations_available":sum(r["spearman_rho"] is not None for r in x["stratified_correlations"])}
    except Exception as exc:
        print("Observational selection analysis unavailable:",exc)
        return {"status":"UNAVAILABLE","reason":str(exc)}

def render(p):
    lines=["","## Observational selection and measurement quality","",f"- Validation: {p['status']}"]
    if "evidence" not in p:return lines+[f"- Reason: {p.get('reason','unavailable')}",""]
    lines += [f"- Evidence: `{p['evidence']}`",f"- Evidence SHA256: `{p['sha256']}`",
              f"- Detailed report: `{p['summary']}`",f"- Exact stored detection and payload versions verified: {p['replayed']:,}",
              f"- Official science visits: {p['official_science']:,}",
              f"- Represented science visits: {p['represented']:,}","",
              "| Observation reason / band | Science visits | Represented | Detections |","|---|---:|---:|---:|"]
    for g in p["by_reason_band"]:
        lines.append(f"| {' / '.join(g['group']).replace('|','/')} | {g['science_visits']} | {g['represented']} | {g['detections']} |")
    q=p["quality"];f=q["flags"]
    lines += ["",f"- All ten briefing flags clear: {q['all_ten_clear']:,}",
              f"- Trail measurement flagged: {f['trail_flag']['set']:,}",
              f"- Cosmic-ray footprint flag: {f['pixelFlags_cr']['set']:,}; centroid-region flag: {f['pixelFlags_crCenter']['set']:,}",
              "", "| Trail algorithm code | Detections | Trail flag set |","|---|---:|---:|"]
    for g in p["trail_algorithm"]:
        q=g["quality"];lines.append(f"| {g['group']} | {q['detections']} | {q['flags']['trail_flag']['set']} |")
    if p["largest_gaps"]:
        g=p["largest_gaps"][0]
        lines += ["",f"- Largest interval between recorded exposures: {g['seconds']:.1f} s ({g['start_utc']} to {g['end_utc']} UTC). Cause unestablished."]
    lines += [f"- Computable descriptive visit-level correlations: {p['correlations_available']}. See detailed report.",
              "- Visit representation is not alert completeness; no new quality screening criteria applied.",""]
    return lines
