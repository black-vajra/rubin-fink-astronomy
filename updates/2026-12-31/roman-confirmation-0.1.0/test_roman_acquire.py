import tempfile
import unittest

from roman_acquire import acquire_catalogue
from roman_products import select_catalogue


class Response:

    status_code = 200
    headers = {}

    def __init__(self, content):
        self.content = content

    def raise_for_status(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def iter_content(self, chunk_size):
        yield self.content


class AcquisitionTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()

        self.selection = select_catalogue(
            {
                "dataset": "test",
                "footprint_status": "INSIDE"
            },
            [{
                "dataset": "test",
                "filename": "test_cat.parquet",
                "size": 12,
                "access": "PUBLIC"
            }]
        )

    def tearDown(self):
        self.temp.cleanup()

    def acquire(self, content):
        return acquire_catalogue(
            self.selection,
            self.temp.name,
            approved=True,
            get=lambda *a, **k: Response(content)
        )

    def test_unauthorized(self):
        with self.assertRaises(PermissionError):
            acquire_catalogue(
                self.selection, self.temp.name
            )

    def test_format_signature(self):
        _, result = self.acquire(b"PAR1abcdPAR1")
        self.assertEqual(result["status"], "ACQUIRED")

    def test_over_budget(self):
        _, result = self.acquire(b"PAR1abcdefghPAR1")
        self.assertEqual(
            result["status"], "ACQUISITION_FAILED"
        )

    def test_wrong_format(self):
        _, result = self.acquire(b"abcdefghijkl")
        self.assertEqual(
            result["status"], "ACQUISITION_FAILED"
        )


if __name__ == "__main__":
    unittest.main()
