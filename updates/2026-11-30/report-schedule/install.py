#!/usr/bin/env python3
"""Install reversible per-user Rubin report scheduling on Pots."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

LEGACY = ['rubin-quasar-report.timer', 'rubin-report.timer', 'rubin-morning-research.timer']
NEW = ['rubin-health-check.timer', 'rubin-science-report.timer']
STOP = 'rubin-quasar-collector-stop.timer'
UNITS = LEGACY + NEW + [STOP]
SERVICES = ['rubin-quasar-report.service', 'rubin-report.service', 'rubin-morning-research.service',
            'rubin-quasar-collector.service', 'rubin-quasar-collector-window.service']


def command(*args, check=True):
    result = subprocess.run(['systemctl', '--user', *args], capture_output=True, text=True, timeout=180)
    if check and result.returncode:
        raise RuntimeError('systemctl '+ ' '.join(args)+': '+result.stderr.strip())
    return result.stdout.strip()


def replace(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.rubin-schedule-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f: f.write(data)
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)


def restore(folder):
    manifest = json.loads((folder/'manifest.json').read_text())
    for unit in NEW:
        command('disable', '--now', unit, check=False)
    command('stop', 'rubin-health-check.service', 'rubin-science-report.service', check=False)
    for item in manifest['files']:
        path = Path(item['path'])
        if item['backup'] is None:
            path.unlink(missing_ok=True)
        else:
            replace(path, (folder/item['backup']).read_bytes())
    command('daemon-reload')
    for unit, state in manifest['units'].items():
        if state['enabled'] in ('enabled', 'enabled-runtime', 'linked', 'linked-runtime'):
            command('enable', unit, check=False)
        else:
            command('disable', unit, check=False)
        if state['active'] == 'active': command('restart', unit, check=False)
        else: command('stop', unit, check=False)
    command('restart', 'rubin-quasar-collector-window.service', check=False)
    print('Restored prior schedule from', folder)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '--restore':
        restore(Path(sys.argv[2]).expanduser().resolve()); return
    home = Path.home(); bundle = Path(__file__).resolve().parent
    python = home/'rubin-live/venv/bin/python'
    if not python.is_file(): raise SystemExit('Missing Rubin Python environment: '+str(python))
    subprocess.run([str(python), str(bundle/'test-schedule.py')], check=True)
    for service in SERVICES:
        if command('show', service, '--property=LoadState', '--value', check=False) != 'loaded':
            raise SystemExit('Required existing service is not loaded: '+service)
    for service in SERVICES[:3]:
        if command('show', service, '--property=ActiveState', '--value', check=False) in ('active','activating'):
            raise SystemExit('A science report is already running; rerun this installer after it finishes: '+service)
    if command('show', STOP, '--property=LoadState', '--value', check=False) != 'loaded':
        raise SystemExit('Required collector stop timer is not loaded: '+STOP)
    units_dir = home/'.config/systemd/user'
    units_dir.mkdir(parents=True, exist_ok=True)
    files = {home/'rubin-live/operations/report-schedule.py': (bundle/'report-schedule.py').read_bytes()}
    for mode, hour in [('health', 9), ('science', 13)]:
        prefix = 'rubin-health-check' if mode == 'health' else 'rubin-science-report'
        pre = 'ExecStartPre=/usr/bin/systemctl --user stop rubin-quasar-collector.service\n' if mode == 'science' else ''
        service = (f'[Unit]\nDescription=Rubin {mode} report with observation freshness checks\n'
                   '[Service]\nType=oneshot\n'+pre+
                   f'ExecStart=%h/rubin-live/venv/bin/python %h/rubin-live/operations/report-schedule.py {mode}\n'
                   'TimeoutStartSec=60min\n')
        timer = (f'[Unit]\nDescription=Rubin {mode} report at {hour:02d}:00 Eastern\n'
                 f'[Timer]\nOnCalendar=*-*-* {hour:02d}:00:00 America/New_York\n'
                 f'Persistent=true\nAccuracySec=1s\nRandomizedDelaySec=0\nUnit={prefix}.service\n'
                 '[Install]\nWantedBy=timers.target\n')
        files[units_dir/(prefix+'.service')] = service.encode()
        files[units_dir/(prefix+'.timer')] = timer.encode()
    files[units_dir/(STOP+'.d')/'report-at-one.conf'] = (
        '[Timer]\nOnCalendar=\nOnCalendar=*-*-* 13:00:00 America/New_York\n').encode()
    # Systemd expands percent and dollar escapes before the shell sees this expression.
    window = ("[Service]\nExecStart=\nExecStart=/bin/bash -ec 'hour=$$(TZ=America/New_York /usr/bin/date +%%H); "
              "if (( 10#$$hour >= 17 || 10#$$hour < 13 )); then exec /usr/bin/systemctl --user start rubin-quasar-collector.service; "
              "else exec /usr/bin/systemctl --user stop rubin-quasar-collector.service; fi'\n")
    files[units_dir/'rubin-quasar-collector-window.service.d'/'report-at-one.conf'] = window.encode()
    backup = home/'Downloads'/('rubin-schedule-backup-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    backup.mkdir(parents=True)
    manifest = dict(files=[], units={})
    for unit in UNITS:
        manifest['units'][unit] = dict(enabled=command('is-enabled', unit, check=False), active=command('is-active', unit, check=False))
    for index, path in enumerate(files):
        stored = None
        if path.exists():
            stored = f'original-{index}'
            shutil.copy2(path, backup/stored)
        manifest['files'].append(dict(path=str(path), backup=stored))
    (backup/'manifest.json').write_text(json.dumps(manifest, indent=2))
    shutil.copy2(__file__, backup/'restore-schedule.py')
    try:
        for unit in LEGACY: command('disable', '--now', unit)
        for path, content in files.items(): replace(path, content)
        command('daemon-reload')
        command('restart', STOP)
        command('restart', 'rubin-quasar-collector-window.service')
        for unit in NEW: command('enable', '--now', unit)
        command('start', '--wait', 'rubin-health-check.service')
    except Exception:
        print('Installation failed; restoring the prior schedule.', file=sys.stderr)
        restore(backup)
        raise
    print('Installed: 09:00 Eastern health check; 13:00 Eastern sequential science reports.')
    print('Bright-source collector: 17:00–13:00 Eastern. General collector unchanged.')
    print('Prior individual science timers disabled; existing report services retained.')
    print('HEALTH REPORT:', home/'rubin-live/daily/health-latest.html')
    print('SCIENCE REPORT (after its first run):', home/'rubin-live/daily/science-latest.html')
    print('BACKUP:', backup)
    print('ROLLBACK:', str(python), str(backup/'restore-schedule.py'), '--restore', str(backup))
    print(command('list-timers', '--all', '--no-pager'))


if __name__ == '__main__': main()
