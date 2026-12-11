"""Accepted scientific photometry quality policy."""

import math

FLAGS = ['psfFlux_flag', 'centroid_flag', 'pixelFlags_bad', 'pixelFlags_saturatedCenter',
         'pixelFlags_crCenter', 'pixelFlags_nodata', 'pixelFlags_edge', 'isDipole',
         'pixelFlags_injected', 'pixelFlags_injected_template', 'glint_trail']
CORE_FLAGS = FLAGS[:6]


def number(value):
    if isinstance(value, bool): return None
    try: result = float(value)
    except (ValueError, TypeError): return None
    return result if math.isfinite(result) else None


def quality(source):
    reasons = []
    for key in FLAGS:
        if source.get(key) is True or (type(source.get(key)) is int and source[key] == 1): reasons.append(key)
    for key in CORE_FLAGS:
        if not (type(source.get(key)) is bool or (type(source.get(key)) is int and source[key] in (0,1))):
            reasons.append('missing_'+key)
    error = number(source.get('psfFluxErr'))
    if number(source.get('psfFlux')) is None or error is None or error <= 0:
        reasons.append('invalid_flux_or_error')
    return reasons
