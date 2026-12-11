"""Offline general and quasar collector lifecycle tests."""

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

ROOT = (
    Path(__file__).resolve().parent.parent
    / "deploy/collectors"
)

sys.path.insert(0, str(ROOT.parent / "shared"))

spec = importlib.util.spec_from_file_location(
    "collector_supervisor",
    ROOT / "supervisor.py",
)

s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


class CollectorIntegrationTests(unittest.TestCase):

    def setUp(self):

        previous_umask = os.umask(0o077)
        self.addCleanup(os.umask, previous_umask)

        shared_tests = {
            "test_child_failure_propagates",
            "test_unexpected_successful_exit_is_failure",
        }

        shared = self._testMethodName in shared_tests

        if shared:

            workspace = tempfile.TemporaryDirectory(
                prefix=".collector-integration-",
                dir="/srv/research/staging",
            )

        else:

            workspace = tempfile.TemporaryDirectory()

        self.addCleanup(workspace.cleanup)

        self.root = Path(workspace.name)

        if shared:

            os.chown(self.root, -1, 3000)
            self.root.chmod(0o2770)

            assert self.root.stat().st_gid == 3000
            assert self.root.stat().st_mode & 0o7777 == 0o2770

        self.home = self.root / "home"
        self.home.mkdir()

    def test_separate_profiles(self):

        general = s.collector_profile(
            "general", self.home
        )

        quasar = s.collector_profile(
            "quasar", self.home
        )

        for field in (
            "alerts",
            "state",
            "credentials_home",
        ):

            self.assertNotEqual(
                general[field],
                quasar[field],
            )

        self.assertEqual(
            general["python"],
            quasar["python"],
        )

    def test_unknown_profile_rejected(self):

        with self.assertRaises(ValueError):

            s.collector_profile(
                "unknown", self.home
            )

    def test_general_credential_environment(self):

        profile = s.collector_profile(
            "general", self.home
        )

        command, env = s.child_launch(profile)

        self.assertEqual(
            env["HOME"],
            str(self.home),
        )

        self.assertEqual(
            command[-1],
            str(profile["alerts"]),
        )

    def test_quasar_credential_environment(self):

        profile = s.collector_profile(
            "quasar", self.home
        )

        command, env = s.child_launch(profile)

        self.assertEqual(
            env["HOME"],
            str(
                self.home
                / "rubin-quasar/fink-home"
            ),
        )

        self.assertEqual(
            command[-1],
            str(profile["alerts"]),
        )

    def test_parent_home_unchanged(self):

        before = os.environ.get("HOME")

        profile = s.collector_profile(
            "quasar", self.home
        )

        s.child_launch(profile)

        self.assertEqual(
            os.environ.get("HOME"),
            before,
        )

    def test_actual_child_import_environment(self):

        for name in ("general", "quasar"):

            profile = s.collector_profile(
                name, self.home
            )

            _, env = s.child_launch(profile)

            result = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    "-c",
                    (
                        "import os; "
                        "from fink_client import configuration; "
                        "assert configuration._ROOTDIR == "
                        "os.path.join(os.environ['HOME'], '.finkclient'); "
                        "print('PASS')"
                    ),
                ],
                env=env,
                capture_output=True,
                text=True,
                check=True,
                timeout=20,
            )

            self.assertEqual(
                result.stdout.strip(),
                "PASS",
            )

    def test_storage_guard_failure_prevents_launch(self):

        with patch.object(
            s,
            "verify_storage",
            side_effect=PermissionError(
                "Injected guard failure"
            ),
        ), patch.object(
            s,
            "supervise",
        ) as supervise:

            with self.assertRaises(PermissionError):

                s.run_profile(
                    "general", self.home
                )

            supervise.assert_not_called()

    def test_child_failure_propagates(self):

        heartbeat = self.root / "heartbeat"

        result = s.supervise(
            [
                sys.executable,
                "-c",
                "raise SystemExit(7)",
            ],
            heartbeat,
            interval=1,
            env=dict(os.environ),
        )

        self.assertEqual(result, 7)

    def test_unexpected_successful_exit_is_failure(self):

        heartbeat = self.root / "heartbeat"

        result = s.supervise(
            [
                sys.executable,
                "-c",
                "raise SystemExit(0)",
            ],
            heartbeat,
            interval=1,
        )

        self.assertEqual(result, 1)


if __name__ == "__main__":
    unittest.main()
