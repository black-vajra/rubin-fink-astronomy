"""Offline retained watchlist artifact acceptance."""

import csv
import json
import shutil
import sys

from pathlib import Path
from unittest.mock import patch

from watchlist_artifacts import (
    validate_watchlist_artifacts,
    WatchlistArtifactError,
)

from watchlist_storage import WatchlistStorageError
from generation_manifest import ManifestError

work = Path(sys.argv[1]).resolve()
coord = Path(sys.argv[2]).resolve()

sys.path.insert(0, str(coord))

import cumulative as c


def entries(root):
    return json.loads(
        (root / "report.json").read_bytes()
    )


def validate(root):
    return validate_watchlist_artifacts(
        root, entries(root)
    )


def reject(root, label):

    try:
        validate(root)

    except (
        WatchlistArtifactError,
        WatchlistStorageError,
        ManifestError,
        FileNotFoundError,
        ValueError,
    ) as exc:

        print("PASS:", label, "-", str(exc))

    else:
        raise AssertionError(
            "Invalid artifact accepted: " + label
        )


historical = (
    work / "historical/offline-historical/watchlist"
)

revised = (
    work / "historical/revised-scientific/watchlist"
)

failed = (
    work / "historical/failed-nonempty/watchlist"
)

expected = {
    "watchlist_entries": 4,
    "retained_retrievals": 4,
    "photometry_rows": 455,
}

assert validate(historical) == expected
assert validate(revised) == expected

print("PASS: All 455 historical photometry rows")
print("PASS: Revised retrieval independently verified")

reject(failed, "Failed refresh rejected")

base = work / "empty/base"
base.mkdir(mode=0o700)

offline = work / "empty/offline"
offline.mkdir(mode=0o700)

with patch.object(
    c,
    "urlopen",
    side_effect=AssertionError("Unexpected network request"),
) as request:

    c.refresh_watchlist(base, offline, offline=True)

    assert request.call_count == 0

assert validate(offline / "watchlist") == {
    "watchlist_entries": 4,
    "retained_retrievals": 0,
    "photometry_rows": 0,
}

print("PASS: Offline uninitialized cache")


class Response:

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size):
        return b"[]"


online = work / "empty/online"
online.mkdir(mode=0o700)

with patch.object(
    c,
    "urlopen",
    side_effect=lambda *a, **k: Response(),
) as request:

    c.refresh_watchlist(base, online)

    assert request.call_count == 4

empty_expected = {
    "watchlist_entries": 4,
    "retained_retrievals": 4,
    "photometry_rows": 0,
}

assert validate(online / "watchlist") == empty_expected

print("PASS: Successful empty retrievals")

recent = work / "empty/recent"
recent.mkdir(mode=0o700)

with patch.object(
    c,
    "urlopen",
    side_effect=AssertionError("Unexpected network request"),
) as request:

    c.refresh_watchlist(base, recent)

    assert request.call_count == 0

assert validate(recent / "watchlist") == empty_expected

print("PASS: Recently cached retrievals")

oid = "313862200773574662"


def change_report(root, action):

    report = entries(root)

    entry = next(
        item for item in report
        if item["object_id"] == oid
    )

    action(entry)

    (root / "report.json").write_text(
        json.dumps(report, allow_nan=False)
    )


def change_csv(root):

    path = root / f"{oid}-photometry.csv"

    with path.open(newline="") as stream:

        reader = csv.DictReader(stream)
        columns = reader.fieldnames
        rows = list(reader)

    rows[0]["difference_flux_njy"] = "999999999"

    with path.open("w", newline="") as stream:

        writer = csv.DictWriter(
            stream, fieldnames=columns
        )

        writer.writeheader()
        writer.writerows(rows)


mutations = {
    "response-content": lambda p: (
        p / f"{oid}-retained-response.json"
    ).write_bytes(b"[]"),

    "response-hash": lambda p: change_report(
        p, lambda r: r.update(
            retained_response_sha256="0" * 64
        )
    ),

    "retrieval-epoch": lambda p: change_report(
        p, lambda r: r.update(
            last_success_utc="2020-01-01T00:00:00+00:00"
        )
    ),

    "photometry-epoch": lambda p: change_report(
        p, lambda r: r["quality_checked_photometry"].update(
            retained_success_utc="2020-01-01T00:00:00+00:00"
        )
    ),

    "photometry-flux": change_csv,

    "quality-summary": lambda p: change_report(
        p, lambda r: r["quality_checked_photometry"].update(
            valid_groups={}
        )
    ),

    "manifest-hash": lambda p: change_report(
        p, lambda r: r["retained_retrieval"].update(
            manifest_sha256="0" * 64
        )
    ),

    "manifest-content": lambda p: (
        p / f"{oid}-retrieval-proof/MANIFEST.json"
    ).write_bytes(b"{}"),

    "missing-photometry": lambda p: (
        p / f"{oid}-photometry.csv"
    ).unlink(),

    "missing-metadata": lambda p: (
        p / f"{oid}-retrieval-proof/metadata.json"
    ).unlink(),

    "unexpected-artifact": lambda p: (
        p / "unexpected.json"
    ).write_bytes(b"{}"),

    "duplicate-target": lambda p: (
        p / "report.json"
    ).write_text(
        json.dumps(entries(p) + entries(p)[:1])
    ),
}

for name, mutation in mutations.items():

    target = work / "mutations" / name

    shutil.copytree(historical, target)

    mutation(target)

    reject(target, name)

assert validate(historical) == expected

print("PASS: Historical fixture remains valid")
print("PASS: All 12 corruption cases rejected")
print("PASS: Independent artifact acceptance")
