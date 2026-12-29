"""Shared constants, frames and site data for the Kenyan EO CubeSat mission study.

Everything here is plain numpy so the study can be rerun on any laptop.
Frames: SGP4 outputs TEME; we treat TEME as inertial and rotate to Earth-fixed
with GMST (IAU-82). The neglected precession/nutation terms (<0.5 deg of
longitude-equivalent rotation in 2027) do not matter for pass counts or revisit.
"""
from datetime import datetime, timedelta, timezone
import numpy as np
from sgp4.api import Satrec, WGS72

# --- Physical constants (WGS-84 / IERS values) ---------------------------------
MU = 398600.4418          # km^3/s^2
RE = 6378.137             # km, equatorial radius
J2 = 1.08262668e-3
F_EARTH = 1 / 298.257223563
OMEGA_E = 7.2921150e-5    # rad/s
SOLAR_FLUX = 1361.0       # W/m^2, total solar irradiance (TSI)
OMEGA_SUN = 2 * np.pi / (365.2422 * 86400)   # rad/s, required SSO node rate
DEG = np.pi / 180

# --- Ground stations and imaging targets -------------------------------------
# Ground stations: Nairobi (generic site near the city; the Kenya Space Agency is
# based there) and the Luigi Broglio Space Centre at Malindi (ASI-operated, on the
# coast). Coordinates are to ~0.01 deg, ample for pass statistics.
STATIONS = {
    "Nairobi":  dict(lat=-1.29, lon=36.82, alt_km=1.70),
    "Malindi":  dict(lat=-3.00, lon=40.19, alt_km=0.01),
}
# Imaging targets chosen to span Kenya's agricultural and flood/drought zones.
TARGETS = {
    "Kisumu (Lake Victoria basin)":   (-0.10, 34.76),
    "Eldoret (maize belt)":           ( 0.51, 35.27),
    "Nakuru (Rift Valley farms)":     (-0.30, 36.07),
    "Meru (Mt Kenya highlands)":      ( 0.05, 37.65),
    "Garissa (Tana River floods)":    (-0.45, 39.65),
    "Lodwar (Turkana drought)":       ( 3.12, 35.60),
    "Marsabit (northern rangeland)":  ( 2.33, 37.99),
    "Kitui (eastern drylands)":       (-1.37, 38.01),
    "Mombasa (coast)":                (-4.04, 39.67),
    "Narok (Mara, wheat)":            (-1.08, 35.87),
}

EPOCH0 = datetime(2027, 6, 1, 0, 0, 0, tzinfo=timezone.utc)   # assumed launch / start epoch


# --- Time and frames ---------------------------------------------------------
def jd_from_datetime(dt):
    dt = dt.astimezone(timezone.utc)
    a = (14 - dt.month) // 12
    y = dt.year + 4800 - a
    m = dt.month + 12 * a - 3
    jdn = dt.day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045
    frac = (dt.hour - 12) / 24 + dt.minute / 1440 + (dt.second + dt.microsecond / 1e6) / 86400
    return jdn + frac


def gmst(jd):
    """Greenwich mean sidereal time, rad (IAU-82)."""
    t = (jd - 2451545.0) / 36525.0
    g = 67310.54841 + (876600 * 3600 + 8640184.812866) * t + 0.093104 * t**2 - 6.2e-6 * t**3
    return np.mod(g % 86400 / 240.0 * DEG, 2 * np.pi)


def sun_eci(jd):
    """Unit vector to the Sun in the mean-equator inertial frame (Astronomical
    Almanac low-precision formula, ~0.01 deg). Also returns the right ascension."""
    n = jd - 2451545.0
    L = (280.460 + 0.9856474 * n) * DEG
    g = (357.528 + 0.9856003 * n) * DEG
    lam = L + (1.915 * np.sin(g) + 0.020 * np.sin(2 * g)) * DEG
    eps = (23.439 - 4.0e-7 * n) * DEG
    s = np.array([np.cos(lam), np.cos(eps) * np.sin(lam), np.sin(eps) * np.sin(lam)])
    return s / np.linalg.norm(s, axis=0), np.arctan2(s[1], s[0])


def geodetic_to_ecef(lat_deg, lon_deg, alt_km):
    lat, lon = lat_deg * DEG, lon_deg * DEG
    e2 = F_EARTH * (2 - F_EARTH)
    N = RE / np.sqrt(1 - e2 * np.sin(lat) ** 2)
    return np.array([(N + alt_km) * np.cos(lat) * np.cos(lon),
                     (N + alt_km) * np.cos(lat) * np.sin(lon),
                     (N * (1 - e2) + alt_km) * np.sin(lat)])


def eci_to_ecef(r, jd):
    th = gmst(jd)
    c, s = np.cos(th), np.sin(th)
    return np.array([c * r[0] + s * r[1], -s * r[0] + c * r[1], r[2]])


def elevation(r_ecef, site_ecef, lat_deg, lon_deg):
    """Elevation (deg) and slant range (km) of satellite positions seen from a site."""
    d = r_ecef - site_ecef[:, None]
    lat, lon = lat_deg * DEG, lon_deg * DEG
    up = np.array([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)])
    rng = np.linalg.norm(d, axis=0)
    return np.arcsin(up @ d / rng) / DEG, rng


def sub_point(r_ecef):
    """Geocentric sub-satellite latitude/longitude (deg) - good to ~0.2 deg."""
    return (np.arcsin(r_ecef[2] / np.linalg.norm(r_ecef, axis=0)) / DEG,
            np.arctan2(r_ecef[1], r_ecef[0]) / DEG)


# --- Orbit design ------------------------------------------------------------
def sso_inclination(alt_km, e=0.0):
    """Inclination (deg) giving a J2 node rate equal to the Sun's mean motion."""
    a = RE + alt_km
    n = np.sqrt(MU / a**3)
    cosi = -OMEGA_SUN * 2 * a**2 * (1 - e**2) ** 2 / (3 * J2 * RE**2 * n)
    return np.arccos(cosi) / DEG


def period_min(alt_km):
    return 2 * np.pi * np.sqrt((RE + alt_km) ** 3 / MU) / 60


def make_satrec(alt_km, ltan_h=10.5, epoch=EPOCH0, bstar=0.0, descending_node=True):
    """Build an SGP4 satellite for a circular SSO.

    ltan_h is the local time of the *descending* node when descending_node=True
    (the usual way EO missions quote it, e.g. 10:30 descending); the ascending
    node is then 12 h later.
    """
    jd = jd_from_datetime(epoch)
    _, sun_ra = sun_eci(jd)
    lt_asc = (ltan_h + 12) % 24 if descending_node else ltan_h
    raan = np.mod(sun_ra + (lt_asc - 12) * 15 * DEG, 2 * np.pi)
    inc = sso_inclination(alt_km) * DEG
    a = RE + alt_km
    n_rad_min = np.sqrt(MU / a**3) * 60
    sat = Satrec()
    epoch_days = jd - 2433281.5     # days since 1949-12-31 00:00 UT
    sat.sgp4init(WGS72, 'i', 99999, epoch_days, bstar, 0.0, 0.0,
                 1e-4, 0.0, inc, 0.0, n_rad_min, raan)
    return sat


def propagate(sat, epoch, seconds):
    """Positions (km, TEME) at epoch+seconds. Returns r (3,N) and jd array."""
    jd0 = jd_from_datetime(epoch)
    jd = jd0 + np.asarray(seconds) / 86400.0
    jd_i = np.floor(jd)
    fr = jd - jd_i
    err, r, v = sat.sgp4_array(jd_i, fr)
    if np.any(err):
        raise RuntimeError(f"SGP4 error codes {set(err[err != 0])}")
    return r.T, v.T, jd


def in_eclipse(r_eci, sun_hat):
    """Cylindrical Earth-shadow test (conservative by ~10 s per pass vs. conical)."""
    proj = np.sum(r_eci * sun_hat, axis=0)
    perp = np.linalg.norm(r_eci - proj * sun_hat, axis=0)
    return (proj < 0) & (perp < RE)
