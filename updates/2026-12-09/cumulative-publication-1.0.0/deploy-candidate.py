"""Reconstruct a verified Rubin runtime from an exact Git revision.

This utility never selects a runtime, authorizes activation,
installs services or starts acquisition.
"""

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile

from datetime import datetime, timezone
from pathlib import Path


CANDIDATE = (
    "updates/2026-12-09/"
    "cumulative-publication-1.0.0"
)


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


def digest(content):

    return hashlib.sha256(content).hexdigest()


def git(repo, *args):

    return subprocess.check_output(
        ["git", "-C", str(repo), *args]
    )


def canonical_directory(path):

    path = Path(path)

    require(
        path.is_absolute()
        and path.resolve() == path
        and path.is_dir(),
        f"Canonical directory required: {path}",
    )

    return path


def private_directory(path):

    info = path.lstat()

    require(
        stat.S_ISDIR(info.st_mode)
        and info.st_uid == os.geteuid()
        and stat.S_IMODE(info.st_mode) == 0o700,
        f"Invalid private directory: {path}",
    )


def revision_inventory(repo, revision):

    require(
        re.fullmatch(r"[0-9a-f]{40}", revision)
        is not None,
        "Full Git revision required",
    )

    resolved = git(
        repo,
        "rev-parse",
        "--verify",
        revision + "^{commit}",
    ).decode().strip()

    require(
        resolved == revision,
        "Git revision mismatch",
    )

    checksum_bytes = git(
        repo,
        "show",
        f"{revision}:{CANDIDATE}/CHECKPOINT-SHA256SUMS",
    )

    inventory = {}

    for line in checksum_bytes.decode().splitlines():

        fingerprint, name = line.split(maxsplit=1)
        name = name.removeprefix("*")

        require(
            re.fullmatch(
                r"[0-9a-f]{64}",
                fingerprint,
            ) is not None,
            "Invalid checkpoint fingerprint",
        )

        path = Path(name)

        require(
            not path.is_absolute()
            and ".." not in path.parts
            and str(path) == name
            and name not in inventory,
            "Invalid checkpoint path",
        )

        inventory[name] = fingerprint

    runtime = {
        name.removeprefix("deploy/"): fingerprint
        for name, fingerprint in inventory.items()
        if name.startswith("deploy/")
    }

    require(runtime, "Empty runtime inventory")

    prefix = CANDIDATE + "/deploy/"

    tree = git(
        repo,
        "ls-tree",
        "-r",
        "-z",
        revision,
        "--",
        prefix,
    )

    actual = set()

    for item in tree.split(b"\0"):

        if not item:
            continue

        metadata, filename = item.split(b"\t", 1)
        mode, kind, _ = metadata.decode().split()
        filename = filename.decode()

        require(
            mode in {"100644", "100755"}
            and kind == "blob",
            "Unsupported runtime Git artifact",
        )

        require(
            filename.startswith(prefix),
            "Unexpected runtime path",
        )

        actual.add(filename.removeprefix(prefix))

    require(
        actual == set(runtime),
        "Runtime tree and checkpoint inventory differ",
    )

    return runtime, digest(checksum_bytes)


def verify_deployment(
    root, revision, runtime, checkpoint_hash
):

    private_directory(root)

    expected_files = {
        "DEPLOYMENT.json",
        *("deploy/" + name for name in runtime),
    }

    expected_dirs = {"deploy"}

    for name in runtime:

        parent = Path("deploy") / Path(name).parent

        while parent != Path("."):

            expected_dirs.add(parent.as_posix())
            parent = parent.parent

    files = set()
    directories = set()

    for path in root.rglob("*"):

        info = path.lstat()
        name = path.relative_to(root).as_posix()

        if stat.S_ISDIR(info.st_mode):

            private_directory(path)
            directories.add(name)

        else:

            require(
                stat.S_ISREG(info.st_mode)
                and info.st_nlink == 1
                and info.st_uid == os.geteuid()
                and stat.S_IMODE(info.st_mode) == 0o600,
                f"Invalid deployment artifact: {name}",
            )

            files.add(name)

    require(
        files == expected_files,
        "Deployment file inventory mismatch",
    )

    require(
        directories == expected_dirs,
        "Deployment directory inventory mismatch",
    )

    receipt = json.loads(
        (root / "DEPLOYMENT.json").read_bytes()
    )

    require(
        receipt["schema_version"] == 1
        and receipt["revision"] == revision
        and receipt["checkpoint_sha256"] == checkpoint_hash
        and receipt["runtime"] == runtime
        and receipt["activation_authorized"] is False,
        "Deployment receipt mismatch",
    )

    for name, fingerprint in runtime.items():

        require(
            digest(
                (root / "deploy" / name).read_bytes()
            ) == fingerprint,
            f"Runtime fingerprint mismatch: {name}",
        )

    return receipt


def write_file(path, content):

    path.parent.mkdir(
        mode=0o700,
        parents=True,
        exist_ok=True,
    )

    with path.open("xb") as stream:

        stream.write(content)
        stream.flush()

        os.fchmod(stream.fileno(), 0o600)
        os.fsync(stream.fileno())


def reconstruct(repo, revision, parent):

    repo = canonical_directory(repo)
    parent = canonical_directory(parent)

    private_directory(parent)

    runtime, checkpoint_hash = revision_inventory(
        repo, revision
    )

    destination = parent / ("rubin-" + revision)

    if os.path.lexists(destination):

        receipt = verify_deployment(
            destination,
            revision,
            runtime,
            checkpoint_hash,
        )

        return {
            "status": "already_deployed",
            "path": str(destination),
            "artifacts": len(receipt["runtime"]),
            "revision": revision,
        }

    # Import the established atomic publication mechanism
    # only from a fingerprint-verified Git reconstruction.

    with tempfile.TemporaryDirectory(
        prefix=".deployment-builder-",
        dir=parent,
    ) as temporary:

        builder_root = Path(temporary)

        for name, fingerprint in runtime.items():

            content = git(
                repo,
                "show",
                f"{revision}:{CANDIDATE}/deploy/{name}",
            )

            require(
                digest(content) == fingerprint,
                f"Git runtime fingerprint mismatch: {name}",
            )

            write_file(
                builder_root / "deploy" / name,
                content,
            )

        receipt = {
            "schema_version": 1,
            "revision": revision,
            "checkpoint_sha256": checkpoint_hash,
            "created_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "activation_authorized": False,
            "runtime": runtime,
        }

        write_file(
            builder_root / "DEPLOYMENT.json",
            (
                json.dumps(
                    receipt,
                    indent=2,
                    sort_keys=True,
                ) + "\n"
            ).encode(),
        )

        verify_deployment(
            builder_root,
            revision,
            runtime,
            checkpoint_hash,
        )

        sys.path.insert(
            0,
            str(builder_root / "deploy/shared"),
        )

        from atomic_generation import publish_generation
        from storage_policy import StorageRoot

        def build(stage):

            for name in runtime:

                relative = Path("deploy") / name

                write_file(
                    stage / relative,
                    (builder_root / relative).read_bytes(),
                )

            write_file(
                stage / "DEPLOYMENT.json",
                (builder_root / "DEPLOYMENT.json").read_bytes(),
            )

            verify_deployment(
                stage,
                revision,
                runtime,
                checkpoint_hash,
            )

        output = publish_generation(
            StorageRoot(parent),
            destination.name,
            build,
        )

        verify_deployment(
            output,
            revision,
            runtime,
            checkpoint_hash,
        )

    return {
        "status": "deployed",
        "path": str(destination),
        "artifacts": len(runtime),
        "revision": revision,
    }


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
        "--revision",
        required=True,
    )

    parser.add_argument(
        "--destination-parent",
        required=True,
        type=Path,
    )

    args = parser.parse_args()

    print(
        json.dumps(
            reconstruct(
                args.repository,
                args.revision,
                args.destination_parent,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
