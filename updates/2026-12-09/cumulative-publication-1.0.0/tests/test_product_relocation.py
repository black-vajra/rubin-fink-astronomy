import hashlib
import json
import tempfile
import unittest

from pathlib import Path

from product_relocation import (
    RelocationError,
    relocate_product_references,
    validate_product_links,
)


class RelocationTests(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.root = Path(temporary.name)

        self.products = self.root / "products"
        self.products.mkdir(mode=0o700)

        self.original = self.root / "temporary-output"
        self.published = self.root / "published/generation-001"

    def relocate(self):
        return relocate_product_references(
            self.products,
            self.original,
            self.published,
        )

    def test_output_paths_relocated(self):

        report = self.products / "report.json"

        report.write_text(json.dumps({
            "database": str(self.original / "derived.sqlite3"),
        }))

        receipt = self.relocate()

        self.assertEqual(
            json.loads(report.read_text())["database"],
            str(self.published / "derived.sqlite3"),
        )

        self.assertIn(
            "report.json",
            receipt["changed_text_artifacts"],
        )

    def test_original_input_provenance_preserved(self):

        raw = self.root / "original-alert.avro"
        script = self.root / "analysis.py"

        report = self.products / "report.json"

        report.write_text(json.dumps({
            "input": str(raw),
            "script": str(script),
            "output": str(self.original / "report.json"),
        }))

        self.relocate()

        result = json.loads(report.read_text())

        self.assertEqual(result["input"], str(raw))
        self.assertEqual(result["script"], str(script))

    def test_sibling_paths_preserved(self):

        report = self.products / "report.json"

        siblings = [
            str(self.original) + "-backup/input.json",
            str(self.original) + ".old",
            str(self.original) + "_archive",
            str(self.original) + "2",
        ]

        report.write_text(json.dumps({
            "historical_inputs": siblings,
            "output": str(self.original / "derived.json"),
        }))

        self.relocate()

        result = json.loads(report.read_text())

        self.assertEqual(
            result["historical_inputs"], siblings
        )

        self.assertEqual(
            result["output"],
            str(self.published / "derived.json"),
        )

    def test_exact_directory_reference_relocated(self):

        report = self.products / "report.json"

        report.write_text(json.dumps({
            "output_directory": str(self.original),
        }))

        self.relocate()

        self.assertEqual(
            json.loads(report.read_text())["output_directory"],
            str(self.published),
        )

    def test_embedded_unrelated_path_preserved(self):

        report = self.products / "report.json"

        unrelated = "/archive" + str(self.original)

        report.write_text(json.dumps({
            "historical": unrelated,
            "output": str(self.original / "derived.json"),
        }))

        self.relocate()

        result = json.loads(report.read_text())

        self.assertEqual(result["historical"], unrelated)

        self.assertEqual(
            result["output"],
            str(self.published / "derived.json"),
        )

    def test_html_escaped_paths_relocated(self):

        import html

        self.original = self.root / "private&output"
        self.published = self.root / "published&output"

        page = self.products / "index.html"

        page.write_text(
            "<pre>" +
            html.escape(str(self.original / "report.json")) +
            "</pre>"
        )

        self.relocate()

        self.assertEqual(
            page.read_text(),
            "<pre>" +
            html.escape(str(self.published / "report.json")) +
            "</pre>",
        )

    def test_log_paths_and_siblings_preserved(self):

        log = self.products / "analysis.log"

        sibling = str(self.original) + "-archive"

        log.write_text(
            f"Output: {self.original}/derived.json\n"
            f"Archive: {sibling}\n"
        )

        self.relocate()

        self.assertEqual(
            log.read_text(),
            f"Output: {self.published}/derived.json\n"
            f"Archive: {sibling}\n",
        )

    def test_binary_artifacts_unchanged(self):

        path = self.products / "measurements.avro"
        path.write_bytes(b"\x00\x01\x02\xff")

        before = path.read_bytes()

        receipt = self.relocate()

        self.assertEqual(path.read_bytes(), before)

        self.assertEqual(
            receipt["unchanged_artifacts"]["measurements.avro"],
            hashlib.sha256(before).hexdigest(),
        )

    def test_relative_links_preserved(self):

        (self.products / "report.json").write_text("{}")

        page = self.products / "index.html"
        page.write_text('<a href="report.json">Report</a>')

        before = page.read_text()

        receipt = self.relocate()

        self.assertEqual(page.read_text(), before)
        self.assertEqual(receipt["validated_local_links"], 1)

    def test_broken_link_rejected(self):

        (self.products / "index.html").write_text(
            '<a href="missing.json">Report</a>'
        )

        with self.assertRaises(RelocationError):
            validate_product_links(self.products)

    def test_escaping_link_rejected(self):

        (self.root / "outside.json").write_text("{}")

        (self.products / "index.html").write_text(
            '<a href="../outside.json">Outside</a>'
        )

        with self.assertRaises(RelocationError):
            validate_product_links(self.products)

    def test_absolute_local_link_rejected(self):

        (self.products / "index.html").write_text(
            '<a href="/tmp/report.json">Report</a>'
        )

        with self.assertRaises(RelocationError):
            validate_product_links(self.products)

    def test_symlink_rejected(self):

        (self.products / "alias").symlink_to(self.root)

        with self.assertRaises(RelocationError):
            self.relocate()

    def test_receipt_preserves_original_location(self):

        receipt = self.relocate()

        self.assertEqual(
            receipt["original_output"],
            str(self.original),
        )

        self.assertEqual(
            receipt,
            json.loads(
                (self.products / "RELOCATION.json").read_text()
            ),
        )

    def test_repeated_relocation_rejected(self):

        self.relocate()

        with self.assertRaises(RelocationError):
            self.relocate()


if __name__ == "__main__":
    unittest.main()
