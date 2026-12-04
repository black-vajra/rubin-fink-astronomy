import csv, io, json, tempfile, unittest, sqlite3
from pathlib import Path
from unittest.mock import patch
import euclid_storage as s
import euclid_acquire as a

class Tests(unittest.TestCase):
    def test_csv(self):
        data=b'obs_id,cloud_access,tail\n1,{"aws":{"bucket_name":"b", "key":"k", "region":"r"}},x\n'
        h,r,n=s.parse(data,{'obs_id'},True)
        self.assertEqual(n,1); self.assertEqual(r[0]['tail'],'x')
        self.assertEqual(json.loads(r[0]['cloud_access'])['aws']['key'],'k')
        with self.assertRaises(ValueError): s.parse(data,{'obs_id'})
        with self.assertRaises(ValueError): s.parse(b'a,b\n1\n',{'a'})
        with self.assertRaises(ValueError): s.parse(b'a,a\n1,2\n',{'a'})
    def test_identifier(self):
        self.assertEqual(s.identifier('-640798335480701568'),'-640798335480701568')
        for x in ('0','1.2','9223372036854775808','',None):
            with self.assertRaises(ValueError): s.identifier(x)
    def test_import(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); con=s.connect(root)
            with con: con.execute("INSERT INTO targets VALUES('rubin:1','rubin','test',1,2,'test')")
            for run in ('a','b'):
                p=root/'raw/spectroscopy/1'/run/'test.csv'; p.parent.mkdir(parents=True)
                p.write_text('object_id,spe_rank\n-123,0\n-123,1\n')
                p.with_suffix('.adql').write_text('SELECT TOP 20 * FROM test WHERE object_id=-123')
            for _ in range(2): s.import_supplementary(con,root)
            for table,count in [('queries',2),('supplementary_records',2),('supplementary_occurrences',4)]:
                self.assertEqual(con.execute(f'SELECT count(*) FROM {table}').fetchone()[0],count)
            s.check(con); con.close()
    def test_failure(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); con=s.connect(root)
            with con: con.execute("INSERT INTO targets VALUES('rubin:1','rubin','test',1,2,'test')")
            with patch.object(a,'ROOT',root),patch.object(a.urllib.request,'urlopen',side_effect=TimeoutError('test timeout')):
                r=a.acquire(con,'rubin:1','TAP','test','https://example.invalid',{},root)
            self.assertEqual(r['status'],'QUERY_FAILED')
            self.assertEqual(con.execute('SELECT status FROM acquisition_attempts').fetchone()[0],'QUERY_FAILED')
            s.check(con); con.close()
if __name__=='__main__': unittest.main()
