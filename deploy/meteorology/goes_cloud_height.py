#!/usr/bin/env python3
"""RUB-MET GOES ABI cloud-top height analysis."""

import argparse
import hashlib
import json
from pathlib import Path

import netCDF4
import numpy as np
from pyproj import CRS, Transformer, Geod

VERSION = "0.2.0"
RADII = (5, 10, 25, 50, 100)


def fingerprint(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


from site_reference import ELEVATION_M


def analyze(path, lat, lon, summit=ELEVATION_M, margin=500.0):
    path = Path(path)
    geod = Geod(ellps="WGS84")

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

        ix = int(np.argmin(abs(x - px/height)))
        iy = int(np.argmin(abs(y - py/height)))

        plon, plat = inverse.transform(
            x[ix]*height, y[iy]*height
        )

        _, _, separation = geod.inv(
            lon, lat, plon, plat
        )

        ht = ds["HT"]
        dqf = ds["DQF"]

        if ht.units != "m":
            raise ValueError("Unexpected height units")

        if ht.standard_name != "geopotential_height_at_cloud_top":
            raise ValueError("Unexpected height reference")

        if dqf.flag_meanings.split() != [
            "good_quality_qf",
            "marginal_quality_qf",
            "retrieval_attempted_qf",
            "bad_quality_qf",
            "opaque_retrieval_qf"
        ]:
            raise ValueError("Unexpected DQF meanings")

        dqf.set_auto_maskandscale(False)

        central = ht[iy, ix]
        central_qf = int(dqf[iy, ix])

        central_height = (
            None if np.ma.is_masked(central)
            else float(central)
        )

        if central_height is not None:
            if not np.isfinite(central_height):
                central_height = None

        def relation(value):
            if value is None:
                return "unavailable"
            if value < summit-margin:
                return "below_comparison_band"
            if value > summit+margin:
                return "above_comparison_band"
            return "within_comparison_band"

        ys = slice(max(0, iy-25), min(len(y), iy+26))
        xs = slice(max(0, ix-25), min(len(x), ix+26))

        xx, yy = np.meshgrid(
            x[xs]*height, y[ys]*height
        )

        glon, glat = inverse.transform(xx, yy)

        _, _, distance = geod.inv(
            np.full(glon.shape, lon),
            np.full(glat.shape, lat),
            glon, glat
        )

        distance /= 1000

        heights = np.ma.filled(
            ht[ys, xs].astype(float), np.nan
        )

        quality = np.asarray(dqf[ys, xs])

        good = np.isfinite(heights) & (quality == 0)
        marginal = np.isfinite(heights) & (quality == 1)

        result = {
            "schema_version": 1,
            "analysis_version": VERSION,
            "source_file": path.name,
            "source_sha256": fingerprint(path),
            "satellite": ds.platform_ID,
            "start_utc": ds.time_coverage_start,
            "end_utc": ds.time_coverage_end,
            "target_latitude": lat,
            "target_longitude": lon,
            "summit_reference_m": summit,
            "comparison_margin_m": margin,
            "height_reference": "geopotential_height",
            "projection_error_m": float(error),
            "central_pixel": {
                "row": iy,
                "column": ix,
                "latitude": plat,
                "longitude": plon,
                "separation_m": separation,
                "cloud_top_m": central_height,
                "dqf": central_qf,
                "cloud_top_minus_summit_m": (
                    central_height-summit
                    if central_height is not None
                    and central_qf == 0
                    else None
                ),
                "summit_relation": (
                    relation(central_height)
                    if central_qf == 0
                    else "indeterminate_quality"
                )
            },
            "regions": []
        }

        for radius in RADII:
            region = (
                np.isfinite(distance) &
                (distance <= radius)
            )

            if (
                region[0, :].any()
                or region[-1, :].any()
                or region[:, 0].any()
                or region[:, -1].any()
            ):
                raise ValueError("Extraction window too small")

            values = heights[region & good]
            total = int(region.sum())
            count = len(values)

            result["regions"].append({
                "radius_km": radius,
                "total_pixels": total,
                "good_retrievals": count,
                "marginal_retrievals": int(
                    (region & marginal).sum()
                ),
                "good_height_fraction": (
                    count/total if total else None
                ),
                "native_dqf_counts": {
                    str(int(q)): int(
                        (region & (quality == q)).sum()
                    )
                    for q in np.unique(quality[region])
                },
                "minimum_cloud_top_m": (
                    float(values.min()) if count else None
                ),
                "median_cloud_top_m": (
                    float(np.median(values))
                    if count else None
                ),
                "maximum_cloud_top_m": (
                    float(values.max()) if count else None
                ),
                "below_comparison_band": int(
                    (values < summit-margin).sum()
                ),
                "within_comparison_band": int((
                    (values >= summit-margin)
                    & (values <= summit+margin)
                ).sum()),
                "above_comparison_band": int(
                    (values > summit+margin).sum()
                )
            })

        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument("dataset", type=Path)
    parser.add_argument("--latitude", type=float, required=True)
    parser.add_argument("--longitude", type=float, required=True)
    parser.add_argument("--summit", type=float, default=ELEVATION_M)
    parser.add_argument("--margin", type=float, default=500.0)

    args = parser.parse_args()

    print(json.dumps(
        analyze(
            args.dataset,
            args.latitude,
            args.longitude,
            args.summit,
            args.margin
        ),
        indent=2,
        allow_nan=False
    ))
