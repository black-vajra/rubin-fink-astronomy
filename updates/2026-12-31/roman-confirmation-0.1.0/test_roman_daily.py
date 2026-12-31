import tempfile
import unittest
from pathlib import Path

from roman_targets import connect, register, approve_query
from roman_query import run_query
from roman_daily import run_cycle

from test_roman_query_storage import MockClient, MockResponse


class DailyTests(unittest.TestCase):

    def test_only_approved_requests_execute(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            con = connect(root / "test.sqlite3")

            for name in ("APPROVED", "PENDING"):
                register(
                    con, name, "RUBIN", "calibration",
                    10.5, 10.5, "Synthetic cycle test"
                )

            approve_query(con, "APPROVED")

            def query(*args, **kwargs):
                return run_query(
                    *args,
                    **kwargs,
                    client=MockClient(MockResponse({
                        "results": [],
                        "totalResults": -1
                    }))
                )

            path, result = run_cycle(
                con, root / "cycles", query=query
            )

            con.close()

            self.assertEqual(result["status"], "COMPLETE")
            self.assertEqual(result["selected_requests"], 1)
            self.assertEqual(result["product_downloads"], 0)
            self.assertEqual(
                result["results"][0]["request_id"],
                "APPROVED"
            )

            self.assertTrue(
                (path / "CYCLE-SHA256SUMS").is_file()
            )


if __name__ == "__main__":
    unittest.main()
