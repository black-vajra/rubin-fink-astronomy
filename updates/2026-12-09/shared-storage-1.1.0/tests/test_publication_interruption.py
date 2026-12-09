"""Real process interruption and concurrent publication tests.

All tests operate on disposable local fixtures.
Linux fork and SIGKILL semantics are intentional.
"""

import json
import multiprocessing
import os
import signal
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from generation_manifest import (
    publish_verified_generation,
    verify_generation,
)
from storage_policy import StorageRoot


class InterruptionTests(unittest.TestCase):

    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)

        self.root = Path(workspace.name)
        self.storage = StorageRoot(self.root)
        self.ctx = multiprocessing.get_context("fork")

    @staticmethod
    def cleanup_process(process):
        if process.is_alive():
            process.kill()

        process.join(timeout=10)
        process.close()

    def start_process(self, target):
        process = self.ctx.Process(target=target)
        process.start()

        self.addCleanup(self.cleanup_process, process)

        return process

    def kill_at_checkpoint(self, process, ready):
        self.assertTrue(
            ready.wait(timeout=30),
            "Child did not reach interruption checkpoint",
        )

        process.kill()
        process.join(timeout=10)

        self.assertFalse(process.is_alive())
        self.assertEqual(process.exitcode, -signal.SIGKILL)

    @staticmethod
    def build(stage, value):
        (stage / "report.json").write_text(
            json.dumps({"value": value})
        )

    @staticmethod
    def validate(stage):
        result = json.loads(
            (stage / "report.json").read_text()
        )

        if "value" not in result:
            raise ValueError("Missing fixture value")

    def publish(self, name, builder):
        return publish_verified_generation(
            self.storage,
            name,
            builder,
            required_files=["report.json"],
            provenance={
                "application": "interruption-regression",
                "source_revision": "test-fixture",
            },
            validator=self.validate,
        )

    def verify(self, name, expected):
        directory = self.root / name

        verify_generation(
            directory,
            required_files=["report.json"],
        )

        self.assertEqual(
            json.loads(
                (directory / "report.json").read_text()
            ),
            {"value": expected},
        )

    def test_killed_file_writer_preserves_previous(self):
        self.storage.publish_text("latest.json", "original")

        ready = self.ctx.Event()
        release = self.ctx.Event()

        def child():
            def writer(stream):
                stream.write(b"incomplete")
                stream.flush()

                ready.set()
                release.wait()

            self.storage.publish_file("latest.json", writer)

        process = self.start_process(child)
        self.kill_at_checkpoint(process, ready)

        self.assertEqual(
            (self.root / "latest.json").read_text(),
            "original",
        )

        # A fresh publication must remain possible.
        self.storage.publish_text("latest.json", "replacement")

        self.assertEqual(
            (self.root / "latest.json").read_text(),
            "replacement",
        )

    def test_killed_builder_and_successful_retry(self):
        self.publish(
            "previous",
            lambda stage: self.build(stage, "previous"),
        )

        ready = self.ctx.Event()
        release = self.ctx.Event()

        def child():
            def builder(stage):
                self.build(stage, "incomplete")

                ready.set()
                release.wait()

            self.publish("next", builder)

        process = self.start_process(child)
        self.kill_at_checkpoint(process, ready)

        self.verify("previous", "previous")
        self.assertFalse((self.root / "next").exists())

        abandoned = list(self.root.glob(".generation-*"))

        self.assertEqual(len(abandoned), 1)
        self.assertTrue(abandoned[0].is_dir())
        self.assertFalse(
            (abandoned[0] / "MANIFEST.json").exists()
        )

        # Retry without trusting or reusing abandoned output.
        self.publish(
            "next",
            lambda stage: self.build(stage, "complete"),
        )

        self.verify("previous", "previous")
        self.verify("next", "complete")

        # Recovery evidence is retained, not silently deleted.
        self.assertTrue(abandoned[0].exists())

    def test_killed_after_rename_before_parent_sync(self):
        ready = self.ctx.Event()
        release = self.ctx.Event()

        parent = self.root.stat()

        def child():
            real_sync = os.fsync

            def interrupt_sync(fd):
                info = os.fstat(fd)

                if (
                    info.st_dev == parent.st_dev
                    and info.st_ino == parent.st_ino
                ):
                    ready.set()
                    release.wait()

                real_sync(fd)

            with patch(
                "atomic_generation.os.fsync",
                side_effect=interrupt_sync,
            ):
                self.publish(
                    "committed",
                    lambda stage: self.build(stage, "complete"),
                )

        process = self.start_process(child)
        self.kill_at_checkpoint(process, ready)

        # The rename occurred before interruption.
        self.verify("committed", "complete")

        self.assertEqual(
            list(self.root.glob(".generation-*")), []
        )

        inode = (self.root / "committed").stat().st_ino

        # A retry cannot overwrite the visible generation.
        with self.assertRaises(FileExistsError):
            self.publish(
                "committed",
                lambda stage: self.build(stage, "replacement"),
            )

        self.assertEqual(
            (self.root / "committed").stat().st_ino,
            inode,
        )

        self.verify("committed", "complete")

    def test_concurrent_generation_name_collision(self):
        barrier = self.ctx.Barrier(2, timeout=30)

        def writer(value):
            def child():
                def builder(stage):
                    self.build(stage, value)
                    barrier.wait()

                try:
                    self.publish("contested", builder)
                except FileExistsError:
                    raise SystemExit(17)

            return child

        first = self.start_process(writer("first"))
        second = self.start_process(writer("second"))

        first.join(timeout=40)
        second.join(timeout=40)

        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())

        self.assertEqual(
            sorted([first.exitcode, second.exitcode]),
            [0, 17],
        )

        winner = (
            "first" if first.exitcode == 0 else "second"
        )

        self.verify("contested", winner)

        self.assertEqual(
            list(self.root.glob(".generation-*")), []
        )


if __name__ == "__main__":
    unittest.main()
