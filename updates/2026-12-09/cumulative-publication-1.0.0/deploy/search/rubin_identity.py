#!/usr/bin/env python3
"""Canonical Rubin/Fink identity and Solar System association rules.

This file is the sole source of truth. Identical copies placed beside
standalone applications are deployment mirrors; update them from src/shared.
"""
from __future__ import annotations

MAX_SIGNED_INT64 = (1 << 63) - 1


def normalize_identifier(value, required=False, allow_zero=False):
    """Return a canonical decimal identifier, or None for absent/invalid optional IDs.

    Rubin Avro identifiers are signed 64-bit integers. Booleans and floats are
    rejected (bool is an int subclass in Python). Strings must contain only
    ASCII decimal digits; whitespace and signs are intentionally not stripped.
    """
    def invalid(message):
        if required:
            raise ValueError(message)
        return None

    if value is None:
        return invalid("Missing identifier")
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return invalid("Missing/unsafe integer identifier (float IDs rejected)")
    text = str(value)
    if not text or not text.isascii() or not text.isdecimal():
        return invalid("Invalid identifier")
    number = int(text)
    if number > MAX_SIGNED_INT64 or number < 0 or (number == 0 and not allow_zero):
        return invalid("Identifier outside permitted positive signed-64-bit range")
    return str(number)


def _field(mapping, *names):
    if not isinstance(mapping, dict):
        return None
    for name in names:
        if name in mapping and mapping.get(name) is not None:
            return mapping.get(name)
    return None


def _designation(value):
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not value or value.casefold() in {"none", "null", "unknown", "fail", "0", "-1"}:
        return None
    return value


def classify_sso(source=None, solar=None):
    """Classify positive SSO evidence from diaSource and ssSource fields.

    Accepts either nested Avro dictionaries (diaSource field names) or
    flattened Fink API dictionaries (r:field names). Invalid IDs and blank
    designations are not positive evidence.
    """
    source_id_raw = _field(source, "ssObjectId", "r:ssObjectId")
    solar_id_raw = _field(solar, "ssObjectId")
    source_id = normalize_identifier(source_id_raw)
    solar_id = normalize_identifier(solar_id_raw)
    designation = _designation(_field(solar, "designation"))

    evidence = []
    if source_id is not None:
        evidence.append("diaSource.ssObjectId")
    if solar_id is not None:
        evidence.append("ssSource.ssObjectId")
    if designation is not None:
        evidence.append("ssSource.designation")

    ids = list(dict.fromkeys(x for x in (source_id, solar_id) if x is not None))
    return {
        "known_sso": bool(evidence),
        "ssObjectId": source_id or solar_id,
        "ssObjectIds": ids,
        "sso_id_conflict": len(ids) > 1,
        "designation": designation,
        "sso_evidence": evidence,
    }


def classify_detection(measurement):
    """Return one of the four disjoint detection/object association classes."""
    measurement = measurement if isinstance(measurement, dict) else {}
    known_sso = measurement.get("known_sso") is True
    oid = normalize_identifier(measurement.get("oid"))
    if known_sso:
        return "known_sso_with_oid" if oid else "known_sso_without_oid"
    return "non_sso_with_oid" if oid else "non_sso_without_oid"
