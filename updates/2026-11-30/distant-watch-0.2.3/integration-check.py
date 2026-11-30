"""Offline synthetic regression in a temporary database, never production data."""
import importlib.util
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import numpy as np

script=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(Path(sys.argv[2]).resolve()))
spec=importlib.util.spec_from_file_location('watch',script)
w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w)
field=dict(label='synthetic control',ra=34.,dec=-4.,radius=1800.)
t=61000+np.arange(6)*2.
earth=w.earth_positions(t)
direction=w.vectors([34.],[-4.])[0]
position=200*direction-earth
position/=np.linalg.norm(position,axis=1)[:,None]
ra=np.degrees(np.arctan2(position[:,1],position[:,0]))%360
dec=np.degrees(np.arcsin(position[:,2]))
rows=[dict(sid=str(i),oid=None,band='i',visit=str(i+1),midpointMjdTai=float(t[i]),ra=float(ra[i]),dec=float(dec[i]),raErr=.1/3600,decErr=.1/3600,matches={}) for i in range(6)]
args=SimpleNamespace(radii=[200],points=3000,seeds=1500,tolerance=.8)
found,stats=w.link_band(rows,field,args,band='i')
assert found and stats['tested_pairs']>0 and stats['status']=='proposals_found'
assert set(found[0]['source_ids'])==set(str(i) for i in range(6))
print('PASS: six-visit synthetic parallax control recovered')
# Static source must not be promoted to a moving-object proposal.
for r in rows:r.update(ra=34.,dec=-4.)
found,_=w.link_band(rows,field,args,band='i')
assert not found
print('PASS: stationary-sky negative control rejected')
# Concentrated visits can pass the model while independent-night validation remains incomplete.
t2=61000+np.array([0,.01,.1,1,8,9])
pos=200*direction-w.earth_positions(t2);pos/=np.linalg.norm(pos,axis=1)[:,None]
ra2=np.degrees(np.arctan2(pos[:,1],pos[:,0]))%360;dec2=np.degrees(np.arcsin(pos[:,2]))
rr=[dict(r,midpointMjdTai=float(t2[i]),ra=float(ra2[i]),dec=float(dec2[i])) for i,r in enumerate(rows)]
found,d=w.link_band(rr,field,args,band='i')
assert not found and d['validation_incomplete_count']>0
q=d['validation_incomplete'][0]
assert len(q['completed_heldout_checks'])==3 and len(q['validation_failure'])==1
assert q['validation_failure'][0]['training_visits']==3
assert sum(d['rejections'].values())==d['tested_pairs']
print('PASS: incomplete-night validation is retained separately; other nights are tested')
with TemporaryDirectory() as temp:
    args.data_dir=Path(temp)
    db=w.core.connect(args.data_dir/'test.sqlite3');w.schema(db)
    with db:
        db.execute('INSERT INTO dw_fields VALUES (?,?,?,?,?,?)',('test',34,-4,1800,0,'synthetic'))
    with db:
        db.execute('INSERT INTO rw_measurements VALUES (?,?,?,?,?)', ('test',None,61372.11317989655,'z','{}'))
    w.record(db,'avro_ingest',dict(packets=6,errors=[]))
    w.record(db,'analysis',dict(total_records=6,eligible=6,proposals=0,budgets=[stats]))
    w.report(db,args,[],[stats])
    output=next((args.data_dir/'reports').glob('*/report.json'))
    data=json.loads(output.read_text())
    page=output.with_name('index.html').read_text()
    assert data['observation_span']['latest_mjd_tai']==61372.11317989655
    assert data['observation_span']['latest_utc'].startswith('2026-11-28')
    assert data['version']=='0.2.3' and data['provenance']['script_sha256']
    assert data['latest_ingestion']['detail']['packets']==6
    assert 'Current analysis and input coverage' in page
    assert 'proposals_found' in page and 'Unknown' not in page
    db.close()
print('PASS: temporary database report generation, provenance, ingestion and diagnostics')
