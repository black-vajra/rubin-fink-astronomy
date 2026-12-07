"""Offline subprocess termination regression tests."""

import importlib.util
import selectors
import signal
import subprocess
import sys
import time
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(REPO / "src/shared"))

spec = importlib.util.spec_from_file_location(
    "live_collector",
    REPO / "src/live-collector/collect.py"
)

collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)


class TerminationTests(unittest.TestCase):

    def start_child(self, source):
        child = subprocess.Popen(
            [sys.executable, "-u", "-c", source],
            stdout=subprocess.PIPE,
            text=True
        )

        self.addCleanup(self.cleanup_child, child)

        with selectors.DefaultSelector() as selector:
            selector.register(
                child.stdout,
                selectors.EVENT_READ
            )

            self.assertTrue(
                selector.select(timeout=5),
                "Synthetic child did not initialize"
            )

            self.assertEqual(
                child.stdout.readline().strip(),
                "READY"
            )

        return child

    @staticmethod
    def cleanup_child(child):
        if child.poll() is None:
            child.kill()

        child.wait(timeout=5)

        if child.stdout is not None:
            child.stdout.close()

    def test_cooperative_child(self):
        child = self.start_child(
            "import signal, time, sys\n"
            "signal.signal(signal.SIGINT, "
            "lambda s, f: sys.exit(0))\n"
            "print('READY', flush=True)\n"
            "while True: time.sleep(1)\n"
        )

        start = time.monotonic()

        collector.stop_child(child)

        elapsed = time.monotonic() - start

        self.assertEqual(child.returncode, 0)
        self.assertLess(elapsed, 5)

        print(
            f"PASS: Cooperative child reaped "
            f"after {elapsed:.3f}s",
            flush=True
        )

    def test_uncooperative_child(self):
        child = self.start_child(
            "import signal, time\n"
            "signal.signal(signal.SIGINT, signal.SIG_IGN)\n"
            "print('READY', flush=True)\n"
            "while True: time.sleep(1)\n"
        )

        start = time.monotonic()

        collector.stop_child(child)

        elapsed = time.monotonic() - start

        self.assertEqual(
            child.returncode,
            -signal.SIGKILL
        )

        self.assertGreaterEqual(elapsed, 19.5)
        self.assertLess(elapsed, 30)

        print(
            f"PASS: Uncooperative child killed and reaped "
            f"after {elapsed:.3f}s",
            flush=True
        )

    def test_already_exited_child(self):
        child = subprocess.Popen(
            [sys.executable, "-c", "raise SystemExit(7)"]
        )

        self.addCleanup(self.cleanup_child, child)

        self.assertEqual(child.wait(timeout=5), 7)

        collector.stop_child(child)

        self.assertEqual(child.returncode, 7)

        print(
            "PASS: Existing child exit status preserved.",
            flush=True
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
