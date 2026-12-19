import json
import tempfile
import unittest
from pathlib import Path
from radio_review import recommend, local_pilots, digest, stable, sidecar, prior_reviews

def fixture():
    report={"top_objects":[(str(i),1) for i in range(1,6)]}
    rec={"candidate_generation":"g","reference_measurements":[],"current_measurements":[],"object_summaries":{}}
    eu={"rubin_generation":"g","candidate_evidence":{}}
    for i in range(1,6):
        oid=str(i)
        r={"source_id":str(i+100),"object_id":oid,"payload_sha256":"p","detection_sha256":"d","database_provenance":True,
           "ra":10.0,"dec":-20.0,"raErr":0.1,"decErr":0.1,"midpointMjdTai":60000.0,"utc":"2026-01-01T00:00:00Z"}
        rec["reference_measurements"].append(r)
        rec["current_measurements"].append(dict(r,state="active"))
        rec["object_summaries"][oid]={"historical_candidate_bands":["r"],"distinct_visits":1,"utc_dates":["2026-01-01"],"astrometric_offset_arcsec":{}}
        eu["candidate_evidence"][oid]={"registered_target":None,"query_ids":[],"catalogue_neighbours":[],"supplementary_records":[]}
    return report,rec,eu

class Tests(unittest.TestCase):
    def test_cap_and_repeat(self):
        r,c,e=fixture()
        a,b,d=recommend(r,c,e,{"1"},set())
        self.assertEqual([x["object_id"] for x in a],["2","3","4"])
        self.assertEqual(len(b),1)
        self.assertEqual(d[0]["object_id"],"1")
        a2,_,_=recommend(r,c,e,{"1"},{x["review_key"] for x in a})
        self.assertTrue(all(x["disposition"]=="UNCHANGED_REVIEW" for x in a2))
        c["current_measurements"][1]["payload_sha256"]="new"
        a3,_,_=recommend(r,c,e,{"1"},set())
        self.assertNotIn("2",[x["object_id"] for x in a3])
    def test_pilot(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); p=root/"day"/"run"; p.mkdir(parents=True)
            f=p/"referral.json"; f.write_text(json.dumps({"target":"1","generation":"g"}))
            m={"schema":"RAD-RUBIN-pilot/1","target":"1","generation":"g","status":"archival screening only",
               "files":{"referral.json":{"bytes":f.stat().st_size,"sha256":digest(f)}},"referral_report_sha256":digest(f)}
            (p/"manifest.json").write_text(json.dumps(m))
            self.assertEqual(len(local_pilots(root)[0]),1)
            f.write_text("{}")
            self.assertEqual(len(local_pilots(root)[1]),1)
    def test_sidecar(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); p=root/"e.json"
            p.write_text(json.dumps({"status":"PASS","report_day":"d","mode":"m","briefing_generation":"g"}))
            report={"report_day":"d","mode":"m","x":{"status":"PASS","evidence":"e.json","sha256":digest(p)}}
            self.assertEqual(sidecar(report,root,"g","x")["status"],"PASS")
            p.write_text("{}")
            with self.assertRaises(ValueError): sidecar(report,root,"g","x")
    def test_previous_review(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); p=root/"radio-followup"/"morning-a"; p.mkdir(parents=True)
            f=p/"radio-review.json"
            f.write_text(json.dumps({"briefing_generation":"a","recommendations":[{"review_key":"foo"}]}))
            (p/"SHA256").write_text(digest(f))
            self.assertEqual(prior_reviews(root,"b")[0],{"foo"})
            f.write_text("{}")
            self.assertEqual(len(prior_reviews(root,"b")[1]),1)
    def test_generation_mismatch(self):
        r,c,e=fixture(); e["rubin_generation"]="other"
        with self.assertRaises(ValueError): recommend(r,c,e,set(),set())

if __name__=="__main__": unittest.main()
