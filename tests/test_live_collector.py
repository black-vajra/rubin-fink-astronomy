"""Offline regression tests for the Rubin collector supervisor."""

import importlib.util
import os
import signal
import stat
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch


REPO = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(REPO / "src/shared"))

spec = importlib.util.spec_from_file_location(
    "live_collector",
    REPO / "src/live-collector/collect.py"
)

collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)


class CollectorTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(
            prefix=".collector-regression-",
            dir="/srv/research/staging"
        )

        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)

        os.chown(self.root, -1, 3000)
        self.root.chmod(0o2770)

        self.heartbeat = self.root / "heartbeat"

    def test_heartbeat_creation(self):
        before = time.time()

        collector.mark_seen(self.heartbeat)

        value = float(self.heartbeat.read_text())

        self.assertGreaterEqual(value, before)
        self.assertLessEqual(value, time.time())

        info = self.heartbeat.stat()

        self.assertEqual(stat.S_IMODE(info.st_mode), 0o660)
        self.assertEqual(info.st_gid, 3000)

    def test_heartbeat_replacement(self):
        collector.mark_seen(self.heartbeat)

        previous = float(self.heartbeat.read_text())

        time.sleep(0.01)

        collector.mark_seen(self.heartbeat)

        self.assertGreater(
            float(self.heartbeat.read_text()),
            previous
        )

    def test_invalid_heartbeat(self):
        for value in ("nan", "inf", "-1", "invalid"):
            with self.subTest(value=value):
                self.heartbeat.write_text(value)

                with self.assertRaises(ValueError):
                    collector.report_gap(self.heartbeat)

    def test_future_heartbeat(self):
        self.heartbeat.write_text(
            str(time.time() + 3600)
        )

        with self.assertRaises(ValueError):
            collector.report_gap(self.heartbeat)

    def test_missing_heartbeat(self):
        collector.report_gap(self.heartbeat)

        self.assertFalse(self.heartbeat.exists())

    def test_unexpected_child_failure(self):
        result = collector.supervise(
            [sys.executable, "-c", "raise SystemExit(7)"],
            self.heartbeat,
            interval=1
        )

        self.assertEqual(result, 7)

    def test_unexpected_clean_child_exit(self):
        result = collector.supervise(
            [sys.executable, "-c", "raise SystemExit(0)"],
            self.heartbeat,
            interval=1
        )

        self.assertEqual(result, 1)

    def test_graceful_shutdown(self):
        original_term = signal.getsignal(signal.SIGTERM)
        original_int = signal.getsignal(signal.SIGINT)
        original_alarm = signal.getsignal(signal.SIGALRM)

        def stop(signum, frame):
            os.kill(os.getpid(), signal.SIGTERM)

        signal.signal(signal.SIGALRM, stop)
        signal.alarm(2)

        try:
            result = collector.supervise(
                [
                    sys.executable,
                    "-c",
                    "import time; time.sleep(120)"
                ],
                self.heartbeat,
                interval=1
            )

            self.assertEqual(result, 0)
            self.assertTrue(self.heartbeat.exists())

        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, original_alarm)

        self.assertEqual(
            signal.getsignal(signal.SIGTERM),
            original_term
        )

        self.assertEqual(
            signal.getsignal(signal.SIGINT),
            original_int
        )

    def test_heartbeat_failure_stops_child(self):
        original_popen = collector.subprocess.Popen
        children = []

        def tracked_popen(*args, **kwargs):
            child = original_popen(*args, **kwargs)
            children.append(child)
            return child

        try:
            with patch.object(
                collector.subprocess,
                "Popen",
                side_effect=tracked_popen
            ):
                with patch.object(
                    collector,
                    "mark_seen",
                    side_effect=OSError(
                        "Injected heartbeat write failure"
                    )
                ):
                    with self.assertRaises(OSError):
                        collector.supervise(
                            [
                                sys.executable,
                                "-c",
                                "import time; time.sleep(120)"
                            ],
                            self.heartbeat,
                            interval=1
                        )

            self.assertEqual(len(children), 1)
            self.assertIsNotNone(children[0].poll())

        finally:
            for child in children:
                if child.poll() is None:
                    child.kill()
                    child.wait()


if __name__ == "__main__":
    unittest.main(verbosity=2)
