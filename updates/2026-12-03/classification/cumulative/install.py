#!/usr/bin/env python3
"""Install the cumulative local coordinator without changing existing science jobs."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

BUNDLE = Path(__file__).resolve().parent
SERVICE = '''[Unit]
Description=Import Rubin observations and refresh cumulative science reports
[Service]
Type=oneshot
ExecStart=%h/rubin-live/venv/bin/python %h/rubin-live/operations/cumulative/cumulative.py
TimeoutStartSec=90min
Nice=10
'''
TIMER = '''[Unit]
Description=Check for new Rubin data after login and every 15 minutes
[Timer]
OnStartupSec=2min
OnUnitInactiveSec=15min
AccuracySec=30s
Unit=rubin-cumulative.service
[Install]
WantedBy=timers.target
'''


def command(*args, check=True):
    return subprocess.run(['systemctl','--user',*args],check=check,capture_output=True,text=True)


def restore(backup):
    manifest = json.loads((backup/'manifest.json').read_text())
    command('disable','--now','rubin-cumulative.timer',check=False)
    command('stop','rubin-cumulative.service',check=False)
    for row in manifest['files']:
        path = Path(row['path'])
        if row['backup'] is None: path.unlink(missing_ok=True)
        else:
            path.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(backup/row['backup'],path)
    command('daemon-reload')
    if manifest['enabled'] in ('enabled','enabled-runtime'): command('enable','rubin-cumulative.timer')
    if manifest['active'] == 'active': command('start','rubin-cumulative.timer')
    print('Restored previous coordinator installation. Observations and generated reports preserved.')


def main():
    if len(sys.argv)==3 and sys.argv[1]=='--restore': return restore(Path(sys.argv[2]))
    home = Path.home(); python = home/'rubin-live/venv/bin/python'
    subprocess.run([str(python),'-c','import astropy, fastavro, yaml, numpy, matplotlib'],check=True)
    repo_root = BUNDLE.parents[3]
    subprocess.run([str(python),str(repo_root/'src/shared/test_rubin_identity.py')],check=True)
    subprocess.run([str(python),str(repo_root/'tools/test_extragalactic_scan.py')],check=True)
    subprocess.run([str(python),str(BUNDLE/'test-cumulative.py')],check=True)
    backend = home/'rubin-live/search/rubin-distant-watch.py'
    if not backend.is_file() or hashlib.sha256(backend.read_bytes()).hexdigest() != 'df05177c902a4b0dcd39894d7267d79fbccc163c05b3ea3dfbd798385cd53b8b':
        raise SystemExit('Installed distant-watch differs from reviewed 0.2.3. No installation changes made.')
    if not (home/'rubin-live/search/pots-smoke-field.json').is_file(): raise SystemExit('Missing current field configuration')
    subprocess.run([str(python),str(BUNDLE/'integration-check.py'),'--backend-dir',str(backend.parent)],check=True)
    state = command('show','rubin-cumulative.service','--property=ActiveState','--value',check=False).stdout.strip()
    if state in ('active','activating'): raise SystemExit('Cumulative updater is running; install after it finishes')
    destination = home/'rubin-live/operations/cumulative'
    unitroot = home/'.config/systemd/user'
    files = {destination/name:(BUNDLE/name).read_bytes()
             for name in ['cumulative.py','extragalactic_scan.py','rubin_identity.py']}
    files[home/'rubin-live/operations/rubin-cumulative'] = (BUNDLE/'rubin-cumulative').read_bytes()
    files[unitroot/'rubin-cumulative.service'] = SERVICE.encode()
    files[unitroot/'rubin-cumulative.timer'] = TIMER.encode()
    backup = home/'Downloads'/('rubin-cumulative-backup-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    backup.mkdir(parents=True)
    manifest = dict(files=[],enabled=command('is-enabled','rubin-cumulative.timer',check=False).stdout.strip(),
                    active=command('is-active','rubin-cumulative.timer',check=False).stdout.strip())
    for i,path in enumerate(files):
        name = f'original-{i}' if path.exists() else None
        if name: shutil.copy2(path,backup/name)
        manifest['files'].append(dict(path=str(path),backup=name))
    (backup/'manifest.json').write_text(json.dumps(manifest,indent=2))
    shutil.copy2(__file__,backup/'restore.py')
    try:
        for path,raw in files.items():
            path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(raw)
            path.chmod(0o755 if path.name=='rubin-cumulative' else 0o644)
        command('daemon-reload')
        command('enable','--now','rubin-cumulative.timer')
        command('start','--no-block','rubin-cumulative.service')
    except Exception:
        restore(backup); raise
    print('Installed cumulative imports and reports: user-manager startup + every 15 minutes.')
    print('Initial import started in the background. Existing raw inputs and completed catch-up transfers will be indexed.')
    print('REPORT:',home/'rubin-live/cumulative/latest.html')
    print('PROGRESS: journalctl --user -u rubin-cumulative.service -f')
    print('ROLLBACK:',python,backup/'restore.py','--restore',backup)


if __name__ == '__main__': main()
