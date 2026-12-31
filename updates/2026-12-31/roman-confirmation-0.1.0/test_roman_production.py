import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path

from roman_targets import connect, register, approve_query
from roman_query import run_query
from roman_production import execute, read_latest, due_requests, MIN_FREE_BYTES
from test_roman_query_storage import MockClient, MockResponse


class ProductionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.clock = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
        self.calls = []
        con = connect(self.root / 'targets.sqlite3')
        for identifier in ['A', 'B', 'C', 'D', 'PENDING']:
            register(con, identifier, 'RUBIN', 'calibration', 10.5, 10.5, 'test')
            if identifier != 'PENDING':
                approve_query(con, identifier)
        con.close()

    def tearDown(self):
        self.temp.cleanup()

    def query(self, *args, **kwargs):
        self.calls.append(args[0])
        return run_query(*args, **kwargs, client=MockClient(MockResponse({'results': [], 'totalResults': -1})))

    def execute(self, hours=0):
        return execute(self.root, query=self.query, clock=lambda: self.clock + timedelta(hours=hours), free_bytes=MIN_FREE_BYTES)

    def test_rotation_and_retry_interval(self):
        self.assertEqual(self.execute()['status'], 'COMPLETE')
        self.assertEqual(self.calls, ['A', 'B', 'C'])
        self.assertEqual(self.execute()['status'], 'COMPLETE')
        self.assertEqual(self.calls, ['A', 'B', 'C', 'D'])
        self.assertEqual(self.execute()['status'], 'NO_TARGETS_DUE')
        self.assertEqual(self.execute(24)['status'], 'COMPLETE')
        self.assertEqual(len(self.calls), 7)
        self.assertNotIn('PENDING', self.calls)

    def test_publication_replay_and_tamper(self):
        receipt = self.execute()
        self.assertEqual(read_latest(self.root), receipt)
        cycle = self.root / receipt['cycle']
        (cycle / 'cycle.json').write_text('{}')
        with self.assertRaises(ValueError):
            read_latest(self.root)

    def test_low_storage(self):
        with self.assertRaises(RuntimeError):
            execute(self.root, query=self.query, free_bytes=0)
        self.assertFalse(self.calls)

    def test_failed_query_records_attempt(self):
        def failed(*args, **kwargs):
            return run_query(*args, **kwargs, client=MockClient(MockResponse({'error':'test'}, 503)))
        receipt = execute(self.root, query=failed, clock=lambda: self.clock, free_bytes=MIN_FREE_BYTES)
        self.assertEqual(receipt['status'], 'REVIEW_REQUIRED')
        self.assertEqual(read_latest(self.root)['status'], 'REVIEW_REQUIRED')
        self.execute()
        self.assertEqual(self.calls, ['D'])

if __name__ == '__main__':
    unittest.main()
