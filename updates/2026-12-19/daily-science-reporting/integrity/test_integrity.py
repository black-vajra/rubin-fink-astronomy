import json
import tempfile
import unittest
from pathlib import Path
from integrity import raw_check,digest,verified_components,evenly,optical_sample,COMPONENTS
import sqlite3

class Tests(unittest.TestCase):
    def test_raw_outcomes(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);p=root/"raw";p.write_bytes(b"abc");h=digest(p)
            self.assertEqual(raw_check(p,h,3,3,[root]),("VERIFIED",3))
            self.assertEqual(raw_check(p,"wrong",3,3,[root]),("HASH_MISMATCH",3))
            self.assertEqual(raw_check(p,h,4,3,[root])[0],"SIZE_MISMATCH")
            self.assertEqual(raw_check(p,h,3,2,[root])[0],"BUDGET_DEFERRED")
            self.assertEqual(raw_check(root/"missing",h,3,4,[root])[0],"UNAVAILABLE")
            self.assertEqual(raw_check(p,h,3,3,[root/"other"])[0],"PATH_OUTSIDE_ALLOWED_ROOT")
    def test_sidecar(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);r={"report_day":"d","mode":"m"}
            for k in COMPONENTS:
                p=root/(k+".json")
                p.write_text(json.dumps({"report_day":"d","mode":"m","briefing_generation":"g","accounting_validation":"PASS","status":"PASS"}))
                r[k]={"status":"PASS","evidence":p.name,"sha256":digest(p)}
            d,rec=verified_components(r,root,"g")
            self.assertEqual(len(d),7)
            (root/"radio_followup.json").write_text("{}")
            self.assertEqual(len(verified_components(r,root,"g")[0]),6)
    def test_path_escape(self):
        with tempfile.TemporaryDirectory() as t:
            r={"report_day":"d","mode":"m","population_accounting":{"status":"PASS","evidence":"../x","sha256":"x"}}
            self.assertEqual(verified_components(r,Path(t),"g")[1]["population_accounting"]["status"],"REVIEW_REQUIRED")
    def test_uniform_time_sampling(self):
        rows=list(range(100))
        r=evenly(rows,16)
        self.assertEqual(len(set(r)),16);self.assertEqual(r[0],0);self.assertEqual(r[-1],99)
    def test_exact_origin_lookup_and_reuse(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);p=root/"x.avro";p.write_bytes(b"abc");h=digest(p)
            db=root/"db"
            c=sqlite3.connect(db)
            c.executescript("CREATE TABLE origins(sid TEXT,processed REAL,hash TEXT,path TEXT,file_sha TEXT,kind TEXT);CREATE TABLE files(path TEXT,size INTEGER,sha256 TEXT);")
            c.execute("INSERT INTO files VALUES(?,?,?)",(str(p),3,h))
            rows=[]
            for sid in ("1","2"):
                c.execute("INSERT INTO origins VALUES(?,?,?,?,?,?)",(sid,1.0,"payload",str(p),h,"sampled-stream"))
                rows.append({"sid":sid,"processed_mjd_tai":1.0,"payload_sha256":"payload","mjd_tai":1.0})
            c.commit();c.close()
            r,n=optical_sample({"measurements":rows},db,10,[root])
            self.assertEqual(n,3)
            self.assertEqual([x["status"] for x in r],["VERIFIED","VERIFIED"])

if __name__=="__main__":unittest.main()
