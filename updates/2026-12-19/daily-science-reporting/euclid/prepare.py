#!/usr/bin/env python3
"""Prepare versioned deployment using verified original source; never activate it."""
import hashlib
import shutil
import sys
import stat
from pathlib import Path

EXPECTED={'run_scheduled.py': 'fe84bce21c3aa7d161ff7e9b1c2176cfd3013bbab5578fffa76809b10dc7df4b', 'daily_briefing.py': 'af81f4adc0acdfb54f89159bce50caea1fba26c814d89279a48adfaf8968d017', 'briefing_context.py': 'e9ba1a1940cd47a0ab5cbce8403aa9f6d319a92b5430cc37a507877b99df51b9', 'population_briefing.py': '233482f9365e7b273c9ed216ccbd293680a46782a6f4e2927afac2cfe12ef907', 'rubin_population.py': '6cbbc138f14c89a9128794ded172b9e4ab7d6f5bb77cf8a0abe582808f7cf603', 'selection_briefing.py': 'eea7beea1121ef6783701e5b465ae99cb42c87fc31069509eb79e3b9bc25a6cd', 'observational_selection.py': 'abc149a81afd3271d975c1e924ed092a4fe91b95b549d1b257d70f9ce0532192', 'recurrence_briefing.py': 'cc284cd33d0a62772b4de4f5e656f0594ca075075099943e1bf2e4e73e0ba710', 'recurring_objects.py': '9638cbbd3655942a54d8038b649d2c6c1668aa62bbec2342a4bdca48164804be'}
def prepare(source,dest):
    for name,expected in EXPECTED.items():
        if hashlib.sha256((source/name).read_bytes()).hexdigest()!=expected:
            raise ValueError("Source changed: "+name)
    shutil.copytree(source,dest,symlinks=True)
    dest.chmod(dest.stat().st_mode | stat.S_IWUSR | stat.S_IXUSR)
    base=Path(__file__).resolve().parent
    for name in ("euclid_science.py","euclid_briefing.py"):
        if (dest/name).exists() or (dest/name).is_symlink(): raise ValueError("Module already exists: "+name)
        shutil.copyfile(base/name,dest/name)
    script=dest/"daily_briefing.py"
    s=script.read_text()
    changes={
      "from recurrence_briefing import build as build_recurrence, render as render_recurrence":
        "from recurrence_briefing import build as build_recurrence, render as render_recurrence\nfrom euclid_briefing import build as build_euclid, render as render_euclid",
      '    serialized = json.dumps(\n        report,':
        '    report["euclid_scientific_evidence"] = build_euclid(report, output, generation)\n\n    serialized = json.dumps(\n        report,',
      '    lines.extend(render_recurrence(report["recurring_object_investigation"]))':
        '    lines.extend(render_recurrence(report["recurring_object_investigation"]))\n    lines.extend(render_euclid(report["euclid_scientific_evidence"]))'
    }
    for old,new in changes.items():
        if s.count(old)!=1: raise ValueError("Unexpected patch anchor: "+old)
        s=s.replace(old,new)
    compile(s,str(script),"exec")
    # Destination is private, new and inactive; never write through a source symlink.
    if script.is_symlink(): raise ValueError("Unexpected symlink")
    temporary=dest/".daily_briefing.phase4b.py"
    with temporary.open("x") as f: f.write(s)
    temporary.chmod(stat.S_IMODE(script.stat().st_mode))
    temporary.replace(script)
    for path in dest.glob("*.py"):
        compile(path.read_text(),str(path),"exec")
    print("Prepared inactive deployment:",dest)

if __name__=="__main__":
    prepare(Path(sys.argv[1]),Path(sys.argv[2]))
