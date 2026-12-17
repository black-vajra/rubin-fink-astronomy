#!/usr/bin/env python3
"""Reconstruct scientific analyses from regional GOES archives."""

import argparse
import json
import tempfile
from pathlib import Path

import netCDF4
import numpy as np

import goes_cloud
import goes_cloud_height
import goes_microphysics

ANALYZERS = {
    "ACMF": goes_cloud,
    "ACHAF": goes_cloud_height,
    "CODF": goes_microphysics,
    "ACTPF": goes_microphysics,
}


def reproduce(archive_path, expected_path):

    with np.load(archive_path, allow_pickle=False) as archive:

        meta = json.loads(archive["metadata"].item())
        expected = json.loads(expected_path.read_text())

        if meta["source_sha256"] != expected["source_sha256"]:
            raise ValueError("Original source fingerprint mismatch")

        with tempfile.TemporaryDirectory() as tmp:

            reconstructed = Path(tmp) / meta["source_file"]

            with netCDF4.Dataset(
                reconstructed, "w", format="NETCDF4"
            ) as ds:

                ds.platform_ID = meta["satellite"]
                ds.time_coverage_start = meta["start_utc"]
                ds.time_coverage_end = meta["end_utc"]

                dimensions = {}

                for name, info in meta["variables"].items():
                    values = archive[name]

                    for dim, size in zip(
                        info["dimensions"], values.shape
                    ):
                        if dim in dimensions:
                            if dimensions[dim] != size:
                                raise ValueError("Dimension mismatch")
                        else:
                            dimensions[dim] = size

                for name, length in dimensions.items():
                    ds.createDimension(name, length)

                for name, info in meta["variables"].items():

                    values = archive[name]
                    attrs = dict(info["attributes"])

                    for key, dtype in info["attribute_dtypes"].items():
                        native = np.asarray(attrs[key], dtype=dtype)
                        attrs[key] = native[()] if native.ndim == 0 else native
                    fill = attrs.pop("_FillValue", None)

                    options = (
                        {"fill_value": fill}
                        if fill is not None else {}
                    )

                    var = ds.createVariable(
                        name,
                        values.dtype,
                        tuple(info["dimensions"]),
                        **options
                    )

                    var.setncatts(attrs)
                    var.set_auto_maskandscale(False)
                    var[...] = values

            observed = ANALYZERS[meta["product"]].analyze(
                reconstructed,
                meta["target_latitude"],
                meta["target_longitude"],
            )

        y0, y1, x0, x1 = meta["native_bounds"]

        observed["central_pixel"]["row"] += y0
        observed["central_pixel"]["column"] += x0

        # The reconstructed file is intentionally not identical
        # to the original full-disk NetCDF container.
        observed["source_sha256"] = meta["source_sha256"]

        differences = [
            key for key, value in observed.items()
            if key not in expected or value != expected[key]
        ]

        print("Product:", meta["product"])
        print("Compared scientific sections:", len(observed))
        print("Differing sections:", differences)

        for key in differences:
            print("Section:", key)
            print("ORIGINAL:", expected.get(key))
            print("RECONSTRUCTED:", observed.get(key))

        if differences:
            raise ValueError("Scientific equivalence failed")

        print("Regional scientific reproduction: PASS")
        print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("expected", type=Path)
    args = parser.parse_args()

    reproduce(args.archive, args.expected)
