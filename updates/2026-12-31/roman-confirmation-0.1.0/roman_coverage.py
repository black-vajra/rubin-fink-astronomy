"""Nominal spherical footprint validation for Roman WFI."""

import math
import numpy as np


def vector(ra, dec):
    ra, dec = np.radians([ra, dec])
    return np.array([
        np.cos(dec) * np.cos(ra),
        np.cos(dec) * np.sin(ra),
        np.sin(dec)
    ])


def classify_polygon(region, ra, dec):
    """Classify a coordinate against a convex ICRS polygon."""

    if not (
        math.isfinite(ra) and math.isfinite(dec)
        and 0 <= ra < 360 and -90 <= dec <= 90
    ):
        return "INVALID_COORDINATE"

    if not isinstance(region, str):
        return "UNAVAILABLE"

    fields = region.split()

    if fields[:2] != ["POLYGON", "ICRS"]:
        return "UNSUPPORTED"

    try:
        coords = np.array(
            list(map(float, fields[2:]))
        ).reshape(-1, 2)
    except ValueError:
        return "INVALID"

    if len(coords) < 3 or not np.isfinite(coords).all():
        return "INVALID"

    if (
        np.any(coords[:, 0] < 0)
        or np.any(coords[:, 0] >= 360)
        or np.any(np.abs(coords[:, 1]) > 90)
    ):
        return "INVALID"

    vertices = np.array([
        vector(x, y) for x, y in coords
    ])

    center = vertices.mean(axis=0)
    norm = np.linalg.norm(center)

    if norm < 1e-14:
        return "DEGENERATE"

    center /= norm

    if np.min(vertices @ center) <= 0:
        return "UNSUPPORTED"

    normals = np.cross(
        vertices, np.roll(vertices, -1, axis=0)
    )

    lengths = np.linalg.norm(normals, axis=1)

    if np.any(lengths < 1e-14):
        return "DEGENERATE"

    normals /= lengths[:, None]
    orientation = normals @ center

    if np.any(np.abs(orientation) < 1e-12):
        return "UNSUPPORTED"

    oriented = normals * np.sign(orientation)[:, None]

    if np.min(oriented @ vertices.T) < -1e-10:
        return "NONCONVEX"

    distances = oriented @ vector(ra, dec)

    if np.min(distances) < -1e-10:
        return "OUTSIDE"

    if np.min(distances) < 1e-10:
        return "BOUNDARY"

    return "INSIDE"


def assess_response(payload, ra, dec, limit):
    rows = payload.get("results")

    if not isinstance(rows, list):
        raise ValueError("Roman response lacks a result list")

    total = payload.get("totalResults")

    records = []

    for row in rows:
        records.append({
            "archive_id": str(row.get("ArchiveFileID")),
            "dataset": row.get("fileSetName"),
            "filter": row.get("optical_element"),
            "footprint_status": classify_polygon(
                row.get("s_region"), ra, dec
            )
        })

    inside = sum(
        r["footprint_status"] == "INSIDE"
        for r in records
    )

    return {
        "returned_records": len(rows),
        "provider_total": total,
        "total_known": isinstance(total, int) and total >= 0,
        "query_limit_reached": len(rows) >= limit,
        "confirmed_nominal_containment": inside,
        "records": records,
        "science_detection_established": False
    }
