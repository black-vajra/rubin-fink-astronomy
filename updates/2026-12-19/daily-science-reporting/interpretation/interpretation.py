"""Deterministic evidence-gated scientific interpretation. No autonomous actions."""
import json
import re
from pathlib import Path
from datetime import date,timedelta
from integrity import COMPONENTS,digest,inside,verified_components

def prior_reference(report,repo):
    day=(date.fromisoformat(report["report_day"])-timedelta(days=1)).isoformat()
    root=repo/"reports/daily"/day.replace("-","/")
    md=root/"evening-summary.md"
    try:
        text=md.read_text()
        names=re.findall(r"^- Evidence: `(evidence/[^/`]+\.json)`$",text,re.M)
        hashes=re.findall(r"^- Evidence SHA256: `([0-9a-f]{64})`$",text,re.M)
        if not names or not hashes:raise ValueError("Prior briefing evidence pointer unavailable")
        p=inside(root,names[0])
        if digest(p)!=hashes[0]:raise ValueError("Prior briefing fingerprint mismatch")
        d=json.loads(p.read_text())
        if d["report_day"]!=day or d["mode"]!="evening":raise ValueError("Prior briefing identity mismatch")
        c=d["context"]["official_visits"]
        if c["status"]!="VERIFIED" or digest(Path(c["reconciliation_path"]))!=c["reconciliation_sha256"]:
            raise ValueError("Prior official reconciliation unavailable")
        return {"status":"VERIFIED","day":day,"path":str(p),"sha256":hashes[0],
                "night_count":d["night_count"],"official_science":c["report"]["official_exposure_types"].get("science",0),
                "retrospective":d["late_or_retrospective"]}
    except Exception as e:
        return {"status":"UNAVAILABLE","day":day,"reason":str(e)}

def interpret(report,data,prior):
    findings=[]; actions=[]
    def finding(code,kind,text,*refs):
        findings.append({"id":code,"classification":kind,"text":text,"sources":list(refs)})
    def action(code,priority,question,next_step,*refs):
        actions.append({"id":code,"priority":priority,"question":question,"next_step":next_step,"sources":list(refs)})
    pop=data["population_accounting"];sel=data["observational_selection"]["analysis"]
    rec=data["recurring_object_investigation"];eu=data["euclid_scientific_evidence"]
    radio=data["radio_followup"];op=data["rubin_operations"];met=data["weather_calibration"]
    integ=data["scientific_integrity"];pub=pop["publication"]; counts=pub["counts"]
    n=report["night_count"];science=sel["official_science_exposures"]; represented=sel["represented_science_visits"]
    finding("population","VERIFIED_ACCOUNTING",f"{n:,} nightly retained detections; {pop['stats']['canonical']:,} canonical records at the independent accounting snapshot. Receipt times remain unavailable.","population_accounting","observational_selection")
    finding("selection","DESCRIPTIVE",f"{represented:,} of {science:,} official science visits are represented by local detections"+(f" ({100*represented/science:.1f}%)." if science else ".")+" This is visit representation, not alert completeness.","observational_selection","rubin_operations")
    if prior["status"]=="VERIFIED":
        pn=prior["night_count"];ps=prior["official_science"]
        finding("previous_night","DESCRIPTIVE",f"Compared with the verified prior evening report ({prior['day']}), retained detections changed from {pn:,} to {n:,} and official science exposures from {ps:,} to {science:,}. Different observing fields, filters, sampling and receipt states preclude causal attribution.","prior_evening","population_accounting","observational_selection")
    delta=pop.get("candidate_changes")
    if delta:
        obj=delta["passing_objects"];groups=delta["passing_groups"]
        finding("candidate_change","VERIFIED_ACCOUNTING",f"Compared with the preceding pinned population publication: candidate objects +{len(obj['added'])}, -{len(obj['removed'])}; object/filter groups +{len(groups['added'])}, -{len(groups['removed'])}. These changes are screening outcomes, not discoveries.","population_accounting")
    finding("candidates","VERIFIED_ACCOUNTING",f"Pinned publication contains {counts['candidate_object_filter_groups']:,} passing groups and {counts['candidate_unique_objects']:,} candidate objects; {pub['distant']['proposals']} accepted distant-object proposals. Zero proposals does not rule out distant objects; preserve existing budget and acceptance criteria.","population_accounting")
    top=sorted(rec["object_summaries"].items(),key=lambda x:(-x[1]["reference_detections"],x[0]))
    if top:
        oid,a=top[0]
        finding("recurrence","REVIEW_CANDIDATE",f"Most recurrent object in the investigated subset: {oid}, {a['reference_detections']} nightly detections and {a['active_provenance_verified']} active linked measurements in the current archive. Recurrence and extreme SNR are diagnostics, not proof of novelty.","recurring_object_investigation")
    c=eu["candidate_evidence_counts"]; total=eu["current_candidate_objects"]
    finding("euclid","DESCRIPTIVE",f"Of {total:,} candidate objects, {c.get('registered',0):,} registered, {c.get('base_queried',0):,} base queried, {c.get('verified_raw_catalog_neighbours',0):,} have verified raw catalogue-neighbour evidence and {c.get('verified_linked_supplementary_evidence',0):,} verified linked supplementary evidence. Neighbours are not validated physical counterparts.","euclid_scientific_evidence")
    radios=radio["recommendations"];new=sum(x["disposition"]=="REVIEW" for x in radios)
    finding("radio","REVIEW_CANDIDATE",f"{len(radios)} bounded radio review opportunities ({new} new to the verified same-day review history). Radio coverage remains unassessed for these recommendations; no referral or acquisition initiated.","radio_followup")
    gaps=[g for g in op["gaps"] if g["kind"]=="INTER_EXPOSURE"]
    largest=max((g["seconds"] for g in gaps),default=None)
    finding("operations","VERIFIED_ACCOUNTING",f"{len(op['exposures'])} official exposures; {op['recorded_exposure_seconds']/3600:.3f} hours of recorded exposure interval union in the reporting window; {op['sky']['verified_unique_frames']} verified camera frames."+ (f" Largest internal gap {largest/60:.2f} minutes." if largest is not None else "")+" Dome state and gap causes are not established.","rubin_operations")
    dark=[x for x in met["state_groups"] if x["solar_period"]=="astronomical_darkness"]
    if dark:
        nb=sum(x["bins"] for x in dark);active=sum(x["bins_with_recorded_science"] for x in dark)
        starts=sum(x["science_starts"] for x in dark);mins=sum(x["science_seconds"] for x in dark)/60
        finding("weather","DESCRIPTIVE",f"{active} of {nb} astronomical-darkness-classified satellite bins contained recorded science; {starts} science starts and {mins:.2f} recorded science minutes across those bins. {met['unavailable_bins']} of {met['expected_bins']} report bins lack published weather evidence. The satellite labels and exposure records do not establish meteorological causation.","weather_calibration","rubin_operations")
    finding("integrity","VERIFIED_ACCOUNTING",f"{len(integ['checks'])} cross-component checks passed. Original-file samples: Rubin {integ['optical_sample_counts']}; GOES {integ['satellite_sample_counts']}. Bounded replay is not full archive verification.","scientific_integrity")
    action("PSA-002","HIGH","Which observing purposes, filters and exposure-quality factors are associated with local visit representation?","Accumulate matched visit strata across independent nights; distinguish selection effects from acquisition completeness.","observational_selection","rubin_operations")
    action("MET-CAL","HIGH","How well do satellite classifications correspond to exposure quality and camera evidence?","Extend longitudinal comparisons and independently validate sky-image interpretation; do not infer gap causes.","weather_calibration","rubin_operations")
    if c.get("base_queried",0)<total:
        action("EUCLID-COVERAGE","REVIEW","Which current candidates still lack catalogue-query evidence?","Review existing registration and acquisition queues; validate associations independently, retaining native quality fields.","euclid_scientific_evidence")
    if radios:
        action("RADIO-REVIEW","REVIEW","Which prioritized optical candidates have suitable archival radio coverage?","Review the existing bounded candidate list with Radio Astronomy; preserve unchanged reviews and require human approval before acquisition.","radio_followup")
    action("ARCHIVE-AUDIT","REVIEW","Can raw-file replay and receipt-time provenance be extended?","Plan an independently scheduled archive audit and an authorized receipt-time design; do not change the canonical schema here.","scientific_integrity","population_accounting")
    action("MOVING-OBJECT","REVIEW","What limits the existing distant-object search?","Review preserved rejection stages, point and seed caps; do not relax acceptance criteria or expand the campaign.","population_accounting")
    return findings,actions

def assess(report,output,generation,repo):
    data,records=verified_components(report,output,generation)
    errors=[k+": "+v.get("reason","unverified") for k,v in records.items() if v["status"]!="VERIFIED"]
    try:
        item=report["scientific_integrity"]
        p=inside(output,item["evidence"])
        if item["status"]!="PASS" or digest(p)!=item["sha256"]:raise ValueError("Integrity evidence failed")
        d=json.loads(p.read_text())
        if any(d[k]!=v for k,v in (("report_day",report["report_day"]),("mode",report["mode"]),("briefing_generation",generation),("status","PASS"))):
            raise ValueError("Integrity evidence identity mismatch")
        if len(d["checks"])!=19 or any(x["status"]!="PASS" for x in d["checks"].values()):raise ValueError("Integrity checks incomplete")
        data["scientific_integrity"]=d
        records["scientific_integrity"]={"status":"VERIFIED","path":item["evidence"],"sha256":item["sha256"]}
    except Exception as e:
        errors.append("scientific_integrity: "+str(e))
    prior=prior_reference(report,repo)
    if prior["status"]=="VERIFIED":records["prior_evening"]={"status":"VERIFIED","path":prior["path"],"sha256":prior["sha256"]}
    if errors:
        findings=[];actions=[{"id":"EVIDENCE-REVIEW","priority":"HIGH","question":"Why is the evidence chain incomplete?",
                             "next_step":"Review component errors before interpreting scientific findings.","sources":[]}];status="REVIEW_REQUIRED"
    else:
        findings,actions=interpret(report,data,prior);status="PASS"
    return {"schema":"rubin-interpretation/1","status":status,"report_day":report["report_day"],"mode":report["mode"],
            "briefing_generation":generation,"retrospective":report["late_or_retrospective"],
            "sources":records,"prior_evening":prior,"errors":errors,"findings":findings,"recommendations":actions,
            "limitations":["Deterministic rule-based synthesis; not an autonomous scientific discovery or statistical significance test.",
                           "Recommendations require human review; no objective changes, referrals or acquisitions are performed.",
                           "Prior evening comparison uses its preserved receipt snapshot, not a reconstructed history."]}
