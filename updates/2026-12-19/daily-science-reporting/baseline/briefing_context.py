import os
import hashlib
import json
import re
import subprocess

from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path


HOME = Path.home()

DIRECT = Path(
    "/srv/research/data/rubin/meteorology/direct-observatory"
)

CUMULATIVE = HOME / "rubin-live/cumulative/runs"
EUCLID = HOME / "rubin-euclid/reports"
REPO = HOME / "rubin-fink-astronomy"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text())


def verified(path, expected):
    if sha(path) != expected:
        raise ValueError(f"Fingerprint mismatch: {path.name}")
    return load(path)


def safe_child(parent, name):
    if Path(name).name != name:
        raise ValueError("Unexpected evidence filename")
    return parent / name


def collect_context(day, visits, output_root):
    result = {}

    result["direct_refresh_status"] = os.environ.get(
        "RUBIN_DIRECT_REFRESH_STATUS", "Not attempted during this run"
    )

    tz = ZoneInfo("America/New_York")

    start = datetime.combine(
        day - timedelta(days=1), time(17), tz
    ).astimezone(timezone.utc)

    end = datetime.combine(
        day, time(9), tz
    ).astimezone(timezone.utc)

    frames = {}
    invalid_receipts = 0
    current = start.date()

    while current <= end.date():
        directory = DIRECT / "sky" / current.strftime("%Y/%m/%d")

        for path in sorted(directory.glob("receipt-*.json")):
            try:
                receipt = load(path)
                meta = receipt["camera_metadata"][0]

                stamp = datetime.strptime(
                    meta["DateTimeOriginal"]
                    + meta["OffsetTimeOriginal"],
                    "%Y:%m:%d %H:%M:%S%z",
                ).astimezone(timezone.utc)

                if start <= stamp < end:
                    image = safe_child(directory, receipt["image"])
                    identity = receipt["sha256"]

                    if identity not in frames:
                        if sha(image) != identity:
                            raise ValueError("Sky image fingerprint mismatch")

                        frames[identity] = stamp.isoformat()

            except Exception:
                invalid_receipts += 1

        current += timedelta(days=1)

    epochs = sorted(frames.values())

    result["all_sky"] = {
        "verified_unique_frames": len(frames),
        "invalid_receipts": invalid_receipts,
        "first_capture_utc": epochs[0] if epochs else None,
        "last_capture_utc": epochs[-1] if epochs else None,
        "image_interpretation": "Not yet automated",
    }

    try:
        previous = day - timedelta(days=1)
        directory = DIRECT / "visits" / previous.isoformat()

        pointer = directory / "LATEST.json"
        receipt = load(pointer)

        parquet = safe_child(directory, receipt["parquet"])
        reconciliation = safe_child(
            directory, receipt["reconciliation"]
        )

        if sha(parquet) != receipt["sha256"]:
            raise ValueError("Official Parquet fingerprint mismatch")

        report = verified(
            reconciliation,
            receipt["reconciliation_sha256"],
        )

        if report["day_obs"] != int(previous.strftime("%Y%m%d")):
            raise ValueError("Official observation date mismatch")

        if report["official_parquet_sha256"] != receipt["sha256"]:
            raise ValueError("Reconciliation input mismatch")

        if report["schema_version"] != 2:
            raise ValueError("Unexpected reconciliation schema")

        reconciled_ids = set(report["matched_visit_ids"])
        reconciled_ids.update(
            report["local_only_visit_ids"]
        )

        result["official_visits"] = {
            "status": "VERIFIED",
            "source_url": receipt["url"],
            "retrieved_utc": receipt["retrieved_utc"],
            "reconciliation_path": str(reconciliation),
            "reconciliation_sha256": receipt["reconciliation_sha256"],
            "visit_population_agrees": set(visits) == reconciled_ids,
            "report": {
                k: v for k, v in report.items()
                if not k.endswith("_ids")
            },
        }

    except Exception as exc:
        result["official_visits"] = {
            "status": "UNAVAILABLE_OR_UNVERIFIED",
            "reason": str(exc),
        }

    try:
        pointer = load(CUMULATIVE / "LATEST.json")
        generation = pointer["generation"]

        if not re.fullmatch(r"\d{8}T\d{12}Z", generation):
            raise ValueError("Unexpected publication generation")

        directory = CUMULATIVE / generation

        manifest = verified(
            directory / "MANIFEST.json",
            pointer["manifest_sha256"],
        )

        entry = manifest["inventory"]["files"]["report.json"]

        report = verified(
            directory / "report.json",
            entry["sha256"],
        )

        result["cumulative_science"] = {
            "status": "VERIFIED",
            "generation": generation,
            "generated_utc": report.get("generated_utc"),
            "report_sha256": entry["sha256"],
            "report_status": report.get("status"),
            "total_unique_sources": report.get("total_unique_sources"),
            "tied_conflict_sources": report.get("tied_conflict_sources"),
            "archive_completeness": report.get("archive_completeness"),
            "distant_proposals": report.get("distant_proposals"),
            "distant_returncode": report.get("distant_returncode"),
            "extragalactic_returncode": report.get("extragalactic_returncode"),
            "extragalactic_counts": report.get("extragalactic_counts"),
            "extragalactic_quality_accounting": report.get(
                "extragalactic_quality_accounting"
            ),
            "watchlist": report.get("watchlist"),
        }

    except Exception as exc:
        result["cumulative_science"] = {
            "status": "UNAVAILABLE_OR_UNVERIFIED",
            "reason": str(exc),
        }

    try:
        candidates = sorted(EUCLID.glob("euclid-daily-*.json"))

        if not candidates:
            raise ValueError("No Euclid production report")

        path = candidates[-1]
        report = load(path)

        result["euclid_production"] = {
            "status": "AVAILABLE",
            "file": path.name,
            "sha256": sha(path),
            "cycle_id": report.get("cycle_id"),
            "started_utc": report.get("started_utc"),
            "completed_utc": report.get("completed_utc"),
            "cycle_status": report.get("status"),
            "inventory": report.get("inventory"),
            "warnings": report.get("warnings"),
        }

    except Exception as exc:
        result["euclid_production"] = {
            "status": "UNAVAILABLE",
            "reason": str(exc),
        }

    try:
        path = EUCLID / "euclid-status-latest.json"
        report = load(path)

        result["euclid_engineering"] = {
            "status": "AVAILABLE",
            "generated_utc": report.get("generated_utc"),
            "sha256": sha(path),
            "inventory": report.get("inventory"),
        }

    except Exception as exc:
        result["euclid_engineering"] = {
            "status": "UNAVAILABLE",
            "reason": str(exc),
        }

    notes = (
        output_root / day.strftime("%Y/%m/%d")
        / "research-notes.md"
    )

    result["research_notes"] = {
        "available": notes.is_file(),
        "sha256": sha(notes) if notes.is_file() else None,
        "content": notes.read_text() if notes.is_file() else None,
    }

    git = subprocess.run(
        ["git", "-C", str(REPO), "status", "--short", "--branch"],
        capture_output=True,
        text=True,
        timeout=15,
    )

    result["git"] = {
        "returncode": git.returncode,
        "status": git.stdout.splitlines()[:40],
    }

    return result


def render_context(context, mode):
    lines = ["", "## Official Rubin telescope activity", ""]

    sky = context["all_sky"]

    lines += [
        f"- Direct acquisition refresh: {context['direct_refresh_status']}",
        f"- Verified overnight all-sky frames: {sky['verified_unique_frames']}",
        f"- Invalid sky receipts: {sky['invalid_receipts']}",
        f"- First sky capture UTC: {sky['first_capture_utc']}",
        f"- Last sky capture UTC: {sky['last_capture_utc']}",
        "- Automated sky image interpretation remains pending.",
        "",
    ]

    direct = context["official_visits"]
    lines.append(f"- Evidence status: {direct['status']}")

    if direct["status"] == "VERIFIED":
        r = direct["report"]

        lines += [
            f"- Official day_obs: {r['day_obs']}",
            f"- Reconciliation generated UTC: {r['generated_utc']}",
            f"- Official exposures: {r['official_visits']}",
            f"- Official science exposures: "
            f"{r['official_exposure_types'].get('science', 0)}",
            f"- Locally represented visits: {r['local_distinct_visits']}",
            f"- Matching visit IDs: {r['matched_visits']}",
            f"- Band mismatches: {r['band_mismatch_count']}",
            f"- Briefing visit population agrees: "
            f"{direct['visit_population_agrees']}",
            "- Visit representation is not alert-acquisition completeness.",
            "",
            "### On-site exposure-time measurements",
            "",
            "| Quantity | Median | Available |",
            "|---|---:|---:|",
        ]

        for key, info in r["observatory_metrics"].items():
            median = info["median"]
            value = f"{median:.2f}" if median is not None else "Unavailable"
            lines.append(
                f"| {key} | {value} | {info['available']} |"
            )

    else:
        lines.append(f"- {direct['reason']}")

    science = context["cumulative_science"]

    lines += [
        "",
        "## Cumulative scientific investigations",
        "",
        f"- Evidence status: {science['status']}",
    ]

    if science["status"] == "VERIFIED":
        counts = science.get("extragalactic_counts") or {}

        lines += [
            f"- Publication generation: {science['generation']}",
            f"- Generated UTC: {science['generated_utc']}",
            f"- Distant-object proposals: {science['distant_proposals']}",
            f"- Extragalactic candidate groups: "
            f"{counts.get('candidate_object_filter_groups')}",
            f"- Unclassified candidate objects: "
            f"{counts.get('candidate_unique_objects')}",
            f"- Archive completeness: {science['archive_completeness']}",
            "- Candidate lists are not astronomical discovery counts.",
        ]

    else:
        lines.append(f"- {science['reason']}")

    for key, title in (
        ("euclid_production", "Euclid production cycle"),
        ("euclid_engineering", "Euclid engineering inventory"),
    ):
        item = context[key]

        lines += ["", f"## {title}", ""]

        if item["status"] != "AVAILABLE":
            lines.append(f"- Unavailable: {item['reason']}")
            continue

        lines.append(
            f"- Report UTC: "
            f"{item.get('generated_utc') or item.get('completed_utc') or item.get('started_utc')}"
        )

        if item.get("cycle_status") is not None:
            lines.append(
                f"- Cycle status: {item['cycle_status']}"
            )

        inventory = item.get("inventory") or {}

        for field in (
            "integrity",
            "targets",
            "queries",
            "catalog_sources",
            "catalog_matches",
            "image_products",
            "supplementary_records",
            "acquisition_attempts",
        ):
            if field in inventory:
                lines.append(f"- {field}: {inventory[field]}")

    if mode == "evening":
        lines += [
            "",
            "## Daily research findings and objective review",
            "",
        ]

        notes = context["research_notes"]

        if notes["available"]:
            lines.append(notes["content"])
        else:
            lines.append(
                "- Human-reviewed daily findings not yet recorded."
            )

        lines += [
            "",
            "## Repository publication readiness",
            "",
            "```text",
            *context["git"]["status"],
            "```",
            "",
            "- Archive validation and human approval remain required.",
            "- No automatic objective changes, commits or pushes performed.",
        ]

    return lines
