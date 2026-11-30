#!/usr/bin/env bash
set -euo pipefail
bundle_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
project_dir="$HOME/rubin-live/search"
python_bin="$HOME/rubin-live/venv/bin/python"
target="$project_dir/rubin-distant-watch.py"
"$python_bin" "$bundle_dir/check-update.py" "$bundle_dir/rubin-distant-watch.py" --require-astropy
# Check imports using the existing local companions, without invoking the application.
if ! "$python_bin" - "$bundle_dir/rubin-distant-watch.py" "$project_dir" <<'PY'
import importlib.util, pathlib, sys
path=pathlib.Path(sys.argv[1]);sys.path.insert(0,sys.argv[2])
spec=importlib.util.spec_from_file_location('rubin_update_check',path)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
print('PASS: installed application imports with existing companions; version',module.VERSION)
PY
then
    printf '%s\n' 'Import failed; nothing was installed. Resolve the dependency error before retrying.'
    exit 1
fi
"$python_bin" "$bundle_dir/integration-check.py" "$bundle_dir/rubin-distant-watch.py" "$project_dir"
"$python_bin" - "$bundle_dir" "$target" <<'PY'
from pathlib import Path
import datetime, hashlib, os, shutil, sys, tempfile
bundle=Path(sys.argv[1]); target=Path(sys.argv[2])
expected=(bundle/'original.sha256').read_text().split()[0]
replacement=(bundle/'rubin-distant-watch.py').read_bytes()
current=target.read_bytes()
if current==replacement:
    print('Update already installed.')
    raise SystemExit(0)
if hashlib.sha256(current).hexdigest()!=expected:
    raise SystemExit('STOP: installed source differs from the reviewed upload. Nothing changed; attach the current script.')
backup=Path.home()/'Downloads'/('rubin-backup-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
backup.mkdir(parents=True)
shutil.copy2(target,backup/target.name)
fd,tmp=tempfile.mkstemp(prefix='rubin-update-',suffix='.py',dir=target.parent)
try:
    with os.fdopen(fd,'wb') as f: f.write(replacement)
    os.chmod(tmp,target.stat().st_mode & 0o777)
    os.replace(tmp,target)
finally:
    if os.path.exists(tmp): os.unlink(tmp)
print('Installed:',target)
print('Previous source:',backup/target.name)
PY
systemctl --user start rubin-report.service
journalctl --user -u rubin-report.service -n 12 --no-pager -o short-iso
"$python_bin" - <<'PY'
from pathlib import Path
from html.parser import HTMLParser
import json
root=Path.home()/'rubin-live/distant-unattended/reports'
class Link(HTMLParser):
    href=None
    def handle_starttag(self,tag,attrs):
        if tag=='a' and self.href is None:self.href=dict(attrs).get('href')
p=Link();p.feed((root/'latest.html').read_text())
if not p.href:raise SystemExit('No report link found')
report=(root/p.href).resolve()
if not report.is_relative_to(root.resolve()):raise SystemExit('Report link leaves the reports directory')
data=json.loads(report.with_name('report.json').read_text())
if data.get('version')!='0.2.1':raise SystemExit('Expected updated report version 0.2.1')
print('NEW REPORT:',report)
print('GENERATED UTC:',data['generated_utc'])
print('OBSERVATION SPAN:',data['observation_span'])
for d in data['analysis_budgets']:
    print(d['band'], 'points=',d['input_points'], 'nights=',d.get('night_bins'),
          'days=',round(d.get('span_days',0),2), 'seed tests=',d['tested_pairs'],
          d.get('status'), d.get('reasons',[]))
PY
