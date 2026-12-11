#!/usr/bin/env python3
"""Versioned Euclid coverage refresh. No scientific analysis."""

import argparse
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from mocpy import MOC
from euclid_storage import connect, check, lock, sha, now

ROOT = Path.home() / "rubin-euclid"

DR1 = "https://nasa-irsa-euclid-dr1.s3.amazonaws.com/dr1/MOC/"
Q1 = "https://nasa-irsa-euclid-q1.s3.amazonaws.com/q1/MOC/"

SOURCES = {
    name: DR1 + name for name in (
        "euclid_dr1_deep.moc.moc.fits",
        "euclid_dr1_wide.moc.moc.fits",
        "euclid_dr1_mer_catalogue_deep_mode.moc.fits",
        "euclid_dr1_mer_catalogue_deep_survey.moc.fits",
        "euclid_dr1_mer_catalogue_wide_mode.moc.fits",
        "euclid_dr1_mer_catalogue_wide_survey.moc.fits",
    )
}

SOURCES["euclid_q1.moc.fits"] = Q1 + "euclid_q1.moc.fits"

LIMIT = 32 * 1024 * 1024


def refresh(con, root):
    stamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )
    directory = root / "raw/moc/refresh" / stamp
    directory.mkdir(parents=True, exist_ok=False)

    report = {
        "started_utc": now(),
        "status": "INCOMPLETE",
        "maps": []
    }
    pending = []

    try:
        for name, url in SOURCES.items():
            entry = {"catalog": name, "url": url}
            report["maps"].append(entry)

            print("REQUEST:", name, flush=True)

            request = urllib.request.Request(
                url,
                headers={"User-Agent": "Rubin-Euclid-Watch/1.0"}
            )

            with urllib.request.urlopen(
                request, timeout=90
            ) as response:
                data = response.read(LIMIT + 1)

            path = directory / name
            path.write_bytes(data)

            if len(data) > LIMIT:
                raise ValueError("Response exceeds size limit")

            digest = sha(data)
            moc = MOC.from_fits(str(path))

            if moc.empty():
                raise ValueError("Empty coverage map: " + name)

            fraction = float(moc.sky_fraction)

            if not 0 < fraction <= 1:
                raise ValueError("Invalid sky coverage")

            existing = con.execute(
                """SELECT sha256, raw_path
                   FROM coverage_maps
                   WHERE catalog=?
                   ORDER BY retrieved_utc DESC, sha256 DESC
                   LIMIT 1""",
                (name,)
            ).fetchone()

            unchanged = False

            if existing:
                old_hash, old_path = existing
                if sha((root / old_path).read_bytes()) != old_hash:
                    raise ValueError("Existing map integrity failure")

                unchanged = old_hash == digest

            rel = str(path.relative_to(root))

            entry.update({
                "sha256": digest,
                "bytes": len(data),
                "sky_fraction": fraction,
                "raw_path": rel,
                "status": "UNCHANGED" if unchanged else "CHANGED"
            })

            if not unchanged:
                known = con.execute(
                    """SELECT raw_path FROM coverage_maps
                       WHERE catalog=? AND sha256=?""",
                    (name, digest)
                ).fetchone()

                if known:
                    raise ValueError(
                        "Previously superseded map returned; "
                        "manual review required: " + name
                    )

                pending.append(
                    (name, digest, rel, now())
                )

            print(
                entry["status"], name,
                len(data), "bytes", flush=True
            )

        with con:
            con.executemany(
                """INSERT INTO coverage_maps
                   (catalog,sha256,raw_path,retrieved_utc)
                   VALUES(?,?,?,?)""",
                pending
            )
            check(con)

        report["status"] = "COMPLETE"
        report["changed"] = len(pending)
        report["unchanged"] = len(SOURCES) - len(pending)

        print("Changed maps:", len(pending))
        print("Unchanged maps:", len(SOURCES) - len(pending))
        print("Integrity and foreign keys: PASS")

    except Exception as exc:
        report["error"] = str(exc)
        raise

    finally:
        report["completed_utc"] = now()
        reports = root / "reports"
        reports.mkdir(exist_ok=True)
        output = reports / f"coverage-refresh-{stamp}.json"
        output.write_text(json.dumps(report, indent=2))
        print("Report:", output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()

    with lock(args.root):
        con = connect(args.root)
        try:
            check(con)
            refresh(con, args.root)
        finally:
            con.close()


if __name__ == "__main__":
    main()
