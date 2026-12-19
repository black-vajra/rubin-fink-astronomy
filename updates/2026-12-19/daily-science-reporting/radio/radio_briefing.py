import json
from pathlib import Path
from radio_review import assess,digest

HOME=Path.home()
def build(report, output, generation):
    try:
        data=assess(report, output, generation, HOME/"rubin-live/reports/radio-coordination",
                    HOME/"rubin-fink-astronomy/reports/2026/12/01/radio-handoff.md")
        out=output/"radio-followup"/(report["mode"]+"-"+generation)
        out.mkdir(parents=True,exist_ok=False)
        p=out/"radio-review.json"
        p.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")
        fp=digest(p)
        (out/"SHA256").write_text(fp+"\n")
        return {k:v for k,v in data.items() if k not in ("limitations",)} | {"evidence":p.relative_to(output).as_posix(),"sha256":fp}
    except Exception as e:
        print("Radio review unavailable:",e)
        return {"status":"UNAVAILABLE","reason":str(e)}

def render(p):
    lines=["","## Radio follow-up opportunities","",f"- Validation: {p['status']}"]
    if p["status"]!="PASS":
        return lines+[f"- Reason: {p.get('reason','unavailable')}","- No referrals issued.",""]
    lines += [f"- Evidence: `{p['evidence']}`",f"- SHA256: `{p['sha256']}`",
              f"- Assessment: {p['outcome']}",f"- Local pilot evidence: {p['local_pilot_status']}",
              f"- Verified prior pilot packages: {len(p['verified_local_pilots'])}",
              f"- Pilot integrity issues: {len(p['pilot_issues'])}",
              f"- Documented prior handoffs: {len(p['documented_handoffs'])}",
              f"- Prior review integrity issues: {len(p['prior_review_issues'])}","",
              "| DIA object | Overnight | Active verified | Anchor RA, Dec (deg) | Disposition |",
              "|---|---:|---:|---|---|"]
    for r in p["recommendations"]:
        a=r["anchor"]
        lines.append(f"| {r['object_id']} | {r['night_detections']} | {r['active_verified']} | {a['ra']:.7f}, {a['dec']:.7f} | {r['disposition']} |")
    lines += ["",f"- Deferred from bounded review: {len(p['deferred'])}",
              f"- Previously investigated targets in nightly top objects: {len(p['previously_reviewed_targets'])}",
              "- Radio coverage and sensitivity remain unassessed for current recommendations.",
              "- Human review required; Radio Astronomy owns external acquisition and association assessment.",
              "- No automatic referrals, external requests or new acceptance criteria.",""]
    return lines
