#!/usr/bin/env python3

import argparse
import os
import subprocess
import sys

from datetime import datetime, date, time
from pathlib import Path
from zoneinfo import ZoneInfo


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "mode",
        choices=["morning", "afternoon", "evening", "sky"],
    )
    parser.add_argument("--date")
    parser.add_argument("--output-root", type=Path)
    args = parser.parse_args()

    if not os.path.ismount("/srv/research"):
        raise SystemExit("Research storage unavailable")

    source = Path(__file__).resolve().parent
    now = datetime.now(ZoneInfo("America/New_York"))

    day = (
        date.fromisoformat(args.date)
        if args.date
        else now.date()
    )

    if args.mode == "sky":
        if time(9) <= now.time() < time(17):
            print("Outside scheduled overnight sky acquisition window.")
            return

        subprocess.run([
            sys.executable,
            str(source / "acquire_direct.py"),
            "sky",
        ], check=True)

        return

    schedules = {
        "morning": time(9, 30),
        "afternoon": time(13, 20),
        "evening": time(18, 15),
    }

    if not args.date and now.time() < schedules[args.mode]:
        print("Skipped premature persistent timer invocation.")
        return

    output = args.output_root or (
        Path.home() / "rubin-fink-astronomy/reports/daily"
    )

    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    try:
        subprocess.run([
            sys.executable,
            str(source / "acquire_direct.py"),
            "visits",
            "--date", day.isoformat(),
        ], timeout=180, check=True, env=env)

        env["RUBIN_DIRECT_REFRESH_STATUS"] = "SUCCESS"

    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        print("Direct Rubin acquisition unsuccessful:", exc)

        env["RUBIN_DIRECT_REFRESH_STATUS"] = (
            "FAILED_THIS_RUN; existing same-night evidence may be retained"
        )

    subprocess.run([
        sys.executable,
        str(source / "daily_briefing.py"),
        "--mode", args.mode,
        "--date", day.isoformat(),
        "--output-root", str(output),
    ], check=True, env=env)


if __name__ == "__main__":
    main()
