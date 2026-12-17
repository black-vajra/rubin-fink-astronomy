#!/usr/bin/env python3
"""Lossless regional GOES scientific evidence extraction."""

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path

import netCDF4
import numpy as np
from pyproj import CRS, Transformer, Geod

from site_reference import LATITUDE, LONGITUDE

VERSION = "0.1.1"
RADIUS_KM = 250

PRODUCTS = {
    "ACMF": ("ACM", "BCM", "DQF"),
    "ACHAF": ("HT", "DQF"),
    "CODF": ("COD", "DQF", "cod_product_wavelength"),
    "ACTPF": ("Phase", "DQF"),
}


def fingerprint(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def attributes(variable):
    result = {}
    for key in variable.ncattrs():
        value = variable.getncattr(key)
        if isinstance(value, np.ndarray):
            value = value.tolist()
        elif isinstance(value, np.generic):
            value = value.item()
        result[key] = value
    return result


def extract(source, destination, product):
    arrays = {}
    digest = fingerprint(source)

    with netCDF4.Dataset(source) as ds:
        projection = ds["goes_imager_projection"]
        cf = attributes(projection)
        height = float(cf["perspective_point_height"])

        crs = CRS.from_cf(cf)

        forward = Transformer.from_crs(
            "EPSG:4326", crs, always_xy=True
        )
        inverse = Transformer.from_crs(
            crs, "EPSG:4326", always_xy=True
        )

        px, py = forward.transform(LONGITUDE, LATITUDE)

        x = np.asarray(ds["x"][:], dtype=float)
        y = np.asarray(ds["y"][:], dtype=float)

        ix = int(np.argmin(abs(x - px / height)))
        iy = int(np.argmin(abs(y - py / height)))

        geod = Geod(ellps="WGS84")

        half = 110 if product != "ACHAF" else 32

        while True:
            x0, x1 = max(0, ix-half), min(len(x), ix+half+1)
            y0, y1 = max(0, iy-half), min(len(y), iy+half+1)

            xx, yy = np.meshgrid(
                x[x0:x1] * height,
                y[y0:y1] * height
            )

            lon, lat = inverse.transform(xx, yy)

            _, _, distance = geod.inv(
                np.full(lon.shape, LONGITUDE),
                np.full(lat.shape, LATITUDE),
                lon, lat
            )

            edges = np.concatenate([
                distance[0], distance[-1],
                distance[:, 0], distance[:, -1]
            ])

            if np.isfinite(edges).all() and edges.min() > RADIUS_KM*1000:
                break

            half *= 2

            if half > 1000:
                raise ValueError("Regional coverage unavailable")

        fields = (
            "x", "y", "goes_imager_projection",
            *PRODUCTS[product]
        )

        metadata = {
            "schema_version": 2,
            "archive_version": VERSION,
            "product": product,
            "source_file": source.name,
            "source_sha256": digest,
            "source_bytes": source.stat().st_size,
            "satellite": ds.platform_ID,
            "start_utc": ds.time_coverage_start,
            "end_utc": ds.time_coverage_end,
            "target_latitude": LATITUDE,
            "target_longitude": LONGITUDE,
            "minimum_radius_km": RADIUS_KM,
            "native_bounds": [y0, y1, x0, x1],
            "variables": {},
        }

        for name in fields:
            var = ds[name]

            metadata["variables"][name] = {
                "dimensions": list(var.dimensions),
                "dtype": str(var.dtype),
                "attributes": attributes(var),
                "attribute_dtypes": {
                    key: str(np.asarray(var.getncattr(key)).dtype)
                    for key in var.ncattrs()
                    if np.asarray(var.getncattr(key)).dtype.kind in "biufc"
                },
            }

            # Preserve original packed values without resampling.
            var.set_auto_maskandscale(False)

            slices = tuple(
                slice(y0, y1) if dim == "y" else
                slice(x0, x1) if dim == "x" else
                slice(None)
                for dim in var.dimensions
            )

            arrays[name] = np.asarray(
                var[slices] if slices else var[...]
            )

    arrays["metadata"] = np.array(json.dumps(metadata))

    destination.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(
        dir=destination.parent, suffix=".npz", delete=False
    ) as f:
        temporary = Path(f.name)

    try:
        np.savez_compressed(temporary, **arrays)

        with np.load(temporary, allow_pickle=False) as archive:
            for name, original in arrays.items():
                restored = archive[name]

                if original.dtype != restored.dtype:
                    raise ValueError("Archive dtype mismatch")

                if original.shape != restored.shape:
                    raise ValueError("Archive shape mismatch")

                if original.tobytes() != restored.tobytes():
                    raise ValueError("Archive value mismatch")

        temporary.chmod(0o660)
        temporary.chmod(0o660)
        os.link(temporary, destination)

    finally:
        temporary.unlink(missing_ok=True)

    print("Product:", product)
    print("Original bytes:", source.stat().st_size)
    print("Archive bytes:", destination.stat().st_size)
    print("Archive SHA256:", fingerprint(destination))
    print("Native regional values: EXACT")
    print("Original dataset: RETAINED")
    print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("product", choices=PRODUCTS)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    extract(args.source, args.destination, args.product)
