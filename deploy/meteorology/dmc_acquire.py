#!/usr/bin/env python3
"""Preserve DMC El Tololo monthly meteorological observations."""

import argparse
import hashlib
import json
import os
import re
import ssl
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path("/srv/research/data/rubin/meteorology/dmc/raw")
CONFIG = Path.home() / ".config/rubin-meteorology"
STATION = "300034"


def validate(raw):
    data = json.loads(raw)

    if data["timezone"] != "UTC":
        raise ValueError("Unexpected provider time scale")

    station = data["datosEstaciones"]["estacion"]

    if str(station["codigoNacional"]) != STATION:
        raise ValueError("Unexpected station")

    rows = data["datosEstaciones"]["datos"]
    times = [r["momento"] for r in rows]

    if not times or len(times) != len(set(times)):
        raise ValueError("Missing or duplicate observations")

    for timestamp in times:
        datetime.fromisoformat(timestamp)

    return times


def summarize(raw, path):
    times = validate(raw)
    digest = hashlib.sha256(raw).hexdigest()

    print("Station:", STATION)
    print("Observations:", len(times))
    print("Earliest UTC:", min(times))
    print("Latest UTC:", max(times))
    print("SHA256:", digest)
    print("Evidence:", path)


def acquire(month):
    if not os.path.ismount("/srv/research"):
        raise RuntimeError("Research storage is not mounted")

    if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month):
        raise ValueError("Expected YYYY-MM")

    credentials = {
        "usuario": (CONFIG / "dmc.user").read_text().strip(),
        "token": (CONFIG / "dmc.token").read_text().strip(),
    }

    if not all(credentials.values()):
        raise RuntimeError("DMC credentials missing")

    year, number = month.split("-")

    url = (
        "https://climatologia.meteochile.gob.cl/application/"
        f"servicios/getDatosRecientesEma/{STATION}/{year}/{number}?"
        + urllib.parse.urlencode(credentials)
    )

    try:
        with urllib.request.urlopen(
            url, timeout=90, context=ssl.create_default_context()
        ) as response:
            raw = response.read()
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"DMC HTTP {error.code}") from None
    except urllib.error.URLError:
        raise RuntimeError("DMC connection failed") from None

    validate(raw)

    digest = hashlib.sha256(raw).hexdigest()
    ROOT.mkdir(parents=True, exist_ok=True)
    target = ROOT / f"dmc-{STATION}-{month}-{digest}.json"

    if target.exists():
        if target.read_bytes() != raw:
            raise RuntimeError("Existing evidence mismatch")
    else:
        with target.open("xb") as f:
            f.write(raw)

    summarize(raw, target)


if __name__ == "__main__":
    os.umask(0o007)

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--month",
        default=datetime.now(timezone.utc).strftime("%Y-%m"),
    )
    parser.add_argument("--validate", type=Path)
    args = parser.parse_args()

    if args.validate:
        raw = args.validate.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()

        if not args.validate.stem.endswith(digest):
            raise ValueError("Evidence fingerprint mismatch")

        summarize(raw, args.validate)
    else:
        acquire(args.month)

    print("DMC ACQUISITION: PASS")
