"""Verify new watchlist comparisons against their actual baseline."""

from watchlist_storage import (
    validate_retrieval,
    source_fingerprints,
    require,
)

from publication_state import validate_pointer


def verify_comparison(oid, metadata, raw, retained):

    rows = validate_retrieval(
        oid, metadata, raw
    )

    current = source_fingerprints(rows)

    if retained is None:

        previous = {}
        baseline_pointer = None

    else:

        baseline_pointer = validate_pointer(
            retained["pointer"]
        )

        previous_rows = validate_retrieval(
            oid,
            retained["metadata"],
            retained["raw"],
        )

        previous = source_fingerprints(
            previous_rows
        )

    added = sorted(
        current.keys() - previous.keys()
    )

    removed = sorted(
        previous.keys() - current.keys()
    )

    revised = sorted(
        sid
        for sid in current.keys() & previous.keys()
        if current[sid] != previous[sid]
    )

    require(
        metadata["comparison_baseline_present"]
        is (retained is not None),
        "Comparison baseline presence mismatch",
    )

    expected = {
        "added_ids": added,
        "removed_ids": removed,
        "revised_ids": revised,
    }

    for name, values in expected.items():

        require(
            sorted(metadata[name]) == values,
            f"Baseline comparison mismatch: {name}",
        )

    return {
        "schema_version": 1,
        "comparison_verified": True,
        "baseline": baseline_pointer,
        "previous_unique_sources": len(previous),
        "current_unique_sources": len(current),
        "added_sources": len(added),
        "removed_sources": len(removed),
        "revised_sources": len(revised),
        "unchanged_sources": (
            len(current) - len(added) - len(revised)
        ),
    }
