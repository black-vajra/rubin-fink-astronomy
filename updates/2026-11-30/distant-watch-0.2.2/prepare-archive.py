#!/usr/bin/env python3
"""Select original Avro packets in configured fields for a separate validation run."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import shlex
import sys
from fastavro import reader, writer
from astropy.time import Time


def separation(ra, dec, field):
    a,d,b,e=map(math.radians,(ra,dec,field['ra'],field['dec']))
    h=math.sin((d-e)/2)**2+math.cos(d)*math.cos(e)*math.sin((a-b)/2)**2
    return math.degrees(2*math.asin(math.sqrt(max(0,min(1,h)))))


def prepare(source, fields_path, output, max_packets=20000):
    fields=json.loads(fields_path.read_text())
    if not isinstance(fields,list) or not fields:
        raise ValueError('Fields must be a nonempty JSON list')
    for f in fields:
        for k in ('ra','dec','radius_arcsec'):
            if not math.isfinite(float(f[k])):raise ValueError('Invalid field coordinates')
    if not source.is_dir():raise ValueError(f'Archive directory missing: {source}')
    files=sorted(source.rglob('*.avro'))
    if not files:raise ValueError('No archive Avro files found')
    output.mkdir(parents=True,exist_ok=False)
    packets=output/'packets';packets.mkdir()
    summary=dict(source=str(source.resolve()),fields=fields,
        selection_buffer_deg=.5,files_total=len(files),files_scanned=0,
        packets_scanned=0,selected_unique=0,duplicates_skipped=0,
        status='incomplete',errors=[],bands={},known_control_coverage=[])
    seen=set();ids=set();band_counts=Counter();controls=defaultdict(dict);epochs=[]
    try:
        for index,path in enumerate(files):
            chosen=[]
            with path.open('rb') as stream:
                avro=reader(stream); schema=avro.writer_schema
                for packet in avro:
                    summary['packets_scanned']+=1
                    s=packet.get('diaSource')
                    if not isinstance(s,dict):raise ValueError(f'{path.name}: missing diaSource')
                    ra,dec=s.get('ra'),s.get('dec')
                    if ra is None or dec is None:continue
                    ra,dec=float(ra),float(dec)
                    if not math.isfinite(ra) or not math.isfinite(dec):continue
                    if not any(separation(ra,dec,f)<=float(f['radius_arcsec'])/3600+.5 for f in fields):continue
                    sid=str(s.get('diaSourceId'))
                    if sid in ('None','0',''):raise ValueError(f'{path.name}: invalid source identifier')
                    version=(sid,s.get('timeProcessedMjdTai'))
                    if version in seen:
                        summary['duplicates_skipped']+=1;continue
                    if len(seen)>=max_packets:raise ValueError('Selection cap reached; incomplete input must not be analyzed. Increase cap only after reviewing coverage.json.')
                    seen.add(version);ids.add(sid);chosen.append(packet)
                    if s.get('midpointMjdTai') is not None:epochs.append(float(s['midpointMjdTai']))
                    band=str(s.get('band'));band_counts[band]+=1
                    ss=packet.get('ssSource') or {};name=str(ss.get('designation') or '').strip()
                    if name:controls[(name,band)][sid]=s
                if chosen:
                    name=hashlib.sha256(str(path.resolve()).encode()).hexdigest()[:24]+'.avro'
                    with (packets/name).open('wb') as target:writer(target,schema,chosen,codec='deflate')
            summary['files_scanned']+=1
            if (index+1)%500==0:print(f'Scanned {index+1}/{len(files)} files; selected {len(seen)} unique packets',flush=True)
        summary['status']='complete'
    except Exception as exc:
        summary['errors'].append(f'{type(exc).__name__}: {exc}')
        raise
    finally:
        summary['selected_unique']=len(ids);summary['selected_versions']=len(seen);summary['bands']=dict(band_counts)
        if epochs:
            summary['earliest_utc']=Time(min(epochs),format='mjd',scale='tai').utc.isot+'Z'
            summary['latest_utc']=Time(max(epochs),format='mjd',scale='tai').utc.isot+'Z'
        for (name,band),measurements in controls.items():
            rows=list(measurements.values())
            times=[float(s['midpointMjdTai']) for s in rows if s.get('midpointMjdTai') is not None]
            summary['known_control_coverage'].append(dict(designation=name,band=band,
                detections=len(rows),visits=len({s.get('visit') or s.get('midpointMjdTai') for s in rows}),
                span_days=max(times)-min(times) if times else None))
        (output/'coverage.json').write_text(json.dumps(summary,indent=2))
    if not seen:raise ValueError('No selected packets; do not run the linker')
    (output/'COMPLETE').write_text('All source files scanned successfully. Coverage completeness relative to the observatory is not established.\n')
    return summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=Path.home()/'rubin-historical-2026/alerts')
    p.add_argument('--fields',type=Path,default=Path.home()/'rubin-live/search/pots-smoke-field.json')
    p.add_argument('--output',type=Path)
    p.add_argument('--max-packets',type=int,default=20000)
    a=p.parse_args()
    if not 1<=a.max_packets<=100000:p.error('max-packets must be 1..100000')
    out=a.output or Path.home()/'rubin-live/archive-validation-input'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    summary=prepare(a.source.expanduser(),a.fields.expanduser(),out.expanduser(),a.max_packets)
    print('ARCHIVE SELECTION:',out)
    print('SELECTED:',summary['selected_unique'],'BANDS:',summary['bands'])
    print('OBSERVATIONS UTC:',summary.get('earliest_utc'), 'through', summary.get('latest_utc'))
    print('KNOWN-CONTROL COVERAGE (raw packets; quality not yet assessed):')
    for c in sorted(summary['known_control_coverage'],key=lambda x:x['detections'],reverse=True)[:12]:print(c)
    cmd=[str(Path.home()/'rubin-live/venv/bin/python'),str(Path.home()/'rubin-live/search/rubin-distant-watch.py'),
         '--data-dir',str(Path.home()/'rubin-live/distant-archive-validation'),
         '--fields',str(a.fields.expanduser().resolve()),'--points','3000','--avro',str(out.expanduser().resolve()/'packets')]
    print('NEXT COMMAND (separate validation database; production schedules unchanged):')
    print(shlex.join(cmd))


if __name__=='__main__':main()
