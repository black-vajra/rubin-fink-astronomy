"""Read-only infrastructure evidence consumption for scientific briefings."""

import hashlib
import json
import os

from datetime import datetime, timezone
from pathlib import Path


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(report, output, generation):

    root = Path(os.environ.get(
        "RUBIN_INFRASTRUCTURE_EVIDENCE_ROOT",
        "/srv/research/data/rubin/infrastructure-evidence"
    ))

    try:
        manifest = json.loads((root / "LATEST.json").read_bytes())

        revision = manifest["revision"]

        if not revision.isalnum():
            raise ValueError("Invalid review identifier")

        path = root / "reviews" / revision / "review.json"

        if path.stat().st_size > 1_000_000:
            raise ValueError("Infrastructure evidence exceeds size limit")

        raw = path.read_bytes()

        if sha(raw) != manifest["sha256"]:
            raise ValueError("Review fingerprint mismatch")

        review = json.loads(raw)

        if review["schema"] != "rubin-infrastructure-review/1":
            raise ValueError("Unsupported infrastructure schema")

        timestamp = datetime.fromisoformat(
            review["prepared_utc"].replace("Z", "+00:00")
        )

        if timestamp.utcoffset().total_seconds() != 0:
            raise ValueError("Review timestamp must be UTC")

        age = (datetime.now(timezone.utc) - timestamp).total_seconds()

        if age < 0:
            raise ValueError("Review timestamp is in the future")

        for key in ("producer", "priority_update"):
            if not isinstance(review[key], str):
                raise ValueError("Invalid review field: " + key)

        if not isinstance(review["notices"], list):
            raise ValueError("Notices must be a list")

        limitations = review["limitations"]

        if not isinstance(limitations, list) or not all(
            isinstance(item, str) for item in limitations
        ):
            raise ValueError("Invalid review limitations")

        for item in review["notices"]:
            if not isinstance(item, dict):
                raise ValueError("Invalid notice object")
            for key in (
                "organization", "classification", "availability",
                "source_url", "source_date", "scientific_impact"
            ):
                if not isinstance(item[key], str) or not item[key]:
                    raise ValueError("Invalid notice field: " + key)

        out = output / "infrastructure" / (
            report["mode"] + "-" + generation
        )
        out.mkdir(parents=True, exist_ok=False)

        evidence = out / "infrastructure-review.json"
        evidence.write_bytes(raw)

        return {
            "status": "AVAILABLE" if age <= 86400 else "STALE",
            "prepared_utc": review["prepared_utc"],
            "age_hours": round(age / 3600, 2),
            "producer": review["producer"],
            "notices": review["notices"],
            "priority_update": review["priority_update"],
            "limitations": review["limitations"],
            "evidence": evidence.relative_to(output).as_posix(),
            "sha256": sha(raw)
        }

    except FileNotFoundError as exc:
        return {"status": "UNAVAILABLE", "reason": str(exc)}

    except Exception as exc:
        return {"status": "REVIEW_REQUIRED", "reason": str(exc)}


def render(result):

    lines = [
        "",
        "## Astronomical infrastructure availability and cybersecurity",
        "",
        f"- Evidence status: {result['status']}"
    ]

    if "notices" not in result:
        return lines + [
            f"- Reason: {result.get('reason', 'Unavailable')}",
            "- Absence of a report does not establish normal operations.",
            ""
        ]

    lines += [
        f"- Review prepared UTC: {result['prepared_utc']}",
        f"- Review age: {result['age_hours']} hours",
        f"- Evidence producer: {result['producer']}",
        f"- Evidence: `{result['evidence']}`",
        f"- SHA256: `{result['sha256']}`"
    ]

    for item in result["notices"]:
        lines += [
            "",
            f"### {item['organization']}",
            "",
            f"- Classification: {item['classification']}",
            f"- Availability: {item['availability']}",
            f"- Scientific impact: {item['scientific_impact']}",
            f"- Source date: {item['source_date']}",
            f"- Official source: {item['source_url']}"
        ]

    lines += [
        "",
        "### Priority infrastructure update",
        "",
        result["priority_update"],
        ""
    ]

    lines += [f"- {x}" for x in result["limitations"]]

    return lines + [""]


def render_daily_security(result):

    lines = [
        "",
        "## Astronomical infrastructure availability and cybersecurity",
        "",
        "### Daily Security Review",
        "",
        f"- Evidence status: {result['status']}"
    ]

    if "notices" not in result:
        return lines + [
            f"- Reason: {result.get('reason', 'Unavailable')}",
            "- No conclusion about current security conditions "
            "can be drawn from unavailable evidence.",
            ""
        ]

    lines += [
        f"- Review prepared UTC: {result['prepared_utc']}",
        f"- Review age: {result['age_hours']} hours",
        f"- Evidence producer: {result['producer']}",
        f"- Notices included: {len(result['notices'])}",
        "",
        "#### Priority security and availability update",
        "",
        result["priority_update"],
        ""
    ]

    if result["status"] == "STALE":
        lines += [
            "- WARNING: This review may not reflect current conditions.",
            ""
        ]

    for item in result["notices"]:
        lines += [
            f"- **{item['organization']}** — "
            f"{item['classification']}; "
            f"availability: {item['availability']}.",
            f"  - Scientific impact: {item['scientific_impact']}",
            f"  - Source ({item['source_date']}): {item['source_url']}"
        ]

    if not result["notices"]:
        lines.append(
            "- No notices included in the supplied review. "
            "This does not establish an absence of incidents."
        )

    lines += [
        "",
        "#### Evidence and limitations",
        "",
        f"- Preserved evidence: `{result['evidence']}`",
        f"- SHA256: `{result['sha256']}`"
    ]

    lines += [f"- {item}" for item in result["limitations"]]

    return lines + [""]
