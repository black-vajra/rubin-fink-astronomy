import tempfile
import unittest
from pathlib import Path

from roman_targets import (
    connect, register, approve_query, approved_requests
)


class TargetTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.con = connect(
            Path(self.temp.name) / "targets.sqlite3"
        )

    def tearDown(self):
        self.con.close()
        self.temp.cleanup()

    def register_control(self):
        return register(
            self.con, "CONTROL", "RUBIN",
            "calibration", 80.8178, -69.5902,
            "RUB-ROMAN-001 positive control"
        )

    def test_registration(self):
        self.assertEqual(
            self.register_control(), "PENDING_REVIEW"
        )
        self.assertEqual(approved_requests(self.con), [])

    def test_approval(self):
        self.register_control()
        approve_query(self.con, "CONTROL")
        self.assertEqual(
            len(approved_requests(self.con)), 1
        )

    def test_duplicate(self):
        self.register_control()
        self.register_control()
        count = self.con.execute(
            "SELECT COUNT(*) FROM requests"
        ).fetchone()[0]
        self.assertEqual(count, 1)

    def test_conflict(self):
        self.register_control()

        with self.assertRaises(ValueError):
            register(
                self.con, "CONTROL", "RUBIN",
                "calibration", 81.0, -69.5902,
                "Conflicting position"
            )

    def test_radio_request(self):
        register(
            self.con, "RADIO-TEST", "RADIO_ASTRONOMY",
            "seti", 10.0, -43.0,
            "Synthetic interface validation"
        )

        self.assertEqual(approved_requests(self.con), [])


if __name__ == "__main__":
    unittest.main()
