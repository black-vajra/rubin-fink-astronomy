"""Compact Rubin/Fink solar-system scientific records."""

import hashlib
import json
import math
import zlib
from datetime import timedelta
from astropy.time import Time

VERSION = "0.1.0"


def scalar_fields(record):
    result = {}

    for key, value in record.items():
        if isinstance(value, float) and not math.isfinite(value):
            result[key] = {"nonfinite": repr(value)}
        elif isinstance(value, (str, int, float, bool, type(None))):
            result[key] = value
        else:
            raise ValueError(f"Unexpected scientific field: {key}")

    return result


def compact(packet):

    d = packet["diaSource"]
    s = packet["ssSource"]

    sid = int(d["diaSourceId"])
    oid = int(d["ssObjectId"])

    if sid <= 0 or oid <= 0:
        raise ValueError("Invalid identifier")

    if int(s["diaSourceId"]) != sid:
        raise ValueError("Source identity mismatch")

    if int(s["ssObjectId"]) != oid:
        raise ValueError("Solar-system identity mismatch")

    if packet.get("diaSourceId") is not None:
        if int(packet["diaSourceId"]) != sid:
            raise ValueError("Packet identity mismatch")

    mjd = float(d["midpointMjdTai"])

    if not math.isfinite(mjd) or not 50000 < mjd < 100000:
        raise ValueError("Invalid observation timestamp")

    t = Time(mjd, format="mjd", scale="tai").utc
    t.precision = 6

    dt = t.to_datetime()
    evening = (dt - timedelta(hours=14)).date()
    following = evening + timedelta(days=1)

    night = (
        f"{evening.isoformat()}_{following.day:02d}"
        if dt.hour >= 22 or dt.hour < 14
        else None
    )

    data = {
        "schema_version": 1,
        "software_version": VERSION,
        "source_id": str(sid),
        "ss_object_id": str(oid),
        "visit": str(d["visit"]),
        "observation_utc": t.isot + "Z",
        "observing_night": night,
        "diaSource": scalar_fields(d),
        "ssSource": scalar_fields(s)
    }

    raw = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False
    ).encode()

    return (
        data,
        hashlib.sha256(raw).hexdigest(),
        zlib.compress(raw, 6)
    )
