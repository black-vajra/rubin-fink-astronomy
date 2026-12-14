#!/usr/bin/env python3
"""Offline astronomical context for RUB-MET observations."""

from datetime import datetime, timedelta, timezone

import numpy as np
from astropy import units as u
from astropy.coordinates import (
    EarthLocation,
    AltAz,
    get_sun,
    solar_system_ephemeris,
)
from astropy.time import Time
from astropy.utils import iers

VERSION = "0.1.0"

iers.conf.auto_download = False
solar_system_ephemeris.set("builtin")

from site_reference import (
    LATITUDE, LONGITUDE, ELEVATION_M,
)


def solar_altitudes(
    times,
    latitude=LATITUDE,
    longitude=LONGITUDE,
    elevation=ELEVATION_M,
):
    location = EarthLocation.from_geodetic(
        lon=longitude * u.deg,
        lat=latitude * u.deg,
        height=elevation * u.m
    )

    times = Time(times, scale="utc")

    frame = AltAz(
        obstime=times,
        location=location,
        pressure=0 * u.hPa
    )

    return np.asarray(
        get_sun(times).transform_to(frame).alt.deg
    )


def classify(altitude):
    if not np.isfinite(altitude):
        return "indeterminate"

    if altitude >= 0:
        return "daylight"
    if altitude >= -6:
        return "civil_twilight"
    if altitude >= -12:
        return "nautical_twilight"
    if altitude >= -18:
        return "astronomical_twilight"

    return "astronomical_darkness"


def parse_utc(value):
    dt = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if dt.tzinfo is None:
        raise ValueError("Timezone required")

    return dt.astimezone(timezone.utc)


def solar_boundaries(start, end):
    """Find geometric solar threshold crossings."""

    start = parse_utc(start)
    end = parse_utc(end)

    if end <= start:
        raise ValueError("Invalid time window")

    duration = (end - start).total_seconds()

    offsets = np.arange(
        0, duration, 60, dtype=float
    )

    offsets = np.append(offsets, duration)

    times = [
        start + timedelta(seconds=float(offset))
        for offset in offsets
    ]

    altitudes = solar_altitudes(times)
    boundaries = []

    for threshold in (0, -6, -12, -18):
        for i in range(len(times)-1):

            a = altitudes[i] - threshold
            b = altitudes[i+1] - threshold

            if (a >= 0) == (b >= 0):
                continue

            left = times[i]
            right = times[i+1]
            descending = a > b

            while (right-left).total_seconds() > 0.1:
                mid = left + (right-left)/2

                value = float(
                    solar_altitudes([mid])[0]
                ) - threshold

                if (value >= 0) == (a >= 0):
                    left = mid
                else:
                    right = mid

            crossing = left + (right-left)/2

            boundaries.append({
                "utc": crossing.isoformat(),
                "threshold_deg": threshold,
                "direction": (
                    "descending" if descending
                    else "ascending"
                )
            })

    return sorted(
        boundaries, key=lambda x: x["utc"]
    )
