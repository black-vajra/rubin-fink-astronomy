"""Bounded nightly target investigation; no changes to scientific acceptance."""
from pathlib import Path
import json
from recurring_objects import investigate, digest

HOME = Path.home()
DB = HOME / "rubin-live/cumulative/measurements.sqlite3"
RUNS = HOME / "rubin-live/cumulative/runs"
OFFICIAL = Path("/srv/research/data/rubin/meteorology/direct-observatory/visits")

def build(report, output, generation):
    try:
        result = investigate(report, DB, RUNS, OFFICIAL)
        out = output / "recurrence" / (report["mode"] + "-" + generation)
        out.mkdir(parents=True, exist_ok=False)
        evidence = out / "object-evidence.json"
        result["briefing_generation"] = generation
        result["mode"] = report["mode"]
        evidence.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
        rows = []
        for oid, r in result["object_summaries"].items():
            groups = [g for g in r["quality_controlled_template_groups"]
                      if g["diagnostic_subset"]["descriptive_reduced_chi2"] is not None]
            maxgroup = max(groups, key=lambda x: x["diagnostic_subset"]["descriptive_reduced_chi2"]) if groups else None
            rows.append({"object_id": oid, "reference": r["reference_detections"],
                         "active": r["active_provenance_verified"], "visits": r["distinct_visits"],
                         "dates": len(r["utc_dates"]), "candidate_bands": r["historical_candidate_bands"],
                         "max_diagnostic_group": maxgroup})
        return {"status": result["status"], "evidence": evidence.relative_to(output).as_posix(),
                "sha256": digest(evidence), "reference_membership_sha256": result["reference_membership_sha256"],
                "replayed": result["reference_measurements_replayed"],
                "current_target_count": len(result["current_measurements"]),
                "historical_provenance_failures": result["historical_provenance_failures"],
                "current_provenance_failures": result["current_target_provenance_failures"],
                "objects": rows, "extremes": result["extreme_measurements"]}
    except Exception as exc:
        print("Recurring-object investigation unavailable:", exc)
        return {"status": "UNAVAILABLE", "reason": str(exc)}

def render(p):
    lines = ["", "## Recurring-object and extreme-measurement investigation", "",
             f"- Validation: {p['status']}"]
    if "evidence" not in p:
        return lines + [f"- Reason: {p.get('reason','unavailable')}", ""]
    lines += [f"- Evidence: `{p['evidence']}`",
              f"- Evidence SHA256: `{p['sha256']}`",
              f"- Historical nightly measurements replayed: {p['replayed']}",
              f"- Current target measurements: {p['current_target_count']}",
              f"- Current targeted provenance failures: {p['current_provenance_failures']}",
              "", "| Object | Night | Active verified | Visits | Dates | Candidate bands | Diagnostic max reduced chi-square (band, n) |",
              "|---|---:|---:|---:|---:|---|---|"]
    for r in sorted(p["objects"], key=lambda r: (-r["reference"], r["object_id"])):
        g = r["max_diagnostic_group"]
        desc = "Unavailable"
        if g:
            a = g["diagnostic_subset"]
            desc = f"{a['descriptive_reduced_chi2']:.2f} ({g['band']}, {a['uncertainty_eligible']})"
        lines.append(f"| {r['object_id']} | {r['reference']} | {r['active']} | {r['visits']} | {r['dates']} | {', '.join(r['candidate_bands']) or 'None'} | {desc} |")
    lines += ["", "| Extreme source | Native SNR | PSF flux/error | Visit | Detector |",
              "|---|---:|---:|---|---|"]
    for r in p["extremes"]:
        ratio = f"{r['flux_over_uncertainty']:.2f}" if r["flux_over_uncertainty"] is not None else "Unavailable"
        lines.append(f"| {r['source_id']} | {r['snr']:.2f} | {ratio} | {r['visit']} | {r['detector']} |")
    return lines + ["", "- Same-band, same-reported-template-epoch diagnostic subsets retain negative difference flux.",
                    "- Reduced chi-square and recurrence do not establish significance, causation or novelty.",
                    "- No candidate acceptance criteria or automatic referrals changed.", ""]
