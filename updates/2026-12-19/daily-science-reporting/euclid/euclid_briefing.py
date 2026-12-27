"""Consume local Euclid evidence, without acquisition or association changes."""
from pathlib import Path
import json
from euclid_science import investigate, digest

HOME = Path.home()
ROOT = Path("/srv/research/data/euclid")
RUNS = HOME / "rubin-live/cumulative/runs"

def build(report, output, generation):
    try:
        data = investigate(report, ROOT, RUNS)
        out = output / "euclid-science" / (report["mode"] + "-" + generation)
        out.mkdir(parents=True, exist_ok=False)
        evidence = out / "euclid-evidence.json"
        data["briefing_generation"] = generation
        data["mode"] = report["mode"]
        evidence.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
        current = data["candidate_evidence"]
        recurring = []
        for oid, n in report["top_objects"]:
            v = current.get(str(oid))
            recurring.append({"object_id":str(oid), "night_detections":n,
                              "in_candidate_cohort":v is not None,
                              "registered":bool(v["registered_target"]) if v is not None else None,
                              "queries":len(v["query_ids"]) if v is not None else None,
                              "catalogue_neighbours":len(v["catalogue_neighbours"]) if v is not None else None,
                              "supplementary_records":len(v["supplementary_records"]) if v is not None else None})
        return {"status":data["status"],"evidence":evidence.relative_to(output).as_posix(),
                "sha256":digest(evidence),"rubin_generation": data["rubin_generation"],
                "euclid_cycle":data["euclid_cycle"],
                "euclid_production_status":data["euclid_production_status"],
                "published_inventory_status":data["published_inventory_status"], "candidate_objects":data["current_candidate_objects"],
                "coverage":data["candidate_evidence_counts"], "queries":data["query_fingerprints"],
                "position":data["positional_diagnostics"], "image_metadata":data["image_metadata_identity"],
                "fits_named_coverage_maps":data["local_fits_named_coverage_maps"],
                "possible_other_fits":len(data["possible_local_fits_files"])-data["local_fits_named_coverage_maps"],
                "cohort_change":data["candidate_cohort_change"], "recurring":recurring}
    except Exception as exc:
        print("Euclid scientific evidence unavailable:",exc)
        return {"status":"UNAVAILABLE","reason":str(exc)}

def render(p):
    lines=["","## Euclid scientific evidence","",f"- Validation: {p['status']}"]
    if "evidence" not in p:return lines+[f"- Reason: {p.get('reason','unavailable')}",""]
    lines += [f"- Evidence: `{p['evidence']}`",f"- Evidence SHA256: `{p['sha256']}`",
              f"- Rubin candidate publication: {p['rubin_generation']}",
              f"- Euclid production cycle: {p['euclid_cycle']}",
              f"- Production cycle status: {p['euclid_production_status']}",
              f"- Published cycle inventory: {p['published_inventory_status']}",
              "- Retained evidence validation is independent of cycle completion.",
              f"- Current candidate objects: {p['candidate_objects']}",
              "", "| Evidence category | Objects |","|---|---:|"]
    for k,v in p["coverage"].items():lines.append(f"| {k.replace('_',' ')} | {v} |")
    lines += ["","Raw query fingerprint results: "+", ".join(f"{k}={v}" for k,v in sorted(p["queries"].items())),
              "", "| Separation diagnostic | Objects with neighbour | Multiple neighbours in same catalogue |",
              "|---|---:|---:|"]
    for r in p["position"]:lines.append(f"| {r['radius_arcsec']} arcsec | {r['objects_with_neighbour']} | {r['objects_multiple_same_catalogue']} |")
    lines += ["","| Instrument | Image metadata records | Distinct recorded URLs |","|---|---:|---:|"]
    for r in p["image_metadata"]:lines.append(f"| {r['instrument']} | {r['records']} | {r['distinct_urls']} |")
    lines += [f"- Local FITS files named as coverage maps: {p['fits_named_coverage_maps']}",
              f"- Other candidate FITS files under raw/: {p['possible_other_fits']}",
              "- These are filename diagnostics, not a verified science-image manifest.", "",
              "| Recurring object | Candidate cohort | Registered | Queries | Neighbour records | Supplementary records |",
              "|---|---|---|---:|---:|---:|"]
    for r in p["recurring"]:
        if not r["in_candidate_cohort"]:
            lines.append(f"| {r['object_id']} | No | Not evaluated | — | — | — |")
        else:
            lines.append(f"| {r['object_id']} | Yes | {'Yes' if r['registered'] else 'No'} | {r['queries']} | {r['catalogue_neighbours']} | {r['supplementary_records']} |")
    return lines+["","- Native redshift, classification, spectral-line and quality fields retained in evidence.",
                  "- Positional proximity is not a validated physical association.",
                  "- Missing query evidence is not a non-detection; no new acquisition or acceptance criteria.",""]
