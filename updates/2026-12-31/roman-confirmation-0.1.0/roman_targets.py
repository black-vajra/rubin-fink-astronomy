"""Independent Roman fixed-coordinate research request register."""

import hashlib
import json
import math
import re
import sqlite3
from datetime import datetime, timezone


ORIGINS = {"RUBIN", "RADIO_ASTRONOMY"}

PURPOSES = {
    "confirmation", "seti", "exoplanet", "microlensing",
    "outer_solar_system", "calibration"
}


def now():
    return datetime.now(timezone.utc).isoformat()


def connect(path):
    con = sqlite3.connect(path)

    version = con.execute("PRAGMA user_version").fetchone()[0]

    if version not in (0, 1):
        con.close()
        raise RuntimeError("Unsupported register version")

    if version == 0:
        existing = con.execute("""
            SELECT name FROM sqlite_master
            WHERE type='table' AND name NOT LIKE 'sqlite_%'
        """).fetchall()

        if existing:
            con.close()
            raise RuntimeError("Refusing unrelated database")

        with con:
            con.execute("""
                CREATE TABLE requests (
                    request_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    registered_utc TEXT NOT NULL,
                    status TEXT NOT NULL,
                    approved_utc TEXT
                )
            """)
            con.execute("PRAGMA user_version=1")

    return con


def register(con, request_id, origin, purpose, ra, dec, provenance):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", request_id):
        raise ValueError("Invalid request identifier")

    if origin not in ORIGINS or purpose not in PURPOSES:
        raise ValueError("Invalid origin or scientific purpose")

    if not (
        math.isfinite(ra) and math.isfinite(dec)
        and 0 <= ra < 360 and -90 <= dec <= 90
    ):
        raise ValueError("Invalid coordinates")

    if not isinstance(provenance, str) or not provenance.strip():
        raise ValueError("Provenance required")

    payload = json.dumps({
        "request_id": request_id,
        "origin": origin,
        "purpose": purpose,
        "target_type": "fixed_coordinate",
        "ra_deg": float(ra),
        "dec_deg": float(dec),
        "frame": "ICRS",
        "provenance": provenance
    }, sort_keys=True, allow_nan=False)

    digest = hashlib.sha256(payload.encode()).hexdigest()

    with con:
        con.execute("""
            INSERT OR IGNORE INTO requests
            VALUES (?, ?, ?, ?, 'PENDING_REVIEW', NULL)
        """, (request_id, payload, digest, now()))

        existing = con.execute("""
            SELECT payload, sha256, status FROM requests
            WHERE request_id=?
        """, (request_id,)).fetchone()

        if existing[:2] != (payload, digest):
            raise ValueError("Conflicting request identity")

    return existing[2]


def approve_query(con, request_id):
    with con:
        cursor = con.execute("""
            UPDATE requests
            SET status='APPROVED_QUERY', approved_utc=?
            WHERE request_id=? AND status='PENDING_REVIEW'
        """, (now(), request_id))

        if cursor.rowcount != 1:
            raise ValueError("Request unavailable for approval")


def approved_requests(con):
    results = []

    for payload, digest in con.execute("""
        SELECT payload, sha256 FROM requests
        WHERE status='APPROVED_QUERY'
        ORDER BY registered_utc, request_id
    """):
        actual = hashlib.sha256(payload.encode()).hexdigest()

        if actual != digest:
            raise RuntimeError("Request fingerprint mismatch")

        results.append(json.loads(payload))

    return results
