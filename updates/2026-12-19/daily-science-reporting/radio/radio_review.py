"""Read-only, bounded optical-radio review. No provider or referral operations."""
import hashlib
import json
import math
from pathlib import Path
from collections import defaultdict

def digest(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()

def stable(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()

def contained(root, name):
    p = (root / name).resolve()
    if not p.is_relative_to(root.resolve()):
        raise ValueError("Evidence path escapes root")
    return p

def sidecar(report, output, generation, key):
    ref = report[key]
    if ref["status"] != "PASS":
        raise ValueError(key + " not validated")
    p = contained(output, ref["evidence"])
    if digest(p) != ref["sha256"]:
        raise ValueError(key + " fingerprint mismatch")
    data = json.loads(p.read_text())
    for field, expected in (("status", "PASS"), ("report_day", report["report_day"]),
                            ("mode", report["mode"]), ("briefing_generation", generation)):
        if data.get(field) != expected:
            raise ValueError(key + " inconsistent " + field)
    return data

def local_pilots(root):
    valid, issues = [], []
    for p in sorted(root.glob("*/*/manifest.json")):
        try:
            p = contained(root, p.relative_to(root))
            m = json.loads(p.read_text())
            if m["schema"] != "RAD-RUBIN-pilot/1": raise ValueError("Unknown schema")
            for name, fp in m["files"].items():
                f = contained(p.parent, name)
                if f.stat().st_size != fp["bytes"] or digest(f) != fp["sha256"]:
                    raise ValueError("Fingerprint mismatch: " + name)
            f = contained(p.parent, "referral.json")
            if "referral.json" not in m["files"] or digest(f) != m["referral_report_sha256"]:
                raise ValueError("Referral fingerprint mismatch")
            r = json.loads(f.read_text())
            if str(r["target"]) != str(m["target"]) or r["generation"] != m["generation"]:
                raise ValueError("Referral identity mismatch")
            valid.append({"target":str(m["target"]), "generation":m["generation"],
                          "manifest":str(p), "manifest_sha256":digest(p),
                          "status":m["status"], "files_verified":len(m["files"])})
        except Exception as e:
            issues.append({"manifest":str(p), "error":str(e)})
    return valid, issues

def prior_reviews(output, generation):
    keys, issues = set(), []
    for p in sorted((output / "radio-followup").glob("*/radio-review.json")):
        try:
            fp = p.with_name("SHA256")
            if digest(p) != fp.read_text().strip():
                raise ValueError("Prior review fingerprint mismatch")
            d = json.loads(p.read_text())
            if d["briefing_generation"] >= generation: continue
            keys.update(r["review_key"] for r in d["recommendations"])
        except Exception as e:
            issues.append({"path":str(p), "error":str(e)})
    return keys, issues

def row_key(row):
    return (str(row["source_id"]), row["payload_sha256"], row["detection_sha256"])

def eligible(row):
    return (row.get("database_provenance") is True and
            all(isinstance(row.get(k), (int, float)) and math.isfinite(row[k])
                for k in ("ra", "dec", "raErr", "decErr", "midpointMjdTai")) and
            0 <= row["ra"] < 360 and -90 <= row["dec"] <= 90 and
            row["raErr"] > 0 and row["decErr"] > 0 and bool(row.get("utc")))

def recommend(report, rec, euclid, referred, prior):
    if rec["candidate_generation"] != euclid["rubin_generation"]:
        raise ValueError("Candidate publications disagree")
    refs, active = defaultdict(list), defaultdict(list)
    for r in rec["reference_measurements"]: refs[str(r["object_id"])].append(r)
    for r in rec["current_measurements"]:
        if r["state"] == "active" and r["database_provenance"] is True:
            active[str(r["object_id"])].append(r)
    recommendations, deferred, already = [], [], []
    for id_, count in sorted(report["top_objects"], key=lambda x:(-x[1],str(x[0]))):
        oid = str(id_)
        s = rec["object_summaries"][oid]
        e = euclid["candidate_evidence"].get(oid)
        if oid in referred:
            already.append({"object_id":oid, "night_detections":count, "disposition":"PRIOR_HANDOFF_OR_PILOT"})
            continue
        if not s["historical_candidate_bands"] or e is None:
            deferred.append({"object_id":oid,"reason":"Not in pinned passing candidate cohort"})
            continue
        if len(refs[oid]) != count:
            raise ValueError("Recurring object count mismatch: "+oid)
        current = {row_key(r) for r in active[oid]}
        anchors = [r for r in refs[oid] if row_key(r) in current and eligible(r)]
        if not anchors:
            deferred.append({"object_id":oid,"reason":"No unchanged, provenance-linked overnight astrometric anchor"})
            continue
        if len(recommendations) >= 3:
            deferred.append({"object_id":oid,"reason":"Bounded review list; lower overnight recurrence"})
            continue
        anchor = max(anchors, key=lambda r:(r["midpointMjdTai"],str(r["source_id"])))
        key = stable({"object_id":oid,"reference":sorted(row_key(r) for r in refs[oid]),
                      "active":sorted(row_key(r) for r in active[oid]),
                      "bands":s["historical_candidate_bands"], "euclid":e})
        recommendations.append({
            "object_id":oid,"disposition":"UNCHANGED_REVIEW" if key in prior else "REVIEW",
            "review_key":key,"night_detections":count,
            "active_verified":len(active[oid]),"distinct_visits":s["distinct_visits"],
            "utc_dates":s["utc_dates"], "candidate_bands":s["historical_candidate_bands"],
            "anchor":{k:anchor.get(k) for k in ("source_id","visit","detector","band","ra","dec","raErr","decErr","ra_dec_Cov","utc","midpointMjdTai","payload_sha256","detection_sha256","flags")},
            "astrometric_offset_arcsec":s["astrometric_offset_arcsec"],
            "euclid":{"registered":bool(e["registered_target"]), "query_ids":e["query_ids"],
                      "catalogue_neighbours":len(e["catalogue_neighbours"]),
                      "supplementary_records":len(e["supplementary_records"])},
            "question":"Is archival radio coverage available at a justified position, epoch and sensitivity?",
            "acceptance":"Independent Radio Astronomy review of astrometry, coverage, sensitivity, timing and association controls; no physical counterpart assumed.",
            "next_step":"Human review of optical evidence and proposed archival screen; no acquisition authorized.",
            "radio_coverage":"NOT_ASSESSED","frequency_band":"To be justified by Radio Astronomy"
        })
    return recommendations, deferred, already

def assess(report, output, generation, radio_root, handoff):
    rec = sidecar(report, output, generation, "recurring_object_investigation")
    eu = sidecar(report, output, generation, "euclid_scientific_evidence")
    if rec["reference_membership_sha256"] != stable(report["measurements"]):
        raise ValueError("Nightly membership mismatch")
    pilots, issues = local_pilots(radio_root)
    previous = {p["target"] for p in pilots}
    handoffs = []
    if handoff.is_file() and "171193975370678326" in handoff.read_text():
        previous.add("171193975370678326")
        handoffs.append({"object_id":"171193975370678326","path":str(handoff),
                         "sha256":digest(handoff),"status":"DOCUMENTED_HANDOFF_COMPLETION_UNVERIFIED"})
    prior, prior_issues = prior_reviews(output, generation)
    recommendations, deferred, already = recommend(report, rec, eu, previous, prior)
    return {"schema":"rubin-radio-review/1","status":"PASS","mode":report["mode"],
            "report_day":report["report_day"],"briefing_generation":generation,
            "rubin_generation":rec["candidate_generation"],
            "observation_window_utc":report["observation_window_utc"],
            "optical_evidence_sha256":report["recurring_object_investigation"]["sha256"],
            "euclid_evidence_sha256":report["euclid_scientific_evidence"]["sha256"],
            "local_pilot_status":"REVIEW_REQUIRED" if issues else ("VERIFIED_LOCAL_PILOTS" if pilots else "NO_LOCAL_EVIDENCE"),
            "verified_local_pilots":pilots,"pilot_issues":issues,"documented_handoffs":handoffs,
            "prior_review_issues":prior_issues,"recommendations":recommendations,"deferred":deferred,
            "previously_reviewed_targets":already,
            "outcome":"REVIEW_LIST" if recommendations else "NO_SUITABLE_TARGET_IN_REVIEWED_SUBSET",
            "limitations":["Review ranking is a bounded scheduling heuristic, not a scientific acceptance rule.",
                "Only the briefing's top recurring objects and pinned passing candidate cohort are screened.",
                "Anchor is a measured DIA position, not a validated radio pointing solution; native uncertainties retained.",
                "Local pilot files establish prior investigation only, not radio coverage or a non-detection.",
                "Missing evidence is not a non-detection. No provider access, referrals or external acquisition."]}
