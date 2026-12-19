import tempfile
import unittest
import json
from pathlib import Path
from weather_calibration import compare,check_product,nominal,dt,digest

class Tests(unittest.TestCase):
    def fixture(self):
        r={"visit":"1","start_utc":"2026-12-19T00:05:00Z","end_utc":"2026-12-19T00:12:00Z",
           "labels":{"img_type":"science","band":"i","observation_reason":"ddf"},
           "metrics":{k:None for k in ("seeingFwhmGeom","skyBrightness","fiveSigmaDepth","eff_time_median","airmass","humidity","wind_speed","moonAlt")}}
        ops={"window_utc":["2026-12-19T00:00:00Z","2026-12-19T00:20:00Z"],"exposures":[r],
             "sky":{"frames":[{"capture_utc":"2026-12-19T00:05:00Z","sha256":"camera"}]}}
        scan={"state":"cloud_detected_above_comparison_band","solar_period":"astronomical_darkness","scan_midpoint_utc":"2026-12-19T00:04:50Z"}
        return ops,{dt("2026-12-19T00:00:00Z"):scan}
    def test_missing_weather_and_crossing_exposure(self):
        ops,scans=self.fixture()
        b,g,q=compare(ops,scans)
        self.assertEqual(len(b),2)
        self.assertEqual(b[0]["recorded_science_exposure_seconds"],300)
        self.assertEqual(b[1]["recorded_science_exposure_seconds"],120)
        self.assertIsNone(b[1]["weather"])
        self.assertEqual(b[1]["science_starts"],0)
        self.assertEqual(b[0]["science_starts"],1)
        self.assertEqual(b[0]["nearest_camera_to_scan"]["offset_seconds"],10)
        self.assertEqual(sum(r["science_seconds"] for r in g),420)
        self.assertEqual(q[0]["visits"],1)
    def test_no_exposure_not_cloud_truth(self):
        ops,scans=self.fixture(); ops["exposures"]=[]
        b,g,q=compare(ops,scans)
        self.assertEqual(b[0]["science_starts"],0)
        self.assertEqual(b[0]["weather"]["state"],"cloud_detected_above_comparison_band")
        self.assertEqual(q,[])
    def test_product_fingerprint(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);d=root/"goes19/results";d.mkdir(parents=True)
            p=d/"file.nc.json"
            v={"source_file":"file.nc","source_sha256":"raw"}
            p.write_text(json.dumps(v))
            row={"mask":v | {"result_sha256":digest(p)}}
            self.assertEqual(check_product(row,"mask",root)["source_sha256"],"raw")
            row["mask"]["source_sha256"]="wrong"
            with self.assertRaises(ValueError):check_product(row,"mask",root)
            p.write_text("{}")
            with self.assertRaises(ValueError):check_product(row,"mask",root)
    def test_nominal_token(self):
        self.assertEqual(nominal(dt("2026-12-19T01:19:52Z")).minute,10)
    def test_no_camera_match_outside_limit(self):
        ops,scans=self.fixture()
        ops["sky"]["frames"][0]["capture_utc"]="2026-12-19T00:15:01Z"
        b,_,_=compare(ops,scans)
        self.assertIsNone(b[0]["nearest_camera_to_scan"])

if __name__=="__main__":unittest.main()
