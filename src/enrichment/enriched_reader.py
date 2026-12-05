"""Read-only, version-aware access to enriched Rubin observations."""

import hashlib
import json
import sqlite3

from pathlib import Path
from contextlib import closing

from compatibility import POLICY_VERSION

ROOT = Path.home() / "rubin-live"

CANONICAL = ROOT / "cumulative/measurements.sqlite3"
ENRICHMENT = ROOT / "enrichment/enrichment.sqlite3"


def fingerprint(text):
    return hashlib.sha256(text.encode()).hexdigest()


def readonly(path):

    con = sqlite3.connect(
        Path(path).resolve().as_uri() + "?mode=ro",
        uri=True,
        timeout=60,
    )

    con.execute("PRAGMA query_only=ON")
    return con


def resolve_enrichment(processed, canonical_hash, rows):

    accepted = {}
    rejected = []
    grouped = {}

    for row in rows:

        (
            field,
            payload,
            payload_hash,
            stored_processed,
            stored_hash,
            policy,
        ) = row

        reason = None

        if (
            stored_processed != processed
            or stored_hash != canonical_hash
        ):
            reason = "stale_canonical_version"

        elif fingerprint(payload) != payload_hash:
            reason = "payload_integrity_failure"

        elif policy != POLICY_VERSION:
            reason = "unsupported_compatibility_policy"

        if reason:
            rejected.append({
                "field": field,
                "reason": reason,
            })
            continue

        grouped.setdefault(field, []).append(
            (payload_hash, payload)
        )

    for field, values in grouped.items():

        hashes = {digest for digest, _ in values}

        if len(hashes) != 1:
            rejected.append({
                "field": field,
                "reason": "conflicting_enrichment",
            })
            continue

        try:
            value = json.loads(values[0][1])
        except (ValueError, TypeError):
            rejected.append({
                "field": field,
                "reason": "invalid_payload",
            })
            continue

        if not isinstance(value, dict):
            rejected.append({
                "field": field,
                "reason": "invalid_payload_type",
            })
            continue

        accepted[field] = value

    # Integrity or policy failures for the current version
    # must not silently permit another record for that field.
    for item in rejected:
        if item["reason"] != "stale_canonical_version":
            accepted.pop(item["field"], None)

    return accepted, rejected


class EnrichedReader:

    def __init__(
        self,
        canonical=CANONICAL,
        enrichment=ENRICHMENT,
    ):
        self.canonical = readonly(canonical)

        try:
            self.enrichment = readonly(enrichment)
        except Exception:
            self.canonical.close()
            raise

    def close(self):
        self.canonical.close()
        self.enrichment.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def get(self, sid):

        sid = str(sid)

        try:
            self.canonical.execute("BEGIN")
            self.enrichment.execute("BEGIN")

            row = self.canonical.execute(
                """SELECT processed,payload,conflict
                   FROM current WHERE sid=?""",
                (sid,),
            ).fetchone()

            if row is None:
                return None

            processed, payload, conflict = row
            original = json.loads(payload)

            if conflict:
                return None

            if original["diaSource"].get(
                "timeWithdrawnMjdTai", 0
            ):
                return None

            canonical_hash = fingerprint(payload)

            rows = self.enrichment.execute(
                """SELECT
                    field_name,
                    payload,
                    payload_sha256,
                    processed_mjd_tai,
                    canonical_payload_sha256,
                    compatibility_policy
                   FROM enrichment
                   WHERE dia_source_id=?""",
                (sid,),
            ).fetchall()

            accepted, rejected = resolve_enrichment(
                processed,
                canonical_hash,
                rows,
            )

            return {
                "diaSourceId": sid,
                "processed_mjd_tai": processed,
                "canonical_payload_sha256": canonical_hash,
                "original": original,
                "enrichment": accepted,
                "excluded_enrichment": rejected,
            }

        finally:
            self.enrichment.rollback()
            self.canonical.rollback()
