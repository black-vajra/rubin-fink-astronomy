import json
from pathlib import Path
from integrity import assess,digest

HOME=Path.home()
def build(report,output,generation):
    try:
        data=assess(report,output,generation,HOME/"rubin-live/cumulative/measurements.sqlite3",
                    [HOME,Path("/srv/research")])
        out=output/"integrity"/(report["mode"]+"-"+generation)
        out.mkdir(parents=True,exist_ok=False)
        p=out/"integrity-evidence.json"
        p.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")
        return {k:data[k] for k in ("status","components","checks","errors","optical_sample_counts","satellite_sample_counts","raw_bytes_replayed","raw_byte_budget")} | {"evidence":p.relative_to(output).as_posix(),"sha256":digest(p)}
    except Exception as e:
        print("Cross-component evidence integrity unavailable:",e)
        return {"status":"UNAVAILABLE","reason":str(e)}

def render(p):
    lines=["","## Scientific evidence integrity","",f"- Validation: {p['status']}"]
    if "evidence" not in p:return lines+[f"- Reason: {p.get('reason','Unavailable')}",""]
    lines += [f"- Evidence: `{p['evidence']}`",f"- SHA256: `{p['sha256']}`",
              f"- Independently verified component sidecars: {sum(x['status']=='VERIFIED' for x in p['components'].values())}/{len(p['components'])}",
              f"- Cross-component checks passed: {sum(x['status']=='PASS' for x in p['checks'].values())}/{len(p['checks'])}",
              f"- Sampled original Rubin file outcomes: {p['optical_sample_counts']}",
              f"- Sampled original satellite file outcomes: {p['satellite_sample_counts']}",
              f"- Raw bytes independently replayed: {p['raw_bytes_replayed']:,} of budget {p['raw_byte_budget']:,}"]
    for k,v in p["checks"].items():
        if v["status"]!="PASS":lines.append(f"- Review needed: {k}: {v.get('reason','reconciliation mismatch')}")
    lines.extend("- "+e for e in p["errors"])
    return lines+["","- Original-file replay is bounded, not a full raw archive replay or packet-level validation.",
                  "- Missing original files and deferred budget are explicitly distinguished from hash mismatches.",""]
