import unittest, tempfile
from pathlib import Path
from euclid_storage import connect
from euclid_register import register

class Registration(unittest.TestCase):
    def test_import(self):
        with tempfile.TemporaryDirectory() as d:
            con=connect(Path(d))
            data=b'object_id,ra,dec,score,band\n123,12,3,1,g\n123,14,4,2,i\n456,22,-3,3,z\n'
            self.assertEqual(register(con,data,'fixture'),2)
            self.assertEqual(con.execute('SELECT count(*) FROM targets').fetchone()[0],0)
            self.assertEqual(register(con,data,'fixture',True),2)
            self.assertEqual(register(con,data,'fixture',True),0)
            self.assertEqual(con.execute('SELECT ra FROM targets WHERE target_id=?',('rubin:123',)).fetchone()[0],14)
            self.assertEqual(con.execute('SELECT count(*) FROM shortlist_registrations').fetchone()[0],2)
            with self.assertRaises(ValueError): register(con,data.replace(b'456,',b'-456,'),'bad',True)
            self.assertEqual(con.execute('SELECT count(*) FROM targets').fetchone()[0],2)
            con.close()

if __name__=='__main__': unittest.main()
