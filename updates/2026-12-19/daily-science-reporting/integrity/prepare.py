#!/usr/bin/env python3
"""Prepare versioned deployment using verified original source; never activate it."""
import hashlib
import shutil
import sys
import stat
from pathlib import Path

EXPECTED={'briefing_context.py': 'e9ba1a1940cd47a0ab5cbce8403aa9f6d319a92b5430cc37a507877b99df51b9', 'daily_briefing.py': '7547b7f4ac3572121856ad7aa9efa7282c91982b2aa86a8005a34f9bd5d6d7f0', 'euclid_briefing.py': '34b3c7f9639538050dd5cfb76dc4e08059b1378cd8de185fdac45d0a9cfe4414', 'euclid_science.py': '4c6de7ba43b6d729d83b9101f7ff62ffb7b6d1d286b81f4379c9678eabf31c9d', 'observational_selection.py': 'abc149a81afd3271d975c1e924ed092a4fe91b95b549d1b257d70f9ce0532192', 'operations.py': '2f344bb399165d9d47cae419916a6072e4c9a23c87e45c44b1bb8f8eeacf9e6d', 'operations_briefing.py': '7f1bfdd8d479c8378c30d637888cfa2acf266819c575520e95aaf2cf0ba757e2', 'population_briefing.py': '233482f9365e7b273c9ed216ccbd293680a46782a6f4e2927afac2cfe12ef907', 'radio_briefing.py': '7e2de30cd0e4ce7a24221a19a422d563b6713a51d48a5065a0799d344be92d98', 'radio_review.py': '76a618bf3ae8f4fa362327e8c36dc78fbfa46773d18985b80d8d0a67b82e2e5f', 'recurrence_briefing.py': 'cc284cd33d0a62772b4de4f5e656f0594ca075075099943e1bf2e4e73e0ba710', 'recurring_objects.py': '9638cbbd3655942a54d8038b649d2c6c1668aa62bbec2342a4bdca48164804be', 'rubin_population.py': '6cbbc138f14c89a9128794ded172b9e4ab7d6f5bb77cf8a0abe582808f7cf603', 'run_scheduled.py': 'fe84bce21c3aa7d161ff7e9b1c2176cfd3013bbab5578fffa76809b10dc7df4b', 'selection_briefing.py': 'eea7beea1121ef6783701e5b465ae99cb42c87fc31069509eb79e3b9bc25a6cd', 'weather_calibration.py': '933f260f009565539ea741550cfe792d64e5d4e62851fdbaa4a852bdfaa5d34d', 'weather_calibration_briefing.py': '120a63e7d8b8265e3bab1786d248794fb1872a2eef48bc9e1f740f8172a67d19'}
def prepare(source,dest):
    for name,expected in EXPECTED.items():
        if hashlib.sha256((source/name).read_bytes()).hexdigest()!=expected:
            raise ValueError("Source changed: "+name)
    shutil.copytree(source,dest,symlinks=True)
    dest.chmod(dest.stat().st_mode | stat.S_IWUSR | stat.S_IXUSR)
    base=Path(__file__).resolve().parent
    for name in ("integrity.py","integrity_briefing.py"):
        if (dest/name).exists() or (dest/name).is_symlink(): raise ValueError("Module already exists: "+name)
        shutil.copyfile(base/name,dest/name)
    script=dest/"daily_briefing.py"
    s=script.read_text()
    changes={'from weather_calibration_briefing import build as build_weather_calibration, render as render_weather_calibration': 'from weather_calibration_briefing import build as build_weather_calibration, render as render_weather_calibration\nfrom integrity_briefing import build as build_integrity, render as render_integrity', '    serialized = json.dumps(\n        report,': '    report["scientific_integrity"] = build_integrity(report, output, generation)\n\n    serialized = json.dumps(\n        report,', '    lines.extend(render_weather_calibration(report["weather_calibration"]))': '    lines.extend(render_weather_calibration(report["weather_calibration"]))\n    lines.extend(render_integrity(report["scientific_integrity"]))', '        "- Detection-only hashes are recorded but not independently replayed.",': '        "- Detection-only and full-payload hashes replayed from retained database versions; see selection evidence.",', '        "- Original raw acquisition-file checksums were not replayed.",': '        "- Original acquisition-file checksum replay is bounded; see scientific evidence integrity."'}
    for old,new in changes.items():
        if s.count(old)!=1: raise ValueError("Unexpected patch anchor: "+old)
        s=s.replace(old,new)
    compile(s,str(script),"exec")
    # Destination is private, new and inactive; never write through a source symlink.
    if script.is_symlink(): raise ValueError("Unexpected symlink")
    temporary=dest/".daily_briefing.phase8.py"
    with temporary.open("x") as f: f.write(s)
    temporary.chmod(stat.S_IMODE(script.stat().st_mode))
    temporary.replace(script)
    for path in dest.glob("*.py"):
        compile(path.read_text(),str(path),"exec")
    print("Prepared inactive deployment:",dest)

if __name__=="__main__":
    prepare(Path(sys.argv[1]),Path(sys.argv[2]))
