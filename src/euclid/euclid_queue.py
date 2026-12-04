#!/usr/bin/env python3
"""Persistent, bounded base-catalog acquisition queue. No scientific analysis."""
import argparse
import json
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
import euclid_acquire as ac
from euclid_storage import connect, check, lock, sha, canonical, now

SCHEMA = '''CREATE TABLE IF NOT EXISTS base_queue (
 key TEXT PRIMARY KEY, target_id TEXT NOT NULL REFERENCES targets(target_id),
 component TEXT NOT NULL, spec TEXT NOT NULL, status TEXT NOT NULL,
 attempts INTEGER NOT NULL DEFAULT 0, next_utc TEXT, raw_path TEXT,
 query_id INTEGER REFERENCES queries(query_id), updated_utc TEXT NOT NULL,
 error TEXT)'''
SUCCESS = {'ROWS_RETURNED','ZERO_ROWS','ROWS_RECOVERED'}

def specs(con, report, root):
    if report.get('coverage_only') is not True or not report.get('completed_utc') or report.get('radius_arcsec') != 10:
        raise ValueError('Require completed 10 arcsec coverage-only report')
    hashes = {}
    for name,h,p in con.execute('SELECT catalog,sha256,raw_path FROM coverage_maps ORDER BY retrieved_utc,sha256'):
        hashes[name] = (h,p)
    if {k:v[0] for k,v in hashes.items()} != report['coverage_map_hashes']:
        raise ValueError('Coverage report is stale')
    for h,p in hashes.values():
        if sha((root/p).read_bytes()) != h: raise ValueError('Coverage map checksum mismatch')
    targets = {t:(ra,dec) for t,ra,dec in con.execute("SELECT target_id,ra,dec FROM targets WHERE target_id LIKE 'rubin:%'")}
    entries = {e['target_id']:e for e in report['targets']}
    if len(entries)!=len(report['targets']) or set(entries)!=set(targets): raise ValueError('Coverage report does not match target population')
    out=[]
    for tid,(ra,dec) in sorted(targets.items()):
        e=entries[tid]; cov=e['coverage']
        if (e['ra'],e['dec'])!=(ra,dec) or set(cov)!=set(hashes) or any(type(v) is not bool for v in cov.values()): raise ValueError('Coverage report mismatch: '+tid)
        comps=[(c,[m]) for c,m in ac.CATALOGS.items() if cov[m]]
        if any(cov[m] for m in ac.IMAGE_MAPS): comps.append(('image-coverage',list(ac.IMAGE_MAPS)))
        for c,ms in comps:
            spec=dict(target=tid,component=c,ra=ra,dec=dec,radius=10,hashes={m:hashes[m][0] for m in ms})
            out.append((sha(canonical(spec).encode()),spec))
    return out

def valid_query(con,root,path,spec):
    q=con.execute('SELECT query_id,target_id,interface,catalog,sha256,row_count,status FROM queries WHERE raw_path=?',(path,)).fetchone()
    if not q: return None
    qid,tid,interface,cat,h,n,status=q
    image=spec['component']=='image-coverage'
    if (tid,interface,cat)!=(spec['target'],'SIA2' if image else 'TAP',None if image else spec['component']) or status not in SUCCESS or (not image and n>=100): return None
    p=root/path
    if not p.is_file() or sha(p.read_bytes())!=h: raise ValueError('Raw evidence missing or altered: '+path)
    table='image_products' if image else 'catalog_matches'
    if con.execute(f'SELECT count(*) FROM {table} WHERE query_id=?',(qid,)).fetchone()[0]!=n: raise ValueError('Incomplete indexed response: '+path)
    return qid

def seed(con,root,spec):
    # Only adopt evidence with matching target, coordinates, radius, map versions and request path.
    for p in sorted((root/'reports').glob('euclid-*.json'),reverse=True):
        r=json.loads(p.read_text())
        if r.get('coverage_only') or not r.get('completed_utc') or r.get('radius_arcsec')!=spec['radius']: continue
        if any(r.get('coverage_map_hashes',{}).get(m)!=h for m,h in spec['hashes'].items()): continue
        for e in r.get('targets',[]):
            if (e['target_id'],e['ra'],e['dec'])!=(spec['target'],spec['ra'],spec['dec']): continue
            c=spec['component']; image=c=='image-coverage'
            if not any(q.get('interface')==('SIA2' if image else 'TAP') and q.get('catalog')==(None if image else c) for q in e.get('queries',[])): continue
            stamp=p.stem.removeprefix('euclid-')
            raw=f"raw/runs/{stamp}/{spec['target'].replace(':','_')}/{c}.csv"
            qid=valid_query(con,root,raw,spec)
            if qid is not None: return raw,qid
    return None

def plan(con,root,report):
    items=specs(con,report,root)
    con.execute(SCHEMA)
    with con:
        for key,s in items:
            if con.execute('SELECT 1 FROM base_queue WHERE key=?',(key,)).fetchone(): continue
            prior=seed(con,root,s)
            con.execute('INSERT INTO base_queue(key,target_id,component,spec,status,raw_path,query_id,updated_utc) VALUES(?,?,?,?,?,?,?,?)',(key,s['target'],s['component'],canonical(s),'COMPLETE' if prior else 'READY',prior[0] if prior else None,prior[1] if prior else None,now()))
    return [k for k,s in items]

def recover(con,root,keys):
    for key in keys:
        row=con.execute('SELECT spec,status,raw_path FROM base_queue WHERE key=?',(key,)).fetchone()
        if row[1]!='IN_PROGRESS': continue
        qid=valid_query(con,root,row[2],json.loads(row[0])) if row[2] else None
        with con:
            con.execute('UPDATE base_queue SET status=?,query_id=?,updated_utc=?,error=? WHERE key=?',('COMPLETE' if qid else 'RETRY_PENDING',qid,now(),None if qid else 'Interrupted attempt',key))

def due(con,keys,budget):
    active=set(keys); selected=[]; targets=set()
    rows=con.execute("SELECT key,target_id,spec FROM base_queue WHERE status IN ('READY','RETRY_PENDING') AND (next_utc IS NULL OR next_utc<=?) ORDER BY attempts,target_id,component",(now(),))
    for key,tid,s in rows:
        if key not in active: continue
        if tid not in targets and len(targets)>=budget: continue
        targets.add(tid); selected.append((key,json.loads(s)))
    return selected

def execute(con,root,key,s):
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    directory=root/'raw'/'queue'/stamp/s['target'].replace(':','_'); directory.mkdir(parents=True,exist_ok=False)
    c=s['component']; image=c=='image-coverage'; ra=s['ra']; dec=s['dec']; radius=s['radius']/3600
    path=str((directory/(c+'.csv')).relative_to(root))
    with con:
        con.execute("UPDATE base_queue SET status='IN_PROGRESS',attempts=attempts+1,raw_path=?,query_id=NULL,updated_utc=? WHERE key=?",(path,now(),key))
    if image:
        result=ac.acquire(con,s['target'],'SIA2',None,ac.SIA,{'POS':f'CIRCLE {ra} {dec} {radius}','FACILITY':'Euclid','RESPONSEFORMAT':'CSV'},directory)
    else:
        query=f"SELECT TOP 100 * FROM {c} WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra},{dec},{radius}))"
        result=ac.acquire(con,s['target'],'TAP',c,ac.TAP,{'REQUEST':'doQuery','LANG':'ADQL','FORMAT':'CSV','QUERY':query},directory)
    qid=valid_query(con,root,path,s)
    attempts=con.execute('SELECT attempts FROM base_queue WHERE key=?',(key,)).fetchone()[0]
    status='COMPLETE' if qid else 'CAP_REACHED' if result.get('cap_reached') else 'REVIEW_REQUIRED' if attempts>=3 else 'RETRY_PENDING'
    next_utc=(datetime.now(timezone.utc)+timedelta(days=2**(attempts-1))).isoformat() if status=='RETRY_PENDING' else None
    with con:
        con.execute('UPDATE base_queue SET status=?,query_id=?,next_utc=?,updated_utc=?,error=? WHERE key=?',(status,qid,next_utc,now(),result.get('error'),key))
    print(s['target'],c,status,flush=True)
    return status

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--coverage-report',type=Path,required=True); p.add_argument('--run',action='store_true'); p.add_argument('--budget',type=int,default=10); a=p.parse_args()
    if not 1<=a.budget<=10: p.error('Budget must be 1–10')
    root=ac.ROOT
    with lock(root):
        con=connect(root)
        try:
            keys=plan(con,root,json.loads(a.coverage_report.read_text())); recover(con,root,keys)
            selected=due(con,keys,a.budget); print('Selected targets:',len({s['target'] for k,s in selected}),'requests:',len(selected),flush=True)
            failures=0
            if a.run:
                for key,s in selected: failures+=execute(con,root,key,s)!='COMPLETE'
            counts=Counter(con.execute('SELECT status FROM base_queue WHERE key=?',(k,)).fetchone()[0] for k in keys)
            print('Active components:',len(keys),'states:',dict(counts)); print('Inactive historical components:',con.execute('SELECT count(*) FROM base_queue').fetchone()[0]-len(keys)); check(con); print('Integrity and foreign keys: PASS')
            return int(bool(failures))
        finally: con.close()
if __name__=='__main__': raise SystemExit(main())
