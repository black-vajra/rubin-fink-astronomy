#!/usr/bin/env python3
"""Resumable nightly GOES-19 acquisition using immutable hourly inventories."""

import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

UTC = timezone.utc
ROOT = Path("/srv/research/data/rubin/meteorology/nights")
BASE = "https://noaa-goes19.s3.amazonaws.com/"
HERE = Path(__file__).resolve().parent

PRODUCTS = {
    "ABI-L2-ACMF": "goes19",
    "ABI-L2-ACHAF": "goes19-height",
    "ABI-L2-CODF": "goes19-codf",
    "ABI-L2-ACTPF": "goes19-actpf",
}

NS = {"s": "http://s3.amazonaws.com/doc/2006-03-01/"}
PATTERN = re.compile(r"_(G19)_(s\d+)_(e\d+)_c\d+\.nc$")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def utc(value):
    return value.isoformat()


def write_atomic(path, data):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def inventory(product, hour, directory):
    previous = list(directory.glob(product + "-*.json"))

    if previous:
        if len(previous) != 1:
            raise ValueError("Ambiguous hourly inventory")

        path = previous[0]
        data = path.read_bytes()
        if not path.stem.endswith(digest(data)):
            raise ValueError("Inventory fingerprint mismatch")
        return path, json.loads(data)

    prefix = f"{product}/{hour:%Y/%j/%H}/"
    query = urllib.parse.urlencode({
        "list-type": 2,
        "prefix": prefix,
    })

    with urllib.request.urlopen(BASE + "?" + query,
                               timeout=60) as response:
        root = ET.fromstring(response.read())

    if root.findtext("s:IsTruncated", namespaces=NS) == "true":
        raise ValueError("Unexpected paginated hourly inventory")

    objects = []
    slots = set()

    for item in root.findall("s:Contents", NS):
        key = item.findtext("s:Key", namespaces=NS)
        name = Path(key).name
        match = PATTERN.search(name)

        if not match:
            continue

        satellite, start, end = match.groups()
        slot = datetime.strptime(
            start[1:12], "%Y%j%H%M"
        ).replace(tzinfo=UTC)

        if slot in slots:
            raise ValueError("Duplicate scan slot")

        slots.add(slot)

        size = int(item.findtext("s:Size", namespaces=NS))

        objects.append({
            "key": key,
            "url": BASE + key,
            "filename": name,
            "bytes": size,
            "size": size,
            "etag": item.findtext("s:ETag", namespaces=NS),
            "last_modified": item.findtext(
                "s:LastModified", namespaces=NS),
            "satellite": satellite,
            "scan_start_native": start,
            "scan_end_native": end,
            "scan_start_minute_utc": utc(slot),
        })

    expected = {
        hour + timedelta(minutes=i)
        for i in range(0, 60, 10)
    }

    if slots != expected:
        raise ValueError(
            f"{product}: hourly coverage {len(slots)}/6"
        )

    manifest = {
        "schema_version": 1,
        "provider": "NOAA",
        "satellite": "GOES-19",
        "product": product,
        "source": BASE,
        "inventory_created_utc": utc(datetime.now(UTC)),
        "start_utc": utc(hour),
        "end_utc": utc(hour + timedelta(hours=1)),
        "window_start_utc": utc(hour),
        "window_end_utc": utc(hour + timedelta(hours=1)),
        "expected_scans": 6,
        "available_objects": 6,
        "matched_scans": 6,
        "total_bytes": sum(o["bytes"] for o in objects),
        "missing_slots": [],
        "duplicate_slots": {},
        "unexpected_slots": [],
        "inventory_failures": [],
        "objects": sorted(objects, key=lambda o: o["key"]),
    }

    data = json.dumps(
        manifest, indent=2, sort_keys=True
    ).encode()

    path = directory / f"{product}-{digest(data)}.json"
    write_atomic(path, data)
    return path, manifest


def process_hour(night, hour):
    directory = night / "inventories" / "hourly" / hour.strftime(
        "%Y%m%dT%H"
    )
    directory.mkdir(parents=True, exist_ok=True)

    receipt = directory / "completed.json"

    if receipt.exists():
        return

    inventories = {}
    reference = None

    for product in PRODUCTS:
        path, manifest = inventory(product, hour, directory)

        identities = {
            (o["satellite"], o["scan_start_native"],
             o["scan_end_native"])
            for o in manifest["objects"]
        }

        if reference is not None and identities != reference:
            raise ValueError("Cross-product scan mismatch")

        reference = identities
        inventories[product] = (path, manifest)

    for product, destination in PRODUCTS.items():
        base = night / destination
        path, manifest = inventories[product]

        subprocess.run([
            sys.executable, str(HERE / "goes_batch.py"),
            str(path),
            "--staging", str(base / "raw"),
            "--results", str(base / "results"),
        ], check=True)

        for obj in manifest["objects"]:
            name = obj["filename"]
            result = json.loads(
                (base / "results" / (name + ".json")).read_text()
            )

            if (result["source_key"] != obj["key"]
                or result["inventory_sha256"] != digest(path.read_bytes())
                or not (base / "raw" / name).is_file()):
                raise ValueError("Batch verification failed")

    write_atomic(receipt, json.dumps({
        "hour_utc": utc(hour),
        "datasets": 24,
        "completed_utc": utc(datetime.now(UTC)),
        "status": "PASS",
    }, indent=2).encode())

    print("COMPLETED:", utc(hour), flush=True)


def main():
    os.umask(0o007)

    if not os.path.ismount("/srv/research"):
        raise RuntimeError("Research storage unavailable")

    now = datetime.now(UTC)
    start = now.replace(hour=22, minute=0, second=0,
                        microsecond=0)

    if now < start:
        start -= timedelta(days=1)

    end = start + timedelta(hours=16)

    night = ROOT / (
        start.strftime("%Y-%m-%d") + "_" + end.strftime("%d")
    )

    failures = 0
    hour = start

    while hour < end:
        if hour + timedelta(hours=1, minutes=8) > now:
            break

        try:
            process_hour(night, hour)
        except Exception as error:
            failures += 1
            print("RETRY REQUIRED:", utc(hour), error, flush=True)

        hour += timedelta(hours=1)

    print("Night:", night, flush=True)
    print("Hourly failures:", failures, flush=True)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
