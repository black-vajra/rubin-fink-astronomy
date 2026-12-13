#!/usr/bin/env python3
"""RUB-MET GOES ABI regional cloud analysis."""

import argparse
import hashlib
import json
from pathlib import Path

import netCDF4
import numpy as np
from pyproj import CRS, Transformer, Geod

VERSION = "0.1.0"
RADII = (5, 10, 25, 50, 100)


def analyze(path, lat, lon):
    path = Path(path)
    geod = Geod(ellps="WGS84")

    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()

    with netCDF4.Dataset(path, "r") as ds:
        projection = ds["goes_imager_projection"]
        cf = {
            k: projection.getncattr(k)
            for k in projection.ncattrs()
        }

        height = float(cf["perspective_point_height"])
        crs = CRS.from_cf(cf)

        forward = Transformer.from_crs(
            "EPSG:4326", crs, always_xy=True
        )
        inverse = Transformer.from_crs(
            crs, "EPSG:4326", always_xy=True
        )

        px, py = forward.transform(lon, lat)
        rlon, rlat = inverse.transform(px, py)
        _, _, error = geod.inv(lon, lat, rlon, rlat)

        if not np.isfinite(error) or error >= 1:
            raise ValueError("Projection validation failed")

        x = np.asarray(ds["x"][:], dtype=float)
        y = np.asarray(ds["y"][:], dtype=float)

        ix = int(np.argmin(abs(x - px / height)))
        iy = int(np.argmin(abs(y - py / height)))

        pixel_lon, pixel_lat = inverse.transform(
            x[ix] * height, y[iy] * height
        )

        _, _, separation = geod.inv(
            lon, lat, pixel_lon, pixel_lat
        )

        ys = slice(max(0, iy-100), min(len(y), iy+101))
        xs = slice(max(0, ix-100), min(len(x), ix+101))

        xx, yy = np.meshgrid(x[xs]*height, y[ys]*height)
        glon, glat = inverse.transform(xx, yy)

        _, _, distance = geod.inv(
            np.full(glon.shape, lon),
            np.full(glat.shape, lat),
            glon, glat
        )
        distance /= 1000

        acm = ds["ACM"]
        labels = acm.flag_meanings.split()

        if labels != [
            "clear", "probably_clear",
            "probably_cloudy", "cloudy"
        ] or list(acm.flag_values) != [0, 1, 2, 3]:
            raise ValueError("Unexpected ACM classification")

        classes = np.ma.filled(acm[ys, xs], 255)
        quality = np.ma.filled(ds["DQF"][ys, xs], 255)
        binary = np.ma.filled(ds["BCM"][ys, xs], 255)

        valid = np.isin(classes, [0, 1, 2, 3]) & (quality == 0)

        def scalar(v):
            return None if np.ma.is_masked(v) else int(v)

        result = {
            "schema_version": 1,
            "analysis_version": VERSION,
            "source_file": path.name,
            "source_sha256": digest,
            "satellite": ds.platform_ID,
            "start_utc": ds.time_coverage_start,
            "end_utc": ds.time_coverage_end,
            "target_latitude": lat,
            "target_longitude": lon,
            "projection_error_m": float(error),
            "central_pixel": {
                "row": iy,
                "column": ix,
                "latitude": pixel_lat,
                "longitude": pixel_lon,
                "separation_m": separation,
                "acm": scalar(acm[iy, ix]),
                "bcm": scalar(ds["BCM"][iy, ix]),
                "dqf": scalar(ds["DQF"][iy, ix]),
            },
            "fraction_method": "good_quality_pixel_count",
            "regions": []
        }

        for radius in RADII:
            region = np.isfinite(distance) & (distance <= radius)

            if (region[0, :].any() or region[-1, :].any()
                    or region[:, 0].any()
                    or region[:, -1].any()):
                raise ValueError("Extraction window too small")

            selected = region & valid
            total = int(region.sum())
            count = int(selected.sum())

            counts = {
                label: int((selected & (classes == code)).sum())
                for code, label in enumerate(labels)
            }

            cloudy = counts["cloudy"] + counts["probably_cloudy"]
            comparable = selected & np.isin(binary, [0, 1])

            disagreements = int((
                comparable & (binary != (classes >= 2))
            ).sum())

            result["regions"].append({
                "radius_km": radius,
                "total_pixels": total,
                "valid_pixels": count,
                "excluded_pixels": total - count,
                "degraded_pixels": int(
                    (region & (quality == 6)).sum()
                ),
                "classification_counts": counts,
                "valid_fraction": count / total if total else None,
                "cloud_fraction": cloudy / count if count else None,
                "comparable_pixels": int(comparable.sum()),
                "classification_disagreements": disagreements,
            })

        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--latitude", type=float, required=True)
    parser.add_argument("--longitude", type=float, required=True)
    args = parser.parse_args()

    print(json.dumps(
        analyze(args.dataset, args.latitude, args.longitude),
        indent=2, allow_nan=False
    ))
