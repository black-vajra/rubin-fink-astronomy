"""Integrated population report. Canonical DB stays read-only."""
import gzip
import csv
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from astropy.time import Time
from astropy.utils import iers
from rubin_population import (now, digest, write_json, collect, compare_night,
                              publication, candidate_delta, require, delta)

iers.conf.auto_download = False
HOME = Path.home()
DEFAULT_ROOT = Path("/srv/research/data/rubin/population-accounting")
RUNS = HOME / "rubin-live/cumulative/runs"
DB = HOME / "rubin-live/cumulative/measurements.sqlite3"

def previous_snapshot(root, new):
    for d in sorted(root.iterdir(), reverse=True):
        if d == new or not (d / "COMPLETE.json").is_file():
            continue
        meta = json.loads((d / "COMPLETE.json").read_text())
        if not meta.get("passed"):
            continue
        snap = d / "population.csv.gz"
        require(digest(snap) == meta["snapshot_sha256"], "Previous population fingerprint mismatch")
        if "evidence_file" in meta:
            ep = Path(meta["evidence_file"])
            require(digest(ep) == meta["evidence_sha256"], "Previous accounting evidence mismatch")
        else:
            ep = Path(meta["report"]) / "population-evidence.json"
        evidence = json.loads(ep.read_text())
        require(evidence["snapshot_sha256"] == meta["snapshot_sha256"], "Prior evidence inventory mismatch")
        return d, snap, evidence
    return None, None, None

def chronological_delta(old,new,cutoff):
    """Classify new-to-view IDs by native observation epoch, not receipt time."""
    result = delta(old,new)
    tai = float(Time(datetime.fromisoformat(cutoff)).tai.mjd)
    def rows(p):
        with gzip.open(p,"rt",newline="") as f:
            yield from csv.DictReader(f)
    old_iter=iter(rows(old))
    a=next(old_iter,None)
    earlier=later=unknown=0
    for b in rows(new):
        while a and a["sid"]<b["sid"]:
            a=next(old_iter,None)
        if a and a["sid"]==b["sid"]:
            continue
        try:
            epoch=float(b["mjd_tai"])
            if not math.isfinite(epoch): unknown+=1
            elif epoch<tai: earlier+=1
            else: later+=1
        except (ValueError,TypeError):
            unknown+=1
    require(earlier+later+unknown==result.get("new_to_current_view",0),"Chronological partition mismatch")
    result.update({"new_previously_observed":earlier,"new_observed_after_prior_snapshot":later,
                   "new_observation_epoch_unknown":unknown})
    return result

def build(report, output, generation, db=None,runs=None,root=None):
    db=db or DB; runs=runs or RUNS
    root=root or Path(os.getenv("RUBIN_POPULATION_ROOT",str(DEFAULT_ROOT)))
    # Actual capture time is independent of the requested observing date.
    root.mkdir(parents=True,exist_ok=True)
    run=now().strftime("%Y%m%dT%H%M%S%fZ")
    directory=root/run
    directory.mkdir()
    out=output/"population"/(report["mode"]+"-"+generation)
    out.mkdir(parents=True,exist_ok=False)
    snap=directory/"population.csv.gz"
    stats,night=collect(db,snap,report["observation_window_mjd_tai"])
    reconcile=compare_night(report,night)
    prior_root=Path(os.getenv("RUBIN_POPULATION_BASELINE_ROOT",str(root)))
    # A shadow test may read a production baseline, without publishing to it.
    prior, prior_snap, before=previous_snapshot(root,directory)
    if before is None and prior_root!=root and prior_root.exists():
        prior,prior_snap,before=previous_snapshot(prior_root,directory)
    differences=None
    if before:
        differences={"generation":prior.name,"prior_snapshot_utc":before["stats"]["snapshot_started_utc"],
                     "changes":chronological_delta(prior_snap,snap,before["stats"]["snapshot_started_utc"])}
    context=report["context"]["cumulative_science"]
    pub=None; candidate_changes=None; publication_error=None
    try:
        require(context["status"]=="VERIFIED","Briefing cumulative publication not verified")
        pub=publication(runs,context["generation"],expected_report=context["report_sha256"])
        if before:
            old=before.get("publication") or before.get("latest_publication")
            if old:
                # Revalidate old pinned publication, not mutable LATEST.
                old=publication(runs,old["generation"],expected_report=old["report_sha256"])
                candidate_changes=candidate_delta(old,pub)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        publication_error=str(exc)
    valid=not (stats["payload_errors"] or stats["id_mismatches"]
               or stats["selected_origin_partition"].get("none",0))
    result={"schema_version":2,"snapshot_generation":run,"briefing_generation":generation,
            "report_day":report["report_day"],"mode":report["mode"],
            "briefing_snapshot_started_utc":report["snapshot_started_utc"],
            "briefing_canonical_count":report["cumulative_count"],
            "stats":stats,"historical_window_reconciliation":reconcile,
            "previous_population_snapshot":differences,"publication":pub,
            "publication_error":publication_error,"candidate_changes":candidate_changes,
            "snapshot_sha256":digest(snap),"snapshot_path":str(snap),
            "receipt_time_status":"UNAVAILABLE_IN_CANONICAL_SCHEMA",
            "limitations":[
                "Population snapshot taken after briefing snapshot; differences may reflect concurrent ingestion.",
                "Source observation times and processing times are not receipt times.",
                "New-to-view means membership gained since previous verified population snapshot.",
                "Selected origin linkage matches the complete payload hash and processing epoch; raw files not replayed.",
                "Candidate publication is pinned to the briefing; its canonical population may differ from the live inventory.",
                "No scientific thresholds changed."],
            "accounting_validation":"PASS" if valid else "REVIEW_REQUIRED"}
    evidence_file=out/"population-evidence.json"
    write_json(evidence_file,result)
    result_hash=digest(evidence_file)
    write_json(directory/"COMPLETE.json",{"passed":valid,"snapshot_sha256":result["snapshot_sha256"],
               "evidence_file":str(evidence_file),"evidence_sha256":result_hash})
    link=evidence_file.relative_to(output).as_posix()
    return {"status":result["accounting_validation"],"evidence":link,"sha256":result_hash,
            "snapshot_started_utc":stats["snapshot_started_utc"],"canonical":stats["canonical"],
            "states":stats["states"],"selected_origins":stats["selected_origin_partition"],
            "ever_origins":stats["ever_origin_partition"],"prior":differences,
            "briefing_membership":{"historical_count":reconcile["historical_count"],
                                  "current_count":reconcile["current_active_in_same_window"],
                                  **{k:len(reconcile[k]) for k in ("added_ids","removed_ids","changed_detection_ids","changed_payload_ids")}},
            "publication":None if pub is None else {
                "generation":pub["generation"],"canonical":pub["population_at_publication"],
                "counts":pub["counts"],"distant":{"eligible":pub["distant"]["eligible"],
                "proposals":pub["distant"]["proposals"],"budgets":[
                    {k:v for k,v in row.items() if k not in ("validation_incomplete",)}
                    for row in (pub["distant"]["budgets"] or [])]}},
            "publication_error":publication_error,"candidate_changes":None if candidate_changes is None else {
                k:{"added":len(v["added"]),"removed":len(v["removed"]),"unchanged":v["unchanged"]}
                for k,v in candidate_changes.items()},
            "receipt_time_status":result["receipt_time_status"]}

def render(p):
    lines=["","## Population accounting and longitudinal changes","",f"- Status: {p['status']}"]
    if "evidence" not in p:
        return lines+[f"- Reason: {p.get('reason','unavailable')}",""]
    lines += [f"- Accounting evidence: `{p['evidence']}`",f"- SHA256: `{p['sha256']}`",
              f"- Independent population snapshot UTC: {p['snapshot_started_utc']}",
              f"- Canonical records at accounting snapshot: {p['canonical']:,}","",
              "| Current measurement state | Count |","|---|---:|"]
    lines += [f"| {k} | {p['states'].get(k,0):,} |" for k in ("active","conflict","withdrawn","invalid")]
    lines += ["","| Origin partition | Any retained version | Current selected version |","|---|---:|---:|"]
    for k in ("archive-only","stream-only","both","other or mixed","none"):
        lines.append(f"| {k} | {p['ever_origins'].get(k,0):,} | {p['selected_origins'].get(k,0):,} |")
    lines += ["","### Changes since previous verified population snapshot",""]
    if p["prior"]:
        lines.append(f"- Prior snapshot: {p['prior']['prior_snapshot_utc']}")
        for k,v in p["prior"]["changes"].items(): lines.append(f"- {k.replace('_',' ')}: {v:,}")
    else: lines.append("- No prior snapshot available.")
    lines += ["","### Membership reconciliation against this briefing",""]
    for k,v in p["briefing_membership"].items(): lines.append(f"- {k.replace('_',' ')}: {v:,}")
    lines += ["","### Pinned cumulative publication",""]
    pub=p["publication"]
    if pub:
        lines += [f"- Generation: {pub['generation']}",f"- Canonical at publication: {pub['canonical']:,}"]
        for k in ("scored_object_filter_groups","candidate_object_filter_groups","candidate_unique_objects"):
            lines.append(f"- {k.replace('_',' ')}: {pub['counts'][k]:,}")
        if p["candidate_changes"]:
            for k,v in p["candidate_changes"].items():
                lines.append(f"- {k}: +{v['added']:,}, -{v['removed']:,}, unchanged {v['unchanged']:,}")
        else: lines.append("- Comparable prior candidate publication unavailable.")
        if p["publication_error"]: lines.append("- Prior comparison limitation: "+p["publication_error"])
        d=pub["distant"]
        lines += [f"- Distant eligible: {d['eligible']}",f"- Accepted proposals: {d['proposals']}","",
                  "| Band | Input points | Used points | Point cap | Seed cap | Status |",
                  "|---|---:|---:|---|---|---|"]
        for row in d["budgets"]:
            lines.append(f"| {row['band']} | {row.get('input_points',0)} | {row.get('used_points',0)} | {row.get('point_limit_hit')} | {row.get('seed_limit_hit')} | {row.get('status')} |")
        lines.append("")
        for row in d["budgets"]:
            if row.get("rejections"):
                lines.append(f"- {row['band']} rejection stages: "+", ".join(f"{k}={v}" for k,v in sorted(row["rejections"].items())))
    else: lines.append("- Unavailable: "+str(p["publication_error"]))
    lines += ["","- Receipt timestamps unavailable in the canonical database.",
              "- Accounting and briefing use separate read snapshots. Concurrent ingestion can explain differences.",
              "- Candidate counts are screening results, and limits are preserved.",""]
    return lines
