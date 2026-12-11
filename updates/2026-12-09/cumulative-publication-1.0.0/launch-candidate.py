"""Verify a selected Rubin runtime and construct its launch contract."""

import argparse
import importlib.util
import json
import os
import sys

from pathlib import Path


spec = importlib.util.spec_from_file_location(
    "candidate_selection",
    Path(__file__).resolve().with_name(
        "select-candidate.py"
    ),
)

selection = importlib.util.module_from_spec(spec)
spec.loader.exec_module(selection)

require = selection.require


PROFILES = {
    "general": (
        "rubin-live",
        "collectors/supervisor.py",
        ["general"],
    ),
    "quasar": (
        "rubin-live",
        "collectors/supervisor.py",
        ["quasar"],
    ),
    "cumulative": (
        "rubin-live",
        "operations/cumulative/cumulative.py",
        [],
    ),
    "euclid": (
        "rubin-euclid",
        "euclid/euclid_daily.py",
        [],
    ),
    "euclid-report": (
        "rubin-euclid",
        "euclid/euclid_daily.py",
        ["--report-only"],
    ),
}


def launch_contract(
    repo,
    parent,
    profile,
    *,
    authorized=False,
    home=None,
):

    require(
        profile in PROFILES,
        "Unknown application profile",
    )

    state = selection.operate(
        repo,
        parent,
        "check-authorized" if authorized else "check",
    )

    revision = state["selected"]["revision"]

    home = Path.home() if home is None else Path(home)

    runtime, entry, arguments = PROFILES[profile]

    python = home / runtime / "venv/bin/python"

    require(
        python.is_file()
        and os.access(python, os.X_OK),
        "Required Python environment unavailable",
    )

    root = parent / ("rubin-" + revision) / "deploy"

    script = root / entry

    require(
        script.is_file()
        and not script.is_symlink(),
        "Selected entry point unavailable",
    )

    return {
        "profile": profile,
        "revision": revision,
        "selection_id": state["selection_id"],
        "authorized": state["authorized"],
        "python": str(python),
        "entry_point": str(script),
        "shared_modules": str(root / "shared"),
        "arguments": list(arguments),
    }



# Establish module paths explicitly under Python isolated mode.
BOOTSTRAP = """
import runpy
import sys
from pathlib import Path

entry = Path(sys.argv[1])
shared = Path(sys.argv[2])
arguments = sys.argv[3:]

sys.path.insert(0, str(shared))
sys.path.insert(0, str(entry.parent))

sys.argv = [str(entry), *arguments]

runpy.run_path(str(entry), run_name="__main__")
"""


def execution_command(contract, *, help_only=False):

    arguments = (
        ["--help"]
        if help_only
        else contract["arguments"]
    )

    return [
        contract["python"],
        "-I",
        "-B",
        "-c",
        BOOTSTRAP,
        contract["entry_point"],
        contract["shared_modules"],
        *arguments,
    ]


def execute_selected(repo, parent, profile):

    contract = launch_contract(
        repo,
        parent,
        profile,
        authorized=True,
    )

    command = execution_command(contract)

    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("PYTHON")
    }

    os.chdir(
        Path(contract["entry_point"]).parent
    )

    os.execve(
        command[0],
        command,
        environment,
    )


def main():

    os.umask(0o077)

    parser = argparse.ArgumentParser(
        description=__doc__,
    )

    parser.add_argument(
        "profile",
        choices=sorted(PROFILES),
    )

    parser.add_argument(
        "--repository",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--destination-parent",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--require-authorization",
        action="store_true",
    )

    parser.add_argument(
        "--run",
        action="store_true",
        help="Execute explicitly authorized deployment",
    )

    args = parser.parse_args()

    if args.run:

        execute_selected(
            args.repository,
            args.destination_parent,
            args.profile,
        )

        raise RuntimeError("Execution unexpectedly returned")

    contract = launch_contract(
        args.repository,
        args.destination_parent,
        args.profile,
        authorized=args.require_authorization,
    )

    print(json.dumps(
        contract,
        indent=2,
        sort_keys=True,
    ))


if __name__ == "__main__":
    main()
