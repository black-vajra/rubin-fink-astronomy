"""Offline integration tests for the collector entry point."""

import fcntl
import importlib.util
import os
import stat
import subprocess
import sys
import tempfile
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

GUARD = (
    Path.home()
    / "sablelinux/tools/maintenance"
    / "research-storage-guard.sh"
)


class EntrypointTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(
            prefix=".collector-entrypoint-",
            dir="/srv/research/staging"
        )

        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)

        self.home = self.root / "home"
        self.research = self.root / "research"

        self.state = self.research / "state/collector"
        self.alerts = self.research / "alerts/unattended"

        self.client = (
            self.home / "rubin-live/venv/bin/finkctl"
        )

        self.guard = (
            self.home / "sablelinux/tools/maintenance"
            / "research-storage-guard.sh"
        )

        for directory in (
            self.root,
            self.state,
            self.alerts,
            self.client.parent,
            self.guard.parent,
        ):
            directory.mkdir(
                parents=True,
                exist_ok=True
            )
            os.chown(directory, -1, 3000)
            directory.chmod(0o2770)

        self.guard.symlink_to(GUARD)

        self.client.write_text(
            "#!/bin/bash\n"
            "exit 99\n"
        )

        self.client.chmod(0o750)

        self.heartbeat = (
            self.state / "last-collector-seen"
        )

        self.lock = self.state / "collector.lock"

        self.addCleanup(os.umask, os.umask(0o007))

        for replacement in (
            patch.object(
                collector.Path,
                "home",
                return_value=self.home
            ),
            patch.object(
                collector,
                "RESEARCH_ROOT",
                self.research
            ),
        ):
            replacement.start()
            self.addCleanup(replacement.stop)

    def test_successful_entrypoint(self):

        def synthetic_supervisor(command, heartbeat):
            self.assertEqual(
                command,
                [
                    str(self.client),
                    "stream",
                    "-survey",
                    "lsst",
                    "--save",
                    "-outdir",
                    str(self.alerts),
                ]
            )

            self.assertEqual(
                heartbeat,
                self.heartbeat
            )

            with self.lock.open("r+b") as contender:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(
                        contender,
                        fcntl.LOCK_EX | fcntl.LOCK_NB
                    )

            collector.mark_seen(heartbeat)

            return 0

        with patch.object(
            collector,
            "supervise",
            side_effect=synthetic_supervisor
        ) as supervisor:

            self.assertEqual(collector.main(), 0)

            supervisor.assert_called_once()

        self.assertTrue(self.heartbeat.exists())

        self.assertEqual(
            stat.S_IMODE(self.heartbeat.stat().st_mode),
            0o660
        )

        self.assertEqual(
            self.heartbeat.stat().st_gid,
            3000
        )

        self.assertEqual(
            stat.S_IMODE(self.lock.stat().st_mode),
            0o660
        )

        with self.lock.open("r+b") as recovered:
            fcntl.flock(
                recovered,
                fcntl.LOCK_EX | fcntl.LOCK_NB
            )

    def test_duplicate_collector_rejected(self):
        self.lock.touch(mode=0o660)
        self.lock.chmod(0o660)

        with self.lock.open("r+b") as holder:
            fcntl.flock(
                holder,
                fcntl.LOCK_EX | fcntl.LOCK_NB
            )

            with patch.object(
                collector, "supervise"
            ) as supervisor:

                self.assertEqual(collector.main(), 1)

                supervisor.assert_not_called()

        self.assertFalse(self.heartbeat.exists())

    def test_missing_alert_directory(self):
        self.alerts.rmdir()

        with patch.object(
            collector, "supervise"
        ) as supervisor:

            with self.assertRaises(
                subprocess.CalledProcessError
            ):
                collector.main()

            supervisor.assert_not_called()

        self.assertFalse(self.heartbeat.exists())
        self.assertFalse(self.lock.exists())

    def test_missing_fink_client(self):
        self.client.unlink()

        with patch.object(
            collector, "supervise"
        ) as supervisor:

            with self.assertRaises(RuntimeError):
                collector.main()

            supervisor.assert_not_called()

        self.assertFalse(self.heartbeat.exists())
        self.assertFalse(self.lock.exists())

    def test_incorrect_lock_permissions(self):
        self.lock.touch()
        self.lock.chmod(0o600)

        with patch.object(
            collector, "supervise"
        ) as supervisor:

            with self.assertRaises(PermissionError):
                collector.main()

            supervisor.assert_not_called()

        self.assertFalse(self.heartbeat.exists())

    def test_symbolic_lock_rejected(self):
        original = self.state / "original.txt"
        original.write_text("preserve")

        self.lock.symlink_to(original)

        with patch.object(
            collector, "supervise"
        ) as supervisor:

            with self.assertRaises(OSError):
                collector.main()

            supervisor.assert_not_called()

        self.assertEqual(
            original.read_text(),
            "preserve"
        )

        self.assertTrue(self.lock.is_symlink())


if __name__ == "__main__":
    unittest.main(verbosity=2)
