"""Transactional watchlist tests with simulated HTTP responses."""

import hashlib
import json
import os
import sys

from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from storage_policy import StorageRoot
from watchlist_storage import (
    publish_retrieval,
    read_retrieval,
)

root = Path(sys.argv[1])
coord = Path(sys.argv[2])
shared = sys.argv[3] == "shared"

sys.path.insert(0, str(coord))

import cumulative as c

cache = root / "watchlist-cache-v2"


def output(name):

    directory = Path(sys.argv[4]) / name
    directory.mkdir(mode=0o700)

    return directory


def selected(oid):

    storage = StorageRoot(
        (cache / oid).resolve(),
        shared_gid=3000 if shared else None,
    )

    return read_retrieval(storage, oid)


def current_umask():

    previous = os.umask(0o077)
    os.umask(previous)

    return previous


class Response:

    def __init__(self, raw):
        self.raw = raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size):
        return self.raw[:size]


def successful_response(request, timeout):

    query = json.loads(request.data)

    assert query["diaObjectId"] in c.WATCH

    return Response(b"[]")


os.umask(0o077)

with patch.object(
    c,
    "urlopen",
    side_effect=OSError("Injected HTTP failure"),
):

    failed = c.refresh_watchlist(
        root,
        output("initial-failure"),
    )

assert all(row["status"] == "failed" for row in failed)

assert all(
    selected(oid) is None for oid in c.WATCH
)

assert current_umask() == 0o077

print("PASS: Initial API failures did not create successful cache entries")

with patch.object(
    c,
    "urlopen",
    side_effect=successful_response,
) as request:

    successful = c.refresh_watchlist(
        root,
        output("successful"),
    )

assert request.call_count == len(c.WATCH)

assert all(
    row["status"] == "success"
    for row in successful
)

first = {
    oid: selected(oid)
    for oid in c.WATCH
}

assert all(
    record["raw"] == b"[]"
    for record in first.values()
)

assert current_umask() == 0o077

print("PASS: Successful responses atomically selected")

with patch.object(
    c,
    "urlopen",
    side_effect=AssertionError("Unexpected network request"),
) as request:

    recent = c.refresh_watchlist(
        root,
        output("recent"),
    )

assert request.call_count == 0

assert all(
    row["status"] == "cached_success_recent"
    for row in recent
)

assert all(
    selected(oid)["pointer"] == first[oid]["pointer"]
    for oid in c.WATCH
)

assert current_umask() == 0o077

print("PASS: Recent cache reused without resetting retrieval epoch")

with patch.object(
    c,
    "urlopen",
    side_effect=AssertionError("Unexpected network request"),
) as request:

    offline = c.refresh_watchlist(
        root,
        output("offline"),
        offline=True,
    )

assert request.call_count == 0

for row in offline:

    oid = row["object_id"]

    assert row["status"] == "offline_not_requested"

    assert (
        row["last_success_utc"]
        == first[oid]["metadata"]["retrieved_utc"]
    )

    assert (
        row["retained_retrieval"]
        == first[oid]["pointer"]
    )

print("PASS: Offline mode preserves verified retrieval provenance")

# Construct an explicitly older successful retrieval in each
# fixture cache to exercise the stale-cache failure path.
old_epoch = (
    datetime.now(timezone.utc) - timedelta(hours=2)
).isoformat()

for oid in c.WATCH:

    storage = StorageRoot(
        (cache / oid).resolve(),
        shared_gid=3000 if shared else None,
    )

    previous = first[oid]

    metadata = dict(previous["metadata"])
    metadata["retrieved_utc"] = old_epoch

    publish_retrieval(
        storage,
        oid,
        "retrieval-stale-fixture",
        metadata,
        previous["raw"],
        expected_current=previous["pointer"]["generation"],
        provenance={"synthetic_test": True},
    )

stale = {
    oid: selected(oid)
    for oid in c.WATCH
}

failure_output = output("stale-failure")

with patch.object(
    c,
    "urlopen",
    side_effect=OSError("Injected refresh failure"),
) as request:

    failed = c.refresh_watchlist(
        root,
        failure_output,
    )

assert request.call_count == len(c.WATCH)

for row in failed:

    oid = row["object_id"]

    assert row["status"] == "failed"
    assert row["last_success_utc"] == old_epoch

    assert (
        row["quality_checked_photometry"]
        ["retained_success_utc"] == old_epoch
    )

    assert selected(oid)["pointer"] == stale[oid]["pointer"]

    assert (
        failure_output / "watchlist" /
        (oid + "-retained-response.json")
    ).read_bytes() == stale[oid]["raw"]

assert current_umask() == 0o077

print("PASS: Failed refresh preserved prior successful retrieval")
print("PASS: Retained photometry correctly labeled")
print("PASS: Caller umask remained restrictive")

for directory in Path(sys.argv[4]).iterdir():

    for path in (directory, *directory.rglob("*")):

        assert not path.stat().st_mode & 0o077, path

print("PASS: Private scientific products remain private")
print("PASS: Transactional watchlist integration")
