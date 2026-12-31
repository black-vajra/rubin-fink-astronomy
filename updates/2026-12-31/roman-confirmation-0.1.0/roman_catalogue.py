"""Verified Roman catalogue extraction at fixed ICRS positions."""

import hashlib
import math

from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import astropy.units as u
from astropy.coordinates import SkyCoord


FIELDS = [
    "label", "flagged_spatial_id", "ra", "dec",
    "ra_centroid_err", "dec_centroid_err",
    "psf_flux", "psf_flux_err",
    "kron_abmag", "kron_abmag_err",
    "is_extended", "warning_flags",
    "image_flags", "image_flags2", "psf_flags"
]


def search_catalogue(path, receipt, ra, dec, radius_arcsec=1.0):
    path = Path(path)

    if (
        not math.isfinite(ra) or not math.isfinite(dec)
        or not 0 <= ra < 360 or not -90 <= dec <= 90
        or not 0 < radius_arcsec <= 10
    ):
        raise ValueError("Invalid catalogue search coordinates or radius")

    if receipt.get("status") != "ACQUIRED":
        raise ValueError("Catalogue not successfully acquired")

    if path.name != receipt["product"]["filename"]:
        raise ValueError("Catalogue identity mismatch")

    if path.stat().st_size != receipt["expected_bytes"]:
        raise ValueError("Catalogue size mismatch")

    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()

    if digest != receipt["sha256"]:
        raise ValueError("Catalogue fingerprint mismatch")

    parquet = pq.ParquetFile(path)

    if parquet.metadata.num_rows > 1_000_000:
        raise ValueError("Catalogue exceeds row budget")

    uncompressed = sum(
        parquet.metadata.row_group(i).total_byte_size
        for i in range(parquet.metadata.num_row_groups)
    )

    if uncompressed > 512 * 1024 * 1024:
        raise ValueError("Catalogue exceeds decoding budget")

    table = parquet.read(columns=FIELDS)

    ras = np.array(table["ra"].to_pylist(), dtype=float)
    decs = np.array(table["dec"].to_pylist(), dtype=float)

    valid = (
        np.isfinite(ras) & np.isfinite(decs)
        & (ras >= 0) & (ras < 360)
        & (decs >= -90) & (decs <= 90)
    )

    indices = np.flatnonzero(valid)

    target = SkyCoord(
        ra=ra*u.deg, dec=dec*u.deg, frame="icrs"
    )

    sources = SkyCoord(
        ra=ras[valid]*u.deg,
        dec=decs[valid]*u.deg,
        frame="icrs"
    )

    separations = target.separation(sources).arcsec

    matches = []

    for index in np.argsort(separations):
        distance = float(separations[index])

        if distance > radius_arcsec:
            break

        row_index = int(indices[index])
        record = {}

        for field in FIELDS:
            value = table[field][row_index].as_py()
            if isinstance(value, float) and not math.isfinite(value):
                value = None
            record[field] = value

        record["separation_arcsec"] = distance
        matches.append(record)

    return {
        "catalogue_sha256": digest,
        "catalogue_rows": len(table),
        "valid_positions": int(valid.sum()),
        "target_ra_deg": ra,
        "target_dec_deg": dec,
        "radius_arcsec": radius_arcsec,
        "nearest_separation_arcsec": (
            float(min(separations)) if len(separations) else None
        ),
        "matching_rows": len(matches),
        "matches": matches[:20],
        "physical_association_established": False
    }
