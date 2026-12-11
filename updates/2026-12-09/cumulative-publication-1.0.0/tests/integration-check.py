"""Reproducible, offline deployment and rollback acceptance.

Replaces the obsolete immediate-activation installer
regression. Never modifies operational systemd units,
scientific databases or existing application deployments.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile

from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


def execute(script, *args, isolated=False):

    command = [
        sys.executable,
        "-I",
        "-B",
        str(ROOT / script),
        *map(str, args),
    ]

    if isolated:

        command = [
            "unshare",
            "--user",
            "--map-current-user",
            "--net",
            *command,
        ]

    subprocess.run(
        command,
        check=True,
        timeout=180,
    )


def fingerprints(root):

    return {
        path.relative_to(root).as_posix():
            hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def reconstruct(repo, parent, revision):

    execute(
        "deploy-candidate.py",
        "--repository", repo,
        "--revision", revision,
        "--destination-parent", parent,
    )


def main():

    os.umask(0o077)

    parser = argparse.ArgumentParser(
        description=__doc__,
    )

    parser.add_argument(
        "--repository",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--previous-revision",
        required=True,
    )

    parser.add_argument(
        "--current-revision",
        required=True,
    )

    parser.add_argument(
        "--workspace-parent",
        required=True,
        type=Path,
    )

    args = parser.parse_args()

    repo = args.repository.resolve()

    previous = args.previous_revision
    current = args.current_revision

    require(
        previous != current,
        "Two distinct revisions required",
    )

    work = Path(tempfile.mkdtemp(
        prefix=".rubin-deployment-acceptance-",
        dir=args.workspace_parent.resolve(),
    ))

    parent = work / "deployments"
    parent.mkdir(mode=0o700)

    execution = work / "execution"
    execution.mkdir(mode=0o700)

    print("Acceptance workspace:", work, flush=True)

    print("=== RECONSTRUCTION ===", flush=True)

    reconstruct(repo, parent, previous)
    reconstruct(repo, parent, current)

    old_root = parent / ("rubin-" + previous)
    new_root = parent / ("rubin-" + current)

    before_old = fingerprints(old_root)
    before_new = fingerprints(new_root)

    require(before_old, "Empty previous deployment")
    require(before_new, "Empty current deployment")

    print("=== IDEMPOTENT RECONSTRUCTION ===", flush=True)

    reconstruct(repo, parent, previous)
    reconstruct(repo, parent, current)

    require(
        fingerprints(old_root) == before_old,
        "Previous deployment changed on replay",
    )

    require(
        fingerprints(new_root) == before_new,
        "Current deployment changed on replay",
    )

    print("PASS: Both reconstruction replays unchanged")

    print("=== SELECTION ACCEPTANCE ===", flush=True)

    execute(
        "validation/deployment_selection.py",
        repo,
        parent,
        current,
        isolated=True,
    )

    print("=== ENTRY POINT ACCEPTANCE ===", flush=True)

    execute(
        "validation/deployment_execution.py",
        repo,
        parent,
        execution,
        isolated=True,
    )

    print("=== ROLLBACK ACCEPTANCE ===", flush=True)

    execute(
        "validation/deployment_rollback.py",
        repo,
        parent,
        work,
        previous,
        current,
        isolated=True,
    )

    state = json.loads(
        (parent / "SELECTION.json").read_bytes()
    )

    require(
        state["selected"]["revision"] == current,
        "Incorrect final selection",
    )

    require(
        state["authorized"] is False,
        "Final selection must remain unauthorized",
    )

    require(
        fingerprints(old_root) == before_old,
        "Previous deployment artifacts changed",
    )

    require(
        fingerprints(new_root) == before_new,
        "Current deployment artifacts changed",
    )

    receipt = {
        "schema_version": 1,
        "status": "PASS",
        "completed_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "previous_revision": previous,
        "current_revision": current,
        "previous_artifacts": len(before_old) - 1,
        "current_artifacts": len(before_new) - 1,
        "reconstruction": "PASS",
        "idempotency": "PASS",
        "selection": "PASS",
        "entry_points": "PASS",
        "rollback": "PASS",
        "final_authorization": False,
        "operational_execution": False,
    }

    output = work / "DEPLOYMENT-ACCEPTANCE.json"

    output.write_text(
        json.dumps(
            receipt,
            indent=2,
            sort_keys=True,
        ) + "\n"
    )

    print(json.dumps(receipt, indent=2))
    print("Acceptance receipt:", output)
    print("PASS: Complete deployment acceptance")


if __name__ == "__main__":
    main()
