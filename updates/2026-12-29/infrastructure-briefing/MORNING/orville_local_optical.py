"""Independent, bounded optical validation for existing watchlist objects."""

import hashlib
import json
import sqlite3

from datetime import datetime, timezone
from pathlib import Path
from rubin_population import classify
from radio_review import eligible, stable


def sha(data):
    return hashlib.sha256(data).hexdigest()


def normalise_utc(value):
    if not isinstance(value, str):
        raise ValueError("UTC timestamp must be a string")

    if value.endswith("Z"):
        result = value
    elif value.endswith("+00:00"):
        result = value[:-6] + "Z"
    else:
        raise ValueError("Explicit UTC required")

    parsed = datetime.fromisoformat(result)

    if parsed.utcoffset().total_seconds() != 0:
        raise ValueError("Non-UTC observation timestamp")

    return result


def build_local(report, watch, output, generation):

    members = {
        str(m["sid"]): m
        for m in report["measurements"]
    }

    targets = sorted(watch)
    accepted, audit = [], []

    if members and targets:

        path = (
            Path.home() /
            "rubin-live/cumulative/measurements.sqlite3"
        ).resolve()

        db = sqlite3.connect(
            path.as_uri() + "?mode=ro",
            uri=True, timeout=15
        )

        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")

        lo = min(m["mjd_tai"] for m in members.values())
        hi = max(m["mjd_tai"] for m in members.values())

        marks = ",".join("?" for _ in targets)

        try:
            rows = db.execute(f"""
                SELECT sid, processed, hash, payload, mjd, conflict
                FROM current
                WHERE mjd BETWEEN ? AND ?
                AND CAST(json_extract(
                    payload, '$.diaSource.diaObjectId'
                ) AS TEXT) IN ({marks})
            """, (lo, hi, *targets))

            for sid, processed, dh, raw, mjd, conflict in rows:

                sid = str(sid)
                ref = members.get(sid)

                if ref is None:
                    continue

                src, state, _ = classify(raw, conflict)
                oid = str(src["diaObjectId"])

                ph = sha(raw.encode())

                fingerprints = (
                    str(src["diaSourceId"]) == sid
                    and oid in watch
                    and sha(json.dumps(
                        src, sort_keys=True
                    ).encode()) == dh
                    and dh == ref["detection_sha256"]
                    and ph == ref["payload_sha256"]
                    and processed == ref["processed_mjd_tai"]
                    and abs(float(src["midpointMjdTai"]) - mjd) <= 1e-9
                    and abs(float(ref["mjd_tai"]) - mjd) <= 1e-9
                )

                retained = db.execute("""
                    SELECT 1 FROM versions
                    WHERE sid=? AND processed=? AND hash=?
                """, (sid, processed, ph)).fetchone()

                links = db.execute("""
                    SELECT f.sha256
                    FROM origins o
                    LEFT JOIN files f
                      ON o.path=f.path AND o.file_sha=f.sha256
                    WHERE o.sid=? AND o.processed=? AND o.hash=?
                """, (sid, processed, ph)).fetchall()

                provenance = bool(
                    retained and links and
                    all(x[0] is not None for x in links)
                )

                row = {
                    "source_id": sid,
                    "object_id": oid,
                    "state": state,
                    "utc": normalise_utc(ref["observation_utc"]),
                    "band": src.get("band"),
                    "ra": src.get("ra"),
                    "dec": src.get("dec"),
                    "raErr": src.get("raErr"),
                    "decErr": src.get("decErr"),
                    "midpointMjdTai": src.get("midpointMjdTai"),
                    "database_provenance": provenance,
                    "detection_sha256": dh,
                    "payload_sha256": ph
                }

                usable = (
                    fingerprints
                    and ref["version_ok"] is True
                    and ref["provenance_ok"] is True
                    and state == "active"
                    and eligible(row)
                )

                audit.append({
                    **row,
                    "fingerprints_verified": fingerprints,
                    "eligible": usable
                })

                if usable:
                    accepted.append(row)

        finally:
            db.rollback()
            db.close()

    out = output / "orville-local-optical" / generation
    out.mkdir(parents=True, exist_ok=False)

    path = out / "local-optical-evidence.json"

    publication = report["context"]["cumulative_science"]["generation"]

    evidence = {
        "status": "PROVISIONAL_LOCAL_OPTICAL_EVIDENCE",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "candidate_generation": publication,
        "reference_membership_sha256": stable(report["measurements"]),
        "watchlist_count": len(watch),
        "eligible_count": len(accepted),
        "measurements": audit,
        "limitations": [
            "Official recurrence validation unavailable",
            "Existing watchlist objects only",
            "No new scientific referrals",
            "Metadata coverage screening only"
        ]
    }

    raw = json.dumps(
        evidence, indent=2, allow_nan=False
    ).encode() + b"\n"

    path.write_bytes(raw)

    return (
        {
            "candidate_generation": publication,
            "current_measurements": accepted
        },
        {
            "optical_evidence_mode": "PROVISIONAL_LOCAL_OPTICAL",
            "local_optical_evidence": path.relative_to(output).as_posix(),
            "local_optical_evidence_sha256": sha(raw),
            "local_eligible_count": len(accepted)
        }
    )
