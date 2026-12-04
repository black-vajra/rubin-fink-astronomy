"""Read-only regression against preserved original SIA2 response on Pots."""
from pathlib import Path
from euclid_storage import parse, sha
root=Path.home()/'rubin-euclid'
p=root/'raw/runs/20261204T135950709528Z/rubin_313862200773574662/image-coverage.csv'
data=p.read_bytes()
assert sha(data)=='975a4ddcbce559aa5bc2d9283302764bdc1a3291c65c0f9cf648932c5fc5c945'
required={'obs_collection','obs_id','access_url','instrument_name'}
h,rows,n=parse(data,required,True)
h2,rows2,n2=parse(p.with_name('image-coverage-repaired.csv').read_bytes(),required)
assert h==h2 and rows==rows2 and n==622 and n2==0 and len(rows)==622
print('Historical SIA2 regression: PASS (622 records; original checksum verified; exact agreement with recovered derivative)')
