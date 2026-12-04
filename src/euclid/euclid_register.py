#!/usr/bin/env python3
"""Register Rubin shortlist targets without network requests or scientific analysis."""
import argparse
import csv
import io
import math
from pathlib import Path
from euclid_storage import connect, check, lock, sha, now, canonical


def register(con, data, source, apply=False):
    reader = csv.DictReader(io.StringIO(data.decode('utf-8-sig')), strict=True)
    required = {'object_id', 'ra', 'dec', 'score', 'band'}
    if not required.issubset(reader.fieldnames or []) or len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError('Invalid shortlist header')
    best = {}; count = 0
    for row in reader:
        count += 1
        if None in row or None in row.values():
            raise ValueError(f'Malformed row {count}')
        oid = row['object_id']
        if not (oid.isascii() and oid.isdecimal() and 0 < int(oid) < 2**63 and str(int(oid)) == oid):
            raise ValueError(f'Invalid Rubin OID at row {count}: {oid!r}')
        ra, dec, score = (float(row[k]) for k in ('ra','dec','score'))
        if not (0 <= ra < 360 and -90 <= dec <= 90 and math.isfinite(score)):
            raise ValueError(f'Invalid coordinates or score at row {count}')
        key = (score, row['band'], canonical(row))
        if oid not in best or key > best[oid][0]:
            best[oid] = (key, ra, dec, row)
    if not count:
        raise ValueError('Empty shortlist; no registration performed')
    existing = {r[0] for r in con.execute('SELECT target_id FROM targets')}
    new = sum('rubin:'+oid not in existing for oid in best)
    if apply:
        h = sha(data)
        with con:
            con.execute('''CREATE TABLE IF NOT EXISTS shortlist_registrations (
                source_path TEXT NOT NULL, source_sha256 TEXT NOT NULL,
                target_id TEXT NOT NULL REFERENCES targets(target_id),
                registered_utc TEXT NOT NULL, score REAL NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY(source_path,source_sha256,target_id))''')
            for oid, (key, ra, dec, row) in best.items():
                tid = 'rubin:'+oid
                con.execute('INSERT OR IGNORE INTO targets VALUES(?,?,?,?,?,?)',
                            (tid,'rubin',oid,ra,dec,'Cumulative extragalactic shortlist'))
                con.execute('INSERT OR IGNORE INTO shortlist_registrations VALUES(?,?,?,?,?,?)',
                            (source,h,tid,now(),key[0],canonical(row)))
        check(con)
    print(f'Mode: {"APPLY" if apply else "PREVIEW"}; rows: {count}; unique OIDs: {len(best)}; new targets: {new}; existing targets: {len(best)-new}')
    print('Shortlist SHA256:',sha(data))
    return new


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--shortlist',type=Path,required=True)
    p.add_argument('--apply',action='store_true')
    a=p.parse_args(); path=a.shortlist.resolve(); root=Path.home()/'rubin-euclid'
    if not (path.parent.parent/'report.json').is_file():
        p.error('Cumulative report.json not found; supply a completed run explicitly')
    data=path.read_bytes()
    with lock(root):
        if a.apply:
            con=connect(root)
        else:
            import sqlite3
            con=sqlite3.connect((root/'euclid.sqlite3').as_uri()+'?mode=ro',uri=True)
        try: register(con,data,str(path),a.apply)
        finally: con.close()

if __name__=='__main__': main()
