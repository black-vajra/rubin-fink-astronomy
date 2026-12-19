import unittest, tempfile, sqlite3, json, hashlib, csv
from pathlib import Path
import rubin_population as m

class TestPopulation(unittest.TestCase):
    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); db=root/"test.db"
            c=sqlite3.connect(db)
            c.executescript("""CREATE TABLE current(sid TEXT PRIMARY KEY,processed REAL,hash TEXT,payload TEXT,mjd REAL,conflict INTEGER);
            CREATE TABLE origins(sid TEXT,processed REAL,hash TEXT,path TEXT,file_sha TEXT,kind TEXT, PRIMARY KEY(sid,processed,hash,path,file_sha));
            CREATE TABLE versions(sid TEXT); CREATE TABLE files(path TEXT);""")
            for sid,withdrawn,conflict in [("10",0,0),("2",0,1),("3",5,0)]:
                payload=json.dumps({"diaSource":{"diaSourceId":int(sid),"timeWithdrawnMjdTai":withdrawn}})
                h=hashlib.sha256(payload.encode()).hexdigest()
                c.execute("INSERT INTO current VALUES(?,?,?,?,?,?)",(sid,10,"detection",payload,9,conflict))
                c.execute("INSERT INTO origins VALUES(?,?,?,?,?,?)",(sid,10,h,"a","f","sampled-stream"))
                if sid=="10": c.execute("INSERT INTO origins VALUES(?,?,?,?,?,?)",(sid,8,"old","b","g","archive-selection"))
            c.commit(); c.close()
            a=root/"a.gz"
            r,night=m.collect(db,a,[0,20])
            self.assertEqual(r["states"],{"active":1,"conflict":1,"withdrawn":1})
            self.assertEqual(r["ever_origin_partition"],{"both":1,"stream-only":2})
            self.assertEqual(r["selected_origin_partition"],{"stream-only":3})
            self.assertEqual(set(night),{"10"})
            before={"night_count":1,"measurements":[{"sid":"10","detection_sha256":"detection","payload_sha256":night["10"][1]}]}
            self.assertEqual(m.compare_night(before,night)["changed_payload_ids"],[])
            self.assertEqual(m.delta(a,a),{"shared":3})
    def test_publication(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); gen="20261218T211428051964Z"; g=root/gen
            x=g/"extragalactic"; x.mkdir(parents=True)
            distant=g/"distant/reports/demo"; distant.mkdir(parents=True)
            data={"report.json":{"total_unique_sources":4,"distant_proposals":0},
                  "extragalactic/results.json":{"parameters":{},"counts":{"scored_object_filter_groups":2,"candidate_object_filter_groups":1,"candidate_unique_objects":1}},
                  "distant/reports/demo/report.json":{"proposals":[],"latest_analysis":{"detail":{"eligible":3,"budgets":[]}}}}
            for path,val in data.items(): m.write_json(g/path,val)
            for name,rows in [("all-scored.csv",["10,y,True","12,r,False"]),("shortlist.csv",["10,y,True"])]:
                (x/name).write_text("object_id,band,passes_variability_cut\n"+"\n".join(rows)+"\n")
            files={str(f.relative_to(g)):{"bytes":f.stat().st_size,"sha256":m.digest(f)} for f in g.rglob("*") if f.is_file()}
            m.write_json(g/"MANIFEST.json",{"generation":gen,"inventory":{"files":files}})
            p=m.publication(root,gen,expected_report=m.digest(g/"report.json"))
            self.assertEqual(p["passing_objects"],["10"])
            self.assertEqual(m.candidate_delta(p,p)["passing_objects"]["unchanged"],1)
            (x/"shortlist.csv").write_text("corrupt")
            with self.assertRaises(ValueError): m.publication(root,gen)
if __name__=="__main__": unittest.main()
