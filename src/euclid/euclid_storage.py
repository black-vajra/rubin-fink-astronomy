"""Local storage and strict CSV parsing; no network access."""
import csv, io, json, hashlib, re, sqlite3, fcntl, math
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

def now(): return datetime.now(timezone.utc).isoformat()
def sha(data): return hashlib.sha256(data).hexdigest()
def canonical(row): return json.dumps(row,sort_keys=True,separators=(',',':'),ensure_ascii=False)
def identifier(value):
    if not isinstance(value,str) or not re.fullmatch(r'-?[0-9]+',value) or not -(2**63)<=int(value)<2**63 or int(value)==0:
        raise ValueError(f'Invalid signed identifier: {value!r}')
    return value

@contextmanager
def lock(root):
    root.mkdir(parents=True,exist_ok=True)
    with (root/'.acquisition.lock').open('a') as f:
        try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise SystemExit('Euclid operation already running')
        yield

def connect(root):
    con=sqlite3.connect(root/'euclid.sqlite3',timeout=30)
    con.execute('PRAGMA foreign_keys=ON')
    con.executescript(Path(__file__).with_name('schema.sql').read_text())
    return con

def check(con):
    if con.execute('PRAGMA integrity_check').fetchall()!=[('ok',)] or con.execute('PRAGMA foreign_key_check').fetchone():
        raise RuntimeError('Database integrity check failed')

def parse(data,required,repair=False):
    reader=csv.reader(io.StringIO(data.decode('utf-8-sig'),newline=''),strict=True)
    header=next(reader,[])
    if not required.issubset(header) or len(set(header))!=len(header) or not all(header):
        raise ValueError('Unexpected CSV schema')
    rows=[]; repaired=0
    for n,row in enumerate(reader,2):
        if repair and len(row)==len(header)+2 and 'cloud_access' in header:
            i=header.index('cloud_access'); cloud=','.join(row[i:i+3]); obj=json.loads(cloud)
            if not isinstance(obj,dict) or not isinstance(obj.get('aws'),dict) or not all(isinstance(obj['aws'].get(k),str) and obj['aws'][k] for k in ('bucket_name','key','region')):
                raise ValueError(f'Invalid cloud metadata at row {n}')
            row=row[:i]+[cloud]+row[i+3:]; repaired+=1
        if len(row)!=len(header): raise ValueError(f'Malformed CSV row {n}')
        record=dict(zip(header,row))
        if not all(record[k] for k in required): raise ValueError(f'Missing required value at row {n}')
        rows.append(record)
    return header,rows,repaired

def import_supplementary(con,root):
    files=[]
    for kind in ('classification','spectroscopy','spectral-lines'):
        files.extend(p for p in (root/'raw'/kind).glob('*/*/*.csv') if not p.stem.endswith('-schema'))
    total=0; new=0
    with con:
        for p in sorted(files):
            target='rubin:'+p.parent.parent.name
            data=p.read_bytes(); digest=sha(data); rel=str(p.relative_to(root)); catalog=p.stem
            adql=p.with_suffix('.adql').read_text()
            match=re.fullmatch(r'\s*SELECT\s+TOP\s+(\d+)\s+\*\s+FROM\s+([a-zA-Z0-9_]+)\s+WHERE\s+object_id\s*=\s*(-?\d+)\s*;?\s*',adql,re.I)
            if not match or match[2]!=catalog: raise ValueError(f'Unexpected ADQL: {p}')
            _,rows,_=parse(data,{'object_id'})
            if len(rows)>=int(match[1]): raise ValueError(f'Query cap reached: {p}')
            if any(identifier(r['object_id'])!=match[3] for r in rows): raise ValueError(f'Object mismatch: {p}')
            existing=con.execute('SELECT query_id,sha256,row_count,target_id,catalog,interface FROM queries WHERE raw_path=?',(rel,)).fetchone()
            if existing:
                if existing[1:]!=(digest,len(rows),target,catalog,'TAP_SUPPLEMENTARY'): raise ValueError(f'Existing import mismatch: {p}')
                if con.execute('SELECT count(*) FROM supplementary_occurrences WHERE query_id=?',(existing[0],)).fetchone()[0]!=len(rows): raise ValueError('Incomplete existing import')
            else:
                qid=con.execute('INSERT INTO queries(target_id,interface,catalog,raw_path,sha256,imported_utc,row_count,status) VALUES(?,?,?,?,?,?,?,?)',(target,'TAP_SUPPLEMENTARY',catalog,rel,digest,now(),len(rows),'ROWS_RETURNED' if rows else 'ZERO_ROWS')).lastrowid
                for n,row in enumerate(rows):
                    payload=canonical(row); h=sha(payload.encode())
                    con.execute('INSERT OR IGNORE INTO supplementary_records VALUES(?,?,?,?)',(catalog,h,row['object_id'],payload))
                    con.execute('INSERT INTO supplementary_occurrences VALUES(?,?,?,?)',(qid,n,catalog,h))
                new+=1
            total+=len(rows)
    check(con)
    print(f'Supplementary responses: {len(files)}; new queries: {new}; row occurrences: {total}; unique payloads: {con.execute("SELECT count(*) FROM supplementary_records").fetchone()[0]}')
