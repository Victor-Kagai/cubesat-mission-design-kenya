"""Orbital lifetime from atmospheric drag, with real and forecast solar activity.

Model
-----
Near-circular orbit, orbit-averaged decay (King-Hele):
    da/dt = -B * rho_avg * sqrt(mu * a),     B = Cd * A / m
rho_avg is the NRLMSIS-2.1 mass density averaged over 12 points around one
orbit of a sun-synchronous plane (so the day-side bulge is sampled at the right
local times). Space weather:
  * up to the last observed day: CelesTrak SW-All.csv (observed or interpolated daily F10.7, 81-day
    centred F10.7, daily Ap);
  * then NOAA SWPC predicted solar cycle (monthly F10.7, to Dec 2030), Ap = 12;
  * after 2030: the observed F10.7 of 11 years earlier (cycle 25 replayed as
    cycle 26), Ap = 12.
Step size adapts so altitude changes < 0.5 km per step; re-entry is declared at
120 km.
"""
import csv, json, os
from datetime import datetime, timedelta, timezone
import numpy as np
import pymsis

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
MU_SI = 3.986004418e14
RE_KM = 6378.137
AP_FUTURE = 12.0


class SpaceWeather:
    def __init__(self):
        self.obs = {}
        with open(os.path.join(DATA, "SW-All.csv")) as f:
            for row in csv.DictReader(f):
                if row["F10.7_DATA_TYPE"] not in ("OBS", "INT") or not row["F10.7_OBS"]:
                    continue
                d = datetime.strptime(row["DATE"], "%Y-%m-%d").date()
                c81 = row["F10.7_OBS_CENTER81"] or row["F10.7_OBS_LAST81"] or row["F10.7_OBS"]
                self.obs[d] = (float(row["F10.7_OBS"]), float(c81), float(row["AP_AVG"]))
        self.last_obs = max(self.obs)
        self.fc = {}
        for e in json.load(open(os.path.join(DATA, "predicted-solar-cycle.json"))):
            y, m = map(int, e["time-tag"].split("-"))
            self.fc[(y, m)] = e["predicted_f10.7"]
        self.fc_end = max(self.fc)

    def get(self, day):
        """(F10.7 of previous day, F10.7 81-day avg, Ap) for a date."""
        prev = day - timedelta(days=1)
        if prev <= self.last_obs and prev in self.obs and day in self.obs:
            return self.obs[prev][0], self.obs[day][1], self.obs[day][2]
        if (day.year, day.month) <= self.fc_end and (day.year, day.month) in self.fc:
            f = self.fc[(day.year, day.month)]
            return f, f, AP_FUTURE
        # replay of 11 years earlier (observed), smoothed with the 81-day value
        back = day.replace(year=day.year - 11) if not (day.month == 2 and day.day == 29) else day.replace(year=day.year - 11, day=28)
        while back not in self.obs and back.year > 1960:
            back -= timedelta(days=1)
        f81 = self.obs[back][1]
        return f81, f81, AP_FUTURE


SW = None


def orbit_density(when, alt_km, inc_deg, ltdn_h, sw):
    """Mean NRLMSIS-2.1 density (kg/m^3) around one orbit."""
    u = np.arange(12) * 30.0 * np.pi / 180      # argument of latitude
    i = inc_deg * np.pi / 180
    lat = np.arcsin(np.sin(i) * np.sin(u)) * 180 / np.pi
    # local solar time along an SSO: descending node at ltdn, ascending at ltdn+12;
    # the in-plane angle maps to hour angle through the node geometry.
    lam = np.arctan2(np.cos(i) * np.sin(u), np.cos(u)) * 180 / np.pi   # longitude from asc. node
    lst = ((ltdn_h + 12) + lam / 15.0) % 24
    utc_h = when.hour + when.minute / 60
    lon = ((lst - utc_h) * 15.0 + 540) % 360 - 180
    f, fa, ap = sw.get(when.date())
    n = 12
    r = pymsis.calculate(np.array([np.datetime64(when.replace(tzinfo=None))] * n), lon, lat,
                         np.full(n, alt_km), f107s=np.full(n, f), f107as=np.full(n, fa),
                         aps=np.full((n, 7), ap))
    return float(np.mean(r[:, pymsis.Variable.MASS_DENSITY]))


def decay(alt0_km, B, start, inc_deg=97.4, ltdn_h=10.5, reentry_km=120.0, max_years=40,
          record_every_days=10):
    """Integrate altitude vs time. Returns (re-entry datetime or None, history list)."""
    global SW
    if SW is None:
        SW = SpaceWeather()
    t, h = start, alt0_km
    hist = [(t, h)]
    last_rec = t
    end = start + timedelta(days=365.25 * max_years)
    while h > reentry_km and t < end:
        rho = orbit_density(t, h, inc_deg, ltdn_h, SW)
        a = (RE_KM + h) * 1e3
        dadt = -B * rho * np.sqrt(MU_SI * a)            # m/s
        dt = min(86400.0, 500.0 / max(abs(dadt), 1e-12))
        dt = max(dt, 60.0)
        h += dadt * dt / 1e3
        t += timedelta(seconds=dt)
        if (t - last_rec).total_seconds() >= record_every_days * 86400 or h <= reentry_km:
            hist.append((t, h))
            last_rec = t
    return (t if h <= reentry_km else None), hist


def ballistic(cd, area_m2, mass_kg):
    return cd * area_m2 / mass_kg


# Tumbling 3U (10 x 10 x 34 cm): mean projected area of a convex body = surface/4
A_3U_TUMBLE = (2 * 0.10 * 0.10 + 4 * 0.10 * 0.34) / 4      # 0.039 m^2
CD = 2.2


def taifa1_validation():
    """Predict Taifa-1's re-entry from its early orbit (489 x 506 km, 97.4 deg,
    launched 15 Apr 2023) without tuning, for a band of plausible masses."""
    start = datetime(2023, 4, 15, 12, tzinfo=timezone.utc)
    out = []
    for m in (3.0, 3.5, 4.0, 4.5):
        B = ballistic(CD, A_3U_TUMBLE, m)
        dte, hist = decay(497.5, B, start)
        out.append(dict(mass_kg=m, B=B, reentry=dte.date().isoformat() if dte else None,
                        days=(dte - start).days if dte else None,
                        hist=[(x.date().isoformat(), round(y, 1)) for x, y in hist]))
    return out


def design_lifetimes(start, alts=(400, 450, 475, 500, 525, 550, 575, 600), masses=(3.0, 4.0, 5.0)):
    res = {}
    for alt in alts:
        row = {}
        for m in masses:
            dte, hist = decay(alt, ballistic(CD, A_3U_TUMBLE, m), start, inc_deg=None or 97.4)
            row[m] = (dte - start).days / 365.25 if dte else None
        res[alt] = row
    return res


if __name__ == "__main__":
    import time
    t0 = time.time()
    v = taifa1_validation()
    for r in v:
        print(r["mass_kg"], r["B"], r["reentry"], r["days"])
    print("actual re-entry 2025-04-24 (CelesTrak SATCAT), 740 days")
    print("t", time.time() - t0)


def fit_B_to_taifa1(target=datetime(2025, 4, 24, tzinfo=timezone.utc)):
    """Ballistic coefficient that reproduces Taifa-1's observed re-entry (bisection)."""
    start = datetime(2023, 4, 15, 12, tzinfo=timezone.utc)
    lo, hi = 0.005, 0.03
    for _ in range(18):
        mid = 0.5 * (lo + hi)
        d, _ = decay(497.5, mid, start)
        if d is None or d > target:
            lo = mid          # lasts too long -> more drag
        else:
            hi = mid
    return 0.5 * (lo + hi)
