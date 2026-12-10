#!/usr/bin/env python3
"""Exercise the installed backend using synthetic temporary observations only."""
import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--backend-dir',type=Path,required=True)
a=p.parse_args()
spec=importlib.util.spec_from_file_location('fixtures',Path(__file__).with_name('test-cumulative.py'))
t=importlib.util.module_from_spec(spec);spec.loader.exec_module(t)
with tempfile.TemporaryDirectory(prefix='rubin-cumulative-integration-') as d:
    home=Path(d);backend=home/'rubin-live/search';backend.mkdir(parents=True)
    for name in ['rubin-distant-watch.py','rw_core.py','live_avro.py','rubin_identity.py']:
        shutil.copy2(a.backend_dir/name,backend/name)
    shutil.copytree(a.backend_dir.parent/'shared',
                    home/'rubin-live/shared')

    # A versioned coordinator must never invoke the legacy backend.
    (backend/'rubin-distant-watch.py').write_text(
        "raise SystemExit('FAIL: Legacy backend invoked')\\n"
    )

    import os
    shared = os.environ.get('RUBIN_TEST_SHARED')

    if shared:
        (home/'rubin-live/cumulative').symlink_to(
            Path(shared), target_is_directory=True
        )

    fields=backend/'pots-smoke-field.json';fields.write_text(json.dumps(t.FIELDS))
    old=home/'rubin-live/archive-validation-input/old';old.mkdir(parents=True);(old/'COMPLETE').touch()
    t.avro(old/'packets/history.avro',[t.packet(sid=t.SID+i,epoch=f'2026-11-{day:02d}T03:00:00',flux=10000.+i*1000.) for i,day in enumerate([20,21,22,23,24,25])])
    topic=home/'rubin-live/catchup/2026-11-28/ftransfer_lsst_2026-12-01_14476'
    t.avro(topic/'raw/latest.avro',[t.packet(sid=t.SID+6,epoch='2026-11-28T03:00:00',flux=20000.)])
    (topic/'report.json').write_text(json.dumps(dict(client_returncode=0,verification=dict(file_errors=[]))))
    args=SimpleNamespace(home=home,fields=fields,days=90,extra_input=[],force=False,offline=True)
    assert t.c.run(args)==0
    result=json.loads((home/'rubin-live/cumulative/latest.json').read_text())
    assert result['total_unique_sources']==7

    provenance = result['analytical_input']
    assert provenance['schema_version'] == 1
    assert provenance['snapshot_bytes'] > 0
    assert len(provenance['snapshot_sha256']) == 64
    assert provenance['snapshot_retained'] is False

    scratch = home / '.rubin-analysis'
    assert scratch.is_dir()
    assert not list(scratch.iterdir())

    print('PASS: Analytical provenance and snapshot cleanup')
    coverage=next(v for v in result['distant_coverage'] if v['band']=='i')
    assert coverage['independent_visits']==7 and coverage['night_bins']==7 and coverage['span_days']==8.,coverage
    assert coverage['tested_pairs']>0,coverage
    assert result['extragalactic_counts']['scored_object_filter_groups']==1,result
    assert t.c.run(args)==0
    # A later withdrawal must remove the old eligible point from the newly built analysis.
    t.avro(topic/'raw/withdrawal.avro',[t.packet(sid=t.SID+6,epoch='2026-11-28T03:00:00',processed=2.,withdrawn=61376.)])
    assert t.c.run(args)==0
    revised=json.loads((home/'rubin-live/cumulative/latest.json').read_text())

    assert revised['analytical_input']['snapshot_sha256'] != provenance['snapshot_sha256']
    assert not list(scratch.iterdir())

    print('PASS: Withdrawal produced a new analytical fingerprint')

    revised_coverage=next(v for v in revised['distant_coverage'] if v['band']=='i')
    assert revised_coverage['input_points']==6,revised_coverage
    assert revised_coverage['span_days']==5.,revised_coverage
    assert revised_coverage['status']=='insufficient_temporal_coverage',revised_coverage
    print('PASS: cumulative 8-day baseline, real motion backend, extragalactic triage, idempotency, and withdrawal-aware rebuild.')
