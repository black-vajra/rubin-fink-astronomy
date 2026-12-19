#!/usr/bin/env python3
"""Prepare versioned deployment using verified original source; never activate it."""
import hashlib
import shutil
import sys
import stat
from pathlib import Path

EXPECTED={
    "run_scheduled.py":"fe84bce21c3aa7d161ff7e9b1c2176cfd3013bbab5578fffa76809b10dc7df4b",
    "daily_briefing.py":"965782bd07c50f58c200b5deb2e0de176b53f26d59947d71b14187211f796378",
    "briefing_context.py":"e9ba1a1940cd47a0ab5cbce8403aa9f6d319a92b5430cc37a507877b99df51b9",
    "population_briefing.py":"233482f9365e7b273c9ed216ccbd293680a46782a6f4e2927afac2cfe12ef907",
    "rubin_population.py":"6cbbc138f14c89a9128794ded172b9e4ab7d6f5bb77cf8a0abe582808f7cf603",
}
def prepare(source,dest):
    for name,expected in EXPECTED.items():
        if hashlib.sha256((source/name).read_bytes()).hexdigest()!=expected:
            raise ValueError("Source changed: "+name)
    shutil.copytree(source,dest,symlinks=True)
    dest.chmod(dest.stat().st_mode | stat.S_IWUSR | stat.S_IXUSR)
    base=Path(__file__).resolve().parent
    for name in ("observational_selection.py","selection_briefing.py"):
        if (dest/name).exists() or (dest/name).is_symlink(): raise ValueError("Module already exists: "+name)
        shutil.copyfile(base/name,dest/name)
    script=dest/"daily_briefing.py"
    s=script.read_text()
    changes={
      "from population_briefing import build as build_population, render as render_population":
        "from population_briefing import build as build_population, render as render_population\nfrom selection_briefing import build as build_selection, render as render_selection",
      '    serialized = json.dumps(\n        report,':
        '    report["observational_selection"] = build_selection(report, output, generation)\n\n    serialized = json.dumps(\n        report,',
      '    lines.extend(render_population(report["population_accounting"]))':
        '    lines.extend(render_population(report["population_accounting"]))\n    lines.extend(render_selection(report["observational_selection"]))'
    }
    for old,new in changes.items():
        if s.count(old)!=1: raise ValueError("Unexpected patch anchor: "+old)
        s=s.replace(old,new)
    compile(s,str(script),"exec")
    # Destination is private, new and inactive; never write through a source symlink.
    if script.is_symlink(): raise ValueError("Unexpected symlink")
    temporary=dest/".daily_briefing.phase2c.py"
    with temporary.open("x") as f: f.write(s)
    temporary.chmod(stat.S_IMODE(script.stat().st_mode))
    temporary.replace(script)
    for path in dest.glob("*.py"):
        compile(path.read_text(),str(path),"exec")
    print("Prepared inactive deployment:",dest)

if __name__=="__main__":
    prepare(Path(sys.argv[1]),Path(sys.argv[2]))
