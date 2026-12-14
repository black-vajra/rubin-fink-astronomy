#!/usr/bin/env python3
"""GOES-19 optical-depth and cloud-phase analysis."""

import hashlib
from collections import Counter
from pathlib import Path

import numpy as np
from netCDF4 import Dataset
from pyproj import CRS, Transformer, Geod

VERSION = "0.1.0"
RADII = (5, 10, 25, 50, 100)


def statistics(values):
    if not len(values):
        return {
            "count": 0,
            "minimum": None,
            "median": None,
            "maximum": None,
        }

    return {
        "count": len(values),
        "minimum": float(values.min()),
        "median": float(np.median(values)),
        "maximum": float(values.max()),
    }


def analyze(path, latitude, longitude):
    path = Path(path)

    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()

    with Dataset(path) as ds:

        if "COD" in ds.variables:
            product, field = "CODF", "COD"
            good_flag = "good_quality_qf"

        elif "Phase" in ds.variables:
            product, field = "ACTPF", "Phase"
            good_flag = "overall_good_quality_qf"

        else:
            raise ValueError("Unsupported scientific product")

        projection = ds.variables["goes_imager_projection"]

        crs = CRS.from_cf({
            k: projection.getncattr(k)
            for k in projection.ncattrs()
        })

        height = float(projection.perspective_point_height)

        forward = Transformer.from_crs(
            "EPSG:4326", crs, always_xy=True
        )

        inverse = Transformer.from_crs(
            crs, "EPSG:4326", always_xy=True
        )

        tx, ty = forward.transform(longitude, latitude)

        x = np.asarray(ds.variables["x"][:], dtype=float)
        y = np.asarray(ds.variables["y"][:], dtype=float)

        col = int(np.argmin(abs(x - tx/height)))
        row = int(np.argmin(abs(y - ty/height)))

        r0, r1 = max(0, row-100), min(len(y), row+101)
        c0, c1 = max(0, col-100), min(len(x), col+101)

        xx, yy = np.meshgrid(
            x[c0:c1]*height,
            y[r0:r1]*height
        )

        lon, lat = inverse.transform(xx, yy)

        geod = Geod(ellps="WGS84")

        _, _, distance = geod.inv(
            np.full(lon.shape, longitude),
            np.full(lat.shape, latitude),
            lon, lat
        )

        if not np.isfinite(distance).all():
            raise ValueError("Invalid regional geolocation")

        edges = np.concatenate([
            distance[0, :], distance[-1, :],
            distance[:, 0], distance[:, -1]
        ])

        if edges.min() <= max(RADII)*1000:
            raise ValueError("Regional extraction incomplete")

        variable = ds.variables[field]
        quality = ds.variables["DQF"]

        values = np.ma.asarray(
            variable[r0:r1, c0:c1]
        ).astype(float).filled(np.nan)

        dqf = np.ma.asarray(
            quality[r0:r1, c0:c1]
        ).astype(np.int32).filled(-1)

        flags = [
            (int(m), int(v), str(n))
            for m, v, n in zip(
                quality.flag_masks,
                quality.flag_values,
                quality.flag_meanings.split()
            )
        ]

        quality_mask, quality_value = [
            (m, v) for m, v, n in flags
            if n == good_flag
        ][0]

        valid = np.isfinite(values) & (dqf >= 0)

        good = valid & (
            (dqf & quality_mask) == quality_value
        )

        degraded = valid & ~good

        def decode(code):
            if code < 0:
                return ["missing_quality_flag"]

            return [
                name for mask, value, name in flags
                if (code & mask) == value
            ]

        if product == "ACTPF":
            meanings = dict(zip(
                map(int, variable.flag_values),
                variable.flag_meanings.split()
            ))

        def summarize(selection):
            selected = values[selection]

            result = {
                "count": int(selection.sum()),
                "decoded_flag_counts": dict(sorted(
                    Counter(
                        flag
                        for code in dqf[selection]
                        for flag in decode(int(code))
                    ).items()
                ))
            }

            if product == "CODF":
                result["optical_depth"] = statistics(selected)

            else:
                result["phase_counts"] = dict(sorted(
                    Counter(
                        meanings[int(v)] for v in selected
                    ).items()
                ))

            return result

        regions = []

        for radius in RADII:
            region = distance <= radius*1000

            total = int(region.sum())
            good_count = int((region & good).sum())
            degraded_count = int((region & degraded).sum())

            regions.append({
                "radius_km": radius,
                "total_pixels": total,
                "valid_retrievals": int((region & valid).sum()),
                "missing_retrievals": int((region & ~valid).sum()),
                "good_retrievals": good_count,
                "degraded_retrievals": degraded_count,
                "native_dqf_counts": {
                    str(k): v for k, v in sorted(
                        Counter(dqf[region].tolist()).items()
                    )
                },
                "good": summarize(region & good),
                "degraded": summarize(region & degraded),
            })

        cr, cc = row-r0, col-c0
        value = values[cr, cc]
        code = int(dqf[cr, cc])

        central = {
            "row": row,
            "column": col,
            "latitude": float(lat[cr, cc]),
            "longitude": float(lon[cr, cc]),
            "separation_m": float(distance[cr, cc]),
            "dqf": code,
            "decoded_quality": decode(code),
            "quality_state": (
                "good" if good[cr, cc]
                else "degraded" if degraded[cr, cc]
                else "unavailable"
            ),
        }

        if product == "CODF":
            central["optical_depth"] = (
                float(value) if np.isfinite(value) else None
            )

        else:
            central["phase"] = (
                meanings[int(value)]
                if np.isfinite(value) else None
            )

        result = {
            "schema_version": 1,
            "analysis_version": VERSION,
            "product": "ABI-L2-" + product,
            "source_file": path.name,
            "source_sha256": digest,
            "satellite": ds.platform_ID,
            "start_utc": ds.time_coverage_start,
            "end_utc": ds.time_coverage_end,
            "target_latitude": latitude,
            "target_longitude": longitude,
            "central_pixel": central,
            "regions": regions,
            "quality_flag_definitions": [
                {"mask": m, "value": v, "meaning": n}
                for m, v, n in flags
            ],
            "scientific_limitations": [
                "Cloud parallax not corrected",
                "Regional statistics use pixel counts",
                "Good and degraded retrievals kept separate",
            ],
        }

        if product == "CODF":
            wavelength = ds.variables["cod_product_wavelength"]

            result["reference_wavelength"] = float(
                wavelength[...]
            )

            result["reference_wavelength_unit"] = wavelength.units

        return result
