import tempfile,sqlite3,unittest,json
from pathlib import Path
from observational_selection import *
class SelectionTest(unittest.TestCase):
    def test_exact_replay_and_denominator(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"db";con=sqlite3.connect(path)
            con.execute("CREATE TABLE versions(sid,processed,hash,payload)")
            src={"diaSourceId":10,"visit":20,"band":"y","midpointMjdTai":61000.1,
                 "diaObjectId":100,"snr":5.5,"trail_flag":True,"pixelFlags_cr":False}
            text=json.dumps({"diaSource":src},sort_keys=True,separators=(",",":"))
            h=sha(text)
            con.execute("INSERT INTO versions VALUES (?,?,?,?)",("10",61000.2,h,text))
            con.commit();con.close()
            evidence={"night_count":1,"measurements":[{"sid":"10","processed_mjd_tai":61000.2,
                       "mjd_tai":61000.1,"payload_sha256":h,"detection_sha256":sha(json.dumps(src,sort_keys=True)),
                       "provenance_ok":True}]}
            rows,errors=replay(path,evidence)
            self.assertEqual(len(rows),1);self.assertEqual(errors,[])
            visits=[{"visit_id":20,"img_type":"science","band":"y","observation_reason":"ddf",
                     "exp_midpt_mjd":61000.1,"obs_start_mjd":61000,"obs_end_mjd":61000.2},
                    {"visit_id":21,"img_type":"acq","band":"y","obs_start_mjd":61000.3,"obs_end_mjd":61000.4},
                    {"visit_id":22,"img_type":"science","band":"y","obs_start_mjd":61000.5,"obs_end_mjd":61000.6}]
            a=summarize(rows,visits)
            self.assertEqual(a["official_exposures"],3)
            self.assertEqual(a["official_science_exposures"],2)
            self.assertEqual(a["visit_tables"]["band"][0]["represented"],1)
            self.assertEqual(a["measurement_quality"]["flags"]["trail_flag"]["set"],1)
            self.assertEqual(a["measurement_quality"]["flags"]["isDipole"]["missing"],1)
            self.assertEqual(a["band_mismatch_source_ids"],[])
            self.assertEqual(len(a["largest_gaps"]),2)
            evidence["measurements"][0]["detection_sha256"]="invalid"
            rows,errors=replay(path,evidence)
            self.assertEqual(len(rows),0);self.assertEqual(len(errors),1)
    def test_duplicate_visit(self):
        with self.assertRaises(ValueError):summarize([], [{"visit_id":10},{"visit_id":10}])
if __name__=="__main__":unittest.main()
