#!/usr/bin/env python3
"""On-demand retrieval of an explicitly dated Fink archive selection."""
import argparse
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
import fcntl
import hashlib
import html
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo('America/New_York')
PORTAL = 'https://lsst.fink-portal.org/download'


def now():
    return datetime.now(timezone.utc).isoformat()


def atomic(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix='.catchup-')
    try:
        with os.fdopen(fd, 'w') as stream:
            stream.write(text)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def window(day):
    day = date.fromisoformat(day)
    return (datetime.combine(day-timedelta(days=1), time(17), EASTERN).astimezone(timezone.utc),
            datetime.combine(day, time(9), EASTERN).astimezone(timezone.utc))


def default_day():
    local = datetime.now(EASTERN)
    return (local.date() if local.hour >= 9 else local.date()-timedelta(days=1)).isoformat()


def request_config(day):
    from astropy.time import Time
    start, end = window(day)
    return dict(dates=dict(startdate=start.date().isoformat(), stopdate=end.date().isoformat()),
                filters=[], blocks=[], content=['diaSource', 'ssSource', 'xm'],
                extra_cond=[f'diaSource.midpointMjdTai >= {Time(start).tai.mjd:.12f}',
                            f'diaSource.midpointMjdTai < {Time(end).tai.mjd:.12f}'],
                catalog_filename='')


def plan(args, folder):
    import yaml
    config = request_config(args.report_date)
    path = folder/'request.yml'
    atomic(path, yaml.safe_dump(config, sort_keys=False))
    start, end = window(args.report_date)
    print(f'Report date: {args.report_date} (Eastern morning ending the observation window)')
    print(f'Observations: {start.isoformat()} through {end.isoformat()} (end exclusive)')
    print('PORTAL:', PORTAL)
    print('UPLOAD CONFIG:', path)
    print('Request: all alerts within that window; diaSource, ssSource and xm only.')
    print('Review the portal volume estimate, download its final configuration, then submit.')
    print('Wait until Fink starts sending data. Keep the topic and final job count/status.')
    print('Then run the same launcher with: fetch --report-date', args.report_date,
          '--topic TOPIC --config /path/to/final-configuration.yml')
    if args.open:
        subprocess.run(['xdg-open', PORTAL], check=True)


def client_command(home, topic, destination):
    for binary, prefix in [('finkctl', ['transfer']), ('fink_datatransfer', [])]:
        candidate = home/'rubin-live/venv/bin'/binary
        executable = str(candidate) if candidate.is_file() else shutil.which(binary)
        if executable:
            return [executable, *prefix, '-survey', 'lsst', '-topic', topic,
                    '-outdir', str(destination), '-outformat', 'avro',
                    '-nconsumers', '2', '--dump_schemas', '--verbose']
    raise ValueError('Fink transfer client missing in ~/rubin-live/venv/bin and PATH')


def inspect(directory, day):
    from astropy.time import Time
    from fastavro import reader
    start, end = window(day)
    lo, hi = Time(start).tai.mjd, Time(end).tai.mjd
    future = Time(datetime.now(timezone.utc)).tai.mjd + 60/86400
    records, hashes, errors = {}, [], []
    packets = 0
    for path in sorted(directory.rglob('*.avro')):
        hashes.append(dict(file=str(path.relative_to(directory)), bytes=path.stat().st_size,
                           sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        pending = []
        try:
            with path.open('rb') as stream:
                avro = reader(stream)
                required = {'diaSource', 'ssSource', 'xm'}
                fields = {
                    field['name']
                    for field in avro.writer_schema.get('fields', [])
                }
                missing = required - fields
                if missing:
                    raise ValueError(
                        f'Missing required Avro structures: {sorted(missing)}'
                    )
                for packet in avro:
                    source = packet.get('diaSource')
                    if not isinstance(source, dict):
                        raise ValueError('missing nested diaSource; choose diaSource root content')
                    sid = source.get('diaSourceId')
                    if type(sid) is not int or sid <= 0:
                        raise ValueError('invalid integer diaSourceId')
                    mjd = source.get('midpointMjdTai')
                    if isinstance(mjd, bool) or not isinstance(mjd, (float, int)) or not math.isfinite(mjd) or not 50000 < mjd < 100000:
                        raise ValueError('invalid midpointMjdTai')
                    processed = float(source.get('timeProcessedMjdTai') or 0)
                    withdrawn = float(source.get('timeWithdrawnMjdTai') or 0)
                    if not math.isfinite(processed) or not math.isfinite(withdrawn):
                        raise ValueError('nonfinite processing/withdrawal epoch')
                    pending.append((str(sid), processed, packet))
        except Exception as exc:
            errors.append(dict(file=str(path.relative_to(directory)), error=f'{type(exc).__name__}: {exc}'))
            continue
        packets += len(pending)
        for sid, processed, packet in pending:
            previous = records.get(sid)
            if previous is None or processed >= previous[0]:
                records[sid] = (processed, packet)
    selected, outside, withdrawn, future_rows = [], 0, 0, 0
    for _, packet in records.values():
        source = packet['diaSource']
        mjd = source['midpointMjdTai']
        if float(source.get('timeWithdrawnMjdTai') or 0) > 0:
            withdrawn += 1
        elif mjd > future:
            future_rows += 1
        elif lo <= mjd < hi:
            selected.append(packet)
        else:
            outside += 1
    selected.sort(key=lambda p: p['diaSource']['midpointMjdTai'])
    stats = dict(files=len(hashes), readable_packets=packets, distinct_source_ids=len(records),
                 target_window_detections=len(selected), outside_window=outside,
                 withdrawn=withdrawn, future_timestamp_rows=future_rows, file_errors=errors,
                 bands=dict(Counter(str(p['diaSource'].get('band', 'unknown')) for p in selected)),
                 earliest_observation_utc=Time(selected[0]['diaSource']['midpointMjdTai'], format='mjd', scale='tai').utc.isot+'Z' if selected else None,
                 latest_observation_utc=Time(selected[-1]['diaSource']['midpointMjdTai'], format='mjd', scale='tai').utc.isot+'Z' if selected else None,
                 inventory=hashes)
    return stats, selected


def export_selection(packets, path):
    # One container per source schema: Fink transfer chunks can evolve independently.
    from fastavro import reader, writer
    def fingerprint(packet):
        return hashlib.sha256(json.dumps(packet, sort_keys=True, default=str).encode()).digest()
    by_id = {p['diaSource']['diaSourceId']: fingerprint(p) for p in packets}
    exported = set()
    path.mkdir(parents=True, exist_ok=True)
    for source_path in sorted((path.parent/'raw').rglob('*.avro')):
        with source_path.open('rb') as stream:
            source = reader(stream)
            wanted = []
            for packet in source:
                sid = packet.get('diaSource', {}).get('diaSourceId')
                if sid not in exported and by_id.get(sid) == fingerprint(packet):
                    wanted.append(packet); exported.add(sid)
            if wanted:
                target = path/(hashlib.sha256(str(source_path).encode()).hexdigest()+'.avro')
                with target.open('wb') as output:
                    writer(output, source.writer_schema, wanted)


def analyze(home, folder, selection, fields):
    backend = home/'rubin-live/search/rubin-distant-watch.py'
    if not backend.is_file() or not fields.is_file():
        raise ValueError('Missing installed distant-watch program or fields file')
    destination = folder/'distant-analysis'
    command = [sys.executable, str(backend), '--data-dir', str(destination), '--fields', str(fields),
               '--avro', str(selection), '--input-kind', 'archive-selection', '--points', '3000', '--skybot', '0']
    with (folder/'analysis.log').open('a') as log:
        result = subprocess.run(command, cwd=backend.parent, stdout=log, stderr=subprocess.STDOUT)
    return dict(returncode=result.returncode, report=str(destination/'reports/latest.html'),
                scope='Existing configured sky fields; selected observation window only. One night may be insufficient for linking.',
                log=str(folder/'analysis.log'))


def save_report(folder, manifest, packets):
    from astropy.time import Time
    manifest['finished_utc'] = now()
    atomic(folder/'report.json', json.dumps(manifest, indent=2, allow_nan=False))
    rows = []
    for packet in reversed(packets[-200:]):
        source = packet['diaSource']; oid = source.get('diaObjectId')
        values = [str(source['diaSourceId']),
                  Time(source['midpointMjdTai'], format='mjd', scale='tai').utc.isot+'Z',
                  str(source.get('band') or ''), str(oid or ''), str(source.get('ssObjectId') or '')]
        rows.append('<tr>'+''.join('<td>'+html.escape(x)+'</td>' for x in values)+'</tr>')
    details = html.escape(json.dumps(manifest, indent=2))
    link = '<p><a href="distant-analysis/reports/latest.html">Distant-object analysis</a></p>' if manifest.get('analysis', {}).get('returncode') == 0 else ''
    doc = ('<!doctype html><meta charset="utf-8"><title>Rubin catch-up '+manifest['report_date']+'</title>'
           '<style>body{font:16px system-ui;max-width:1100px;margin:2rem auto;padding:1rem}td,th{padding:.5rem;text-align:left}pre{white-space:pre-wrap}</style>'
           '<h1>Rubin archive catch-up · '+manifest['report_date']+'</h1><p>'+html.escape(manifest['status'])+'</p>'
           '<p>Retrieval time and observation dates are separate. No confirmed discoveries. This is a retrieval inventory; '
           'the optional analysis uses only the configured fields. Counts do not prove full-survey or full-night completeness.</p>'
           +link+'<p><a href="report.json">Full provenance JSON</a></p><h2>Latest 200 selected detections</h2>'
           '<table><tr><th>Source ID</th><th>Observation UTC</th><th>Band</th><th>Object ID</th><th>SSO ID</th></tr>'
           +''.join(rows)+'</table><details><summary>Retrieval and verification</summary><pre>'+details+'</pre></details>')
    atomic(folder/'report.html', doc)


def fetch(args, home, folder):
    import yaml
    if not re.fullmatch(r'ftransfer_lsst_\d{4}-\d{2}-\d{2}_\d+', args.topic):
        raise ValueError('Expected the ftransfer_lsst_YYYY-MM-DD_NUMBER topic returned by Fink')
    if args.expected_count is not None and args.expected_count < 0:
        raise ValueError('Expected count must be nonnegative')
    if args.analyze and (not args.fields.is_file() or not (home/'rubin-live/search/rubin-distant-watch.py').is_file()):
        raise ValueError('Analysis preflight failed: installed backend or fields file missing')
    raw_config = args.config.read_bytes()
    config = yaml.safe_load(raw_config)
    if not isinstance(config, dict) or not isinstance(config.get('dates'), dict):
        raise ValueError('Supply the configuration downloaded from the final Fink request')
    start, end = window(args.report_date)
    first = date.fromisoformat(str(config['dates']['startdate']))
    last = date.fromisoformat(str(config['dates']['stopdate']))
    config['dates']['startdate'] = first.isoformat()
    config['dates']['stopdate'] = last.isoformat()
    if first > start.date() or last < end.date():
        raise ValueError('Configuration dates do not cover the requested UTC window')
    folder = folder/args.topic
    folder.mkdir(parents=True, exist_ok=True)
    with (folder/'fetch.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        saved = folder/'submitted-config.yml'
        if saved.exists() and saved.read_bytes() != raw_config:
            raise ValueError('This topic already has a different saved configuration')
        if not saved.exists():
            saved.write_bytes(raw_config)
        destination = folder/'raw'; destination.mkdir(exist_ok=True)
        manifest = dict(report_date=args.report_date, topic=args.topic, requested_utc=now(),
                        window_utc=[start.isoformat(), end.isoformat()], portal=PORTAL,
                        submitted_config_sha256=hashlib.sha256(raw_config).hexdigest(), configuration=config,
                        job_finished_operator_declared=args.job_finished,
                        expected_job_packets_operator_supplied=args.expected_count,
                        completeness='Unverified: no independent broker manifest/offset reconciliation',
                        status='Retrieval in progress')
        atomic(folder/'report.json', json.dumps(manifest, indent=2))
        if not args.verify_only:
            manifest['transfer_started_utc'] = now()
            print('Downloading; Ctrl+C stops the client. Rerun this exact command to resume.', flush=True)
            try:
                command = client_command(home, args.topic, destination)
                manifest['command'] = command
                with (folder/'transfer.log').open('a') as log:
                    process = subprocess.Popen(command, cwd=folder, stdout=log, stderr=subprocess.STDOUT)
                    print('TRANSFER LOG:', folder/'transfer.log', flush=True)
                    try:
                        returncode = process.wait()
                    except KeyboardInterrupt:
                        # The terminal also sends SIGINT to the client; allow it to flush.
                        try:
                            returncode = process.wait(timeout=20)
                        except subprocess.TimeoutExpired:
                            process.terminate(); returncode = process.wait(timeout=10)
                        manifest['interrupted'] = True
                manifest['client_returncode'] = returncode
            except (OSError, ValueError) as exc:
                manifest['client_error'] = str(exc)
                manifest['client_returncode'] = -1
        else:
            manifest['download_skipped'] = True
        stats, packets = inspect(destination, args.report_date)
        manifest['verification'] = stats
        if args.expected_count is not None:
            manifest['job_count_matches_readable_packets'] = stats['readable_packets'] == args.expected_count
        bad = (stats['file_errors'] or stats['future_timestamp_rows'] or
               manifest.get('client_returncode', 0) != 0 or manifest.get('interrupted') or
               manifest.get('job_count_matches_readable_packets') is False)
        manifest['status'] = ('ATTENTION: interrupted/failed transfer, invalid input or job-count mismatch' if bad else
                              'NO TARGET-WINDOW DATA RECEIVED' if not packets else
                              'ARCHIVE DATA RECEIVED — completeness unverified')
        if args.job_finished and manifest.get('job_count_matches_readable_packets') is True and not bad:
            manifest['status'] = 'JOB COUNT RECONCILED — operator-supplied final count; selection completeness unverified'
        if args.analyze and packets and not bad:
            selection = folder/('selected-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
            export_selection(packets, selection)
            manifest['analysis'] = analyze(home, folder, selection, args.fields)
            if manifest['analysis']['returncode']:
                manifest['status'] = 'ATTENTION: analysis failed; inspect analysis.log'
                bad = True
        save_report(folder, manifest, packets)
        print(manifest['status'])
        print('TARGET-WINDOW DETECTIONS:', len(packets))
        print('REPORT:', folder/'report.html')
        print('JSON:', folder/'report.json')
        return 2 if bad or not packets else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='mode', required=True)
    for name in ('plan', 'fetch'):
        child = sub.add_parser(name)
        child.add_argument('--report-date', default=default_day(), help='Eastern date on which the night ends; YYYY-MM-DD')
        if name == 'plan':
            child.add_argument('--open', action='store_true', help='Open the Fink portal')
        else:
            child.add_argument('--topic', required=True)
            child.add_argument('--config', required=True, type=Path)
            child.add_argument('--expected-count', type=int, help='Actual final job packet count, never the estimate or statistics total')
            child.add_argument('--job-finished', action='store_true', help='You checked Fink says the job finished successfully')
            child.add_argument('--verify-only', action='store_true', help='Inspect existing downloaded files without contacting Kafka')
            child.add_argument('--analyze', action='store_true', help='Run installed distant-watch analysis in a separate database')
            child.add_argument('--fields', type=Path, default=Path.home()/'rubin-live/search/pots-smoke-field.json')
    args = parser.parse_args()
    start, end = window(args.report_date)
    if end > datetime.now(timezone.utc):
        parser.error('Choose an observation window that has already ended')
    home = Path.home()
    folder = home/'rubin-live/catchup'/args.report_date
    folder.mkdir(parents=True, exist_ok=True)
    try:
        return plan(args, folder) if args.mode == 'plan' else fetch(args, home, folder)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f'Catch-up stopped: {exc}\n')


if __name__ == '__main__':
    sys.exit(main())
