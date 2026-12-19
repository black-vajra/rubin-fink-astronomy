import tempfile
import unittest
import json
from pathlib import Path
from datetime import timedelta
from operations import dt,interval_partition,sky_inventory,digest,summary,FIELDS

def row(i,a,b):
    return {"visit":str(i),"start_utc":a,"end_utc":b}

class Tests(unittest.TestCase):
    def test_union_overlap_and_clip(self):
        a=dt("2026-12-19T00:00:00Z"); b=a+timedelta(hours=1)
        rows=[row(1,"2026-12-18T23:59:00Z","2026-12-19T00:10:00Z"),
              row(2,"2026-12-19T00:05:00Z","2026-12-19T00:15:00Z"),
              row(3,"2026-12-19T00:30:00Z","2026-12-19T01:05:00Z")]
        t,g=interval_partition(rows,a,b)
        self.assertEqual(t,2700)
        self.assertEqual(len(g),1)
        self.assertEqual(g[0]["seconds"],900)
        self.assertEqual(g[0]["cause"],"NOT_ESTABLISHED")
        self.assertEqual(g[0]["before_visit"],"2")
    def test_empty_and_boundaries(self):
        a=dt("2026-12-19T00:00:00Z"); b=a+timedelta(hours=1)
        t,g=interval_partition([],a,b)
        self.assertEqual(t,0);self.assertEqual(g[0]["seconds"],3600)
        self.assertEqual(g[0]["kind"],"WINDOW_BOUNDARY")
        t,g=interval_partition([row(1,"2026-12-19T00:10:00Z","2026-12-19T00:20:00Z")],a,b)
        self.assertEqual(t,600);self.assertEqual(len(g),2)
    def test_camera_receipts(self):
        with tempfile.TemporaryDirectory() as s:
            root=Path(s);d=root/"sky/2026/12/19";d.mkdir(parents=True)
            f=d/"im.jpg";f.write_bytes(b"test")
            r={"camera_metadata":[{"DateTimeOriginal":"2026:12:18 21:00:00","OffsetTimeOriginal":"-03:00"}],
               "sha256":digest(f),"image":f.name,"bytes":4}
            for i in range(2):(d/f"receipt-{i}.json").write_text(json.dumps(r))
            a=dt("2026-12-19T00:00:00Z");b=a+timedelta(hours=1)
            result=sky_inventory(root,a,b)
            self.assertEqual(result["verified_unique_frames"],1)
            self.assertEqual(result["duplicate_receipts"],1)
            f.write_bytes(b"bad")
            self.assertEqual(len(sky_inventory(root,a,b)["invalid_receipts"]),2)
    def test_missing_and_circular_fields(self):
        r={"metrics":{k:None for k in FIELDS}}
        r["metrics"]["wind_dir"]=359
        s=summary([r])
        self.assertEqual(s["cloud"]["missing"],1)
        self.assertNotIn("median",s["wind_dir"])
        self.assertNotIn("median",s["cloud"])
    def test_timestamp_timezone(self):
        with self.assertRaises(ValueError):dt("2026-12-19T00:00:00")

if __name__=="__main__":unittest.main()
