"""Independent verification of published watchlist evidence."""

import csv
import hashlib

from collections import defaultdict
from pathlib import Path

from astropy.time import Time

from generation_manifest import verify_generation
from photometry_policy import number, quality
from watchlist_storage import (
    decode_json,
    exact_identifier,
    validate_retrieval,
)


WATCH = {'171141216913588260': 'PGC 766016', '313774266976305153': 'Quasar crossmatch',
         '313862200773574662': 'Science-image high', '170653056044630027': 'AT 2019hkw'}


FIELDS = (
    "source_id",
    "band",
    "observation_utc",
    "difference_flux_njy",
    "difference_flux_error_njy",
    "science_flux_njy",
    "science_flux_error_njy",
    "quality_exclusions",
)


class WatchlistArtifactError(RuntimeError):
    """Incomplete or inconsistent watchlist scientific evidence."""


def require(condition, message):

    if not condition:
        raise WatchlistArtifactError(message)


def digest(raw):

    return hashlib.sha256(raw).hexdigest()


def csv_value(value):

    return "" if value is None else str(value)


def validate_watchlist_artifacts(root, entries):

    root = Path(root)

    require(isinstance(entries, list), "Invalid watchlist report")

    seen = set()
    expected = {"report.json", "report.html"}

    retained_count = 0
    photometry_count = 0

    for entry in entries:

        oid = entry["object_id"]

        require(
            isinstance(oid, str)
            and exact_identifier(oid) == oid
            and oid not in seen,
            "Invalid or duplicate watchlist identity",
        )

        require(
            oid in WATCH and entry.get("label") == WATCH[oid],
            "Unexpected watchlist target or label",
        )

        seen.add(oid)

        status = entry["status"]

        require(
            status in {
                "success",
                "cached_success_recent",
                "offline_not_requested",
            },
            "Unsuccessful watchlist retrieval",
        )

        pointer = entry.get("retained_retrieval")

        if pointer is None:

            require(
                status == "offline_not_requested",
                "Successful retrieval lacks retained evidence",
            )

            require(
                entry.get("last_success_utc") is None
                and "retained_response_sha256" not in entry
                and "quality_checked_photometry" not in entry,
                "Uninitialized cache claims retained results",
            )

            continue

        require(
            isinstance(pointer, dict)
            and set(pointer) == {
                "schema_version",
                "generation",
                "manifest_sha256",
            }
            and type(pointer["schema_version"]) is int
            and pointer["schema_version"] == 1,
            "Invalid retained generation pointer",
        )

        proof = root / (oid + "-retrieval-proof")

        verify_generation(
            proof,
            required_files=("metadata.json", "response.json"),
            expected_generation=pointer["generation"],
        )

        manifest_raw = (proof / "MANIFEST.json").read_bytes()

        require(
            digest(manifest_raw) == pointer["manifest_sha256"],
            "Retained manifest fingerprint mismatch",
        )

        metadata = decode_json(
            (proof / "metadata.json").read_bytes()
        )

        raw = (proof / "response.json").read_bytes()

        rows = validate_retrieval(oid, metadata, raw)

        require(
            digest(raw) == entry["retained_response_sha256"],
            "Retained response fingerprint mismatch",
        )

        retained_path = root / (oid + "-retained-response.json")

        require(
            retained_path.read_bytes() == raw,
            "Retained report response differs from retrieval",
        )

        expected.update({
            retained_path.name,
            oid + "-retrieval-proof/MANIFEST.json",
            oid + "-retrieval-proof/metadata.json",
            oid + "-retrieval-proof/response.json",
        })

        if status == "success":

            fresh = root / (oid + "-response.json")

            require(
                fresh.read_bytes() == raw,
                "Fresh response differs from retained retrieval",
            )

            expected.add(fresh.name)

        if status in {"success", "cached_success_recent"}:

            for key in (
                "retrieved_utc",
                "rows",
                "unique_source_ids",
                "source_hashes",
                "response_sha256",
                "comparison_baseline_present",
                "added_ids",
                "removed_ids",
                "revised_ids",
            ):

                require(
                    entry.get(key) == metadata[key],
                    "Retrieval metadata mismatch: " + key,
                )

        else:

            require(
                entry.get("last_success_utc")
                == metadata["retrieved_utc"],
                "Offline retained epoch mismatch",
            )

        summary = entry["quality_checked_photometry"]

        require(
            summary["retained_success_utc"]
            == metadata["retrieved_utc"],
            "Photometry retrieval epoch mismatch",
        )

        reconstructed = []
        groups = defaultdict(list)

        for row in rows:

            source = {
                key[2:]: value
                for key, value in row.items()
                if key.startswith("r:")
            }

            mjd = number(source.get("midpointMjdTai"))

            if mjd is None:
                continue

            reasons = quality(source)

            if (
                number(source.get("timeWithdrawnMjdTai"))
                or 0
            ) > 0:
                reasons.append("withdrawn")

            values = (
                str(source.get("diaSourceId", "")),
                str(source.get("band", "")),
                Time(
                    mjd,
                    format="mjd",
                    scale="tai",
                ).utc.isot + "Z",
                source.get("psfFlux"),
                source.get("psfFluxErr"),
                source.get("scienceFlux"),
                source.get("scienceFluxErr"),
                ";".join(reasons),
            )

            reconstructed.append({
                key: csv_value(value)
                for key, value in zip(FIELDS, values)
            })

            if not reasons:
                groups[str(source.get("band", ""))].append(source)

        csv_path = root / (oid + "-photometry.csv")

        with csv_path.open(newline="") as stream:

            reader = csv.DictReader(stream)

            require(
                tuple(reader.fieldnames or ()) == FIELDS,
                "Unexpected photometry CSV columns",
            )

            require(
                list(reader) == reconstructed,
                "Photometry rows differ from retained response",
            )

        expected.add(csv_path.name)

        calculated = {}

        for band, sources in groups.items():

            epochs = [
                source["midpointMjdTai"]
                for source in sources
            ]

            fluxes = [
                number(source["psfFlux"])
                for source in sources
            ]

            calculated[band] = {
                "points": len(sources),
                "span_days": max(epochs) - min(epochs),
                "difference_flux_range_njy":
                    max(fluxes) - min(fluxes),
            }

        require(
            summary["valid_groups"] == calculated,
            "Photometry group summary mismatch",
        )

        retained_count += 1
        photometry_count += len(reconstructed)

    require(
        seen == set(WATCH),
        "Incomplete configured watchlist inventory",
    )

    actual = {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file()
    }

    require(
        actual == expected,
        "Unexpected or missing watchlist artifact",
    )

    return {
        "watchlist_entries": len(entries),
        "retained_retrievals": retained_count,
        "photometry_rows": photometry_count,
    }
