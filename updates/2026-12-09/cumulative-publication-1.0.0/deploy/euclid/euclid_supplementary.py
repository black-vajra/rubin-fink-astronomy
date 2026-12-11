#!/usr/bin/env python3
"""Bounded supplementary TAP acquisition; no scientific interpretation."""
import argparse
import re
import json
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from euclid_storage import connect, check, lock, sha, canonical, now, parse, identifier

ROOT = Path.home() / 'rubin-euclid'
TAP = 'https://irsa.ipac.caltech.edu/TAP/sync'
CAP = 5000
LIMIT = 32 * 1024 * 1024
MAPPING = {}
for mode, suffix in [('wide_survey','wide'), ('deep_survey','deep_survey')]:
    spe = 'wide_survey' if mode == 'wide_survey' else 'deep'
    MAPPING['euclid_dr1_mer_catalogue_'+mode] = [
        'euclid_dr1_phz_'+kind+'_'+suffix for kind in ('classification','photo_z')
    ] + ['euclid_dr1_spectro_z_spe_'+kind+'_'+spe for kind in ('classification','galaxy_candidates','quality')] + ['euclid_dr1_spectro_line_features_spe_line_features_'+spe]
MAPPING['euclid_q1_mer_catalogue'] = ['euclid_q1_phz_'+k for k in ('classification','photo_z')] + ['euclid_q1_spectro_zcatalog_spe_'+k for k in ('classification','galaxy_candidates','qso_candidates','quality')] + ['euclid_q1_spe_lines_line_features']
SCHEMA = '''CREATE TABLE IF NOT EXISTS supplementary_queue(
 catalog TEXT NOT NULL, object_id TEXT NOT NULL, status TEXT NOT NULL,
 attempts INTEGER NOT NULL DEFAULT 0, next_utc TEXT, query_id INTEGER REFERENCES queries(query_id),
 row_count INTEGER, error TEXT, updated_utc TEXT NOT NULL, PRIMARY KEY(catalog,object_id));
CREATE TABLE IF NOT EXISTS supplementary_links(
 catalog TEXT NOT NULL, object_id TEXT NOT NULL, mer_catalog TEXT NOT NULL,
 target_id TEXT NOT NULL REFERENCES targets(target_id),
 PRIMARY KEY(catalog,object_id,mer_catalog,target_id),
 FOREIGN KEY(catalog,object_id) REFERENCES supplementary_queue(catalog,object_id),
 FOREIGN KEY(mer_catalog,object_id) REFERENCES catalog_sources(catalog,object_id));'''

def plan(con, root):
    con.executescript(SCHEMA)
    sources = con.execute('''SELECT DISTINCT m.catalog,m.object_id,q.target_id FROM catalog_matches m JOIN queries q USING(query_id) WHERE q.target_id LIKE 'rubin:%' ''').fetchall()
    unsupported = Counter()
    with con:
        for mer, oid, target in sources:
            identifier(oid)
            if mer not in MAPPING:
                unsupported[mer] += 1
                continue
            for cat in MAPPING[mer]:
                con.execute("INSERT OR IGNORE INTO supplementary_queue(catalog,object_id,status,updated_utc) VALUES(?,?,'READY',?)",(cat,oid,now()))
                con.execute('INSERT OR IGNORE INTO supplementary_links VALUES(?,?,?,?)',(cat,oid,mer,target))
        # Recover interrupted attempts. No successful batch can be half committed.
        con.execute("UPDATE supplementary_queue SET status=CASE WHEN attempts>=3 THEN 'REVIEW_REQUIRED' ELSE 'RETRY_PENDING' END,next_utc=?,error='Interrupted batch',updated_utc=? WHERE status='IN_PROGRESS'",((datetime.now(timezone.utc)+timedelta(days=1)).isoformat(),now()))
        # Adopt validated original single-ID imports, including zero-row responses.
        for qid,cat,rel,h,n in con.execute("SELECT query_id,catalog,raw_path,sha256,row_count FROM queries WHERE interface='TAP_SUPPLEMENTARY' AND status IN ('ROWS_RETURNED','ZERO_ROWS') ORDER BY query_id"):
            p=root/rel
            if not p.with_suffix('.adql').is_file(): continue
            match=re.fullmatch(r'\s*SELECT\s+TOP\s+(\d+)\s+\*\s+FROM\s+([a-zA-Z0-9_]+)\s+WHERE\s+object_id\s*=\s*(-?\d+)\s*;?\s*',p.with_suffix('.adql').read_text(),re.I)
            if not match or match[2]!=cat or n>=int(match[1]): continue
            oid=identifier(match[3])
            if not con.execute("SELECT 1 FROM supplementary_queue WHERE catalog=? AND object_id=? AND status='READY'",(cat,oid)).fetchone(): continue
            data=p.read_bytes()
            rows=parse(data,{'object_id'})[1]
            if sha(data)!=h or len(rows)!=n or any(r['object_id']!=oid for r in rows): raise ValueError('Historical evidence mismatch: '+rel)
            indexed=con.execute('SELECT r.payload FROM supplementary_occurrences o JOIN supplementary_records r USING(catalog,payload_sha256) WHERE o.query_id=? ORDER BY o.row_number',(qid,)).fetchall()
            if [json.loads(v[0]) for v in indexed]!=rows: raise ValueError('Historical index mismatch: '+rel)
            con.execute("UPDATE supplementary_queue SET status='COMPLETE',query_id=?,row_count=?,updated_utc=? WHERE catalog=? AND object_id=?",(qid,n,now(),cat,oid))
    return unsupported

def batches(con, size, budget):
    groups=defaultdict(list)
    for cat,oid in con.execute("SELECT catalog,object_id FROM supplementary_queue WHERE status IN ('READY','RETRY_PENDING') AND (next_utc IS NULL OR next_utc<=?) ORDER BY catalog,attempts,object_id",(now(),)):
        groups[cat].append(oid)
    # Round-robin across tables, not all of one table first.
    out=[]
    while groups and len(out)<budget:
        for cat in list(groups):
            out.append((cat,groups[cat][:size])); del groups[cat][:size]
            if not groups[cat]: del groups[cat]
            if len(out)>=budget: break
    return out

def fetch(con,root,target,cat,query,path):
    url=TAP+'?'+urllib.parse.urlencode({'REQUEST':'doQuery','LANG':'ADQL','FORMAT':'CSV','QUERY':query})
    rel=str(path.relative_to(root)); path.with_suffix('.adql').write_text(query+'\n')
    with con:
        aid=con.execute("INSERT INTO acquisition_attempts(target_id,interface,catalog,url,raw_path,started_utc,status) VALUES(?,?,?,?,?,?,'STARTED')",(target,'TAP_SUPPLEMENTARY',cat,url,rel,now())).lastrowid
    data=None
    print('REQUEST:',cat,path.name,flush=True)
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Rubin-Euclid-Research/0.1.3'}),timeout=120) as response:
            data=response.read(LIMIT+1)
        with path.open('xb') as f: f.write(data)
        if len(data)>LIMIT: raise ValueError('Response exceeds size limit; raw file is partial')
        print('RECEIVED:',len(data),'bytes',flush=True)
        return data,aid
    except Exception as exc:
        finish(con,aid,'QUERY_FAILED',str(exc),data)
        raise

def finish(con,aid,status,error,data):
    con.execute('UPDATE acquisition_attempts SET completed_utc=?,status=?,error=?,sha256=?,bytes=? WHERE attempt_id=?',(now(),status,error,sha(data) if data is not None else None,len(data) if data is not None else None,aid))
    con.commit()

def counts(data,ids):
    rows=parse(data,{'object_id','row_count'})[1]; out={}
    for row in rows:
        oid=identifier(row['object_id']); n=int(row['row_count'])
        if oid not in ids or oid in out or n<=0: raise ValueError('Invalid count response')
        out[oid]=n
    return Counter(out)

def validate(data,ids,expected):
    rows=parse(data,{'object_id'})[1]
    actual=Counter(identifier(r['object_id']) for r in rows)
    if set(actual)-set(ids) or actual!=expected or len(rows)>=CAP: raise ValueError('Incomplete or unexpected batch response')
    return rows

def store(con,root,target,cat,ids,path,data,rows):
    qid=con.execute('INSERT INTO queries(target_id,interface,catalog,raw_path,sha256,imported_utc,row_count,status) VALUES(?,?,?,?,?,?,?,?)',(target,'TAP_SUPPLEMENTARY_BATCH',cat,str(path.relative_to(root)),sha(data),now(),len(rows),'ROWS_RETURNED' if rows else 'ZERO_ROWS')).lastrowid
    for n,row in enumerate(rows):
        payload=canonical(row); h=sha(payload.encode())
        con.execute('INSERT OR IGNORE INTO supplementary_records VALUES(?,?,?,?)',(cat,h,row['object_id'],payload))
        con.execute('INSERT INTO supplementary_occurrences VALUES(?,?,?,?)',(qid,n,cat,h))
    c=Counter(r['object_id'] for r in rows)
    for oid in ids:
        con.execute("UPDATE supplementary_queue SET status='COMPLETE',query_id=?,row_count=?,next_utc=NULL,error=NULL,updated_utc=? WHERE catalog=? AND object_id=?",(qid,c[oid],now(),cat,oid))
    return qid

def execute(con,root,cat,ids):
    if cat not in {c for cats in MAPPING.values() for c in cats}: raise ValueError('Unapproved catalog')
    ids=[identifier(i) for i in ids]
    target=con.execute('SELECT min(target_id) FROM supplementary_links WHERE catalog=? AND object_id=?',(cat,ids[0])).fetchone()[0]
    directory=root/'raw'/'supplementary-batches'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'); directory.mkdir(parents=True,exist_ok=False)
    (directory/'request.json').write_text(json.dumps({'catalog':cat,'object_ids':ids,'anchor_target':target},indent=2))
    with con:
        con.executemany("UPDATE supplementary_queue SET status='IN_PROGRESS',attempts=attempts+1,updated_utc=? WHERE catalog=? AND object_id=?",[(now(),cat,i) for i in ids])
    where=' FROM '+cat+' WHERE object_id IN ('+','.join(ids)+')'
    aid=None; data=None
    try:
        data,aid=fetch(con,root,target,cat,'SELECT object_id, COUNT(*) AS row_count'+where+' GROUP BY object_id',directory/'count.csv')
        expected=counts(data,ids); finish(con,aid,'ROWS_RETURNED' if expected else 'ZERO_ROWS',None,data); aid=None
        if sum(expected.values())>=CAP: raise ValueError('Batch count exceeds safe cap; manual smaller batch required')
        path=directory/'records.csv'
        data,aid=fetch(con,root,target,cat,f'SELECT TOP {CAP} *'+where,path)
        rows=validate(data,ids,expected)
        with con:
            store(con,root,target,cat,ids,path,data,rows)
            con.execute('UPDATE acquisition_attempts SET completed_utc=?,status=?,sha256=?,bytes=? WHERE attempt_id=?',(now(),'ROWS_RETURNED' if rows else 'ZERO_ROWS',sha(data),len(data),aid))
        print('COMPLETE:',cat,len(ids),'objects',len(rows),'rows',flush=True)
        return True
    except Exception as exc:
        if aid is not None: finish(con,aid,'QUERY_FAILED',str(exc),data)
        with con:
            for oid in ids:
                n=con.execute('SELECT attempts FROM supplementary_queue WHERE catalog=? AND object_id=?',(cat,oid)).fetchone()[0]
                status='REVIEW_REQUIRED' if n>=3 or 'safe cap' in str(exc) else 'RETRY_PENDING'
                nxt=(datetime.now(timezone.utc)+timedelta(days=2**(n-1))).isoformat() if status=='RETRY_PENDING' else None
                con.execute('UPDATE supplementary_queue SET status=?,next_utc=?,error=?,updated_utc=? WHERE catalog=? AND object_id=?',(status,nxt,str(exc),now(),cat,oid))
        print('FAILED:',cat,str(exc),flush=True); return False

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--run',action='store_true'); p.add_argument('--batch-size',type=int,default=25); p.add_argument('--request-budget',type=int,default=30); a=p.parse_args()
    if not 1<=a.batch_size<=25 or not 2<=a.request_budget<=30: p.error('batch size 1–25; request budget 2–30')
    with lock(ROOT):
        con=connect(ROOT)
        try:
            unsupported=plan(con,ROOT); selected=batches(con,a.batch_size,a.request_budget//2)
            print('Unsupported MER associations:',dict(unsupported)); print('Selected batches:',len(selected),'maximum HTTP requests:',2*len(selected))
            failures=0
            if a.run:
                for cat,ids in selected: failures+=not execute(con,ROOT,cat,ids)
            print('Queue states:',dict(con.execute('SELECT status,count(*) FROM supplementary_queue GROUP BY status')))
            check(con); print('Integrity and foreign keys: PASS'); return int(bool(failures))
        finally: con.close()
if __name__=='__main__': raise SystemExit(main())
