"""Conservative source compatibility policy for enrichment."""

import json

POLICY_VERSION = "psa001-null-compatibility-v1"

APPROVED_NULL_FIELDS = frozenset({
    "mixedInstruments",
    "pixelFlags_spike",
    "templateInstrument",
    "templateMjdMax",
    "templateMjdMean",
    "templateMjdMin",
    "templateVersion",
})

MISSING = object()


def canonical_json(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def compare_sources(original, recovered):

    permitted = []
    rejected = []

    for field in sorted(set(original) | set(recovered)):

        before = original.get(field, MISSING)
        after = recovered.get(field, MISSING)

        if before is MISSING and after is MISSING:
            continue

        if before is not MISSING and after is not MISSING:
            if canonical_json(before) == canonical_json(after):
                continue

        null_absent = (
            (before is MISSING and after is None)
            or
            (before is None and after is MISSING)
        )

        if field in APPROVED_NULL_FIELDS and null_absent:
            permitted.append(field)
        else:
            rejected.append(field)

    return {
        "compatible": not rejected,
        "permitted_differences": permitted,
        "rejected_differences": rejected,
        "policy": POLICY_VERSION,
    }
