import tempfile, unittest
from pathlib import Path
from euclid_storage import connect, sha, check
import euclid_queue as q

class QueueTest(unittest.TestCase):
    def test_plan_and_budget(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/'reports').mkdir(); con=connect(root)
            maps=set(q.ac.CATALOGS.values())|set(q.ac.IMAGE_MAPS); hashes={}
            for m in maps:
                p=root/m; p.write_bytes(m.encode()); hashes[m]=sha(p.read_bytes()); con.execute('INSERT INTO coverage_maps VALUES(?,?,?,?)',(m,hashes[m],m,'2026-12-04'))
            entries=[]
            for i in range(3):
                tid=f'rubin:{i+1}'; con.execute('INSERT INTO targets VALUES(?,?,?,?,?,?)',(tid,'rubin',tid,10.,20.,'test')); entries.append(dict(target_id=tid,ra=10.,dec=20.,coverage={m:i<2 for m in maps}))
            con.commit(); report=dict(coverage_only=True,completed_utc='2026-12-04',radius_arcsec=10,coverage_map_hashes=hashes,targets=entries)
            keys=q.plan(con,root,report); self.assertEqual(len(keys),12); self.assertEqual(q.plan(con,root,report),keys); self.assertEqual(con.execute('SELECT count(*) FROM base_queue').fetchone()[0],12)
            selected=q.due(con,keys,1); self.assertEqual(len(selected),6); self.assertEqual(len({s['target'] for k,s in selected}),1)
            key=selected[0][0]; con.execute("UPDATE base_queue SET status='COMPLETE' WHERE key=?",(key,)); con.commit(); self.assertNotIn(key,[k for k,s in q.due(con,keys,2)])
            con.execute("UPDATE base_queue SET status='IN_PROGRESS' WHERE key=?",(key,)); con.commit(); q.recover(con,root,keys); self.assertEqual(con.execute('SELECT status FROM base_queue WHERE key=?',(key,)).fetchone()[0],'RETRY_PENDING')
            report['radius_arcsec']=1
            with self.assertRaises(ValueError): q.plan(con,root,report)
            check(con); con.close()
if __name__=='__main__': unittest.main()
