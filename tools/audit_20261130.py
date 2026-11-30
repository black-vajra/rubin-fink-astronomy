#!/usr/bin/env python3
"""Reproduce November 30 pilot diagnostics using a read-only supplied snapshot."""
import argparse
from collections import defaultdict
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--database',type=Path,default=ROOT/'data/snapshots/2026-11-30/archive-validation.sqlite3')
    p.add_argument('--output',type=Path)
    p.add_argument('--check',action='store_true')
    args=p.parse_args()
    sys.path.insert(0,str(ROOT/'data/snapshots/2026-11-30/source-captures'))
    path=ROOT/'updates/2026-11-30/distant-watch-0.2.3/rubin-distant-watch.py'
    spec=importlib.util.spec_from_file_location('audit_watch',path)
    watch=importlib.util.module_from_spec(spec);spec.loader.exec_module(watch)
    source=sqlite3.connect(args.database.resolve().as_uri()+'?mode=ro',uri=True)
    db=sqlite3.connect(':memory:');source.backup(db);source.close();db.row_factory=sqlite3.Row
    settings=SimpleNamespace(radii=watch.RADII,points=4000,seeds=10000,tolerance=.8)
    tracks,statistics=watch.analyze(db,settings)
    rows=watch.all_measurements(db)
    control_groups=defaultdict(list)
    for r in rows:
        if r['known_sso']:
            masked=dict(r,known_sso=False)
            if watch.eligible(masked):control_groups[(r.get('designation'),r['band'])].append(masked)
    qualified=[]
    field=dict(db.execute('SELECT * FROM dw_fields LIMIT 1').fetchone())
    for (name,band),group in control_groups.items():
        times=watch.np.array([r['midpointMjdTai'] for r in group])
        nights=watch.np.floor(watch.Time(times,format='mjd',scale='tai').utc.mjd-.5)
        if len({r['visit'] for r in group})>=6 and len(set(nights))>=4 and watch.np.ptp(times)>=7:
            found,diagnostic=watch.link_band(group,field,settings,band=band)
            qualified.append(dict(name=name,band=band,detections=len(group),proposals=len(found),diagnostics=diagnostic))
    output=dict(total_records=len(rows),eligible=sum(watch.eligible(r) for r in rows),accepted_proposals=len(tracks),
                statistics=statistics,control_groups=len(control_groups),temporally_qualified_controls=qualified)
    if args.check:
        by_band={d['band']:d for d in statistics}
        assert len(rows)==10549 and output['eligible']==4933 and not tracks
        assert by_band['i']['used_points']==3584 and by_band['z']['used_points']==1349
        assert by_band['i']['tested_pairs']==11945 and by_band['z']['tested_pairs']==1806
        for d in statistics:
            assert not d['point_limit_hit'] and not d['seed_limit_hit']
            if d['input_points']:
                assert sum(d['rejections'].values())+d['accepted_seed_hypotheses']==d['tested_pairs']
        q=by_band['i']['validation_incomplete']
        assert len(q)==1 and q[0]['validation_failure'][0]['training_visits']==3
        assert len(q[0]['completed_heldout_checks'])==3
        assert .69<q[0]['partial_max_heldout_residual_arcsec']<.70
        assert len(qualified)==1 and qualified[0]['name']=='2013 JB21' and qualified[0]['proposals']==0
        print('PASS: complete snapshot, no truncation, exact rejection accounting and incomplete-validation/control results')
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(output,indent=2,allow_nan=False)+'\n')
    db.close()

if __name__=='__main__':main()
