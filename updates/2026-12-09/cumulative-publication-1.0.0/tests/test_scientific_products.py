import os
import subprocess
import sys
import sqlite3
import tempfile
import unittest

from contextlib import closing
from pathlib import Path

from analytical_workspace import analytical_workspace
from scientific_products import (
    ProductError,
    build_scientific_products,
    finalize_scientific_products,
)

from sqlite_snapshot import validate_sqlite_snapshot


class ProductTests(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.root = Path(temporary.name)
        self.scratch = self.root / "scratch"
        self.scratch.mkdir(mode=0o700)

        self.source = sqlite3.connect(
            self.root / "source.sqlite3"
        )
        self.addCleanup(self.source.close)

        self.source.execute(
            "CREATE TABLE measurements (id INTEGER PRIMARY KEY)"
        )
        self.source.execute(
            "INSERT INTO measurements VALUES (1001)"
        )
        self.source.commit()

    def test_private_product_construction(self):

        with analytical_workspace(
            self.source, self.scratch
        ) as workspace:

            def builder(db, output):
                self.assertEqual(
                    db.execute(
                        "PRAGMA query_only"
                    ).fetchone()[0],
                    1,
                )

                count = db.execute(
                    "SELECT COUNT(*) FROM measurements"
                ).fetchone()[0]

                distant = output / "distant"
                distant.mkdir(mode=0o700)

                database = distant / "derived.sqlite3"

                with closing(
                    sqlite3.connect(database)
                ) as derived:

                    derived.execute("PRAGMA journal_mode=WAL")
                    derived.execute("CREATE TABLE results (n INTEGER)")
                    derived.execute(
                        "INSERT INTO results VALUES (?)", (count,)
                    )
                    derived.commit()

                (distant / "distant-watch.lock").touch()

                (output / "report.json").write_text("{}")

                return count

            output, result = build_scientific_products(
                workspace, builder
            )

            self.assertEqual(result, 1)

            validate_sqlite_snapshot(
                output / "distant/derived.sqlite3"
            )

            self.assertFalse(
                (output / "distant/distant-watch.lock").exists()
            )

            self.assertTrue(
                (output / "report.json").is_file()
            )

    def test_symlink_rejected(self):

        output = self.scratch / "products"
        output.mkdir(mode=0o700)

        (output / "alias").symlink_to(self.root)

        with self.assertRaises(ProductError):
            finalize_scientific_products(output)

    def test_hardlink_rejected(self):

        output = self.scratch / "products"
        output.mkdir(mode=0o700)

        file = output / "report.json"
        file.write_text("{}")

        (output / "alias").hardlink_to(file)

        with self.assertRaises(ProductError):
            finalize_scientific_products(output)

    def test_insecure_directory_rejected(self):

        output = self.scratch / "products"
        output.mkdir(mode=0o700)

        nested = output / "nested"
        nested.mkdir(mode=0o700)
        nested.chmod(0o770)

        with self.assertRaises(ProductError):
            finalize_scientific_products(output)

    def test_orphan_sidecar_rejected(self):

        output = self.scratch / "products"
        output.mkdir(mode=0o700)

        (output / "unexpected.sqlite3-wal").touch()

        with self.assertRaises(ProductError):
            finalize_scientific_products(output)

    def test_unexpected_lock_contents_rejected(self):

        output = self.scratch / "products"
        output.mkdir(mode=0o700)

        distant = output / "distant"
        distant.mkdir(mode=0o700)

        lock = distant / "distant-watch.lock"
        lock.write_text("unexpected contents")

        with self.assertRaises(ProductError):
            finalize_scientific_products(output)

        self.assertEqual(
            lock.read_text(), "unexpected contents"
        )

    def test_shared_caller_umask_isolated(self):

        original = os.umask(0o007)

        try:
            with analytical_workspace(
                self.source, self.scratch
            ) as workspace:

                def builder(db, output):

                    directory = output / "backend"
                    directory.mkdir()

                    (directory / "report.json").write_text("{}")

                    subprocess.run(
                        [
                            sys.executable, "-B", "-c",
                            "from pathlib import Path; import sys; "
                            "Path(sys.argv[1]).mkdir()",
                            str(output / "subprocess"),
                        ],
                        check=True,
                    )

                    return True

                output, result = build_scientific_products(
                    workspace, builder
                )

                self.assertTrue(result)

                self.assertEqual(
                    (output / "backend").stat().st_mode & 0o777,
                    0o700,
                )

                self.assertEqual(
                    (output / "backend/report.json").stat().st_mode & 0o777,
                    0o600,
                )

                self.assertEqual(
                    (output / "subprocess").stat().st_mode & 0o777,
                    0o700,
                )

                observed = os.umask(0o007)
                self.assertEqual(observed, 0o007)

        finally:
            os.umask(original)

    def test_umask_restored_after_builder_failure(self):

        original = os.umask(0o007)

        try:
            with analytical_workspace(
                self.source, self.scratch
            ) as workspace:

                def builder(db, output):
                    raise RuntimeError("Injected failure")

                with self.assertRaisesRegex(
                    RuntimeError, "Injected failure"
                ):
                    build_scientific_products(
                        workspace, builder
                    )

                observed = os.umask(0o007)
                self.assertEqual(observed, 0o007)

        finally:
            os.umask(original)

    def test_builder_failure_cleanup(self):

        def builder(db, output):
            (output / "incomplete.json").write_text("{}")
            raise RuntimeError("Injected backend failure")

        with self.assertRaisesRegex(
            RuntimeError, "Injected backend failure"
        ):
            with analytical_workspace(
                self.source, self.scratch
            ) as workspace:

                build_scientific_products(workspace, builder)

        self.assertEqual(list(self.scratch.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
