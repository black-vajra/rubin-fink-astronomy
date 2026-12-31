import unittest

from roman_products import select_catalogue


class ProductTests(unittest.TestCase):

    def setUp(self):
        self.coverage = {
            "dataset": "test_dataset",
            "footprint_status": "INSIDE"
        }

        self.product = {
            "dataset": "test_dataset",
            "filename": "test_dataset_cat.parquet",
            "access": "PUBLIC",
            "size": 1000
        }

    def test_valid(self):
        result = select_catalogue(
            self.coverage, [self.product]
        )

        self.assertEqual(
            result["status"], "CATALOGUE_SELECTED"
        )
        self.assertFalse(result["download_authorized"])

    def test_budget(self):
        result = select_catalogue(
            self.coverage, [self.product], budget=500
        )
        self.assertEqual(result["status"], "OVER_BUDGET")

    def test_coverage(self):
        self.coverage["footprint_status"] = "OUTSIDE"

        result = select_catalogue(
            self.coverage, [self.product]
        )

        self.assertEqual(
            result["status"], "COVERAGE_NOT_ESTABLISHED"
        )

    def test_nonpublic(self):
        self.product["access"] = "EXCLUSIVE"

        result = select_catalogue(
            self.coverage, [self.product]
        )

        self.assertEqual(
            result["status"], "NO_PUBLIC_CATALOGUE"
        )

    def test_duplicate(self):
        result = select_catalogue(
            self.coverage, [self.product, self.product]
        )

        self.assertEqual(
            result["status"], "AMBIGUOUS_PRODUCT_IDENTITY"
        )


if __name__ == "__main__":
    unittest.main()
