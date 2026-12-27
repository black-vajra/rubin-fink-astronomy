#!/usr/bin/env python3

import sys
import csv
import json
import math
import sqlite3
import hashlib
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime, timezone

from rubin_population import publication, digest, require

def now():
    return datetime.now(timezone.utc).isoformat()

def separation(ra1, dec1, ra2, dec2):
    a, b, c, d = map(math.radians, (ra1, dec1, ra2, dec2))
    h = math.sin((d-b)/2)**2 + math.cos(b)*math.cos(d)*math.sin((c-a)/2)**2
    return math.degrees(2*math.asin(math.sqrt(max(0, min(1, h)))))*3600

def native_science_field(name):
    return name.startswith(("phz_", "spe_", "flux_", "fluxerr_", "flag_")) or name in ("best_chi2","photometric_system","z","object_id") or any(x in name for x in ("redshift","class","quality","prob","flag"))

def positional_diagnostics(results):
    out=[]
    for radius in (0.1, 0.3, 0.5, 1.0, 2.0, 5.0):
        represented=ambiguous=0
        for target in results.values():
            per_catalog=defaultdict(set)
            for r in target["catalogue_neighbours"]:
                if r["raw_evidence_status"] == "VERIFIED" and min(r["candidate_band_separations_arcsec"].values()) <= radius:
                    per_catalog[r["catalog"]].add(r["euclid_object_id"])
            represented += bool(per_catalog)
            ambiguous += any(len(ids)>1 for ids in per_catalog.values())
        out.append({"radius_arcsec":radius, "objects_with_neighbour":represented,
                    "objects_multiple_same_catalogue":ambiguous})
    return out

def investigate(briefing, root, runs, reference_sha256=None):
    root = root.resolve()
    context = briefing["context"]["cumulative_science"]
    require(context["status"] == "VERIFIED", "Rubin publication not verified")

    pub = publication(
        runs,
        context["generation"],
        expected_report=context["report_sha256"]
    )

    shortlist = (
        runs / pub["generation"]
        / "extragalactic/shortlist.csv"
    )

    with shortlist.open(newline="") as f:
        groups = list(csv.DictReader(f))

    candidate_groups = defaultdict(list)

    for r in groups:
        candidate_groups[r["object_id"]].append(r)

    require(
        set(candidate_groups) == set(pub["passing_objects"]),
        "Candidate membership mismatch"
    )

    current_ids = set(candidate_groups)

    print("Pinned Rubin publication:", pub["generation"])
    print("Current candidate groups:", len(groups))
    print("Current candidate objects:", len(current_ids))

    # Recover the exact Euclid production-cycle report.

    ec = briefing["context"]["euclid_production"]
    require(ec["status"] == "AVAILABLE", "Euclid production report unavailable")
    production_path = root / "reports" / ec["file"]

    require(
        digest(production_path) == ec["sha256"],
        "Euclid production report fingerprint mismatch"
    )

    production = json.loads(production_path.read_text())
    cycle_status = production["status"]

    require(
        cycle_status in ("COMPLETE", "FAILED"),
        "Unrecognized Euclid production-cycle status"
    )

    published_inventory = production.get("inventory")

    require(
        cycle_status != "COMPLETE" or isinstance(published_inventory, dict),
        "Completed Euclid cycle missing its published inventory"
    )

    require(
        published_inventory is None or isinstance(published_inventory, dict),
        "Invalid published Euclid inventory"
    )

    previous_ids = None
    old_shortlist = Path(production["shortlist"])

    if old_shortlist.is_file():
        require(
            digest(old_shortlist) == production["shortlist_sha256"],
            "Historical Euclid shortlist fingerprint mismatch"
        )
        with old_shortlist.open(newline="") as f:
            previous_ids = {r["object_id"] for r in csv.DictReader(f)}

    print("Euclid production evidence: VERIFIED")

    # Consistent read-only database snapshot.

    con = sqlite3.connect(
        (root / "euclid.sqlite3").as_uri() + "?mode=ro",
        uri=True, timeout=20
    )

    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")
    con.execute("BEGIN")

    started = now()

    def fetch(sql):
        return [dict(r) for r in con.execute(sql)]

    try:
        tables = (
            "targets", "queries", "catalog_sources", "catalog_matches",
            "image_products", "coverage_maps", "supplementary_records",
            "supplementary_occurrences", "acquisition_attempts",
            "shortlist_registrations", "base_queue",
            "supplementary_queue", "supplementary_links"
        )

        inventory = {
            t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            for t in tables
        }

        targets = fetch("SELECT * FROM targets")

        queries = fetch("""
            SELECT query_id,target_id,interface,catalog,raw_path,
                   sha256,row_count,status,imported_utc
            FROM queries
        """)

        matches = fetch("""
            SELECT q.target_id,m.query_id,m.catalog,m.object_id,
                   s.ra,s.dec,m.payload
            FROM catalog_matches m
            JOIN queries q USING(query_id)
            JOIN catalog_sources s USING(catalog,object_id)
        """)

        images = fetch("""
            SELECT q.target_id,i.instrument,count(*) AS records,
                   count(DISTINCT i.access_url) AS distinct_urls
            FROM image_products i
            JOIN queries q USING(query_id)
            GROUP BY q.target_id,i.instrument
        """)

        image_identity = fetch("""
            SELECT instrument,count(*) AS records,
                   count(DISTINCT access_url) AS distinct_urls,
                   sum(CASE WHEN access_url IS NULL OR access_url=''
                       THEN 1 ELSE 0 END) AS missing_urls
            FROM image_products
            GROUP BY instrument
        """)

        base_queue = fetch("""
            SELECT target_id,component,status,count(*) AS n
            FROM base_queue
            GROUP BY target_id,component,status
        """)

        supplement_links = fetch("""
            SELECT l.target_id,l.mer_catalog,l.object_id,l.catalog,
                   q.status,q.query_id,q.row_count
            FROM supplementary_links l
            JOIN supplementary_queue q USING(catalog,object_id)
        """)

        supplement_records = fetch("""
            SELECT o.query_id,r.catalog,r.object_id,
                   r.payload_sha256,r.payload
            FROM supplementary_occurrences o
            JOIN supplementary_records r USING(catalog,payload_sha256)
        """)

        attempts = fetch("""
            SELECT interface,catalog,status,count(*) AS n
            FROM acquisition_attempts
            GROUP BY interface,catalog,status
        """)

        registrations = fetch("""
            SELECT target_id,source_sha256,count(*) AS n
            FROM shortlist_registrations
            GROUP BY target_id,source_sha256
        """)

    finally:
        con.rollback()
        con.close()

    finished = now()

    print("Euclid read snapshot: COMPLETE")
    print("Inventory:", inventory)

    # Independently verify existing raw acquisition-response fingerprints.

    query_index = {}
    raw_status = Counter()

    for q in queries:

        path = (root / q["raw_path"]).resolve()

        result = "UNAVAILABLE"

        if not path.is_relative_to(root):
            result = "PATH_OUTSIDE_ROOT"
        elif not path.is_file():
            result = "MISSING"
        elif digest(path) == q["sha256"]:
            result = "VERIFIED"
        else:
            result = "HASH_MISMATCH"

        q["raw_evidence_status"] = result
        query_index[q["query_id"]] = q
        raw_status[result] += 1

    print("Raw query response fingerprints:", dict(raw_status))

    # Preserve supplementary payload identities and available science fields.

    supp_by_query = defaultdict(list)
    supp_catalogues = defaultdict(
        lambda: {"occurrences": 0, "hash_failures": 0, "fields": Counter()}
    )

    for r in supplement_records:

        actual = hashlib.sha256(r["payload"].encode()).hexdigest()
        valid = actual == r["payload_sha256"]

        payload = json.loads(r["payload"])
        require(isinstance(payload, dict), "Unexpected supplementary payload")

        summary = supp_catalogues[r["catalog"]]
        summary["occurrences"] += 1
        summary["hash_failures"] += int(not valid)

        science = {}

        for k, v in payload.items():
            if v is None or v == "":
                continue

            summary["fields"][k] += 1

            name = k.lower()

            if native_science_field(name):
                science[k] = v


        supp_by_query[r["query_id"]].append({
            "catalog": r["catalog"],
            "object_id": r["object_id"],
            "payload_sha256": r["payload_sha256"],
            "payload_verified": valid,
            "query_id": r["query_id"],
            "raw_evidence_status": query_index[r["query_id"]]["raw_evidence_status"],
            "native_science_fields": science
        })

    # Build target-level evidence without assuming physical counterparts.

    target_index = {
        t["target_id"]: t for t in targets
    }

    queries_by_target = defaultdict(list)
    matches_by_target = defaultdict(list)
    images_by_target = defaultdict(list)
    base_by_target = defaultdict(list)
    supp_by_target = defaultdict(list)

    for q in queries:
        queries_by_target[q["target_id"]].append(q)

    for r in matches:
        matches_by_target[r["target_id"]].append(r)

    for r in images:
        images_by_target[r["target_id"]].append(r)

    for r in base_queue:
        base_by_target[r["target_id"]].append(r)

    for r in supplement_links:
        supp_by_target[r["target_id"]].append(r)

    results = {}
    counts = Counter({k:0 for k in ("registered","queried","base_queried","catalog_neighbours","verified_raw_catalog_neighbours","image_product_metadata","supplementary_evidence","verified_linked_supplementary_evidence")})

    for oid, rows in sorted(candidate_groups.items()):

        tid = "rubin:" + oid
        target = target_index.get(tid)

        qs = queries_by_target[tid]
        ms = matches_by_target[tid]
        im = images_by_target[tid]
        links = supp_by_target[tid]

        nearest = {}

        counterpart_rows = []

        for m in ms:

            distances = {
                r["band"]: separation(
                    float(r["ra"]), float(r["dec"]),
                    m["ra"], m["dec"]
                )
                for r in rows
            }

            minimum = min(distances.values())

            item = {
                "catalog": m["catalog"],
                "euclid_object_id": m["object_id"],
                "query_id": m["query_id"],
                "ra": m["ra"],
                "dec": m["dec"],
                "candidate_band_separations_arcsec": distances,
                "registered_target_separation_arcsec": separation(
                    target["ra"], target["dec"], m["ra"], m["dec"]
                ) if target else None,
                "raw_evidence_status":
                    query_index[m["query_id"]]["raw_evidence_status"],
                "indexed_match_payload_sha256": hashlib.sha256(m["payload"].encode()).hexdigest()
            }

            counterpart_rows.append(item)

            old = nearest.get(m["catalog"])

            if old is None or minimum < old["minimum_separation_arcsec"]:
                nearest[m["catalog"]] = {
                    "euclid_object_id": m["object_id"],
                    "minimum_separation_arcsec": minimum,
                    "raw_evidence_status": item["raw_evidence_status"]
                }

        supplements = {}
        mer_keys = {(m["catalog"],m["object_id"]) for m in ms}
        verified_mer_keys = {(m["catalog"],m["object_id"]) for m in ms if query_index[m["query_id"]]["raw_evidence_status"] == "VERIFIED"}

        for link in links:

            for record in supp_by_query.get(link["query_id"], []):

                if (
                    record["object_id"] == link["object_id"]
                    and record["catalog"] == link["catalog"]
                ):
                    key = (
                        record["catalog"],
                        record["payload_sha256"]
                    )
                    if key not in supplements:
                        supplements[key] = dict(record, mer_links=[])
                    mer_link = {
                        "mer_catalog": link["mer_catalog"],
                        "mer_object_id": link["object_id"],
                        "query_id": link["query_id"],
                        "raw_evidence_status": record["raw_evidence_status"],
                        "matching_indexed_neighbour": (link["mer_catalog"], link["object_id"]) in mer_keys,
                        "matching_verified_raw_neighbour": (link["mer_catalog"], link["object_id"]) in verified_mer_keys
                    }
                    if mer_link not in supplements[key]["mer_links"]:
                        supplements[key]["mer_links"].append(mer_link)

        counts["registered"] += bool(target)
        counts["queried"] += bool(qs)
        counts["base_queried"] += any(q["interface"] in ("TAP","SIA2") for q in qs)
        counts["catalog_neighbours"] += bool(ms)
        counts["verified_raw_catalog_neighbours"] += any(
            r["raw_evidence_status"] == "VERIFIED"
            for r in counterpart_rows
        )
        counts["image_product_metadata"] += bool(im)
        counts["supplementary_evidence"] += bool(supplements)
        counts["verified_linked_supplementary_evidence"] += any(
            r["payload_verified"] and any(l["matching_verified_raw_neighbour"]
            and l["raw_evidence_status"] == "VERIFIED" for l in r["mer_links"])
            for r in supplements.values()
        )

        results[oid] = {
            "candidate_bands": sorted(r["band"] for r in rows),
            "registered_target": target,
            "query_statuses": dict(Counter(q["status"] for q in qs)),
            "query_ids": [q["query_id"] for q in qs],
            "catalogue_neighbours": counterpart_rows,
            "nearest_per_catalogue": nearest,
            "image_metadata": im,
            "base_queue": base_by_target[tid],
            "supplementary_queue_statuses": dict(
                Counter(r["status"] for r in links)
            ),
            "supplementary_records": list(supplements.values())
        }

    # Count possible local FITS files separately from discovery metadata.

    fits = []

    for p in (root / "raw").rglob("*"):
        if p.is_file() and p.name.lower().endswith(
            (".fits", ".fits.gz", ".fit", ".fit.gz", ".fz")
        ):
            fits.append({
                "path": str(p.relative_to(root)),
                "bytes": p.stat().st_size,
                "filename_indicates_coverage_map": "moc" in p.name.lower() or "moc" in p.relative_to(root).parts
            })

    cohort = None

    if previous_ids is not None:
        cohort = {
            "previous_objects": len(previous_ids),
            "current_objects": len(current_ids),
            "retained": len(previous_ids & current_ids),
            "added": sorted(current_ids - previous_ids),
            "removed": sorted(previous_ids - current_ids)
        }

    report = {
        "reference_sha256": reference_sha256,
        "rubin_report_sha256": context["report_sha256"],
        "rubin_shortlist_sha256": digest(shortlist),
        "report_day": briefing["report_day"],
        "rubin_generation": pub["generation"],
        "euclid_cycle": production["cycle_id"],
        "euclid_production_sha256": digest(production_path),
        "snapshot_started_utc": started,
        "snapshot_finished_utc": finished,
        "inventory": inventory,
        "published_inventory": published_inventory,
        "published_inventory_status": (
            "AVAILABLE" if published_inventory is not None
            else "UNAVAILABLE"
        ),
        "euclid_production_status": cycle_status,
        "current_candidate_groups": len(groups),
        "current_candidate_objects": len(current_ids),
        "candidate_cohort_change": cohort,
        "target_namespaces": dict(Counter(t["namespace"] for t in targets)),
        "candidate_evidence_counts": dict(counts),
        "positional_diagnostics": positional_diagnostics(results),
        "local_fits_named_coverage_maps": sum(r["filename_indicates_coverage_map"] for r in fits),
        "query_fingerprints": dict(raw_status),
        "queries": queries,
        "acquisition_attempt_statuses": attempts,
        "image_metadata_identity": image_identity,
        "possible_local_fits_files": fits,
        "supplementary_catalogues": supp_catalogues,
        "registration_records": len(registrations),
        "candidate_evidence": results,
        "limitations": [
            "Catalogue neighbours are not validated physical counterparts.",
            "Angular separations are descriptive; no new matching threshold applied.",
            "Native classification and redshift fields require schema and quality interpretation.",
            "Image metadata records and distinct URLs are not verified downloaded images.",
            "Possible local FITS files have not been validated or associated with product identities.",
            "Missing or pending evidence does not establish a non-detection.",
            "Native source identities are kept catalogue-specific; no cross-release identity equivalence is assumed.",
            "Positional diagnostics are not association thresholds.",
            "No database changes, external requests or automatic referrals."
        ]
    }

    if cycle_status == "FAILED":
        report["limitations"].append(
            "Latest Euclid production cycle failed. Retained scientific "
            "evidence was evaluated independently; acquisition completeness "
            "is not established."
        )

    report["status"] = "PASS" if all(q["raw_evidence_status"] == "VERIFIED" for q in queries) and not any(v["hash_failures"] for v in supp_catalogues.values()) else "REVIEW"
    return report
