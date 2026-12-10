"""Fingerprint the inputs governing cumulative analysis."""

import hashlib
import json

from pathlib import Path


def digest(content):
    return hashlib.sha256(content).hexdigest()


def analysis_configuration(args, deployment):

    deployment = Path(deployment).resolve()

    fields = Path(args.fields).resolve()

    if not fields.is_file():
        raise ValueError("Missing analytical fields configuration")

    implementation = {}

    for path in sorted(deployment.rglob("*.py")):

        if path.name.startswith("test-"):
            continue

        if path.is_symlink() or not path.is_file():
            raise ValueError(
                f"Invalid implementation file: {path}"
            )

        relative = path.relative_to(deployment).as_posix()

        implementation[relative] = digest(
            path.read_bytes()
        )

    if not implementation:
        raise ValueError("Empty scientific implementation")

    inputs = {
        "schema_version": 1,
        "analysis_days": args.days,
        "offline": bool(args.offline),
        "fields_sha256": digest(fields.read_bytes()),
        "extra_input_roots": sorted({
            str(Path(path).resolve())
            for path in args.extra_input
        }),
        "implementation_sha256": implementation,
    }

    encoded = json.dumps(
        inputs,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")

    return {
        "sha256": digest(encoded),
        "inputs": inputs,
    }
