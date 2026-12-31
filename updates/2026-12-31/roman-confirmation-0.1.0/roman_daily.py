"""Bounded Roman metadata-only research coordinator."""

import fcntl
import hashlib
import json
import tempfile

from pathlib import Path

from roman_targets import approved_requests
from roman_query import run_query, now
from roman_storage import verify_query_run


MAX_TARGETS = 3


def run_cycle(con, output_parent, max_targets=3, query=run_query, request_ids=None):
    if type(max_targets) is not int or not 1 <= max_targets <= MAX_TARGETS:
        raise ValueError("Invalid cycle target limit")

    parent = Path(output_parent)
    parent.mkdir(parents=True, exist_ok=True)

    with (parent / ".cycle.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)

        out = Path(tempfile.mkdtemp(
            prefix="roman-cycle-", dir=parent
        ))

        requests = approved_requests(con)
        if request_ids is None:
            selected = requests[:max_targets]
        else:
            by_id = {r["request_id"]: r for r in requests}
            if (len(request_ids) > max_targets or len(set(request_ids)) != len(request_ids)
                    or any(i not in by_id for i in request_ids)):
                raise ValueError("Invalid approved selection")
            selected = [by_id[i] for i in request_ids]

        summary = {
            "started_utc": now(),
            "approved_requests": len(requests),
            "selected_requests": len(selected),
            "deferred_requests": len(requests) - len(selected),
            "status": "STARTED",
            "product_downloads": 0,
            "results": []
        }

        (out / "cycle-start.json").write_text(
            json.dumps(summary, indent=2)
        )

        (out / "selected-requests.json").write_text(
            json.dumps(selected, indent=2)
        )

        for request in selected:
            result = {
                "request_id": request["request_id"],
                "origin": request["origin"],
                "purpose": request["purpose"]
            }

            try:
                evidence, receipt = query(
                    request["request_id"],
                    request["ra_deg"],
                    request["dec_deg"],
                    out / "queries",
                    radius=1.0,
                    limit=20
                )

                result["evidence"] = str(
                    evidence.relative_to(out)
                )

                verification = verify_query_run(evidence)

                if (
                    receipt["target_id"] != request["request_id"]
                    or receipt["ra_deg"] != request["ra_deg"]
                    or receipt["dec_deg"] != request["dec_deg"]
                ):
                    raise ValueError("Request identity mismatch")

                result.update(verification)

            except Exception as exc:
                result["integrity"] = "REVIEW_REQUIRED"
                result["error"] = str(exc)

            summary["results"].append(result)

        if not selected:
            summary["status"] = "NO_APPROVED_TARGETS"

        elif all(
            r.get("integrity") == "PASS"
            and r.get("query_status") != "QUERY_FAILED"
            for r in summary["results"]
        ):
            summary["status"] = "COMPLETE"

        else:
            summary["status"] = "REVIEW_REQUIRED"

        summary["completed_utc"] = now()

        temporary = out / "cycle.tmp"
        temporary.write_text(
            json.dumps(summary, indent=2) + "\n"
        )
        temporary.replace(out / "cycle.json")

        files = sorted(
            p for p in out.rglob("*") if p.is_file()
        )

        with (out / "CYCLE-SHA256SUMS").open("x") as stream:
            for path in files:
                with path.open("rb") as source:
                    digest = hashlib.file_digest(
                        source, "sha256"
                    ).hexdigest()

                stream.write(
                    f"{digest}  {path.relative_to(out)}\n"
                )

        return out, summary
