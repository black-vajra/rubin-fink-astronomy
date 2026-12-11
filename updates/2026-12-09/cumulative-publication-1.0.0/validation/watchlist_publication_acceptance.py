"""Verify complete watchlist inventory and independent publication."""

import copy
import json
import sys

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from storage_policy import StorageRoot
from watchlist_storage import (
    publish_retrieval,
    read_retrieval,
)
from watchlist_artifacts import (
    WATCH,
    WatchlistArtifactError,
    validate_watchlist_artifacts,
)
from cumulative_validation import (
    validate_selected_cumulative_generation,
)

work = Path(sys.argv[1]).resolve()
coord = Path(sys.argv[2]).resolve()

sys.path.insert(0, str(coord))

import cumulative as c

assert c.WATCH == WATCH

print("=== COMPLETE TARGET INVENTORY ===")

offline = work / "empty/offline/watchlist"

entries = json.loads(
    (offline / "report.json").read_bytes()
)

assert validate_watchlist_artifacts(
    offline, entries
)["watchlist_entries"] == 4


def reject_inventory(rows, label, expected):

    try:

        validate_watchlist_artifacts(
            offline, rows
        )

    except WatchlistArtifactError as exc:

        assert expected in str(exc), str(exc)

        print("PASS:", label, "-", str(exc))

    else:

        raise AssertionError(
            "Invalid inventory accepted: " + label
        )


reject_inventory(
    entries[:-1],
    "Missing configured target",
    "Incomplete configured watchlist inventory",
)

reject_inventory(
    [],
    "Empty target inventory",
    "Incomplete configured watchlist inventory",
)

unknown = copy.deepcopy(entries)

unknown[0]["object_id"] = "999"

reject_inventory(
    unknown,
    "Unknown target",
    "Unexpected watchlist target or label",
)

wrong_label = copy.deepcopy(entries)

wrong_label[0]["label"] = "Incorrect target label"

reject_inventory(
    wrong_label,
    "Incorrect target label",
    "Unexpected watchlist target or label",
)

print()
print("=== INDEPENDENT NONEMPTY SCIENTIFIC PUBLICATION ===")

home = work / "integrated/synthetic-home"
base = home / "rubin-live/cumulative"
cache = base / "watchlist-cache-v2"

historical = work / "historical-input"

expected_counts = {
    "170653056044630027": 5,
    "171141216913588260": 8,
    "313774266976305153": 9,
    "313862200773574662": 433,
}

for oid in WATCH:

    root = cache / oid

    root.mkdir(
        mode=0o700,
        parents=True,
        exist_ok=True,
    )

    metadata = json.loads(
        (historical / f"{oid}.json").read_bytes()
    )

    raw = (
        historical / f"{oid}-response.json"
    ).read_bytes()

    storage = StorageRoot(root.resolve())

    previous = read_retrieval(storage, oid)

    publish_retrieval(
        storage,
        oid,
        "historical-artifact-acceptance",
        metadata,
        raw,
        expected_current=(
            previous["pointer"]["generation"]
            if previous else None
        ),
        provenance={
            "validation": "AN23E8D",
            "historical": True,
        },
    )

    retained = read_retrieval(storage, oid)

    assert retained["raw"] == raw
    assert len(retained["rows"]) == expected_counts[oid]

    print("PASS: Imported historical target", oid)


args = SimpleNamespace(
    home=home,
    fields=home / "fields.json",
    days=90,
    extra_input=[home / "raw"],
    force=True,
    offline=True,
)

with patch.object(
    c,
    "urlopen",
    side_effect=AssertionError(
        "Unexpected HTTP request"
    ),
) as request:

    assert c.run(args) == 0
    assert request.call_count == 0

storage = StorageRoot(
    (base / "runs").resolve()
)

result = validate_selected_cumulative_generation(
    storage
)

assert result["scientific_validation"]["watchlist_validation"] == {
    "watchlist_entries": 4,
    "retained_retrievals": 4,
    "photometry_rows": 455,
}

print(json.dumps(result, indent=2))

print("PASS: Complete nonempty scientific publication")
print("PASS: All embedded retrieval proofs verified")
print("PASS: No network acquisition performed")

print()
print("=== DISCONNECT PRIVATE RETRIEVAL CACHE ===")

disconnected = base / "watchlist-cache-v2-disconnected"

assert not disconnected.exists()

cache.rename(disconnected)

try:

    assert not cache.exists()

    assert (
        validate_selected_cumulative_generation(storage)
        == result
    )

    print("PASS: Published evidence independent of cache")

finally:

    disconnected.rename(cache)

assert cache.is_dir()

print("PASS: Private fixture cache restored")

args.force = False

assert c.run(args) == 0

assert (
    validate_selected_cumulative_generation(storage)
    == result
)

print("PASS: Nonempty publication idempotency")

receipt = work / "WATCHLIST-PUBLICATION-ACCEPTANCE.json"

with receipt.open("x") as stream:

    json.dump(
        {
            "checkpoint": "AN.23-E.8D",
            "inventory_mutation_tests": 4,
            "network_requests": 0,
            "cache_independence": "PASS",
            "idempotency": "PASS",
            "validation": result,
        },
        stream,
        indent=2,
    )

    stream.write("\n")

print("Receipt:", receipt)
print("PASS: Final watchlist acceptance")
