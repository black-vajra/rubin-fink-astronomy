#!/usr/bin/env python3
"""Check incomplete-validation review hypotheses against SkyBoT; never promote them."""
import argparse
from datetime import datetime,timezone
from html.parser import HTMLParser
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--data-dir',type=Path,default=Path.home()/'rubin-live/distant-archive-validation')
a=p.parse_args();root=a.data_dir.expanduser().resolve()
script=Path.home()/'rubin-live/search/rubin-distant-watch.py'
sys.path.insert(0,str(script.parent))
spec=importlib.util.spec_from_file_location('watch',script)
w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w)
class Link(HTMLParser):
    href=None
    def handle_starttag(self,tag,attrs):
        if tag=='a' and self.href is None:self.href=dict(attrs).get('href')
link=Link();link.feed((root/'reports/latest.html').read_text())
if not link.href:raise SystemExit('No latest report link')
report_path=(root/'reports'/link.href).resolve().with_name('report.json')
if not report_path.is_relative_to(root/'reports'):raise SystemExit('Report path is outside reports directory')
report=json.loads(report_path.read_text())
items=[x for d in report['analysis_budgets'] for x in d.get('validation_incomplete',[])]
if not items:print('No incomplete-validation review hypotheses in this report.');raise SystemExit(0)
# Only inspect the first hypothesis in this bounded follow-up; additional ones remain unchecked.
folder=Path.home()/'Downloads'/('rubin-catalog-review-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
folder.mkdir(parents=True)
source=sqlite3.connect((root/'rubin-distant.sqlite3').as_uri()+'?mode=ro',uri=True)
cache=sqlite3.connect(folder/'catalog-cache.sqlite3');cache.row_factory=sqlite3.Row;w.schema(cache)
results=[]
for item in items[:1]:
    rows=[]
    for sid in item['source_ids']:
        record=source.execute('SELECT normalized FROM rw_measurements WHERE sid=?',(sid,)).fetchone()
        if record is None:raise SystemExit('Missing reviewed source '+sid)
        rows.append(json.loads(record[0]))
    print('Checking three epochs for an UNVALIDATED hypothesis; service failures remain unchecked.',flush=True)
    result=w.skybot(cache,dict(rows=rows))
    results.append(dict(hypothesis=item,catalog_review=result))
    print('CATALOG STATUS:',result['status'])
    for check in result['checks']:print(check['epoch_utc'],json.dumps(check['result']))
source.close();cache.close()
out=folder/'catalog-review.json';out.write_text(json.dumps(dict(source_report=str(report_path),checked=results,
    remaining_unchecked=max(0,len(items)-1)),indent=2,allow_nan=False))
print('REVIEW FILE:',out)
print('A catalog proximity result is not an identity match. No match does not prove novelty. No discovery status was changed.')
