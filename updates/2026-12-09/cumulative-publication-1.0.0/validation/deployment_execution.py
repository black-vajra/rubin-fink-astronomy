"""Network-isolated entry-point and launcher acceptance."""

import importlib.util
import os
import subprocess
import sys

from pathlib import Path
from unittest.mock import patch

root = Path(__file__).resolve().parent.parent

spec = importlib.util.spec_from_file_location(
    "launcher",
    root / "launch-candidate.py",
)

launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)

repo = Path(sys.argv[1])
parent = Path(sys.argv[2])
work = Path(sys.argv[3])

profiles = (
    "general",
    "quasar",
    "cumulative",
    "euclid",
    "euclid-report",
)

# Check the actual execution gate without allowing execve.
print("=== UNAUTHORIZED EXECUTION GATE ===")

for profile in profiles:

    with patch.object(launcher.os, "execve") as execute:

        try:

            launcher.execute_selected(
                repo, parent, profile
            )

        except RuntimeError as exc:

            assert "Activation is not authorized" in str(exc)

        else:

            raise AssertionError(
                "Unauthorized execution accepted"
            )

        execute.assert_not_called()

    print("PASS:", profile, "execution refused")

print()
print("=== ACTUAL ENTRY-POINT IMPORT AND CLI ACCEPTANCE ===")

private_home = work / "execution-home"

private_home.mkdir(mode=0o700)

environment = {
    key: value
    for key, value in os.environ.items()
    if not key.startswith("PYTHON")
}

environment["HOME"] = str(private_home)

for profile in profiles:

    contract = launcher.launch_contract(
        repo,
        parent,
        profile,
    )

    command = launcher.execution_command(
        contract,
        help_only=True,
    )

    result = subprocess.run(
        command,
        cwd=Path(contract["entry_point"]).parent,
        env=environment,
        capture_output=True,
        text=True,
        timeout=30,
    )

    output = result.stdout + result.stderr

    (work / f"HELP-{profile}.log").write_text(output)

    if result.returncode != 0:

        print(output)

        raise RuntimeError(
            f"Entry point failed: {profile}"
        )

    assert "usage:" in result.stdout.lower(), output

    print("PASS:", profile, "actual imports and CLI")

print()
print("=== VERIFY EXECUTION CONTRACT ===")

for profile in profiles:

    contract = launcher.launch_contract(
        repo,
        parent,
        profile,
    )

    command = launcher.execution_command(contract)

    assert command[0] == contract["python"]
    assert command[1:4] == ["-I", "-B", "-c"]
    assert command[5] == contract["entry_point"]
    assert command[6] == contract["shared_modules"]
    assert command[7:] == contract["arguments"]

    print("PASS:", profile, "execution arguments")

assert not list(private_home.glob(".finkclient/*"))

print("PASS: No credentials provisioned or accessed in fixture")
print("PASS: All operational execution gates remain closed")
print("PASS: Deployment execution acceptance")
