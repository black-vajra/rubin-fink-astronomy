import tempfile
import unittest
from pathlib import Path
from interpretation import interpret,assess,prior_reference

def fixture():
    report={"night_count":20}
    d={"population_accounting":{"stats":{"canonical":100},"publication":{"counts":{"candidate_object_filter_groups":5,"candidate_unique_objects":4},"distant":{"proposals":0}}},
       "observational_selection":{"analysis":{"official_science_exposures":10,"represented_science_visits":4}},
       "recurring_object_investigation":{"object_summaries":{"42":{"reference_detections":5,"active_provenance_verified":7}}},
       "euclid_scientific_evidence":{"candidate_evidence_counts":{"base_queried":1},"current_candidate_objects":4},
       "radio_followup":{"recommendations":[{"disposition":"UNCHANGED_REVIEW"}]},
       "rubin_operations":{"exposures":[{}]*10,"recorded_exposure_seconds":3600,"sky":{"verified_unique_frames":4},"gaps":[]},
       "weather_calibration":{"state_groups":[{"solar_period":"astronomical_darkness","bins":3,"bins_with_recorded_science":2,"science_starts":4,"science_seconds":100}],"unavailable_bins":1,"expected_bins":4},
       "scientific_integrity":{"checks":{"a":{"status":"PASS"}},"optical_sample_counts":{"VERIFIED":1},"satellite_sample_counts":{"UNAVAILABLE":1}}}
    return report,d
class Tests(unittest.TestCase):
    def test_normal(self):
        report,d=fixture()
        findings,actions=interpret(report,d,{"status":"UNAVAILABLE"})
        self.assertIn("40.0%",next(f["text"] for f in findings if f["id"]=="selection"))
        self.assertIn("0 new",next(f["text"] for f in findings if f["id"]=="radio"))
        self.assertTrue(all(f["sources"] for f in findings))
        self.assertTrue(any(a["id"]=="MET-CAL" for a in actions))
    def test_empty_science(self):
        report,d=fixture();d["observational_selection"]["analysis"]["official_science_exposures"]=0
        d["observational_selection"]["analysis"]["represented_science_visits"]=0
        findings,_=interpret(report,d,{"status":"UNAVAILABLE"})
        self.assertNotIn("%",next(f["text"] for f in findings if f["id"]=="selection"))
    def test_prior(self):
        report,d=fixture()
        f,_=interpret(report,d,{"status":"VERIFIED","day":"2026-12-18","night_count":10,"official_science":5})
        self.assertIn("10 to 20",next(x["text"] for x in f if x["id"]=="previous_night"))
    def test_gate(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            r=assess({"report_day":"2026-12-19","mode":"morning","late_or_retrospective":True},p,"g",p)
            self.assertEqual(r["status"],"REVIEW_REQUIRED")
            self.assertEqual(r["findings"],[])
            self.assertEqual(r["recommendations"][0]["id"],"EVIDENCE-REVIEW")
    def test_prior_missing(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(prior_reference({"report_day":"2026-12-19"},Path(t))["status"],"UNAVAILABLE")
if __name__=="__main__":unittest.main()
