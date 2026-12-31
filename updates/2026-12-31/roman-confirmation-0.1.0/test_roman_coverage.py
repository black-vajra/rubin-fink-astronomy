import unittest
from roman_coverage import classify_polygon, assess_response


class CoverageTests(unittest.TestCase):

    polygon = "POLYGON ICRS 10 10 11 10 11 11 10 11"

    def test_inside(self):
        self.assertEqual(
            classify_polygon(self.polygon, 10.5, 10.5),
            "INSIDE"
        )

    def test_outside(self):
        self.assertEqual(
            classify_polygon(self.polygon, 12, 12),
            "OUTSIDE"
        )

    def test_missing(self):
        self.assertEqual(
            classify_polygon(None, 10, 10),
            "UNAVAILABLE"
        )

    def test_ra_wrap(self):
        polygon = "POLYGON ICRS 359 -1 1 -1 1 1 359 1"
        self.assertEqual(
            classify_polygon(polygon, 0, 0),
            "INSIDE"
        )

    def test_empty_response(self):
        result = assess_response(
            {"results": [], "totalResults": -1},
            10, 10, 20
        )

        self.assertEqual(result["returned_records"], 0)
        self.assertFalse(result["total_known"])
        self.assertFalse(result["science_detection_established"])


if __name__ == "__main__":
    unittest.main()
