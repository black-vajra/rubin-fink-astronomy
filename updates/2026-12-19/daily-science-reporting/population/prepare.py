#!/usr/bin/env python3
"""Prepare versioned deployment using verified original source; never activate it."""
import hashlib
import shutil
import sys
import stat
from pathlib import Path

EXPECTED={
    "run_scheduled.py":"fe84bce21c3aa7d161ff7e9b1c2176cfd3013bbab5578fffa76809b10dc7df4b",
    "daily_briefing.py":"6e78e4ef076a5b44ea2f7646d40cfb409aa0458a83428e471a1dba62bfd4e44b",
    "briefing_context.py":"e9ba1a1940cd47a0ab5cbce8403aa9f6d319a92b5430cc37a507877b99df51b9",
}
def prepare(source,dest):
    for name,expected in EXPECTED.items():
        if hashlib.sha256((source/name).read_bytes()).hexdigest()!=expected:
            raise ValueError("Source changed: "+name)
    shutil.copytree(source,dest,symlinks=True)
    dest.chmod(dest.stat().st_mode | stat.S_IWUSR | stat.S_IXUSR)
    base=Path(__file__).resolve().parent
    for name in ("rubin_population.py","population_briefing.py"):
        if (dest/name).exists() or (dest/name).is_symlink(): raise ValueError("Module already exists: "+name)
        shutil.copyfile(base/name,dest/name)
    script=dest/"daily_briefing.py"
    s=script.read_text()
    changes={
      "from briefing_context import collect_context, render_context":
        "from briefing_context import collect_context, render_context\nfrom population_briefing import build as build_population, render as render_population",
      '    serialized = json.dumps(\n        report,':
        '    try:\n        report["population_accounting"] = build_population(report, output, generation)\n    except Exception as exc:\n        report["population_accounting"] = {"status": "UNAVAILABLE", "reason": str(exc)}\n        print("Population accounting unavailable:", exc)\n\n    serialized = json.dumps(\n        report,',
      "    lines.extend(render_context(context, args.mode))":
        '    lines.extend(render_population(report["population_accounting"]))\n    lines.extend(render_context(context, args.mode))'
    }
    for old,new in changes.items():
        if s.count(old)!=1: raise ValueError("Unexpected patch anchor: "+old)
        s=s.replace(old,new)
    compile(s,str(script),"exec")
    # Destination is private, new and inactive; never write through a source symlink.
    if script.is_symlink(): raise ValueError("Unexpected symlink")
    temporary=dest/".daily_briefing.phase1c.py"
    with temporary.open("x") as f: f.write(s)
    temporary.chmod(stat.S_IMODE(script.stat().st_mode))
    temporary.replace(script)
    for path in dest.glob("*.py"):
        compile(path.read_text(),str(path),"exec")
    print("Prepared inactive deployment:",dest)

if __name__=="__main__":
    prepare(Path(sys.argv[1]),Path(sys.argv[2]))
