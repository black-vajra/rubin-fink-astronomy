#!/usr/bin/env python3
"""Incremental local Rubin evidence store and cumulative science coordinator."""
import argparse
from copy import copy
import csv
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import html
import importlib.util
import json
import math
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, urlopen

VERSION = '1.0.0'



NUMBERS = ['midpointMjdTai', 'timeProcessedMjdTai', 'timeWithdrawnMjdTai', 'psfFlux', 'psfFluxErr',
           'scienceFlux', 'scienceFluxErr', 'ra', 'dec', 'raErr', 'decErr', 'reliability', 'trailLength']
ROOT = Path(__file__).resolve().parent

sys.path.insert(0, str(ROOT.parents[1] / 'shared'))
from output_policy import (
    is_shared, atomic_write_text, prepare_output_directory,
    connect_output_database, open_writer_lock
)

from rubin_identity import classify_sso, normalize_identifier

from analytical_workspace import (
    analytical_workspace,
    open_analytical_database,
)



from cumulative_publication import publish_cumulative_products
from cumulative_validation import REQUIRED_FILES
from generation_selection import read_latest
from scientific_products import build_scientific_products
from storage_policy import StorageRoot
from output_policy import is_shared

from publication_state import (
    begin_publication,
    complete_publication,
    reconciliation_required,
)


from watchlist_storage import (
    publish_retrieval,
    read_retrieval,
    validate_retrieval,
    source_fingerprints,
    decode_json,
)


from analysis_configuration import (
    analysis_configuration,
    capture_fields,
    write_fields_snapshot,
)


from watchlist_comparison import verify_comparison
from photometry_policy import number, quality, FLAGS, CORE_FLAGS
from watchlist_artifacts import WATCH
from failure_receipts import write_failure_receipt


def stamp():
    return datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')


def utc():
    return datetime.now(timezone.utc).isoformat()


def atomic(path, text):
    prepare_output_directory(path.parent)
    if is_shared(path):
        return atomic_write_text(path, text)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix='.cumulative-')
    try:
        with os.fdopen(fd, 'w') as stream: stream.write(text)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)


def dump(path, value):
    atomic(path, json.dumps(value, indent=2, allow_nan=False, default=str)+'\n')





def identity(value, required=False):
    return normalize_identifier(value, required=required, allow_zero=False)


def clean_packet(packet):
    s = packet.get('diaSource')
    if not isinstance(s, dict): raise ValueError('Missing nested diaSource')
    sid = identity(s.get('diaSourceId'), True)
    if packet.get('diaSourceId') is not None and identity(packet['diaSourceId'], True) != sid:
        raise ValueError('Packet and detection source IDs disagree')
    mjd = number(s.get('midpointMjdTai'))
    if mjd is None or not 50000 < mjd < 100000: raise ValueError('Invalid observation time')
    from astropy.time import Time
    if mjd > Time.now().tai.mjd+60/86400: raise ValueError('Future observation time')
    # Keep all scalar source fields and catalog labels; original raw files retain images/history.
    scalar = {k: (None if isinstance(v, float) and not math.isfinite(v) else v)
              for k, v in s.items() if isinstance(v, (str, int, float, bool, type(None)))}
    scalar['diaSourceId'] = int(sid)
    scalar['midpointMjdTai'] = mjd
    processed = number(s.get('timeProcessedMjdTai')) or 0.
    scalar['timeProcessedMjdTai'] = processed
    scalar['timeWithdrawnMjdTai'] = number(s.get('timeWithdrawnMjdTai')) or 0.
    solar = packet.get('ssSource') if isinstance(packet.get('ssSource'), dict) else {}
    xm = packet.get('xm') if isinstance(packet.get('xm'), dict) else {}
    solar = {k: v for k,v in solar.items() if isinstance(v,(str,int,bool,type(None))) or number(v) is not None}
    xm = {k: v for k,v in xm.items() if isinstance(v,(str,int,bool,type(None))) or number(v) is not None}
    return sid, processed, dict(diaSource=scalar, ssSource=solar, xm=xm)


def connect(path):
    con = connect_output_database(path, timeout=60)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA journal_mode=WAL')
    con.executescript('''
      CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY,size INTEGER,mtime_ns INTEGER,sha256 TEXT,kind TEXT,packets INTEGER);
      CREATE TABLE IF NOT EXISTS versions(sid TEXT,processed REAL,hash TEXT,payload TEXT,PRIMARY KEY(sid,processed,hash));
      CREATE TABLE IF NOT EXISTS origins(sid TEXT,processed REAL,hash TEXT,path TEXT,file_sha TEXT,kind TEXT,
        PRIMARY KEY(sid,processed,hash,path,file_sha));
      CREATE TABLE IF NOT EXISTS current(sid TEXT PRIMARY KEY,processed REAL,hash TEXT,payload TEXT,mjd REAL,
        conflict INTEGER NOT NULL DEFAULT 0);
      CREATE INDEX IF NOT EXISTS current_mjd ON current(mjd);
      CREATE TABLE IF NOT EXISTS state(key TEXT PRIMARY KEY,value TEXT);
    ''')
    return con


def ingest_file(con, path, kind):
    from fastavro import reader
    import io
    before = path.stat()
    old = con.execute('SELECT * FROM files WHERE path=?', (str(path),)).fetchone()
    if old and (old['size'], old['mtime_ns']) == (before.st_size, before.st_mtime_ns):
        return dict(status='unchanged', packets=0)
    raw = path.read_bytes(); after = path.stat()
    if (before.st_size,before.st_mtime_ns) != (after.st_size,after.st_mtime_ns):
        return dict(status='writing', packets=0)
    digest = hashlib.sha256(raw).hexdigest()
    counts = Counter()
    # A bad record rolls back this entire file. The next cycle retries it.
    with con:
        for packet in reader(io.BytesIO(raw)):
            sid, processed, compact = clean_packet(packet)
            payload = json.dumps(compact, sort_keys=True, separators=(',', ':'), allow_nan=False)
            # Catalog enrichment may change independently of diaSource processing; it is retained
            # as a version, but only disagreement in the detection itself creates a conflict.
            source_hash = hashlib.sha256(json.dumps(compact['diaSource'],sort_keys=True).encode()).hexdigest()
            full_hash = hashlib.sha256(payload.encode()).hexdigest()
            con.execute('INSERT OR IGNORE INTO versions VALUES (?,?,?,?)', (sid, processed, full_hash, payload))
            con.execute('INSERT OR IGNORE INTO origins VALUES (?,?,?,?,?,?)', (sid,processed,full_hash,str(path),digest,kind))
            previous = con.execute('SELECT processed,hash,payload FROM current WHERE sid=?', (sid,)).fetchone()
            if previous is None or processed > previous['processed']:
                con.execute('INSERT OR REPLACE INTO current VALUES (?,?,?,?,?,0)',
                            (sid,processed,source_hash,payload,compact['diaSource']['midpointMjdTai']))
                counts['changed'] += 1
            elif processed == previous['processed'] and source_hash != previous['hash']:
                con.execute('UPDATE current SET conflict=1 WHERE sid=?', (sid,))
                counts['conflicts'] += 1
            elif processed == previous['processed'] and payload != previous['payload']:
                # Same detection, newly received catalog/SSO enrichment. Preserve both originals.
                con.execute('UPDATE current SET payload=? WHERE sid=?',(payload,sid))
                counts['changed'] += 1
            counts['packets'] += 1
        con.execute('INSERT OR REPLACE INTO files VALUES (?,?,?,?,?,?)',
                    (str(path),after.st_size,after.st_mtime_ns,digest,kind,counts['packets']))
    return dict(status='imported', **counts)


def discover(home, extra):
    paths = {}; notes = []
    for root in [home/'rubin-live/alerts', home/'rubin-quasar/alerts', *extra]:
        if root.is_dir():
            for path in root.rglob('*.avro'):
                kind = 'archive-selection' if 'ftransfer_lsst_' in str(path) else 'sampled-stream'
                paths[path.resolve()] = kind
    validation = home/'rubin-live/archive-validation-input'
    if validation.is_dir():
        for complete in validation.glob('*/COMPLETE'):
            for path in (complete.parent/'packets').rglob('*.avro'):
                paths[path.resolve()] = 'archive-selection'
    catchup = home/'rubin-live/catchup'
    if catchup.is_dir():
        for receipt in catchup.glob('*/*/report.json'):
            try:
                data = json.loads(receipt.read_text())
                v = data.get('verification', {})
                ready = (data.get('client_returncode') == 0 and not data.get('interrupted') and
                         not v.get('file_errors') and not v.get('future_timestamp_rows'))
                # verify-only receipts have no client status; rely on explicit validation status.
                if data.get('download_skipped') and str(data.get('status','')).startswith(('ARCHIVE DATA RECEIVED','JOB COUNT RECONCILED')):
                    ready = not v.get('file_errors') and not v.get('future_timestamp_rows')
                if ready:
                    for path in (receipt.parent/'raw').rglob('*.avro'): paths[path.resolve()] = 'archive-selection'
                else: notes.append(dict(receipt=str(receipt), status='not_yet_successful_or_has_errors'))
            except Exception as exc: notes.append(dict(receipt=str(receipt), error=str(exc)))
    return sorted(paths.items()), notes


def is_sso(packet):
    if not isinstance(packet, dict):
        return False
    source = packet.get('diaSource')
    solar = packet.get('ssSource')
    return classify_sso(source, solar)['known_sso']





def active(con, lower):
    for row in con.execute('SELECT * FROM current WHERE mjd>=? ORDER BY sid', (lower,)):
        if row['conflict']: continue
        packet = json.loads(row['payload'])
        if packet['diaSource'].get('timeWithdrawnMjdTai',0) > 0: continue
        yield packet


def field_contains(source, fields):
    ra, dec = number(source.get('ra')), number(source.get('dec'))
    if ra is None or dec is None or not (0 <= ra < 360 and -90 <= dec <= 90): return False
    for f in fields:
        # Match the existing backend's field radius plus its unchanged 0.5-degree buffer.
        a,b,c,d = map(math.radians, [ra,dec,float(f['ra']),float(f['dec'])])
        angle = math.degrees(2*math.asin(min(1.,math.sqrt(math.sin((b-d)/2)**2+math.cos(b)*math.cos(d)*math.sin((a-c)/2)**2))))
        if angle <= float(f['radius_arcsec'])/3600+.5: return True
    return False


def export_distant(con, lower, fields, out):
    from fastavro import writer
    out.mkdir()
    definitions = [{'name':'diaSourceId','type':'long'}]
    for key in ['diaObjectId','ssObjectId']:
        definitions.append({'name':key,'type':['null','long'],'default':None})
    for key in NUMBERS:
        definitions.append({'name':key,'type':['null','double'],'default':None})
    for key in [*FLAGS,'forced_PsfFlux_flag','forced_PsfFlux_flag_edge','forced_PsfFlux_flag_noGoodPixels']:
        definitions.append({'name':key,'type':['null','boolean'],'default':None})
    for key in ['visit','band']:
        definitions.append({'name':key,'type':['null','string'],'default':None})
    schema = {'type':'record','name':'CumulativeAlert','fields':[
        {'name':'diaSource','type':{'type':'record','name':'CumulativeSource','fields':definitions}},
        {'name':'ssSource','type':{'type':'record','name':'CumulativeSolarSource','fields':[
          {'name':'designation','type':['null','string'],'default':None},
          {'name':'ssObjectId','type':['null','long'],'default':None}]}}]}
    count = 0
    def rows():
        nonlocal count
        for packet in active(con, lower):
            s = packet['diaSource']
            if not field_contains(s,fields): continue
            source = {'diaSourceId':int(s['diaSourceId'])}
            for key in ['diaObjectId','ssObjectId']:
                value = identity(s.get(key)); source[key] = int(value) if value else None
            for key in NUMBERS: source[key] = number(s.get(key))
            for key in [*FLAGS,'forced_PsfFlux_flag','forced_PsfFlux_flag_edge','forced_PsfFlux_flag_noGoodPixels']:
                v = s.get(key); source[key] = bool(v) if type(v) is bool or (type(v) is int and v in (0,1)) else None
            for key in ['visit','band']: source[key] = str(s[key]) if s.get(key) is not None else None
            count += 1
            solar = packet.get('ssSource') or {}; solar_id = identity(solar.get('ssObjectId'))
            yield dict(diaSource=source,ssSource=dict(designation=solar.get('designation'),ssObjectId=int(solar_id) if solar_id else None))
    with (out/'measurements.avro').open('wb') as stream: writer(stream,schema,rows())
    return count


def build_extragalactic_index(con, lower, output):
    from astropy.time import Time
    index = connect_output_database(output)
    index.execute('CREATE TABLE sources(sid TEXT PRIMARY KEY,object_id TEXT,band TEXT,visit TEXT,mjd REAL,utc_night TEXT,ra REAL,dec REAL,sso TEXT,science REAL,difference REAL)')
    counts = Counter(); known_objects = set()
    for packet in active(con,lower):
        oid = identity(packet['diaSource'].get('diaObjectId'))
        if oid and is_sso(packet): known_objects.add(oid)
    with index:
        for packet in active(con,lower):
            s = packet['diaSource']; counts['active_rows'] += 1
            reasons = quality(s)
            for reason in reasons: counts['excluded_'+reason] += 1
            if reasons: continue
            values = [number(s.get(k)) for k in ('ra','dec','scienceFlux','psfFlux')]
            if any(v is None for v in values): counts['missing_position_or_photometry'] += 1; continue
            ra,dec,science,difference = values
            oid = identity(s.get('diaObjectId')) or ''
            mjd = s['midpointMjdTai']
            night = Time(mjd,format='mjd',scale='tai').utc.isot[:10]
            index.execute('INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                          (str(s['diaSourceId']),oid,str(s.get('band') or ''),str(s.get('visit') or ''),
                           mjd,night,ra,dec,'known' if is_sso(packet) or oid in known_objects else '',science,difference))
            counts['index_rows'] += 1
    index.close()
    return dict(counts)


def refresh_watchlist(base, out, offline=False, *, attempt_id=None):
    from astropy.time import Time
    cache = base/'watchlist-cache-v2'

    def prepare_cache_directory(directory):

        # Legacy shared output preparation changes process umask.
        # Confine that side effect to the storage operation.
        previous_umask = os.umask(0o077)

        try:
            prepare_output_directory(directory)
        finally:
            os.umask(previous_umask)

    prepare_cache_directory(cache)
    report = []
    (out/'watchlist').mkdir()
    for oid,label in WATCH.items():
        object_root = cache / oid
        prepare_cache_directory(object_root)

        storage = StorageRoot(
            object_root.resolve(),
            shared_gid=3000 if is_shared(object_root) else None,
        )

        retained = read_retrieval(storage, oid)

        previous = (
            retained['metadata']
            if retained is not None else None
        )
        query = {'diaObjectId':oid,'output-format':'json'}
        entry = dict(object_id=oid,label=label,endpoint='https://api.lsst.fink-portal.org/api/v1/sources',parameters=query)
        if offline:
            entry.update(status='offline_not_requested', last_success_utc=previous.get('retrieved_utc') if previous else None)
        elif previous and (datetime.now(timezone.utc)-datetime.fromisoformat(previous['retrieved_utc'])).total_seconds()<3600:
            entry.update(previous); entry['status'] = 'cached_success_recent'
        else:
            entry['attempted_utc'] = utc()
            failure_stage = 'transport'

            try:
                request = Request(entry['endpoint'],data=json.dumps(query).encode(),headers={'Content-Type':'application/json'})
                with urlopen(request,timeout=30) as response: raw = response.read(16*1024*1024+1)
                failure_stage = 'response_validation'

                if len(raw) > 16*1024*1024: raise ValueError('Response exceeds 16 MiB limit')
                rows = decode_json(raw)
                if not isinstance(rows,list): raise ValueError('Expected JSON row list')
                if any(not isinstance(r,dict) or str(r.get('r:diaObjectId')) != oid for r in rows):
                    raise ValueError('Returned rows have missing or unexpected object ID')
                hashes = source_fingerprints(rows)
                old_sources = previous.get('source_hashes',{}) if previous else {}
                times = [number(r.get('r:midpointMjdTai')) for r in rows if not (number(r.get('r:timeWithdrawnMjdTai')) or 0)>0]
                times = [v for v in times if v is not None]
                entry.update(status='success',retrieved_utc=utc(),rows=len(rows),unique_source_ids=len(hashes),
                             comparison_baseline_present=bool(previous),
                             source_hashes=hashes, added_ids=sorted(hashes.keys()-old_sources.keys()),
                             removed_ids=sorted(old_sources.keys()-hashes.keys()),
                             revised_ids=sorted(k for k in hashes.keys()&old_sources.keys() if hashes[k]!=old_sources[k]),
                             latest_observation_utc=Time(max(times),format='mjd',scale='tai').utc.isot+'Z' if times else None,
                             response_sha256=hashlib.sha256(raw).hexdigest())
                validate_retrieval(oid, entry, raw)

            except Exception as exc:

                write_failure_receipt(
                    base,
                    component="watchlist",
                    stage=failure_stage,
                    error=exc,
                    attempt_id=attempt_id,
                    object_id=oid,
                    previous_selection=(
                        retained["pointer"]
                        if retained is not None else None
                    ),
                    last_success_utc=(
                        previous["retrieved_utc"]
                        if previous is not None else None
                    ),
                )

                entry = dict(
                    object_id=oid,
                    label=label,
                    endpoint='https://api.lsst.fink-portal.org/api/v1/sources',
                    parameters=query,
                    attempted_utc=entry['attempted_utc'],
                    status='failed',
                    failure_stage=failure_stage,
                    error=f'{type(exc).__name__}: {exc}',
                    last_success_utc=(
                        previous.get('retrieved_utc')
                        if previous else None
                    ),
                )

                print(
                    f"WATCHLIST FAILURE [{failure_stage}] "
                    f"{oid}: {type(exc).__name__}: {exc}",
                    file=sys.stderr,
                    flush=True,
                )

            else:

                local_stage = "local_retrieval_publication"
                try:
                    comparison = verify_comparison(
                        oid, entry, raw, retained
                    )

                    expected = (
                        retained['pointer']['generation']
                        if retained is not None else None
                    )

                    _, pointer = publish_retrieval(
                        storage,
                        oid,
                        'retrieval-' + stamp(),
                        entry,
                        raw,
                        expected_current=expected,
                        provenance={
                            'origin': 'fink-watchlist-api',
                            'retrieved_utc': entry['retrieved_utc'],
                            'comparison': comparison,
                        },
                    )

                    selected = read_retrieval(storage, oid)

                    if selected['pointer'] != pointer:
                        raise RuntimeError(
                            'Watchlist selection verification failed'
                        )

                    retained = selected

                    local_stage = "local_report_writing"

                    atomic(
                        out/'watchlist'/(oid+'-response.json'),
                        raw.decode(),
                    )
                except Exception as exc:

                    write_failure_receipt(
                        base,
                        component="watchlist",
                        stage=local_stage,
                        error=exc,
                        attempt_id=attempt_id,
                        object_id=oid,
                        previous_selection=(
                            retained["pointer"]
                            if retained is not None else None
                        ),
                        last_success_utc=(
                            retained["metadata"]["retrieved_utc"]
                            if retained is not None else None
                        ),
                    )

                    raise

        if retained is not None:
            # Metadata and response originate from one verified
            # retrieval generation.
            rows = retained['rows']

            retrieval = object_root / retained['pointer']['generation']

            proof = out/'watchlist'/(oid+'-retrieval-proof')
            proof.mkdir(mode=0o700)

            for name in ('MANIFEST.json', 'metadata.json', 'response.json'):
                content = (retrieval / name).read_bytes()
                with (proof / name).open('xb') as stream:
                    stream.write(content)

            entry['retained_retrieval'] = retained['pointer']
            entry['retained_response_sha256'] = (
                retained['metadata']['response_sha256']
            )

            atomic(
                out/'watchlist'/(oid+'-retained-response.json'),
                retained['raw'].decode(),
            )
            bands = defaultdict(list); exported = []
            for row in rows:
                s = {k[2:]:v for k,v in row.items() if k.startswith('r:')}
                mjd = number(s.get('midpointMjdTai'))
                if mjd is None: continue
                reasons = quality(s)
                if (number(s.get('timeWithdrawnMjdTai')) or 0)>0: reasons.append('withdrawn')
                exported.append(dict(source_id=str(s.get('diaSourceId','')),band=str(s.get('band','')),
                   observation_utc=Time(mjd,format='mjd',scale='tai').utc.isot+'Z',
                   difference_flux_njy=s.get('psfFlux'),difference_flux_error_njy=s.get('psfFluxErr'),
                   science_flux_njy=s.get('scienceFlux'),science_flux_error_njy=s.get('scienceFluxErr'),
                   quality_exclusions=';'.join(reasons)))
                if not reasons: bands[str(s.get('band',''))].append(s)
            with (out/'watchlist'/(oid+'-photometry.csv')).open('w',newline='') as stream:
                fields = ['source_id','band','observation_utc','difference_flux_njy','difference_flux_error_njy','science_flux_njy','science_flux_error_njy','quality_exclusions']
                writer = csv.DictWriter(stream,fieldnames=fields); writer.writeheader(); writer.writerows(exported)
            entry['quality_checked_photometry'] = dict(retained_success_utc=retained['metadata']['retrieved_utc'],
                valid_groups={band:dict(points=len(rr),span_days=max(r['midpointMjdTai'] for r in rr)-min(r['midpointMjdTai'] for r in rr),
                   difference_flux_range_njy=max(number(r['psfFlux']) for r in rr)-min(number(r['psfFlux']) for r in rr)) for band,rr in bands.items()},
                interpretation='Descriptive same-band ranges, not statistical flare significance. Science-image/template differences require image-level review.')
        report.append(entry)
    dump(out/'watchlist/report.json',report)
    text = '<h1>Extragalactic watchlist freshness</h1><p>Four existing targets only. Retrieved history is not complete coverage. Changes require quality, catalog and image review; no flare or discovery is confirmed. First retrieval establishes a baseline.</p>'
    text += '<pre>'+html.escape(json.dumps(report,indent=2))+'</pre>'
    atomic(out/'watchlist/report.html','<!doctype html><meta charset="utf-8">'+text)
    return report


def report_run(
    con, home, base, out, ingest, args,
    analytical_provenance=None,
):
    from astropy.time import Time
    from zoneinfo import ZoneInfo
    fields_path = args.fields
    fields = json.loads(fields_path.read_text())
    if not isinstance(fields,list) or not fields: raise ValueError('Missing configured fields')
    upper = con.execute('SELECT MAX(mjd) FROM current').fetchone()[0]
    lower = upper-args.days if upper is not None else 0.
    snapshot = dict(version=VERSION,generated_utc=utc(),database=str(base/'measurements.sqlite3'),
                    analysis_window_observed_days=args.days,ingestion=ingest,
                    total_unique_sources=con.execute('SELECT COUNT(*) FROM current').fetchone()[0],
                    tied_conflict_sources=con.execute('SELECT COUNT(*) FROM current WHERE conflict=1').fetchone()[0],
                    source_kinds=[dict(r) for r in con.execute('SELECT kind,COUNT(*) AS files,SUM(packets) AS packets_before_deduplication FROM files GROUP BY kind')],
                    fields=fields, archive_completeness='Unverified; source origins retain archive selections versus sampled streams',
                    limitations=['No measurements or raw files are deleted. Analysis uses the latest observed 90-day span by default.',
                      'The configured distant pilot field is unchanged; no expansion of the four named moving-object research targets.',
                      'Single-filter motion prerequisites remain 6 visits, 4 UTC-noon night bins, span >=7 days. Input/seed budgets remain explicit.',
                      'Extragalactic scores are exploratory; missing catalog entries do not establish novelty. Image-level PGC review is not automated.'])
    if analytical_provenance is not None:
        snapshot['analytical_input'] = analytical_provenance

    dates = Counter(); bright = Counter(); catalogs = Counter()
    for packet in active(con,lower):
        s = packet['diaSource']; mjd = s['midpointMjdTai']
        dt = Time(mjd,format='mjd',scale='tai').utc.to_datetime(timezone.utc).astimezone(ZoneInfo('America/New_York'))
        if dt.hour>=17 or dt.hour<9:
            report_day = (dt.date()+timedelta(days=1)) if dt.hour>=17 else dt.date()
            dates[report_day.isoformat()] += 1
        else: dates['outside_17_to_09_window'] += 1
        flux = number(s.get('scienceFlux'))
        if flux is not None and flux > 0 and 31.4-2.5*math.log10(flux)<20 and not is_sso(packet):
            bright['science_mag_lt20_detections_unclassified'] += 1
        xm = packet.get('xm') or {}
        useful = {k:v for k,v in xm.items() if v is not None and str(v).strip().lower() not in ('','unknown','none','null','fail','nan')}
        catalogs['detections_with_some_catalog_value' if useful else 'detections_without_usable_catalog_values'] += 1
    snapshot['counts_by_eastern_night_end'] = dict(sorted(dates.items()))
    snapshot['bright_inventory'] = dict(bright)
    snapshot['catalog_presence'] = dict(catalogs)
    snapshot['newest_observation_utc'] = Time(upper,format='mjd',scale='tai').utc.isot+'Z' if upper else None
    snapshot['newest_observation_age_hours'] = float((Time.now().tai.mjd-upper)*24) if upper else None
    print('Creating cumulative snapshot and reports...',flush=True)
    count = export_distant(con,lower,fields,out/'distant-input')
    snapshot['distant_field_input_points'] = count
    if count:
        backend = ROOT.parents[1]/'search/rubin-distant-watch.py'
        command = [sys.executable,'-B',str(backend),'--data-dir',str(out/'distant'),
                   '--fields',str(fields_path),'--avro',str(out/'distant-input'),
                   '--input-kind','unspecified','--points','4000','--seeds','10000','--skybot','0']
        with (out/'distant.log').open('w') as log:
            status = subprocess.run(command,cwd=backend.parent,stdout=log,stderr=subprocess.STDOUT).returncode
        snapshot['distant_returncode'] = status
        results = sorted((out/'distant/reports').glob('*/report.json'))
        if status == 0 and results:
            result = json.loads(results[-1].read_text())
            snapshot['distant_coverage'] = result['analysis_budgets']
            snapshot['distant_proposals'] = len(result['proposals'])
    else: snapshot['distant_status'] = 'No active observations in configured fields'
    snapshot['extragalactic_quality_accounting'] = build_extragalactic_index(con,lower,out/'extragalactic-input.sqlite3')
    with (out/'extragalactic.log').open('w') as log:
        snapshot['extragalactic_returncode'] = subprocess.run([sys.executable,'-B',str(ROOT/'extragalactic_scan.py'),
          '--database',str(out/'extragalactic-input.sqlite3'),'--output',str(out/'extragalactic')],stdout=log,stderr=subprocess.STDOUT).returncode
    if snapshot['extragalactic_returncode'] == 0:
        snapshot['extragalactic_counts'] = json.loads((out/'extragalactic/results.json').read_text())['counts']
    snapshot['watchlist'] = refresh_watchlist(
        base,
        out,
        args.offline,
        attempt_id=getattr(args, 'publication_attempt_id', None),
    )
    failed = bool(ingest['errors'] or snapshot.get('distant_returncode',0) or snapshot['extragalactic_returncode'])
    snapshot['status'] = ('ATTENTION: input or local analysis failures' if failed else
                          'AWAITING LOCAL DATA' if not snapshot['total_unique_sources'] else 'LOCAL REPORTS COMPLETE')
    if any(v['status']=='failed' for v in snapshot['watchlist']): snapshot['status'] += '; watchlist API failures'
    dump(out/'report.json',snapshot)
    links = '<ul><li><a href="extragalactic/report.html">Archive-wide variability triage</a></li><li><a href="watchlist/report.html">Four-object watchlist freshness</a></li>'
    if snapshot.get('distant_returncode') == 0: links += '<li><a href="distant/reports/latest.html">Cumulative distant pilot</a></li>'
    links += '</ul>'
    page = '<!doctype html><meta charset="utf-8"><title>Cumulative Rubin reports</title><style>body{font:16px system-ui;max-width:1100px;margin:2rem auto;padding:1rem}pre{white-space:pre-wrap}</style>'
    page += '<h1>Cumulative Rubin reports</h1><p>'+html.escape(snapshot['status'])+'</p>'+links
    page += '<p>Detection inventories and heuristic candidates are not discoveries. Existing source selection, API limitations, quality exclusions and motion coverage gates apply. Latest observation: '+html.escape(str(snapshot['newest_observation_utc']))+'</p>'
    page += '<p><a href="report.json">Full provenance and coverage JSON</a></p><pre>'+html.escape(json.dumps(snapshot,indent=2))+'</pre>'
    atomic(out/'index.html',page)
    return snapshot


def publish_legacy_report(base, out, snapshot):
    # Transitional compatibility interface.
    # Authoritative generation selection will replace this.
    relative = out.relative_to(base).as_posix()
    atomic(base/'latest.html',f'<!doctype html><meta charset="utf-8"><a href="{relative}/index.html">Latest cumulative Rubin reports</a>')
    dump(base/'latest.json',snapshot)


def run(args):
    home = args.home
    base = home / 'rubin-live/cumulative'
    prepare_output_directory(base)

    with open_writer_lock(base / 'coordinator.lock') as lock:

        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)

        except BlockingIOError:
            print('Cumulative updater already running; next timer cycle will retry.')
            return 0

        runs = base / 'runs'
        prepare_output_directory(runs)

        storage = StorageRoot(
            runs.resolve(),
            shared_gid=3000 if is_shared(runs) else None,
        )

        con = connect(base / 'measurements.sqlite3')

        selected = None
        pending = None
        failure_stage = "initialization"

        try:
            con.execute('PRAGMA synchronous=FULL')

            selected = read_latest(
                storage,
                required_files=REQUIRED_FILES,
            )

            recovery = reconciliation_required(
                con, selected
            )

            previous = None

            if selected is not None:
                previous = json.loads(
                    (
                        storage.root /
                        selected['generation'] /
                        'report.json'
                    ).read_text()
                )

            failure_stage = "configuration"
            original_fields = Path(args.fields).resolve()
            captured_fields = capture_fields(original_fields)

            configuration = analysis_configuration(
                args,
                ROOT.parents[1],
                fields_bytes=captured_fields,
            )

            previous_configuration = None

            if selected is not None:

                previous_manifest = json.loads(
                    (
                        storage.root /
                        selected['generation'] /
                        'MANIFEST.json'
                    ).read_text()
                )

                previous_configuration = (
                    previous_manifest.get('provenance', {})
                    .get('analysis_configuration')
                )

            failure_stage = "ingestion"
            pending = begin_publication(con)

            paths, notes = discover(home, args.extra_input)

            ingest = dict(
                files_seen=len(paths),
                files_imported=0,
                files_unchanged=0,
                changed_records=0,
                errors=[],
                pending=notes,
            )

            for n, (path, kind) in enumerate(paths):

                if path.stat().st_mtime > time.time()-30:
                    ingest['pending'].append(dict(
                        file=str(path),
                        status='recent_file_waiting_for_stability',
                    ))
                    continue

                try:
                    result = ingest_file(con, path, kind)

                    if result['status'] == 'imported':
                        ingest['files_imported'] += 1

                    elif result['status'] == 'unchanged':
                        ingest['files_unchanged'] += 1

                    ingest['changed_records'] += (
                        result.get('changed', 0)
                        + result.get('conflicts', 0)
                    )

                except Exception as exc:
                    ingest['errors'].append(dict(
                        file=str(path),
                        error=f'{type(exc).__name__}: {exc}',
                    ))

                if (n+1) % 100 == 0:
                    print(
                        f'Inspected {n+1}/{len(paths)} files',
                        flush=True,
                    )

            previous_day = (
                previous.get('generated_utc', '')[:10]
                if previous else ''
            )

            refresh_due = previous and (
                datetime.now(timezone.utc)
                - datetime.fromisoformat(
                    previous['generated_utc']
                )
            ).total_seconds() >= 6*3600

            if (
                not recovery
                and not args.force
                and previous_configuration == configuration
                and selected is not None
                and not ingest['files_imported']
                and not ingest['changed_records']
                and not ingest['errors']
                and previous_day == utc()[:10]
                and not refresh_due
                and previous['analysis_window_observed_days'] == args.days
            ):
                current = read_latest(
                    storage,
                    required_files=REQUIRED_FILES,
                )

                if current != selected:
                    raise RuntimeError(
                        'Selection changed during ingestion'
                    )

                if analysis_configuration(
                    args, ROOT.parents[1]
                ) != configuration:
                    raise RuntimeError(
                        'Configuration changed during ingestion'
                    )

                failure_stage = "completion"

                complete_publication(
                    con,
                    pending['attempt_id'],
                    current,
                )

                print('No changed inputs; selected generation retained.')
                return 0

            failure_stage = "analysis"
            scratch = getattr(args, 'scratch_root', None)

            if scratch is None:
                scratch = home / '.rubin-analysis'

            scratch = Path(scratch)
            scratch.mkdir(mode=0o700, parents=True, exist_ok=True)

            generation = stamp()

            expected = (
                selected['generation']
                if selected is not None else None
            )

            with analytical_workspace(con, scratch) as workspace:

                fields_snapshot = write_fields_snapshot(
                    workspace.directory,
                    captured_fields,
                )

                scientific_args = copy(args)
                scientific_args.fields = fields_snapshot
                scientific_args.publication_attempt_id = pending['attempt_id']

                def builder(analytical, output):
                    return report_run(
                        analytical,
                        home,
                        base,
                        output,
                        ingest,
                        scientific_args,
                        analytical_provenance=workspace.provenance,
                    )

                products, snapshot = build_scientific_products(
                    workspace,
                    builder,
                )

                if analysis_configuration(
                    args, ROOT.parents[1]
                ) != configuration:
                    raise RuntimeError(
                        'Configuration changed during analysis'
                    )

                if fields_snapshot.read_bytes() != captured_fields:
                    raise RuntimeError(
                        'Captured configuration changed during analysis'
                    )

                failure_stage = "publication"

                output, manifest, pointer = publish_cumulative_products(
                    storage,
                    generation,
                    products,
                    provenance={
                        'application': 'cumulative-publication',
                        'application_version': '1.0.0-candidate',
                        'publication_attempt_id': pending['attempt_id'],
                        'analytical_input': workspace.provenance,
                        'analysis_configuration': configuration,
                        'fields_snapshot': {
                            'source': str(original_fields),
                            'sha256': configuration['inputs']['fields_sha256'],
                            'bytes': len(captured_fields),
                            'snapshot_retained': False,
                        },
                    },
                    expected_current=expected,
                )

                failure_stage = "selection_verification"

                verified = read_latest(
                    storage,
                    required_files=REQUIRED_FILES,
                )

                if verified != pointer:
                    raise RuntimeError(
                        'Published selection verification failed'
                    )

                failure_stage = "completion"

                complete_publication(
                    con,
                    pending['attempt_id'],
                    verified,
                )

            print(snapshot['status'])
            print('REPORT:', output / 'index.html')
            print('JSON:', output / 'report.json')
            print('GENERATION:', generation)

            return 0

        except Exception as exc:

            write_failure_receipt(
                base,
                component="cumulative",
                stage=failure_stage,
                error=exc,
                attempt_id=(
                    pending["attempt_id"]
                    if pending is not None else None
                ),
                previous_selection=selected,
            )

            raise

        finally:
            con.close()



def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--home',type=Path,default=Path.home(),help=argparse.SUPPRESS)
    p.add_argument('--days',type=int,default=90)
    p.add_argument('--extra-input',type=Path,action='append',default=[],help='Additional original Avro root, explicitly operator-declared')
    p.add_argument('--fields',type=Path)
    p.add_argument('--force',action='store_true')
    p.add_argument(
        '--scratch-root',
        type=Path,
        help='Explicit private directory for temporary analytical snapshots',
    )
    p.add_argument('--offline',action='store_true',help='Generate local reports without watchlist HTTP requests')
    p.add_argument('--plan-backfill',type=int,metavar='NIGHTS',help='Prepare a multi-night Fink portal request, without submitting a job')
    p.add_argument('--report-date',help='Eastern morning ending a backfill request; YYYY-MM-DD')
    p.add_argument('--export-review',action='store_true',help='Package the latest cumulative reports in Downloads')
    args = p.parse_args()
    if not 8 <= args.days <= 90: p.error('Analyze 8–90 observed days; keep the >=7-day motion gate')
    args.home = args.home.expanduser().resolve()
    if args.export_review:
        import io
        import tarfile
        import tempfile

        base = args.home / 'rubin-live/cumulative'
        runs = base / 'runs'

        if not runs.is_dir():
            p.error('No authoritative cumulative generation available')

        storage = StorageRoot(
            runs.resolve(),
            shared_gid=3000 if is_shared(runs) else None,
        )

        pointer = read_latest(
            storage,
            required_files=REQUIRED_FILES,
        )

        if pointer is None:
            p.error('No authoritative cumulative generation available')

        latest = storage.root / pointer['generation']

        destination = (
            args.home / 'Downloads' /
            ('rubin-cumulative-review-' + latest.name + '.tar.gz')
        )

        destination.parent.mkdir(
            parents=True, exist_ok=True
        )

        members = [
            name for name in (
                'report.json',
                'index.html',
                'distant.log',
                'extragalactic.log',
                'extragalactic',
                'watchlist',
                'distant/reports',
            )
            if (latest / name).exists()
        ]

        receipt = {
            'schema_version': 1,
            'export_type': 'scientific-review-subset',
            'exported_utc': utc(),
            'selected_generation': pointer,
            'included_products': members,
            'complete_generation': False,
        }

        receipt_bytes = (
            json.dumps(
                receipt,
                indent=2,
                sort_keys=True,
                allow_nan=False,
            ) + chr(10)
        ).encode('utf-8')

        fd, temporary = tempfile.mkstemp(
            prefix='.rubin-review-',
            suffix='.tar.gz',
            dir=destination.parent,
        )

        temporary = Path(temporary)

        try:
            with os.fdopen(fd, 'wb') as stream:

                with tarfile.open(
                    fileobj=stream, mode='w:gz'
                ) as archive:

                    for name in members:
                        archive.add(
                            latest / name,
                            arcname=name,
                        )

                    archive.add(
                        latest / 'MANIFEST.json',
                        arcname='SOURCE-MANIFEST.json',
                    )

                    info = tarfile.TarInfo(
                        'REVIEW-EXPORT.json'
                    )
                    info.size = len(receipt_bytes)
                    info.mode = 0o600

                    archive.addfile(
                        info,
                        io.BytesIO(receipt_bytes),
                    )

                stream.flush()
                os.fsync(stream.fileno())

            if read_latest(
                storage,
                required_files=REQUIRED_FILES,
            ) != pointer:
                raise RuntimeError(
                    'Authoritative selection changed during export'
                )

            os.replace(temporary, destination)

        finally:
            temporary.unlink(missing_ok=True)

        print('GENERATION:', pointer['generation'])
        print('MANIFEST SHA256:', pointer['manifest_sha256'])
        print('UPLOAD:', destination)

        return 0
    if args.plan_backfill is not None:
        from datetime import date
        from zoneinfo import ZoneInfo
        from astropy.time import Time
        import yaml
        if not 1 <= args.plan_backfill <= 90: p.error('Choose 1–90 observing nights')
        local = datetime.now(ZoneInfo('America/New_York'))
        day = date.fromisoformat(args.report_date) if args.report_date else (local.date() if local.hour>=9 else local.date()-timedelta(days=1))
        start = datetime.combine(day-timedelta(days=args.plan_backfill),datetime.min.time().replace(hour=17),ZoneInfo('America/New_York')).astimezone(timezone.utc)
        end = datetime.combine(day,datetime.min.time().replace(hour=9),ZoneInfo('America/New_York')).astimezone(timezone.utc)
        if end>datetime.now(timezone.utc): p.error('Choose an observing window that has ended')
        config = dict(dates=dict(startdate=start.date().isoformat(),stopdate=end.date().isoformat()),filters=[],blocks=[],content=['diaSource','ssSource','xm'],
          extra_cond=[f'diaSource.midpointMjdTai >= {Time(start).tai.mjd:.12f}',f'diaSource.midpointMjdTai < {Time(end).tai.mjd:.12f}'],catalog_filename='')
        path = args.home/'rubin-live/cumulative'/f'backfill-{day.isoformat()}-{args.plan_backfill}-nights.yml'
        atomic(path,yaml.safe_dump(config,sort_keys=False))
        print('UPLOAD CONFIG:',path); print('OBSERVATION WINDOW UTC:',start.isoformat(),'through',end.isoformat())
        print('Review and submit at https://lsst.fink-portal.org/download; use the existing catch-up fetch command with this config and report date',day.isoformat())
        print('The cumulative updater reads every received observation, including the older nights outside the one-night catch-up inventory.')
        return 0
    args.fields = args.fields or args.home/'rubin-live/search/pots-smoke-field.json'
    if not args.fields.is_file(): p.error('Missing configured fields file')
    return run(args)


if __name__ == '__main__': sys.exit(main())
