#!/usr/bin/env python3
"""Offline behavior checks; no credentials or external requests."""
import argparse
from contextlib import redirect_stdout
from datetime import datetime, timezone
import importlib.util
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from astropy.time import Time
from fastavro import writer, reader
import yaml

spec = importlib.util.spec_from_file_location('catchup', Path(__file__).with_name('rubin-catchup.py'))
c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
SID = 170112044651511875
SCHEMA = {'type': 'record', 'name': 'Alert', 'fields': [{'name': 'diaSource', 'type': {
    'type': 'record', 'name': 'Source', 'fields': [
        {'name': 'diaSourceId', 'type': 'long'},
        {'name': 'midpointMjdTai', 'type': 'double'},
        {'name': 'timeProcessedMjdTai', 'type': 'double'},
        {'name': 'timeWithdrawnMjdTai', 'type': 'double'},
        {'name': 'band', 'type': 'string'}]}}]}


# Standard fixtures must contain the required root structures.
# Nullable fields represent observations without associations.
SCHEMA["fields"].extend([
    {
        "name": "ssSource",
        "type": ["null", {
            "type": "record",
            "name": "SolarSource",
            "fields": [
                {"name": "ssObjectId", "type": "long"}
            ]
        }],
        "default": None,
    },
    {
        "name": "xm",
        "type": ["null", {
            "type": "map",
            "values": "string"
        }],
        "default": None,
    },
])


def packet(sid=SID, utc='2026-12-01T04:00:00', processed=1., withdrawn=0.):
    return {'diaSource': dict(diaSourceId=sid, midpointMjdTai=float(Time(utc, scale='utc').tai.mjd),
                              timeProcessedMjdTai=processed, timeWithdrawnMjdTai=withdrawn, band='g')}


def avro(path, packets, schema=SCHEMA):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('wb') as stream:
        writer(stream, schema, packets)


class Checks(unittest.TestCase):
    def test_windows_and_tai(self):
        start, end = c.window('2026-12-01')
        self.assertEqual(start.isoformat(), '2026-11-30T22:00:00+00:00')
        self.assertEqual(end.isoformat(), '2026-12-01T14:00:00+00:00')
        start, end = c.window('2026-11-01')
        self.assertEqual((end-start).total_seconds(), 17*3600)
        start, end = c.window('2026-03-08')
        self.assertEqual((end-start).total_seconds(), 15*3600)
        config = c.request_config('2026-12-01')
        self.assertEqual(config['dates'], {'startdate': '2026-11-30', 'stopdate': '2026-12-01'})
        start, _ = c.window('2026-12-01')
        value = float(config['extra_cond'][0].split()[-1])
        self.assertAlmostEqual(value, Time(start).tai.mjd, places=10)

    def test_default_date_independent_of_science_time(self):
        class Fixed(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 12, 1, 15, 30, tzinfo=timezone.utc).astimezone(tz)
        with patch.object(c, 'datetime', Fixed):
            self.assertEqual(c.default_day(), '2026-12-01')

    def test_deduplicate_reprocessing_withdrawal_time_and_id(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            avro(root/'a.avro', [packet(), packet(processed=2), packet(SID+1),
                                 packet(SID+2, utc='2026-11-30T21:59:59'),
                                 packet(SID+3, utc='2026-12-01T14:00:00')])
            avro(root/'b.avro', [packet(SID+1, processed=3, withdrawn=60000)])
            stats, selected = c.inspect(root, '2026-12-01')
            self.assertEqual(stats['readable_packets'], 6)
            self.assertEqual(stats['distinct_source_ids'], 4)
            self.assertEqual(stats['target_window_detections'], 1)
            self.assertEqual(stats['outside_window'], 2)
            self.assertEqual(stats['withdrawn'], 1)
            self.assertEqual(selected[0]['diaSource']['diaSourceId'], SID)
            self.assertEqual(selected[0]['diaSource']['timeProcessedMjdTai'], 2)

    def test_corrupt_file_and_selected_export(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            avro(root/'raw/a.avro', [packet(), packet(utc='2026-11-29T04:00:00', processed=0), packet(SID+1)])
            (root/'raw/b.avro').write_bytes(b'broken')
            stats, selected = c.inspect(root/'raw', '2026-12-01')
            self.assertEqual(len(stats['file_errors']), 1)
            self.assertEqual(len(selected), 2)
            (root/'raw/b.avro').unlink()
            c.export_selection(selected, root/'selected')
            out = []
            for path in (root/'selected').glob('*.avro'):
                with path.open('rb') as stream:
                    out.extend(reader(stream))
            self.assertEqual({p['diaSource']['diaSourceId'] for p in out}, {SID, SID+1})
            self.assertTrue(all(p['diaSource']['timeProcessedMjdTai'] == 1 for p in out))

    def test_client_resume_arguments_and_cpu_limit(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            binary = home/'rubin-live/venv/bin/finkctl'
            binary.parent.mkdir(parents=True); binary.touch()
            command = c.client_command(home, 'ftransfer_lsst_2026-12-01_1', home/'output')
            self.assertEqual(command[1:3], ['transfer', '-survey'])
            self.assertNotIn('--restart_from_beginning', command)
            self.assertEqual(command[command.index('-nconsumers')+1], '2')
            self.assertEqual(command[command.index('-outformat')+1], 'avro')

    def run_fetch(self, root, **kwargs):
        config = root/'config.yml'
        config.write_text(yaml.safe_dump(c.request_config('2026-12-01')))
        args = argparse.Namespace(report_date='2026-12-01', topic='ftransfer_lsst_2026-12-01_1',
                                  config=config, expected_count=None, job_finished=False,
                                  analyze=False, verify_only=True, fields=root/'fields.json')
        for key, value in kwargs.items():
            setattr(args, key, value)
        with redirect_stdout(io.StringIO()):
            code = c.fetch(args, root, root/'catchup')
        manifest = json.loads((root/'catchup'/args.topic/'report.json').read_text())
        return code, manifest

    def test_expected_count_mismatch_and_successful_reconciliation(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            avro(root/'catchup/ftransfer_lsst_2026-12-01_1/raw/a.avro', [packet()])
            code, manifest = self.run_fetch(root, expected_count=2, job_finished=True)
            self.assertEqual(code, 2)
            self.assertFalse(manifest['job_count_matches_readable_packets'])
            code, manifest = self.run_fetch(root, expected_count=1, job_finished=True)
            self.assertEqual(code, 0)
            self.assertIn('JOB COUNT RECONCILED', manifest['status'])
            self.assertIn('Unverified', manifest['completeness'])
            self.assertTrue((root/'catchup/ftransfer_lsst_2026-12-01_1/report.html').is_file())

    def test_empty_transfer_is_non_success(self):
        with tempfile.TemporaryDirectory() as d:
            code, manifest = self.run_fetch(Path(d))
            self.assertEqual(code, 2)
            self.assertEqual(manifest['status'], 'NO TARGET-WINDOW DATA RECEIVED')

    def test_bad_topic_and_short_configuration_dates(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                self.run_fetch(Path(d), topic='../escape')
            root = Path(d)
            config = root/'short.yml'
            config.write_text(yaml.safe_dump({'dates': {'startdate': '2026-12-01', 'stopdate': '2026-12-01'}}))
            with self.assertRaises(ValueError):
                self.run_fetch(root, config=config)

    def test_client_failure_keeps_packets_but_blocks_analysis(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            avro(root/'catchup/ftransfer_lsst_2026-12-01_1/raw/a.avro', [packet()])
            with patch.object(c, 'client_command', return_value=['/bin/false']):
                code, manifest = self.run_fetch(root, verify_only=False)
            self.assertEqual(code, 2)
            self.assertEqual(manifest['client_returncode'], 1)
            self.assertEqual(manifest['verification']['target_window_detections'], 1)

    def test_interruption_reports_partial_retrieval(self):
        class Interrupted:
            def __init__(self): self.calls = 0
            def wait(self, **kwargs):
                self.calls += 1
                if self.calls == 1: raise KeyboardInterrupt()
                return 130
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            avro(root/'catchup/ftransfer_lsst_2026-12-01_1/raw/a.avro', [packet()])
            with patch.object(c, 'client_command', return_value=['fake']), patch.object(c.subprocess, 'Popen', return_value=Interrupted()):
                code, manifest = self.run_fetch(root, verify_only=False)
            self.assertEqual(code, 2)
            self.assertTrue(manifest['interrupted'])
            self.assertEqual(manifest['verification']['target_window_detections'], 1)

    def test_changed_config_is_rejected_for_existing_topic(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.run_fetch(root)
            other = root/'other.yml'
            value = c.request_config('2026-12-01'); value['filters'] = ['different']
            other.write_text(yaml.safe_dump(value))
            with self.assertRaises(ValueError):
                self.run_fetch(root, config=other)



    def reduced_schema(self, missing):
        return {
            **SCHEMA,
            "fields": [
                field for field in SCHEMA["fields"]
                if field["name"] != missing
            ],
        }

    def test_complete_schema_with_null_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            avro(root/"complete.avro", [packet()])

            stats, selected = c.inspect(root, "2026-12-01")

            self.assertEqual(stats["readable_packets"], 1)
            self.assertFalse(stats["file_errors"])
            self.assertEqual(len(selected), 1)
            self.assertIn("ssSource", selected[0])
            self.assertIn("xm", selected[0])
            self.assertIsNone(selected[0]["ssSource"])
            self.assertIsNone(selected[0]["xm"])

    def test_missing_ssSource_schema_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = root/"reduced.avro"

            avro(path, [packet()],
                 self.reduced_schema("ssSource"))

            original = path.read_bytes()
            stats, selected = c.inspect(root, "2026-12-01")

            self.assertEqual(stats["readable_packets"], 0)
            self.assertEqual(len(stats["file_errors"]), 1)
            self.assertIn(
                "ssSource",
                stats["file_errors"][0]["error"],
            )
            self.assertFalse(selected)
            self.assertEqual(path.read_bytes(), original)

    def test_missing_xm_schema_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = root/"reduced.avro"

            avro(path, [packet()],
                 self.reduced_schema("xm"))

            original = path.read_bytes()
            stats, selected = c.inspect(root, "2026-12-01")

            self.assertEqual(stats["readable_packets"], 0)
            self.assertEqual(len(stats["file_errors"]), 1)
            self.assertIn(
                "xm",
                stats["file_errors"][0]["error"],
            )
            self.assertFalse(selected)
            self.assertEqual(path.read_bytes(), original)

    def test_mixed_complete_and_incomplete_schemas(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)

            complete = root/"complete.avro"
            incomplete = root/"incomplete.avro"

            avro(complete, [packet()])
            avro(incomplete, [packet(SID+1)],
                 self.reduced_schema("xm"))

            before = {
                path: path.read_bytes()
                for path in (complete, incomplete)
            }

            stats, selected = c.inspect(root, "2026-12-01")

            self.assertEqual(stats["readable_packets"], 1)
            self.assertEqual(len(stats["file_errors"]), 1)
            self.assertEqual(len(selected), 1)
            self.assertEqual(
                selected[0]["diaSource"]["diaSourceId"],
                SID,
            )

            for path, original in before.items():
                self.assertEqual(path.read_bytes(), original)

    def test_incomplete_schema_blocks_reconciliation(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)

            raw = (
                root/"catchup"
                /"ftransfer_lsst_2026-12-01_1"/"raw"
            )

            avro(raw/"complete.avro", [packet()])

            incomplete = raw/"incomplete.avro"

            avro(incomplete, [packet(SID+1)],
                 self.reduced_schema("ssSource"))

            original = incomplete.read_bytes()

            code, manifest = self.run_fetch(
                root,
                expected_count=1,
                job_finished=True,
            )

            # Even a matching readable-packet count must
            # not conceal a rejected acquisition file.
            self.assertEqual(code, 2)
            self.assertEqual(
                len(manifest["verification"]["file_errors"]),
                1,
            )
            self.assertEqual(incomplete.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
