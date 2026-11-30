"""Focused numerical and selection regression checks; no network or database writes."""
import ast
import math
from pathlib import Path
from types import SimpleNamespace
import sys
import numpy as np

source = Path(sys.argv[1]).read_text()
tree = ast.parse(source)
names = {'astrometric_error_arcsec', 'fit_line', 'link_band'}
selected = ast.Module(body=[n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names], type_ignores=[])
namespace = {'np': np, 'math': math}
exec(compile(selected, '<checked-functions>', 'exec'), namespace)
err = namespace['astrometric_error_arcsec']
assert np.allclose(err([dict(dec=0, raErr=0, decErr=0)]), [.2])
assert np.allclose(err([dict(dec=0, raErr=.1/3600, decErr=.1/3600)]), [math.hypot(.2,.1)])
assert np.allclose(err([dict(dec=60, raErr=.4/3600, decErr=.1/3600)]), [math.hypot(.2,.2)])
# A clearly inconsistent trajectory must have a poor fit under the corrected errors.
rows=[dict(dec=0,raErr=.1/3600,decErr=.1/3600)]*6
t=np.arange(6.)
xy=np.column_stack((t, t)); xy[3,0] += 5
_,_,chi,_ = namespace['fit_line'](t,xy,err(rows))
assert chi > 4, chi
args=SimpleNamespace(radii=[50], points=3000)
_, d=namespace['link_band']([], {'label':'test'}, args, band='g')
assert d['band']=='g' and d['status']=='insufficient_points' and d['tested_pairs']==0
print('PASS: error floor, degree conversion, RA projection, inconsistent-fit rejection, empty-filter diagnostics')
try:
    from astropy.time import Time
except ImportError:
    if '--require-astropy' in sys.argv:
        raise SystemExit('FAIL: astropy is required in the installed Rubin environment')
    print('SKIP: temporal-coverage regression requires astropy; installer runs this on Pots')
else:
    namespace['Time']=Time
    def coverage(offsets, visits):
        rows=[dict(band='i',midpointMjdTai=61000+x,visit=v) for x,v in zip(offsets,visits)]
        return namespace['link_band'](rows, {'label':'test'}, args, band='i')[1]
    d=coverage([0,.1,.2,1,1.1,1.2], range(6))
    assert d['status']=='insufficient_temporal_coverage'
    assert 'fewer_than_4_nights' in d['reasons'] and 'span_under_7_days' in d['reasons']
    d=coverage([0,2,4,6,8,10], [1]*6)
    assert 'fewer_than_6_visits' in d['reasons']
    print('PASS: real Astropy temporal-coverage and independent-visit gates')
