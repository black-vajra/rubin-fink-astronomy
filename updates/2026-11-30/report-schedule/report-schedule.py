#!/usr/bin/env python3
"""Coordinate Eastern-time Rubin health checks and explicitly dated science reports."""
import argparse
from datetime import date, datetime, time, timedelta, timezone
import fcntl
import html
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo('America/New_York')
STREAMS = {'general': 'rubin-live/alerts/unattended', 'bright': 'rubin-quasar/alerts/unattended'}
REPORTS = [('bright', 'rubin-quasar-report.service', 'rubin-quasar/reports/latest.html'),
           ('general', 'rubin-report.service', 'rubin-live/distant-unattended/reports/latest.html'),
           ('research', 'rubin-morning-research.service', 'rubin-live/research/latest.html')]


def atomic(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.report-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(name, path)
    finally:
        if os.path.exists(name): os.unlink(name)


def night_window(now, mode):
    local = now.astimezone(EASTERN)
    due_hour = 9 if mode == 'health' else 13
    day = local.date() if local.hour >= due_hour else local.date() - timedelta(days=1)
    start = datetime.combine(day-timedelta(days=1), time(17), EASTERN)
    end = datetime.combine(day, time(9), EASTERN)
    return day, start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def inspect_stream(path, start, end, now):
    from astropy.time import Time
    from fastavro import reader
    lo, hi = Time(start).tai.mjd, Time(end).tai.mjd
    future = Time(now).tai.mjd + 60/86400
    files = sorted(path.glob('*.avro')) if path.is_dir() else []
    records = {}
    seen, current = set(), set()
    latest = None
    errors, future_rows = [], 0
    for path in files:
        try:
            with path.open('rb') as stream:
                for packet in reader(stream):
                    source = packet.get('diaSource') or {}
                    sid = source.get('diaSourceId')
                    mjd = source.get('midpointMjdTai')
                    if sid is None or mjd is None: continue
                    mjd = float(mjd)
                    if not 50000 < mjd < 100000: continue
                    processed = float(source.get('timeProcessedMjdTai') or 0)
                    previous = records.get(str(sid))
                    if previous is not None and processed < previous[0]: continue
                    withdrawn = float(source.get('timeWithdrawnMjdTai') or 0) > 0
                    records[str(sid)] = (processed, mjd, withdrawn)
                    if mjd > future:
                        future_rows += 1
                        continue

        except Exception as exc:
            errors.append({'file': path.name, 'error': type(exc).__name__})
    for sid, (processed, mjd, withdrawn) in records.items():
        if withdrawn or mjd > future: continue
        seen.add(sid)
        latest = mjd if latest is None else max(latest, mjd)
        if lo <= mjd < hi: current.add(sid)
    return dict(files=len(files), distinct_detections=len(seen), target_night_detections=len(current),
                latest_observation_utc=Time(latest, format='mjd', scale='tai').utc.isot+'Z' if latest is not None else None,
                observation_age_hours=float((Time(now).tai.mjd-latest)*24) if latest is not None else None,
                file_errors=errors, future_timestamp_rows=future_rows,
                status='new_local_observations' if current else 'awaiting_local_data')


def upstream_statistics(start, end):
    # Published statistics indicate broker activity, never verified transfer completeness.
    dates = sorted({start.date(), end.date()})
    results = []
    for day in dates:
        try:
            params = {'date': day.strftime('%Y%m%d'), 'output-format': 'json'}
            req = Request('https://api.lsst.fink-portal.org/api/v1/statistics',
                          data=json.dumps(params).encode(), headers={'Content-Type': 'application/json'})
            with urlopen(req, timeout=8) as response: raw = response.read(512001)
            if len(raw) > 512000: raise ValueError('Response limit')
            rows = json.loads(raw)
            if not isinstance(rows, list): raise ValueError('Unexpected response')
            results.append(dict(date=day.isoformat(), status='published_entry_present' if rows else 'no_published_entry', rows=rows))
        except Exception as exc:
            results.append(dict(date=day.isoformat(), status='unavailable', error=type(exc).__name__))
    return results


def service_state(unit):
    p = subprocess.run(['systemctl', '--user', 'show', unit, '--property=ActiveState,SubState,Result'],
                       capture_output=True, text=True, timeout=15)
    return dict(line.split('=', 1) for line in p.stdout.splitlines() if '=' in line)


def overall_state(streams):
    if any(s['file_errors'] or s['future_timestamp_rows'] for s in streams.values()):
        return 'ATTENTION REQUIRED — input integrity checks need review'
    if any(s['target_night_detections'] for s in streams.values()):
        return 'NEW LOCAL OBSERVATIONS — nightly bulk-transfer completeness remains unverified'
    return 'AWAITING DATA — no local observations in the target collection window'


def actual_report(path):
    # The distant report latest.html is a link stub; never mark a stale target as newly generated.
    if not path.is_file(): return path
    text = path.read_text(encoding='utf-8')
    if '<main' in text.lower() or '<body' in text.lower(): return path
    class Link(HTMLParser):
        href = None
        def handle_starttag(self, tag, attrs):
            if tag == 'a' and self.href is None: self.href = dict(attrs).get('href')
    link = Link(); link.feed(text)
    if link.href and not re.match(r'^[a-z]+:', link.href, re.I):
        target = (path.parent/link.href).resolve()
        if target.is_relative_to(path.parent.resolve()): return target
    return path


def banner(path, message):
    if not path.is_file(): return
    text = path.read_text(encoding='utf-8')
    text = re.sub(r'<!-- RUBIN_SCHEDULE_STATUS -->.*?<!-- /RUBIN_SCHEDULE_STATUS -->', '', text, flags=re.S)
    block = ('<!-- RUBIN_SCHEDULE_STATUS --><section style="padding:16px;margin:12px;'
             'border:2px solid #b47818;background:#fff6dc;color:#302000;font:16px/1.5 system-ui">' +
             html.escape(message) + '</section><!-- /RUBIN_SCHEDULE_STATUS -->')
    body = re.search(r'<body\b[^>]*>', text, re.I)
    main = re.search(r'<main\b[^>]*>', text, re.I)
    if body: text = text[:body.end()] + block + text[body.end():]
    elif main: text = text[:main.start()] + block + text[main.start():]
    else: return  # The dashboard remains authoritative for unsupported HTML layouts.
    atomic(path, text)


def run_reports(home, streams, runner=None):
    outcomes = []
    for branch, unit, relative in REPORTS:
        path = home/relative
        fresh = branch == 'research' or streams[branch]['target_night_detections'] > 0
        clean = branch == 'research' or not (streams[branch]['file_errors'] or streams[branch]['future_timestamp_rows'])
        if not fresh or not clean:
            outcomes.append(dict(branch=branch, unit=unit, status='awaiting_data' if clean else 'input_error', report=str(actual_report(path))))
            continue
        try:
            if runner is None:
                p = subprocess.run(['systemctl', '--user', 'start', '--wait', unit],
                                   capture_output=True, text=True, timeout=900)
                code = p.returncode
            else: code = runner(unit)
            outcomes.append(dict(branch=branch, unit=unit, status='generated' if code == 0 else 'failed',
                                 exit_code=code, report=str(actual_report(path))))
        except Exception as exc:
            outcomes.append(dict(branch=branch, unit=unit, status='failed', error=type(exc).__name__, report=str(actual_report(path))))
    return outcomes


def render(data, directory):
    esc = lambda value: html.escape(str(value))
    rows = ''.join('<tr>'+''.join('<td>'+esc(x)+'</td>' for x in (
        name, s['target_night_detections'], s['latest_observation_utc'] or 'none', len(s['file_errors']), s['status']))+'</tr>'
        for name, s in data['streams'].items())
    reports = []
    for result in data.get('reports', []):
        path = Path(result['report'])
        label = 'Previous report; no new local input' if result['status'] == 'awaiting_data' else result['status']
        link = '<a href="'+esc(os.path.relpath(path, directory))+'">'+esc(result['branch'])+'</a>' if path.is_file() else esc(result['branch'])
        reports.append('<li>'+link+' — '+esc(label)+'</li>')
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><title>Rubin daily status</title>'
            '<body style="max-width:1100px;margin:30px auto;padding:15px;font:16px/1.6 system-ui">'
            '<h1>Rubin '+esc(data['mode'])+' report</h1><h2>'+esc(data['status'])+'</h2>'
            '<p>Generated '+esc(data['generated_eastern'])+'. Target collection window: '+esc(data['window_eastern'])+'.</p>'
            '<p>Observation dates determine freshness; file modification times do not. '
            'This window does not certify telescope coverage or observing-night completeness.</p>'
            '<table cellpadding="8"><tr><th>Stream</th><th>Target-window detections</th><th>Newest observation UTC</th><th>File errors</th><th>Status</th></tr>'+rows+'</table>'
            '<h2>Science reports</h2><ul>'+''.join(reports)+'</ul>'
            '<p>The research report may query the public API and rerun historical benchmarks. Its generation date does not date its observations.</p>'
            '<h2>Upstream availability</h2><pre>'+esc(json.dumps(data['upstream'], indent=2))+'</pre>'
            '<p>Published statistics do not verify a download. Automatic nightly bulk acquisition is not configured by this schedule update.</p>'
            '<h2>Collectors</h2><pre>'+esc(json.dumps(data['collectors'], indent=2))+'</pre></body></html>')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=['health', 'science'])
    p.add_argument('--offline', action='store_true', help='Skip the upstream statistics request')
    args = p.parse_args()
    home = Path.home(); directory = home/'rubin-live/daily'; directory.mkdir(parents=True, exist_ok=True)
    with (directory/'schedule.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        now = datetime.now(timezone.utc)
        day, start, end = night_window(now, args.mode)
        streams = {name: inspect_stream(home/relative, start, end, now) for name, relative in STREAMS.items()}
        data = dict(mode=args.mode, report_day=day.isoformat(), generated_utc=now.isoformat(),
                    generated_eastern=now.astimezone(EASTERN).isoformat(),
                    window_eastern=start.astimezone(EASTERN).isoformat()+' through '+end.astimezone(EASTERN).isoformat(),
                    window_utc=[start.isoformat(), end.isoformat()], streams=streams,
                    status=overall_state(streams),
                    upstream=[{'status': 'not_requested'}] if args.offline else upstream_statistics(start, end),
                    bulk_transfer_verification='not_configured',
                    collectors={unit: service_state(unit) for unit in ('rubin-collector.service', 'rubin-quasar-collector.service')})
        if args.mode == 'science':
            data['reports'] = run_reports(home, streams)
            for result in data['reports']:
                if result['status'] == 'generated':
                    context = ((('AWAITING LOCAL NIGHT DATA. ' if not any(v['target_night_detections'] for v in streams.values()) else '') + 'Public-API/history analysis; older benchmark results may be included.') if result['branch'] == 'research' else
                               'New local observations reached this stream; full-night completeness is unverified.')
                else:
                    context = ('AWAITING DATA: retained previous analysis; no new analysis was run for this branch.' if result['status'] == 'awaiting_data' else
                               'ATTENTION: this run failed or input integrity checks need review; inspect the service log.')
                banner(Path(result['report']), 'Availability check '+data['generated_eastern']+'. '+context+' Target window: '+data['window_eastern']+'. Read individual observation dates.')
            if any(r['status'] in ('failed', 'input_error') for r in data['reports']):
                data['status'] = 'ATTENTION REQUIRED — a science branch failed or has input errors'
        data['finished_utc'] = datetime.now(timezone.utc).isoformat()
        text = json.dumps(data, indent=2, allow_nan=False)
        page = render(data, directory)
        for suffix, content in [('json', text), ('html', page)]:
            atomic(directory/f'{args.mode}-{day.isoformat()}.{suffix}', content)
            atomic(directory/f'{args.mode}-latest.{suffix}', content)
        print(data['status'])
        for name, s in streams.items(): print(name, s['target_night_detections'], 'target-window detections; latest', s['latest_observation_utc'])
        print('REPORT:', directory/f'{args.mode}-latest.html')
        if args.mode == 'science' and any(r['status'] == 'failed' for r in data['reports']): return 1
    return 0


if __name__ == '__main__': raise SystemExit(main())
