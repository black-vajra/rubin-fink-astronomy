import json
from pathlib import Path
from interpretation import assess,digest

REPO=Path.home()/"rubin-fink-astronomy"
def build(report,output,generation):
    try:
        d=assess(report,output,generation,REPO)
        dest=output/"interpretation"/(report["mode"]+"-"+generation)
        dest.mkdir(parents=True,exist_ok=False)
        p=dest/"interpretation-evidence.json"
        p.write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")
        return {k:d[k] for k in ("status","findings","recommendations","errors","prior_evening","retrospective")} | {"evidence":p.relative_to(output).as_posix(),"sha256":digest(p)}
    except Exception as e:
        print("Scientific synthesis unavailable:",e)
        return {"status":"UNAVAILABLE","reason":str(e)}

def render(p):
    lines=["","## Scientific findings and next investigations","",f"- Synthesis validation: {p['status']}"]
    if "evidence" not in p:return lines+[f"- Reason: {p.get('reason','Unavailable')}",""]
    lines += [f"- Evidence: `{p['evidence']}`",f"- SHA256: `{p['sha256']}`"]
    if p["retrospective"]:lines.append("- Retrospective or late run; not a reconstructed historical receipt snapshot.")
    if p["errors"]:
        lines += ["- Scientific interpretation withheld pending evidence review."]+["- "+e for e in p["errors"]]
    for f in p["findings"]:
        lines += [f"- **{f['classification']} — {f['id']}:** {f['text']} (Evidence: {', '.join(f['sources'])})"]
    lines += ["","### Proposed research and engineering follow-up",""]
    for r in p["recommendations"]:
        lines += [f"- **{r['priority']} — {r['id']}:** {r['question']} {r['next_step']}"]
    return lines+["","- Rule-based scientific synthesis; recommendations do not change objectives or initiate acquisitions.",""]
