import unittest

from rubin_identity import (
    classify_detection, classify_sso, normalize_identifier,
)


class IdentityTests(unittest.TestCase):
    def test_identifier_validation_and_canonicalization(self):
        self.assertEqual(normalize_identifier("000123"), "123")
        self.assertEqual(normalize_identifier(2**63 - 1), str(2**63 - 1))
        self.assertIsNone(normalize_identifier(None))
        self.assertIsNone(normalize_identifier(True))
        self.assertIsNone(normalize_identifier(12.0))
        self.assertIsNone(normalize_identifier(" 123 "))
        self.assertIsNone(normalize_identifier("-1"))
        self.assertIsNone(normalize_identifier("0"))
        self.assertIsNone(normalize_identifier(2**63))
        self.assertEqual(normalize_identifier(0, allow_zero=True), "0")
        with self.assertRaises(ValueError):
            normalize_identifier(2**63, required=True)

    def test_flattened_fink_source_sso_id(self):
        result = classify_sso({"r:ssObjectId": "123"})
        self.assertTrue(result["known_sso"])
        self.assertEqual(result["ssObjectId"], "123")
        self.assertEqual(result["sso_evidence"], ["diaSource.ssObjectId"])

    def test_nested_avro_solar_designation_and_id(self):
        result = classify_sso(
            {"ssObjectId": 123},
            {"ssObjectId": 456, "designation": "  2000 AB  "},
        )
        self.assertTrue(result["known_sso"])
        self.assertEqual(result["ssObjectIds"], ["123", "456"])
        self.assertEqual(result["designation"], "2000 AB")
        self.assertEqual(len(result["sso_evidence"]), 3)

    def test_invalid_ids_and_blank_designations_are_not_evidence(self):
        result = classify_sso(
            {"ssObjectId": True},
            {"ssObjectId": 1.5, "designation": "   "},
        )
        self.assertFalse(result["known_sso"])
        self.assertEqual(result["sso_evidence"], [])
        for sentinel in ("None", "null", "Unknown", "Fail", "0", "-1"):
            self.assertFalse(classify_sso({}, {"designation": sentinel})["known_sso"])

    def test_detection_categories_are_disjoint(self):
        self.assertEqual(classify_detection({"known_sso": True, "oid": "9"}),
                         "known_sso_with_oid")
        self.assertEqual(classify_detection({"known_sso": True, "oid": None}),
                         "known_sso_without_oid")
        self.assertEqual(classify_detection({"known_sso": False, "oid": "9"}),
                         "non_sso_with_oid")
        self.assertEqual(classify_detection({"known_sso": False, "oid": None}),
                         "non_sso_without_oid")

    def test_mirrors_match_canonical_source(self):
        from pathlib import Path
        canonical = Path(__file__).with_name("rubin_identity.py").read_bytes()
        repo = Path(__file__).resolve().parents[2]
        mirrors = [
            repo / "src" / "distant-watch" / "rubin_identity.py",
            repo / "src" / "public-watch" / "rubin_identity.py",
            repo / "updates" / "2026-12-01" / "cumulative" / "rubin_identity.py",
            repo / "tools" / "rubin_identity.py",
        ]
        for mirror in mirrors:
            with self.subTest(mirror=str(mirror)):
                self.assertEqual(mirror.read_bytes(), canonical)


if __name__ == "__main__":
    unittest.main()
