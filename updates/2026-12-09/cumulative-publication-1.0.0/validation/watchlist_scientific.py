"""Validate scientific watchlist behavior using historical responses.

All simulated revisions are confined to the test workspace.
No network requests or operational writes are permitted.
"""

import copy
import csv
import hashlib
import json
import sys

from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from storage_policy import StorageRoot
from watchlist_storage import (
    publish_retrieval,
    read_retrieval,
)

work = Path(sys.argv[1])
coord = Path(sys.argv[2])
source = Path(sys.argv[3])

sys.path.insert(0, str(coord))

import cumulative as c

base = work / "scientific-fixture"
base.mkdir(mode=0o700)

cache = base / "watchlist-cache-v2"
cache.mkdir(mode=0o700)

expected = {
    "170653056044630027": 5,
    "171141216913588260": 8,
    "313774266976305153": 9,
    "313862200773574662": 433,
}

assert set(expected) == set(c.WATCH)


def storage(oid):

    return StorageRoot(cache / oid)


def selected(oid):

    return read_retrieval(storage(oid), oid)


def output(name):

    path = work / name
    path.mkdir(mode=0o700)

    return path


def digest(raw):

    return hashlib.sha256(raw).hexdigest()


print("=== IMPORT VERIFIED HISTORICAL RETRIEVALS ===")

original = {}

for oid, count in expected.items():

    (cache / oid).mkdir(mode=0o700)

    metadata = json.loads(
        (source / f"{oid}.json").read_bytes()
    )

    raw = (
        source / f"{oid}-response.json"
    ).read_bytes()

    publish_retrieval(
        storage(oid),
        oid,
        "historical-baseline",
        metadata,
        raw,
        expected_current=None,
        provenance={"validation": "AN23E3S"},
    )

    original[oid] = selected(oid)

    assert len(original[oid]["rows"]) == count

    assert original[oid]["raw"] == raw

print("PASS: All 455 historical rows imported")


print()
print("=== OFFLINE HISTORICAL PHOTOMETRY ===")

offline_output = output("offline-historical")

with patch.object(
    c,
    "urlopen",
    side_effect=AssertionError("Unexpected network request"),
) as request:

    reports = c.refresh_watchlist(
        base,
        offline_output,
        offline=True,
    )

assert request.call_count == 0

exported = 0

for report in reports:

    oid = report["object_id"]
    baseline = original[oid]

    assert report["status"] == "offline_not_requested"

    assert (
        report["retained_retrieval"]
        == baseline["pointer"]
    )

    assert (
        report["retained_response_sha256"]
        == digest(baseline["raw"])
    )

    assert (
        report["quality_checked_photometry"]
        ["retained_success_utc"]
        == baseline["metadata"]["retrieved_utc"]
    )

    retained_path = (
        offline_output / "watchlist" /
        f"{oid}-retained-response.json"
    )

    assert retained_path.read_bytes() == baseline["raw"]

    csv_path = (
        offline_output / "watchlist" /
        f"{oid}-photometry.csv"
    )

    with csv_path.open(newline="") as stream:
        photometry = list(csv.DictReader(stream))

    eligible = [
        row for row in baseline["rows"]
        if c.number(row.get("r:midpointMjdTai"))
        is not None
    ]

    assert len(photometry) == len(eligible)

    assert [
        row["source_id"] for row in photometry
    ] == [
        str(row.get("r:diaSourceId", ""))
        for row in eligible
    ]

    exported += len(photometry)

    print(
        "PASS:", oid,
        "retrieved:", len(baseline["rows"]),
        "exported:", len(photometry),
    )

print("Total exported photometry rows:", exported)


print()
print("=== CONSTRUCT CONTROLLED SOURCE CHANGES ===")

target = "313862200773574662"

revised = copy.deepcopy(
    original[target]["rows"]
)

removed = revised.pop()

removed_id = c.identity(
    removed["r:diaSourceId"], True
)

changed = revised[0]

changed_id = c.identity(
    changed["r:diaSourceId"], True
)

# A test-only flux revision, not an actual observation.
old_flux = c.number(changed.get("r:psfFlux"))

changed["r:psfFlux"] = (
    old_flux + 1.0
    if old_flux is not None else 1.0
)

added = copy.deepcopy(revised[1])

existing_ids = {
    int(c.identity(row["r:diaSourceId"], True))
    for row in original[target]["rows"]
}

new_id = str(max(existing_ids) + 1)

added["r:diaSourceId"] = new_id

revised.append(added)

responses = {
    oid: record["raw"]
    for oid, record in original.items()
}

responses[target] = json.dumps(
    revised,
    allow_nan=False,
).encode()

print("Synthetic removed source:", removed_id)
print("Synthetic revised source:", changed_id)
print("Synthetic added source:", new_id)


class Response:

    def __init__(self, raw):
        self.raw = raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size):
        return self.raw[:size]


def simulated_response(request, timeout):

    query = json.loads(request.data)

    return Response(
        responses[query["diaObjectId"]]
    )


print()
print("=== EXECUTE SIMULATED SUCCESSFUL REFRESH ===")

with patch.object(
    c,
    "urlopen",
    side_effect=simulated_response,
) as request:

    refreshed = c.refresh_watchlist(
        base,
        output("revised-scientific"),
    )

assert request.call_count == len(expected)

for report in refreshed:

    oid = report["object_id"]

    assert report["status"] == "success", report

    if oid == target:

        assert report["added_ids"] == [new_id]
        assert report["removed_ids"] == [removed_id]
        assert report["revised_ids"] == [changed_id]

    else:

        assert report["added_ids"] == []
        assert report["removed_ids"] == []
        assert report["revised_ids"] == []

    current = selected(oid)

    assert current["raw"] == responses[oid]

    assert (
        current["pointer"]
        != original[oid]["pointer"]
    )

    assert (
        cache / oid / "historical-baseline" /
        "response.json"
    ).read_bytes() == original[oid]["raw"]

    assert (
        report["retained_retrieval"]
        == current["pointer"]
    )

    assert (
        report["quality_checked_photometry"]
        ["retained_success_utc"]
        == current["metadata"]["retrieved_utc"]
    )

print("PASS: Source addition correctly detected")
print("PASS: Source removal correctly detected")
print("PASS: Source revision correctly detected")
print("PASS: Unchanged sources remained unchanged")
print("PASS: Historical retrievals preserved")


print()
print("=== EXERCISE FAILED REFRESH WITH NONEMPTY CACHE ===")

old_epoch = (
    datetime.now(timezone.utc) - timedelta(hours=2)
).isoformat()

for oid in expected:

    current = selected(oid)

    metadata = dict(current["metadata"])

    metadata["retrieved_utc"] = old_epoch

    publish_retrieval(
        storage(oid),
        oid,
        "stale-test-retrieval",
        metadata,
        current["raw"],
        expected_current=(
            current["pointer"]["generation"]
        ),
        provenance={"synthetic_test": True},
    )

previous = {
    oid: selected(oid)
    for oid in expected
}

failed_output = output("failed-nonempty")

with patch.object(
    c,
    "urlopen",
    side_effect=OSError("Injected HTTP failure"),
) as request:

    failed = c.refresh_watchlist(
        base,
        failed_output,
    )

assert request.call_count == len(expected)

for report in failed:

    oid = report["object_id"]

    assert report["status"] == "failed"

    assert selected(oid)["pointer"] == (
        previous[oid]["pointer"]
    )

    assert (
        report["quality_checked_photometry"]
        ["retained_success_utc"]
        == old_epoch
    )

    assert (
        failed_output / "watchlist" /
        f"{oid}-retained-response.json"
    ).read_bytes() == previous[oid]["raw"]

print("PASS: Failed refresh preserved nonempty retrievals")
print("PASS: Retained photometry provenance remains correct")
print("PASS: Nonempty scientific watchlist validation")
