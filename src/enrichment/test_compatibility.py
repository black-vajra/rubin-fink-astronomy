import unittest

from compatibility import (
    compare_sources,
    APPROVED_NULL_FIELDS,
)


class CompatibilityTests(unittest.TestCase):

    def test_identical_source(self):
        source = {"ra": 34.5, "dec": -5.2}
        self.assertTrue(
            compare_sources(source, source)["compatible"]
        )

    def test_approved_null_fields(self):
        original = {
            field: None
            for field in APPROVED_NULL_FIELDS
        }
        self.assertTrue(
            compare_sources(original, {})["compatible"]
        )

    def test_reverse_null_compatibility(self):
        self.assertTrue(
            compare_sources(
                {}, {"templateVersion": None}
            )["compatible"]
        )

    def test_unapproved_null_field(self):
        self.assertFalse(
            compare_sources(
                {"unknownField": None}, {}
            )["compatible"]
        )

    def test_astrometric_difference(self):
        self.assertFalse(
            compare_sources(
                {"ra": 34.5}, {"ra": 34.6}
            )["compatible"]
        )

    def test_photometric_difference(self):
        self.assertFalse(
            compare_sources(
                {"psfFlux": 100.0}, {"psfFlux": 101.0}
            )["compatible"]
        )

    def test_nonnull_template_difference(self):
        self.assertFalse(
            compare_sources(
                {"templateVersion": 1}, {}
            )["compatible"]
        )

    def test_zero_is_not_null(self):
        self.assertFalse(
            compare_sources(
                {"templateMjdMin": 0},
                {"templateMjdMin": None}
            )["compatible"]
        )

    def test_false_is_not_absent(self):
        self.assertFalse(
            compare_sources(
                {"pixelFlags_spike": False}, {}
            )["compatible"]
        )

    def test_boolean_is_not_integer(self):
        self.assertFalse(
            compare_sources(
                {"pixelFlags_spike": False},
                {"pixelFlags_spike": 0}
            )["compatible"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
