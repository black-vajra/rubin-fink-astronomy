"""Verify transport, response and local publication failure boundaries."""

import json
import sys

from pathlib import Path
from unittest.mock import patch

from storage_policy import StorageRoot
from watchlist_storage import read_retrieval

work = Path(sys.argv[1])
coord = Path(sys.argv[2])

sys.path.insert(0, str(coord))

import cumulative as c


class Response:

    def __init__(self, raw):
        self.raw = raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size):
        return self.raw[:size]


def fixture(name):

    root = work / name
    root.mkdir(mode=0o700)

    base = root / "base"
    base.mkdir(mode=0o700)

    out = root / "products"
    out.mkdir(mode=0o700)

    return base, out


def assert_no_selection(base):

    cache = base / "watchlist-cache-v2"

    for directory in cache.iterdir():

        assert read_retrieval(
            StorageRoot(directory),
            directory.name,
        ) is None


def assert_failed(rows, expected_stage):

    assert len(rows) == len(c.WATCH)

    for row in rows:

        assert row["status"] == "failed"
        assert row["failure_stage"] == expected_stage

        # Failed attempts must not advertise successful
        # acquisition metadata.
        for key in (
            "retrieved_utc",
            "source_hashes",
            "response_sha256",
            "added_ids",
            "removed_ids",
            "revised_ids",
        ):

            assert key not in row, (key, row)


print("=== TRANSPORT FAILURE ===")

base, out = fixture("transport-failure")

with patch.object(
    c,
    "urlopen",
    side_effect=OSError("Injected transport failure"),
):

    rows = c.refresh_watchlist(base, out)

assert_failed(rows, "transport")
assert_no_selection(base)

print("PASS: Transport failure explicitly classified")


print()
print("=== MALFORMED RESPONSE ===")

base, out = fixture("malformed-response")

with patch.object(
    c,
    "urlopen",
    side_effect=lambda *a, **k: Response(b"{broken"),
):

    rows = c.refresh_watchlist(base, out)

assert_failed(rows, "response_validation")
assert_no_selection(base)

print("PASS: Invalid JSON classified as response failure")


print()
print("=== DUPLICATE ASTRONOMICAL SOURCES ===")

base, out = fixture("duplicate-sources")


def duplicate_response(request, timeout):

    oid = json.loads(request.data)["diaObjectId"]

    row = {
        "r:diaObjectId": oid,
        "r:diaSourceId": 1000,
    }

    return Response(
        json.dumps([row, row]).encode()
    )


with patch.object(
    c,
    "urlopen",
    side_effect=duplicate_response,
):

    rows = c.refresh_watchlist(base, out)

assert_failed(rows, "response_validation")
assert_no_selection(base)

print("PASS: Duplicate source response rejected before publication")


print()
print("=== LOCAL RETRIEVAL PUBLICATION FAILURE ===")

base, out = fixture("publication-failure")

with patch.object(
    c,
    "urlopen",
    side_effect=lambda *a, **k: Response(b"[]"),
):

    with patch.object(
        c,
        "publish_retrieval",
        side_effect=OSError("Injected local storage failure"),
    ):

        try:
            c.refresh_watchlist(base, out)

        except OSError as exc:

            assert "local storage failure" in str(exc)

        else:

            raise AssertionError(
                "Local storage exception incorrectly swallowed"
            )

assert not (out / "watchlist/report.json").exists()

print("PASS: Local storage exception propagated")


print()
print("=== LOCAL REPORT WRITING FAILURE ===")

base, out = fixture("report-writing-failure")

real_atomic = c.atomic


def failing_write(path, content):

    if path.name.endswith("-response.json"):

        raise OSError("Injected local report writing failure")

    return real_atomic(path, content)


with patch.object(
    c,
    "urlopen",
    side_effect=lambda *a, **k: Response(b"[]"),
):

    with patch.object(
        c,
        "atomic",
        side_effect=failing_write,
    ):

        try:
            c.refresh_watchlist(base, out)

        except OSError as exc:

            assert "local report writing failure" in str(exc)

        else:

            raise AssertionError(
                "Local report failure incorrectly swallowed"
            )

oid = next(iter(c.WATCH))

retained = read_retrieval(
    StorageRoot(
        base / "watchlist-cache-v2" / oid
    ),
    oid,
)

assert retained is not None
assert retained["raw"] == b"[]"
assert retained["metadata"]["status"] == "success"

assert not (out / "watchlist/report.json").exists()

print("PASS: Report-writing failure propagated")
print("PASS: Independently committed retrieval remains valid")

print()
print("PASS: All five failure classification scenarios")
