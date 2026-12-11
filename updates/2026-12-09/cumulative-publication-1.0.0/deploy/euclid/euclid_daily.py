#!/usr/bin/env python3
"""Daily Euclid acquisition orchestration. No scientific analysis."""

import argparse
import csv
import fcntl
import json
import re
import sqlite3
import subprocess
import sys
import traceback

from datetime import datetime, timezone, timedelta
from pathlib import Path

from euclid_storage import check, sha, now

HOME = Path.home()
ROOT = HOME / "rubin-euclid"
RUNS = HOME / "rubin-live/cumulative/runs"
MODULES = Path(__file__).resolve().parent
REPORTS = ROOT / "reports"


def stamp():
    return datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )


def publish(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n"
    )
    temporary.replace(path)


def select_shortlist(*, with_provenance=False):
    """Consume only a verified authoritative cumulative generation."""

    shared = Path(__file__).resolve().parents[1] / "shared"

    if not shared.is_dir():
        raise RuntimeError("Missing release generation reader")

    sys.path.insert(0, str(shared))

    from storage_policy import StorageRoot
    from generation_selection import read_latest
    from output_policy import is_shared

    if not RUNS.is_dir():
        raise RuntimeError("No authoritative cumulative generation available")

    storage = StorageRoot(
        RUNS.resolve(),
        shared_gid=3000 if is_shared(RUNS) else None,
    )

    required = ('report.json', 'index.html', 'RELOCATION.json', 'distant-input/measurements.avro', 'extragalactic-input.sqlite3', 'extragalactic/results.json', 'extragalactic/report.html', 'extragalactic/report.md', 'extragalactic/all-scored.csv', 'extragalactic/shortlist.csv', 'extragalactic.log', 'watchlist/report.json', 'watchlist/report.html')

    pointer = read_latest(
        storage,
        required_files=required,
    )

    if pointer is None:
        raise RuntimeError("No authoritative cumulative generation available")

    run = storage.root / pointer["generation"]

    report = run / "report.json"
    shortlist = run / "extragalactic/shortlist.csv"

    r = json.loads(report.read_text())

    if r.get("status") != "LOCAL REPORTS COMPLETE":
        raise RuntimeError("Selected generation has no completed local analysis")

    if r.get("extragalactic_returncode") != 0:
        raise RuntimeError("Selected extragalactic analysis failed")

    if r.get("distant_returncode", 0) != 0:
        raise RuntimeError("Selected distant analysis failed")

    if r["ingestion"]["errors"]:
        raise RuntimeError("Selected generation contains ingestion failures")

    with shortlist.open(newline="") as stream:

        reader = csv.DictReader(stream)

        if not {
            "object_id", "ra", "dec", "score"
        }.issubset(reader.fieldnames or []):

            raise RuntimeError("Invalid selected shortlist schema")

        rows = list(reader)

    counts = r["extragalactic_counts"]

    if len(rows) != counts["candidate_object_filter_groups"]:
        raise RuntimeError("Selected shortlist group count mismatch")

    if len({row["object_id"] for row in rows}) != counts["candidate_unique_objects"]:
        raise RuntimeError("Selected shortlist object count mismatch")

    if read_latest(
        storage,
        required_files=required,
    ) != pointer:

        raise RuntimeError("Authoritative selection changed during shortlist validation")

    if with_provenance:

        manifest = json.loads(
            (run / "MANIFEST.json").read_bytes()
        )

        shortlist_sha256 = sha(shortlist.read_bytes())

        expected = manifest["inventory"]["files"][
            "extragalactic/shortlist.csv"
        ]["sha256"]

        if shortlist_sha256 != expected:
            raise RuntimeError("Shortlist fingerprint changed")

        if read_latest(
            storage,
            required_files=required,
        ) != pointer:
            raise RuntimeError(
                "Selection changed during provenance capture"
            )

        return shortlist, {
            "selected_generation": pointer,
            "shortlist_sha256": shortlist_sha256,
            "shortlist_rows": len(rows),
            "unique_objects": len({
                row["object_id"] for row in rows
            }),
        }

    return shortlist


def refresh_due():
    for p in sorted(
        REPORTS.glob("coverage-refresh-*.json"),
        reverse=True
    ):
        try:
            r = json.loads(p.read_text())

            if r["status"] != "COMPLETE":
                continue

            completed = datetime.fromisoformat(r["completed_utc"])

            return (
                datetime.now(timezone.utc) - completed
                >= timedelta(days=7)
            )

        except (ValueError, KeyError, OSError):
            continue

    return True


def inventory():
    con = sqlite3.connect(
        (ROOT / "euclid.sqlite3").as_uri() + "?mode=ro",
        uri=True, timeout=30
    )

    try:
        con.execute("BEGIN")
        check(con)

        result = {"integrity": "PASS"}

        for table in (
            "targets",
            "queries",
            "catalog_sources",
            "catalog_matches",
            "image_products",
            "coverage_maps",
            "supplementary_records",
            "supplementary_occurrences",
            "acquisition_attempts",
            "shortlist_registrations"
        ):
            result[table] = con.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

        for table in ("base_queue", "supplementary_queue"):
            result[table] = dict(con.execute(
                f"""SELECT status, COUNT(*)
                    FROM {table}
                    GROUP BY status"""
            ))

        return result

    finally:
        con.close()


def execute(report, directory, module, *arguments):
    command = [
        sys.executable,
        "-B",
        str(MODULES / f"euclid_{module}.py"),
        *map(str, arguments)
    ]

    logfile = directory / f"{module}.log"

    step = {
        "module": module,
        "command": command,
        "started_utc": now(),
        "log": str(logfile)
    }

    report["steps"].append(step)

    print("START:", module, flush=True)

    try:
        with logfile.open("w") as log:
            completed = subprocess.run(
                command,
                cwd=MODULES,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=3600
            )

        step["returncode"] = completed.returncode

        print(
            "FINISH:", module, completed.returncode,
            flush=True
        )

        if completed.returncode:
            raise RuntimeError(
                f"{module} failed; inspect {logfile}"
            )

    finally:
        step["completed_utc"] = now()

    return logfile.read_text()


def cycle(offline=False):
    cycle_id = stamp()
    directory = ROOT / "daily" / cycle_id
    directory.mkdir(parents=True, exist_ok=False)

    output = REPORTS / f"euclid-daily-{cycle_id}.json"

    report = {
        "cycle_id": cycle_id,
        "started_utc": now(),
        "offline": offline,
        "status": "RUNNING",
        "steps": [],
        "warnings": []
    }

    publish(output, report)

    try:
        shortlist, provenance = select_shortlist(
            with_provenance=True
        )

        report["shortlist"] = str(shortlist)
        report["shortlist_sha256"] = provenance["shortlist_sha256"]
        report["cumulative_input"] = provenance

        print("SHORTLIST:", shortlist, flush=True)

        execute(
            report, directory, "register",
            "--shortlist", shortlist, "--apply"
        )

        if refresh_due() and not offline:
            try:
                execute(report, directory, "refresh")
            except Exception as exc:
                report["warnings"].append(
                    "Coverage refresh failed; retained maps: "
                    + str(exc)
                )

        elif offline:
            print("REFRESH: skipped in offline mode")
        else:
            print("REFRESH: not due")

        previous = set(REPORTS.glob("euclid-*.json"))

        execute(
            report, directory, "acquire",
            "--coverage-only", "--radius", "10"
        )

        coverage = []

        for path in set(REPORTS.glob("euclid-*.json")) - previous:
            if not re.fullmatch(
                r"euclid-\d{8}T\d{12}Z\.json", path.name
            ):
                continue

            r = json.loads(path.read_text())

            if (
                r.get("coverage_only") is True
                and r.get("completed_utc")
                and r.get("radius_arcsec") == 10
            ):
                coverage.append(path)

        if len(coverage) != 1:
            raise RuntimeError(
                "Expected exactly one new coverage report"
            )

        report["coverage_report"] = str(coverage[0])

        base_args = [
            "--coverage-report", str(coverage[0]),
            "--budget", "10"
        ]

        if not offline:
            base_args.append("--run")

        execute(
            report, directory, "queue", *base_args
        )

        supplementary_args = [
            "--batch-size", "25",
            "--request-budget", "30"
        ]

        if not offline:
            supplementary_args.append("--run")

        execute(
            report, directory, "supplementary",
            *supplementary_args
        )

        report["inventory"] = inventory()

        report["status"] = (
            "COMPLETE_WITH_WARNINGS"
            if report["warnings"]
            else "COMPLETE"
        )

        return 0

    except Exception as exc:
        report["status"] = "FAILED"
        report["error"] = str(exc)
        traceback.print_exc()
        return 1

    finally:
        report["completed_utc"] = now()

        publish(output, report)

        print("STATUS:", report["status"])
        print("REPORT:", output)


def status_report():
    latest = None

    for p in sorted(
        REPORTS.glob("euclid-daily-*.json"),
        reverse=True
    ):
        r = json.loads(p.read_text())

        if not r.get("offline"):
            latest = r
            break

    result = {
        "generated_utc": now(),
        "latest_production_cycle": latest,
        "inventory": inventory()
    }

    output = REPORTS / f"euclid-status-{stamp()}.json"

    publish(output, result)
    publish(REPORTS / "euclid-status-latest.json", result)

    print(json.dumps(result, indent=2))
    print("REPORT:", output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)

    mode = parser.add_mutually_exclusive_group()

    mode.add_argument("--offline", action="store_true")
    mode.add_argument("--report-only", action="store_true")

    args = parser.parse_args()

    REPORTS.mkdir(parents=True, exist_ok=True)

    if args.report_only:
        status_report()
        return 0

    with (ROOT / ".daily.lock").open("a") as f:
        try:
            fcntl.flock(
                f, fcntl.LOCK_EX | fcntl.LOCK_NB
            )
        except BlockingIOError:
            raise SystemExit("Daily Euclid cycle already running")

        return cycle(offline=args.offline)


if __name__ == "__main__":
    sys.exit(main())
