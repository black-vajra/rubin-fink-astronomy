import unittest
from unittest.mock import patch
from pathlib import Path
import tempfile, sqlite3, json, hashlib
from euclid_science import native_science_field, separation, positional_diagnostics, investigate
from euclid_briefing import render
def sha(x):return hashlib.sha256(x).hexdigest()
class TestEuclid(unittest.TestCase):
    def test_native_fields(self):
        for k in ("phz_median","phz_95_int_2","spe_z","spe_z_err","spe_line_central_wl_gf","spe_line_snr_di","spe_line_id","spe_rank"):
            self.assertTrue(native_science_field(k))
        self.assertFalse(native_science_field("access_url"))
    def test_geometry(self):
        self.assertAlmostEqual(separation(359.999,0,0.001,0),7.2)
    def test_ambiguity_catalogue_specific(self):
        def r(c,i,d):return {"catalog":c,"euclid_object_id":i,"raw_evidence_status":"VERIFIED","candidate_band_separations_arcsec":{"i":d}}
        data={"a":{"catalogue_neighbours":[r("cat1","1",.01),r("cat2","2",.02)]},
              "b":{"catalogue_neighbours":[r("cat1","1",.01),r("cat1","2",.02)]}}
        self.assertEqual(positional_diagnostics(data)[0]["objects_multiple_same_catalogue"],1)
        self.assertEqual(positional_diagnostics(data)[0]["objects_with_neighbour"],2)
    def test_live_shape_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);runs=root/"runs"; shortlist=runs/"g/extragalactic/shortlist.csv"
            shortlist.parent.mkdir(parents=True)
            shortlist.write_text("object_id,band,ra,dec\n123,i,10,20\n")
            (root/"reports").mkdir();(root/"raw/moc").mkdir(parents=True)
            (root/"raw/moc/test.fits").write_bytes(b"test")
            (root/"raw/q1").write_bytes(b"query1")
            (root/"raw/q2").write_bytes(b"query2")
            production={"shortlist":str(shortlist),"shortlist_sha256":sha(shortlist.read_bytes()),"cycle_id":"cycle","inventory":{}}
            rp=root/"reports/cycle.json";rp.write_text(json.dumps(production))
            briefing={"report_day":"2026-12-19","context":{
                "cumulative_science":{"status":"VERIFIED","generation":"g","report_sha256":"test"},
                "euclid_production":{"status":"AVAILABLE","file":"cycle.json","sha256":sha(rp.read_bytes())}}}
            con=sqlite3.connect(root/"euclid.sqlite3")
            con.executescript("""
            CREATE TABLE targets(target_id,namespace,ra,dec);
            CREATE TABLE queries(query_id,target_id,interface,catalog,raw_path,sha256,row_count,status,imported_utc);
            CREATE TABLE catalog_sources(catalog,object_id,ra,dec);
            CREATE TABLE catalog_matches(query_id,catalog,object_id,payload);
            CREATE TABLE image_products(query_id,instrument,access_url);
            CREATE TABLE coverage_maps(dummy);
            CREATE TABLE supplementary_records(catalog,payload_sha256,object_id,payload);
            CREATE TABLE supplementary_occurrences(query_id,row_number,catalog,payload_sha256);
            CREATE TABLE acquisition_attempts(interface,catalog,status);
            CREATE TABLE shortlist_registrations(target_id,source_sha256);
            CREATE TABLE base_queue(target_id,component,status);
            CREATE TABLE supplementary_queue(catalog,object_id,status,query_id,row_count);
            CREATE TABLE supplementary_links(catalog,object_id,mer_catalog,target_id);
            INSERT INTO targets VALUES('rubin:123','rubin',10,20);
            INSERT INTO catalog_sources VALUES('MER','777',10,20);
            INSERT INTO catalog_matches VALUES(1,'MER','777','{}');
            INSERT INTO image_products VALUES(1,'VIS','http://example.invalid');
            INSERT INTO supplementary_links VALUES('PHZ','777','MER','rubin:123');
            INSERT INTO supplementary_queue VALUES('PHZ','777','COMPLETE',2,1);
            """)
            con.execute("INSERT INTO queries VALUES(1,'rubin:123','TAP','MER','raw/q1',?,1,'ROWS_RETURNED','now')",(sha(b"query1"),))
            con.execute("INSERT INTO queries VALUES(2,'rubin:123','TAP_SUPPLEMENTARY','PHZ','raw/q2',?,1,'ROWS_RETURNED','now')",(sha(b"query2"),))
            payload=json.dumps({"object_id":"777","phz_median":"1.23","phz_95_int_1":"1.0","phz_flags":"0"})
            h=sha(payload.encode())
            con.execute("INSERT INTO supplementary_records VALUES('PHZ',?,'777',?)",(h,payload))
            con.execute("INSERT INTO supplementary_occurrences VALUES(2,1,'PHZ',?)",(h,))
            con.commit();con.close()
            with patch("euclid_science.publication",return_value={"generation":"g","passing_objects":["123"]}):
                result=investigate(briefing,root,runs)
                self.assertEqual(result["status"],"PASS")
                self.assertEqual(result["candidate_evidence_counts"]["verified_linked_supplementary_evidence"],1)
                r=result["candidate_evidence"]["123"]["supplementary_records"][0]
                self.assertEqual(r["native_science_fields"]["phz_median"],"1.23")
                self.assertTrue(r["mer_links"][0]["matching_verified_raw_neighbour"])
                self.assertEqual(result["local_fits_named_coverage_maps"],1)
                (root/"raw/q2").write_bytes(b"modified")
                result=investigate(briefing,root,runs)
                self.assertEqual(result["status"],"REVIEW")
                self.assertEqual(result["candidate_evidence_counts"]["verified_linked_supplementary_evidence"],0)
    def test_unavailable_render(self):
        self.assertIn("- Reason: missing",render({"status":"UNAVAILABLE","reason":"missing"}))
if __name__=="__main__":unittest.main()
