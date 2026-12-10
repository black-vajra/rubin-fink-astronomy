#!/usr/bin/env python3
"""Offline coordinator tests. Optional real-backend integration: --backend-dir PATH."""
import argparse
from contextlib import redirect_stdout
from datetime import datetime, timezone
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from astropy.time import Time
from fastavro import writer, reader

spec=importlib.util.spec_from_file_location('cumulative',Path(__file__).with_name('cumulative.py'))
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
SID=170112044651511875
FIELDS=[dict(label='Existing Pots field',ra=34.5,dec=-4.5,radius_arcsec=1800)]


def packet(sid=SID, epoch='2026-11-20T03:00:00',processed=1.,withdrawn=0.,oid=313774266976305153,flux=10000.,solar=False):
    s=dict(diaSourceId=sid,diaObjectId=oid,ssObjectId=0,midpointMjdTai=float(Time(epoch,scale='utc').tai.mjd),
       timeProcessedMjdTai=processed,timeWithdrawnMjdTai=withdrawn,psfFlux=flux,psfFluxErr=100.,scienceFlux=20000.,scienceFluxErr=100.,
       ra=34.5,dec=-4.5,raErr=.00001,decErr=.00001,band='i',visit=epoch,forced_PsfFlux_flag=False)
    s.update({k:False for k in c.FLAGS})
    return dict(diaSource=s,ssSource=dict(designation='Known SSO' if solar else None,ssObjectId=None),xm={})


def avro(path, packets):
    path.parent.mkdir(parents=True,exist_ok=True)
    s=packet()['diaSource']; defs=[]
    for k,v in s.items():
        typ='boolean' if type(v) is bool else 'long' if type(v) is int else 'double' if type(v) is float else 'string'
        defs.append(dict(name=k,type=typ))
    schema=dict(type='record',name='Alert',fields=[dict(name='diaSource',type=dict(type='record',name='Source',fields=defs)),
      dict(name='ssSource',type=dict(type='record',name='Solar',fields=[dict(name='designation',type=['null','string']),dict(name='ssObjectId',type=['null','long'])]))])
    with path.open('wb') as stream:writer(stream,schema,packets)
    old=time.time()-60;os.utime(path,(old,old))


class Checks(unittest.TestCase):
    def test_exact_ids_duplicate_origins_and_revisions(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);db=c.connect(root/'state.sqlite3')
            avro(root/'a.avro',[packet()]); avro(root/'b.avro',[packet()])
            c.ingest_file(db,root/'a.avro','sampled-stream');c.ingest_file(db,root/'b.avro','archive-selection')
            self.assertEqual(db.execute('SELECT sid FROM current').fetchone()[0],str(SID))
            self.assertEqual(db.execute('SELECT COUNT(*) FROM current').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM origins').fetchone()[0],2)
            self.assertEqual(c.ingest_file(db,root/'a.avro','sampled-stream')['status'],'unchanged')
            avro(root/'c.avro',[packet(processed=2,withdrawn=60000)])
            c.ingest_file(db,root/'c.avro','archive-selection')
            self.assertEqual(list(c.active(db,0)),[])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM versions').fetchone()[0],2)
            db.close()

    def test_conflict_quarantine_and_newer_resolution(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);db=c.connect(root/'state.sqlite3')
            for name,p in [('a',packet()),('b',packet(flux=11000.)),('c',packet(processed=3,flux=12000.))]:
                avro(root/(name+'.avro'),[p]);c.ingest_file(db,root/(name+'.avro'),'archive-selection')
                if name=='b':self.assertEqual(list(c.active(db,0)),[])
            self.assertEqual(len(list(c.active(db,0))),1)
            self.assertEqual(list(c.active(db,0))[0]['diaSource']['psfFlux'],12000.)
            db.close()

    def test_enrichment_update_keeps_detection_and_provenance(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);db=c.connect(root/'state.sqlite3')
            avro(root/'a.avro',[packet()]);c.ingest_file(db,root/'a.avro','sampled-stream')
            avro(root/'b.avro',[packet(solar=True)]);c.ingest_file(db,root/'b.avro','archive-selection')
            row=db.execute('SELECT * FROM current').fetchone()
            self.assertEqual(row['conflict'],0)
            self.assertTrue(c.is_sso(json.loads(row['payload'])))
            self.assertEqual(db.execute('SELECT COUNT(*) FROM versions').fetchone()[0],2)
            db.close()

    def test_canonical_sso_classifier_rejects_blank_and_invalid_values(self):
        p = packet()
        self.assertFalse(c.is_sso(p))
        p['ssSource']['designation'] = '   '
        p['ssSource']['ssObjectId'] = True
        self.assertFalse(c.is_sso(p))
        p['ssSource']['ssObjectId'] = 12345
        self.assertTrue(c.is_sso(p))
        p = packet()
        p['ssSource']['designation'] = '  2000 AB  '
        self.assertTrue(c.is_sso(p))
        self.assertEqual(c.identity('000123'), '123')
        self.assertIsNone(c.identity(2**63))
        with self.assertRaises(ValueError):
            c.identity(2**63, required=True)

    def test_bad_file_atomicity_and_retry(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);db=c.connect(root/'state.sqlite3');path=root/'bad.avro'
            avro(path,[packet(),packet(sid=0)])
            with self.assertRaises(ValueError):c.ingest_file(db,path,'archive-selection')
            self.assertEqual(db.execute('SELECT COUNT(*) FROM current').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM files').fetchone()[0],0)
            avro(path,[packet()]);c.ingest_file(db,path,'archive-selection')
            self.assertEqual(db.execute('SELECT COUNT(*) FROM current').fetchone()[0],1)
            db.close()

    def test_raw_discovery_requires_success_and_complete_marker(self):
        with tempfile.TemporaryDirectory() as d:
            home=Path(d)
            for topic,rc in [('good',0),('bad',1)]:
                folder=home/'rubin-live/catchup/2026-12-01'/topic
                avro(folder/'raw/a.avro',[packet()])
                (folder/'report.json').write_text(json.dumps(dict(client_returncode=rc,verification=dict(file_errors=[]))))
                avro(folder/'selected/duplicate.avro',[packet()])
            validate=home/'rubin-live/archive-validation-input/old'
            avro(validate/'packets/history.avro',[packet()]);(validate/'COMPLETE').touch()
            paths,notes=c.discover(home,[])
            self.assertEqual(len(paths),2)
            self.assertEqual(len(notes),1)
            self.assertTrue(all(kind=='archive-selection' for _,kind in paths))

    def test_export_contains_history_and_true_sso_label(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);db=c.connect(root/'state.sqlite3')
            avro(root/'a.avro',[packet(),packet(sid=SID+1,epoch='2026-11-28T03:00:00',solar=True)])
            c.ingest_file(db,root/'a.avro','archive-selection')
            self.assertEqual(c.export_distant(db,0,FIELDS,root/'export'),2)
            with (root/'export/measurements.avro').open('rb') as stream:rows=list(reader(stream))
            self.assertEqual(rows[1]['ssSource']['designation'],'Known SSO')
            self.assertIsNone(rows[1]['diaSource']['ssObjectId'])
            self.assertEqual(rows[0]['diaSource']['diaSourceId'],SID)
            db.close()

    def test_extragalactic_quality_and_sso_accounting(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);db=c.connect(root/'state.sqlite3')
            bad=packet(sid=SID+1);bad['diaSource']['psfFlux_flag']=True
            avro(root/'a.avro',[packet(),bad,packet(sid=SID+2,solar=True)])
            c.ingest_file(db,root/'a.avro','archive-selection')
            result=c.build_extragalactic_index(db,0,root/'extra.sqlite3')
            self.assertEqual(result['index_rows'],2);self.assertEqual(result['excluded_psfFlux_flag'],1)
            index=__import__('sqlite3').connect(root/'extra.sqlite3')
            self.assertEqual(index.execute("SELECT COUNT(*) FROM sources WHERE sso='known'").fetchone()[0],2)
            index.close();db.close()

    def test_watchlist_failures_are_explicit_and_do_not_create_empty_success(self):
        from storage_policy import StorageRoot
        from watchlist_storage import read_retrieval

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            out = root / 'run'
            out.mkdir()

            with patch.object(
                c, 'urlopen', side_effect=OSError('offline')
            ):
                rows = c.refresh_watchlist(root, out)

            self.assertTrue(
                all(r['status'] == 'failed' for r in rows)
            )

            for oid in c.WATCH:
                storage = StorageRoot(
                    root / 'watchlist-cache-v2' / oid
                )

                self.assertIsNone(
                    read_retrieval(storage, oid)
                )

            self.assertFalse(
                any(
                    (root / 'watchlist-cache-v2')
                    .rglob('response.json')
                )
            )

            self.assertFalse(
                (root / 'watchlist-cache').exists()
            )

    def test_watchlist_cache_keeps_original_retrieval_epoch(self):
        import hashlib

        from storage_policy import StorageRoot
        from watchlist_storage import (
            publish_retrieval,
            read_retrieval,
        )

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)

            cache = root / 'watchlist-cache-v2'
            cache.mkdir(mode=0o700)

            epoch = c.utc()
            raw = b'[]'
            expected = {}

            for oid, label in c.WATCH.items():
                directory = cache / oid
                directory.mkdir(mode=0o700)

                storage = StorageRoot(directory)

                metadata = dict(
                    retrieved_utc=epoch,
                    object_id=oid,
                    label=label,
                    status='success',
                    rows=0,
                    unique_source_ids=0,
                    source_hashes={},
                    comparison_baseline_present=False,
                    added_ids=[],
                    removed_ids=[],
                    revised_ids=[],
                    response_sha256=(
                        hashlib.sha256(raw).hexdigest()
                    ),
                )

                _, pointer = publish_retrieval(
                    storage,
                    oid,
                    'retrieval-test-baseline',
                    metadata,
                    raw,
                    expected_current=None,
                    provenance={'synthetic_test': True},
                )

                expected[oid] = pointer

            out = root / 'run'
            out.mkdir()

            with patch.object(
                c, 'urlopen',
                side_effect=AssertionError('Should use cache')
            ) as request:
                rows = c.refresh_watchlist(root, out)

            self.assertEqual(request.call_count, 0)

            self.assertTrue(
                all(
                    r['status'] == 'cached_success_recent'
                    for r in rows
                )
            )

            for row in rows:
                oid = row['object_id']

                self.assertEqual(
                    row['retrieved_utc'], epoch
                )

                self.assertEqual(
                    row['retained_retrieval'],
                    expected[oid],
                )

                self.assertEqual(
                    row['quality_checked_photometry']
                       ['retained_success_utc'],
                    epoch,
                )

                selected = read_retrieval(
                    StorageRoot(cache / oid),
                    oid,
                )

                self.assertEqual(
                    selected['pointer'], expected[oid]
                )

                self.assertTrue(
                    (
                        out / 'watchlist' /
                        (oid + '-photometry.csv')
                    ).exists()
                )


class InstallationChecks(unittest.TestCase):
    def test_install_and_rollback_preserve_legacy_jobs(self):
        spec=importlib.util.spec_from_file_location('installer',Path(__file__).with_name('install.py'))
        ins=importlib.util.module_from_spec(spec);spec.loader.exec_module(ins)
        with tempfile.TemporaryDirectory() as d:
            home=Path(d);backend=home/'rubin-live/search/rubin-distant-watch.py';backend.parent.mkdir(parents=True)
            backend.write_text('reviewed backend');backend.with_name('pots-smoke-field.json').write_text(json.dumps(FIELDS))
            calls=[]
            def fake(*args,check=True):
                calls.append(args)
                return SimpleNamespace(stdout='inactive' if args[0]=='show' else 'disabled',returncode=0)
            with patch.object(Path,'home',return_value=home),patch.object(ins,'command',side_effect=fake), \
                 patch.object(ins.subprocess,'run',return_value=SimpleNamespace(returncode=0)), \
                 patch.object(ins.hashlib,'sha256',return_value=SimpleNamespace(hexdigest=lambda:'df05177c902a4b0dcd39894d7267d79fbccc163c05b3ea3dfbd798385cd53b8b')), \
                 patch.object(ins.sys,'argv',['install.py']),redirect_stdout(io.StringIO()):
                ins.main()
                backup=next((home/'Downloads').glob('rubin-cumulative-backup-*'))
                self.assertIn('OnUnitInactiveSec=15min',(home/'.config/systemd/user/rubin-cumulative.timer').read_text())
                self.assertIn(('start','--no-block','rubin-cumulative.service'),calls)
                self.assertFalse(any('rubin-report.service' in row for row in calls))
                ins.restore(backup)
                self.assertFalse((home/'rubin-live/operations/rubin-cumulative').exists())


if __name__=='__main__':unittest.main()
