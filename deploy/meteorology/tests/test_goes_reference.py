#!/usr/bin/env python3
"""Scientific regression fixture for Kubuntu and SableLinux."""

import sys
import math
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from goes_cloud import analyze

if len(sys.argv) != 2:
    raise SystemExit("Usage: test_goes_reference.py DATASET.nc")

result = analyze(Path(sys.argv[1]), -30.2446, -70.7494)

assert result["source_sha256"] == (
    "edecb03a6c671b1d9cfc0373eebaf1b677"
    "ec54987128619f62d45f22811d7f19"
)

central = result["central_pixel"]

assert central["row"] == 4263
assert central["column"] == 2910
assert central["acm"] == 3
assert central["bcm"] == 1
assert central["dqf"] == 0

assert math.isclose(
    central["separation_m"],
    454.6732979588677,
    abs_tol=0.1
)

expected = {
    5:   (0, 0, 0, 15),
    10:  (0, 0, 1, 59),
    25:  (0, 0, 1, 372),
    50:  (0, 0, 3, 1497),
    100: (97, 48, 80, 5800),
}

for region in result["regions"]:
    radius = region["radius_km"]
    counts = region["classification_counts"]

    actual = tuple(counts[k] for k in (
        "clear",
        "probably_clear",
        "probably_cloudy",
        "cloudy"
    ))

    assert actual == expected[radius]
    assert region["valid_fraction"] == 1.0
    assert region["classification_disagreements"] == 0
    assert region["total_pixels"] == sum(actual)
    assert region["valid_pixels"] == sum(actual)

    expected_fraction = (actual[2] + actual[3]) / sum(actual)

    assert math.isclose(
        region["cloud_fraction"],
        expected_fraction,
        abs_tol=1e-12
    )

print("Reference dataset fingerprint: PASS")
print("Central pixel regression: PASS")
print("All regional classifications: PASS")
print("Numerical equivalence: PASS")
print("RUB-MET reference fixture: PASS")
