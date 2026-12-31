import json
import tempfile
import unittest
from pathlib import Path

from roman_query import run_query
from roman_storage import verify_query_run


class MockResponse:

    def __init__(self, payload, status=200):
        self.content = json.dumps(payload).encode()
        self.status_code = status

    def raise_for_status(self):
        if self.status_code != 200:
            raise RuntimeError("Synthetic HTTP failure")


class MockClient:

    def __init__(self, response):
        self.response = response

    def query_region_async(self, *args, **kwargs):
        return self.response


class QueryStorageTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.temp.cleanup()

    def query(self, payload, status=200):
        return run_query(
            "TEST", 10.5, 10.5, self.temp.name,
            client=MockClient(MockResponse(payload, status))
        )

    def test_empty_response(self):
        path, receipt = self.query({
            "results": [], "totalResults": -1
        })

        self.assertEqual(
            receipt["status"], "NO_PRODUCTS_RETURNED"
        )
        self.assertEqual(
            verify_query_run(path)["integrity"], "PASS"
        )

    def test_positive_response(self):
        path, receipt = self.query({
            "results": [{
                "ArchiveFileID": 123,
                "fileSetName": "synthetic",
                "optical_element": "F213",
                "s_region": "POLYGON ICRS 10 10 11 10 11 11 10 11"
            }],
            "totalResults": -1
        })

        self.assertEqual(
            receipt["status"], "NOMINAL_COVERAGE_FOUND"
        )
        self.assertEqual(
            verify_query_run(path)["confirmed_nominal_containment"],
            1
        )

    def test_http_failure(self):
        path, receipt = self.query({"error": "test"}, 503)

        self.assertEqual(receipt["status"], "QUERY_FAILED")
        self.assertEqual(
            verify_query_run(path)["integrity"], "PASS"
        )

    def test_invalid_schema(self):
        path, receipt = self.query({"unexpected": True})

        self.assertEqual(receipt["status"], "QUERY_FAILED")

    def test_tampering(self):
        path, _ = self.query({
            "results": [], "totalResults": -1
        })

        (Path(path) / "response.json").write_text("{}")

        with self.assertRaises(ValueError):
            verify_query_run(path)

    def test_invalid_radius(self):
        with self.assertRaises(ValueError):
            run_query(
                "TEST", 10.5, 10.5, self.temp.name,
                radius=500
            )


if __name__ == "__main__":
    unittest.main()
