import fcntl
import hashlib
import json
import os
import subprocess

from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from radio_review import sidecar, eligible, stable
from orville_local_optical import build_local, normalise_utc

HOME = Path.home()

PILOT = HOME / (
    "rubin-live/reports/orville-correlation/"
    "20261223T165717Z"
)

PILOT_SHA = (
    "6da36206e07b481c3c9649575652abfb3"
    "9a7ba1a2f963ff543f8be92582edf23"
)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def encode(obj):
    return json.dumps(
        obj, indent=2, allow_nan=False
    ).encode() + b"\n"

def seed_watchlist():
    report_bytes = (
        PILOT / "radio-correlation.json"
    ).read_bytes()

    assert digest(report_bytes) == PILOT_SHA

    result = json.loads(report_bytes)

    raw = (PILOT / "referral.json").read_bytes()

    assert digest(raw) == result["referral_sha256"]

    referral = json.loads(raw)

    return {
        c["object_id"]: c
        for c in referral["candidates"]
    }

def build(report, output, generation, source_output=None):

    if report["mode"] != "morning":
        return {"status": "NOT_SCHEDULED"}

    try:
        source_output = source_output or output

        recurrence_ref = report["recurring_object_investigation"]

        local_fallback = recurrence_ref["status"] == "UNAVAILABLE"
        recurring_sha = None
        optical_context = {
            "optical_evidence_mode": "VALIDATED_RECURRENCE"
        }

        if not local_fallback:
            rec = sidecar(
                report, source_output, generation,
                "recurring_object_investigation"
            )

            assert rec["reference_membership_sha256"] == stable(
                report["measurements"]
            )

            assert rec["candidate_generation"] == (
                report["context"]["cumulative_science"]["generation"]
            )

            recurring_sha = recurrence_ref["sha256"]

        radio_ref = report.get("radio_followup", {})
        radio_status = radio_ref.get("status", "UNAVAILABLE")

        if radio_status == "PASS":
            assert not local_fallback
            radio = sidecar(
                report, source_output, generation,
                "radio_followup"
            )

            assert radio["rubin_generation"] == rec["candidate_generation"]
            review_mode = "FULL_COORDINATED_REVIEW"
            recommendations = radio["recommendations"]
            review_sha = radio_ref["sha256"]
        else:
            review_mode = "EXISTING_WATCHLIST_ONLY"
            recommendations = []
            review_sha = None

        state = Path(os.environ.get(
            "RUBIN_ORVILLE_STATE_ROOT",
            str(HOME / "rubin-live/reports/orville-correlation/state")
        ))

        state.mkdir(parents=True, exist_ok=True)

        watchfile = state / "watchlist-v1.json"

        with (state / ".lock").open("a") as lock:

            fcntl.flock(lock, fcntl.LOCK_EX)

            watch = (
                json.loads(watchfile.read_text())
                if watchfile.exists()
                else seed_watchlist()
            )

            prior_watch_sha = digest(encode(watch))

            if local_fallback:
                rec, optical_context = build_local(
                    report, watch, output, generation
                )

            for r in recommendations:

                oid = str(r["object_id"])
                a = r["anchor"]

                if oid not in watch:
                    watch[oid] = {
                        "object_id": oid,
                        "ra_deg": a["ra"],
                        "dec_deg": a["dec"],
                        "observations": []
                    }

            for m in rec["current_measurements"]:

                oid = str(m["object_id"])

                if oid not in watch:
                    continue

                if m.get("state") != "active" or not eligible(m):
                    continue

                entry = {
                    "source_id": str(m["source_id"]),
                    "utc": normalise_utc(m["utc"]),
                    "band": m["band"],
                    "detection_sha256": m["detection_sha256"]
                }

                observations = watch[oid]["observations"]

                key = (
                    entry["source_id"],
                    entry["detection_sha256"]
                )

                if not any((
                    x["source_id"],
                    x["detection_sha256"]
                ) == key for x in observations):

                    observations.append(entry)

            temp = watchfile.with_suffix(".tmp")
            temp.write_bytes(encode(watch))
            temp.replace(watchfile)

        day = date.fromisoformat(report["report_day"])
        earliest = (day - timedelta(days=2)).isoformat()
        latest = day.isoformat()

        candidates = []

        for c in watch.values():

            recent = [
                x for x in c["observations"]
                if earliest <= x["utc"][:10] <= latest
            ]

            if recent:
                candidates.append(
                    dict(c, observations=recent)
                )

        # Explicit resource bound; retain unscreened candidates.
        planned = []
        budget = 500
        deferred = 0

        for c in sorted(
            candidates,
            key=lambda x: max(
                y["utc"] for y in x["observations"]
            ),
            reverse=True
        ):
            rows = sorted(
                c["observations"],
                key=lambda x: x["utc"],
                reverse=True
            )

            chosen = rows[:budget]

            deferred += len(rows) - len(chosen)
            budget -= len(chosen)

            if chosen:
                planned.append(dict(c, observations=[
                    dict(o, utc=normalise_utc(o["utc"]))
                    for o in chosen
                ]))

        if not planned:
            return {
                "status": "NO_RECENT_OPTICAL_EPOCHS",
                **optical_context,
                "watchlist_count": len(watch),
                "review_mode": review_mode,
                "radio_review_status": radio_status
            }

        referral = {
            "schema": "rubin-orville-referral/1",
            "publication_generation": rec["candidate_generation"],
            "briefing_generation": generation,
            "optical_review_sha256": review_sha,
            "recurring_evidence_sha256": recurring_sha,
            "optical_evidence_mode": optical_context["optical_evidence_mode"],
            "local_optical_evidence_sha256": optical_context.get(
                "local_optical_evidence_sha256"
            ),
            "review_mode": review_mode,
            "radio_review_status": radio_status,
            "prior_watchlist_sha256": prior_watch_sha,
            "candidates": planned
        }

        raw = encode(referral)

        remote = (
            'LD_LIBRARY_PATH="$HOME/radio-dev-orville/native/lib" '
            '"$HOME/radio-dev-orville/.venv/bin/python" '
            '"$HOME/radio-dev-orville/bin/orville-correlate-v1.py"'
        )

        response = subprocess.run(
            [
                "ssh", "-T",
                "-o", "BatchMode=yes",
                "-o", "ConnectTimeout=8",
                "sable-hp-lan", remote
            ],
            input=raw,
            capture_output=True,
            timeout=45,
            check=True
        )

        data = json.loads(response.stdout)

        assert data["schema"] == \
            "rubin-orville-correlation/1"

        assert data["referral_sha256"] == digest(raw)

        assert data["publication_generation"] == \
            referral["publication_generation"]

        assert data["scientific_status"] == \
            "METADATA_SCREENING_ONLY"

        assert data["candidate_count"] == len(planned)

        expected = Counter(
            (c["object_id"], obs["source_id"], station)
            for c in planned
            for obs in c["observations"]
            for station in ("LWA-SV", "LWA-NA", "LWA1")
        )

        actual = Counter(
            (x["object_id"], x["optical_source_id"], x["station"])
            for x in data["comparisons"]
        )

        assert actual == expected

        counts = dict(Counter(
            x["status"] for x in data["comparisons"]
        ))

        assert counts == data["status_counts"]

        out = output / "orville-followup" / generation
        out.mkdir(parents=True, exist_ok=False)

        (out / "referral.json").write_bytes(raw)
        (out / "radio-correlation.json").write_bytes(
            response.stdout
        )

        return {
            "status": "PASS",
            **optical_context,
            "scientific_status": "METADATA_SCREENING_ONLY",
            "review_mode": review_mode,
            "radio_review_status": radio_status,
            "watchlist_count": len(watch),
            "candidate_count": len(planned),
            "deferred_optical_epochs": deferred,
            "status_counts": counts,
            "unique_acquisition_files": len(
                data["unique_acquisition_files"]
            ),
            "evidence": (
                out / "radio-correlation.json"
            ).relative_to(output).as_posix(),
            "sha256": digest(response.stdout),
            "referral_sha256": digest(raw)
        }

    except Exception as exc:
        return {
            "status": "UNAVAILABLE",
            "reason": str(exc) or type(exc).__name__
        }

def _render_original(p):

    if p["status"] == "NOT_SCHEDULED":
        return []

    lines = [
        "",
        "## Contemporary radio coverage — Orville",
        "",
        f"- Validation: {p['status']}",
        f"- Coverage review mode: {p.get('review_mode', 'UNAVAILABLE')}",
        f"- Coordinated radio review: {p.get('radio_review_status', 'UNAVAILABLE')}"
    ]

    if p["status"] != "PASS":
        return lines + [
            f"- Reason: {p.get('reason', p['status'])}",
            "- Unavailable radio evidence is not a non-detection.",
            ""
        ]

    lines += [
        f"- Persistent watchlist: {p['watchlist_count']} objects",
        f"- Candidates screened: {p['candidate_count']}",
        f"- Deferred optical epochs: {p['deferred_optical_epochs']}",
        f"- Unique prospective radio files: {p['unique_acquisition_files']}",
        f"- Evidence: `{p['evidence']}`",
        f"- SHA256: `{p['sha256']}`",
        ""
    ]

    lines.extend(
        f"- {key}: {count}"
        for key, count in sorted(p["status_counts"].items())
    )

    return lines + [
        "",
        "- Potential coverage remains nominal and geometry-screened.",
        "- Decoded coverage, sensitivity and associations are unverified.",
        "- Metadata search only; no bulk acquisition performed.",
        ""
    ]


def render(p):
    lines = _render_original(p)

    if p.get("local_optical_evidence"):
        lines += [
            "- Optical evidence: PROVISIONAL_LOCAL_OPTICAL",
            "- Official recurrence validation remains unavailable.",
            "- Existing watchlist only; no new scientific referrals.",
            f"- Local optical evidence: {p['local_optical_evidence']}",
            f"- Local evidence SHA256: {p['local_optical_evidence_sha256']}",
            f"- Locally validated epochs: {p['local_eligible_count']}",
            ""
        ]

    return lines
