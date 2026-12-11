"""Version-checked entry point for durable Fink acquisition."""

import hashlib
import importlib.metadata
import importlib.util
import sys

from pathlib import Path


def verify_upstream():

    if importlib.metadata.version("fink-client") != "12.3.0":

        raise RuntimeError("Unvalidated Fink version")

    root = Path(
        importlib.util.find_spec("fink_client").origin
    ).parent

    expected = {
        "consumer.py":
            "d2c102c988ac16fa087fd89e6264a7c9edc22c70dc653b26127c52b97233c36c",
        "configuration.py":
            "d117c8fffe20475a6ce393dc58715c445d04c5cfeaec3f5ab67fb4beb49021a6",
        "avro_utils.py":
            "5b79be6f50f11e41a62239cf9fce552daec1c78f5f822e266498fc8fb46eb2ab",
    }

    for name, fingerprint in expected.items():

        actual = hashlib.sha256(
            (root / name).read_bytes()
        ).hexdigest()

        if actual != fingerprint:

            raise RuntimeError(
                f"Unvalidated Fink implementation: {name}"
            )


def main():

    if len(sys.argv) != 2:

        raise ValueError("Expected one alert directory")

    directory = Path(sys.argv[1])

    if directory not in {
        Path("/srv/research/data/rubin/live/alerts/unattended"),
        Path("/srv/research/data/rubin/quasar/alerts/unattended"),
    }:

        raise ValueError("Unauthorized acquisition directory")

    verify_upstream()

    shared = (
        Path(__file__).resolve().parent.parent / "shared"
    )

    sys.path.insert(0, str(shared))

    # HOME was established by the supervisor BEFORE
    # importing any Fink configuration module.
    from durable_fink import collect

    collect(directory, shared_gid=3000)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
