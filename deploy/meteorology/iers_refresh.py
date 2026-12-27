#!/usr/bin/env python3
"""Acquire, validate and retain IERS Earth orientation calibration."""

import hashlib
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from astropy.time import Time
from astropy.utils import iers
from astropy.utils.data import download_file

ROOT = Path("/srv/research/data/rubin/meteorology/calibration/iers")
SOURCE = "https://datacenter.iers.org/data/9/finals2000A.all"
MAX_AGE_DAYS = 30.0


def main():
    if not os.path.ismount("/srv/research"):
        raise RuntimeError("Research storage not mounted")

    ROOT.mkdir(parents=True, exist_ok=True)

    iers.conf.auto_max_age = MAX_AGE_DAYS
    iers.conf.remote_timeout = 45

    cached = download_file(SOURCE, cache="update", timeout=45)

    now = Time.now()
    generation = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        staging = Path(tmp) / generation
        staging.mkdir()

        raw = staging / "finals2000A.all"
        shutil.copyfile(cached, raw)

        with iers.conf.set_temp("auto_download", False):
            table = iers.IERS_Auto.read(file=str(raw))

            predictive_mjd = float(table.meta["predictive_mjd"])
            age = float(now.mjd - predictive_mjd)

            if not np.isfinite(age) or age > MAX_AGE_DAYS:
                raise RuntimeError("IERS predictions are stale")

            mjd = table["MJD"].to_value("d")

            if not mjd[0] <= now.mjd <= mjd[-1] - 1:
                raise RuntimeError("Insufficient calibration coverage")

            with iers.earth_orientation_table.set(table):
                correction = float(now.delta_ut1_utc)
                ut1 = now.ut1.iso

            if not np.isfinite(correction):
                raise RuntimeError("Invalid UT1 correction")

        digest = hashlib.sha256(raw.read_bytes()).hexdigest()

        metadata = {
            "status": "PASS",
            "source": SOURCE,
            "generation": generation,
            "validated_utc": now.utc.iso,
            "sha256": digest,
            "bytes": raw.stat().st_size,
            "predictive_mjd": predictive_mjd,
            "predictive_age_days": age,
            "maximum_age_days": MAX_AGE_DAYS,
            "coverage_end_mjd": float(mjd[-1]),
            "ut1_test": ut1,
            "ut1_utc_seconds": correction,
        }

        (staging / "metadata.json").write_text(
            json.dumps(metadata, indent=2) + "\n"
        )

        os.replace(staging, ROOT / generation)

        link = Path(tmp) / "current"
        link.symlink_to(generation)
        os.replace(link, ROOT / "current")

    print(json.dumps(metadata, indent=2))
    print("IERS CALIBRATION: PASS")


if __name__ == "__main__":
    main()
