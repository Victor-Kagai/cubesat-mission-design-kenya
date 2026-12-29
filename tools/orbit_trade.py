"""Orbit trade for the Kenyan EO CubeSat: altitude vs revisit, contacts, eclipse,
image resolution and orbital lifetime. Writes data/orbit_trade.json."""
import json, os, sys
from datetime import timedelta
import numpy as np
from common import *
import lifetime as LT

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "data")

# --- Payload and constraints (generic 3U EO payload class) -------------------
PIXEL_UM = 5.5          # detector pitch
FOCAL_M = 0.58          # telescope focal length
NPIX_X = 4096           # cross-track pixels
OFF_NADIR_MAX = 20.0    # deg, ADCS slew limit for imaging
SUN_EL_MIN = 15.0       # deg, minimum sun elevation at target for imaging
GS_EL_MIN = 10.0        # deg, ground-station elevation mask
LTDN = 10.5             # local time of descending node, h
SIM_DAYS = 60
STEP_S = 10.0

# Ballistic-coefficient cases for lifetime (Cd*A/m, m^2/kg)
B_CASES = {
    "light_tumbling": LT.ballistic(LT.CD, LT.A_3U_TUMBLE, 3.0),    # short-life bound
    "taifa1_fit": None,                                            # filled at run time
    "heavy_lowdrag": LT.ballistic(LT.CD, 0.025, 5.0),              # long-life bound
}


def gsd_m(alt_km):
    return alt_km * 1e3 * PIXEL_UM * 1e-6 / FOCAL_M


def events(mask, t):
    """Contiguous True runs -> list of (start_idx, end_idx)."""
    d = np.diff(mask.astype(int), prepend=0, append=0)
    s = np.where(d == 1)[0]
    e = np.where(d == -1)[0] - 1
    return list(zip(s, e))


def analyse(alt, days=SIM_DAYS, keep_passes=False):
    sat = make_satrec(alt, LTDN)
    t = np.arange(0, days * 86400, STEP_S)
    r, v, jd = propagate(sat, EPOCH0, t)
    rf = eci_to_ecef(r, jd)
    sun, _ = sun_eci(jd)
    sun_f = eci_to_ecef(sun, jd)
    out = dict(alt_km=alt, inc_deg=sso_inclination(alt), period_min=period_min(alt),
               gsd_m=gsd_m(alt), swath_km=gsd_m(alt) * NPIX_X / 1e3)
    # --- revisit over targets
    rev = {}
    for name, (lat, lon) in TARGETS.items():
        g = geodetic_to_ecef(lat, lon, 0.0)
        d = g[:, None] - rf
        nadir = -rf / np.linalg.norm(rf, axis=0)
        off = np.degrees(np.arccos(np.clip(np.sum(nadir * d, axis=0) / np.linalg.norm(d, axis=0), -1, 1)))
        up = g / np.linalg.norm(g)
        sun_el = np.degrees(np.arcsin(up @ sun_f))
        above = (up @ (-d)) > 0          # satellite above the target's horizon
        ok = above & (off <= OFF_NADIR_MAX) & (sun_el >= SUN_EL_MIN)
        ev = events(ok, t)
        times = np.array([t[(a + b) // 2] for a, b in ev]) / 86400
        gaps = np.diff(times) if len(times) > 1 else np.array([days])
        rev[name] = dict(n_access=len(ev), mean_gap_d=float(np.mean(gaps)), max_gap_d=float(np.max(gaps)),
                         first=float(times[0]) if len(times) else None)
    out["revisit"] = rev
    out["mean_revisit_d"] = float(np.mean([x["mean_gap_d"] for x in rev.values()]))
    out["worst_gap_d"] = float(np.max([x["max_gap_d"] for x in rev.values()]))
    out["accesses_per_target_per_day"] = float(np.mean([x["n_access"] for x in rev.values()]) / days)
    # --- ground-station contacts
    gs = {}
    for name, s in STATIONS.items():
        site = geodetic_to_ecef(s["lat"], s["lon"], s["alt_km"])
        el, rng = elevation(rf, site, s["lat"], s["lon"])
        ev = events(el >= GS_EL_MIN, t)
        passes = []
        for a, b in ev:
            seg = slice(a, b + 1)
            passes.append(dict(start_d=float(t[a] / 86400), dur_s=float(t[b] - t[a] + STEP_S),
                               max_el=float(el[seg].max()), min_range_km=float(rng[seg].min()),
                               mean_range_km=float(rng[seg].mean())))
        durs = np.array([p["dur_s"] for p in passes])
        gs[name] = dict(passes_per_day=len(passes) / days, contact_min_per_day=durs.sum() / 60 / days,
                        mean_pass_min=float(durs.mean() / 60) if len(durs) else 0,
                        max_range_km=float(np.max(rng[el >= GS_EL_MIN])) if np.any(el >= GS_EL_MIN) else None)
        if keep_passes:
            gs[name]["passes"] = passes
    out["stations"] = gs
    # --- eclipse over a year (one orbit on the 1st of each month)
    ecl = []
    for mth in range(12):
        tt = mth * 30.44 * 86400 + np.arange(0, period_min(alt) * 60, 10.0)
        r2, _, jd2 = propagate(sat, EPOCH0, tt)
        s2, _ = sun_eci(jd2)
        ecl.append(float(np.mean(in_eclipse(r2, s2))))
    out["eclipse_frac_by_month"] = ecl
    out["eclipse_frac_max"] = max(ecl)
    out["eclipse_min_max"] = max(ecl) * period_min(alt)
    return out


def main():
    alts = [400, 425, 450, 475, 500, 525, 550, 575, 600]
    B_CASES["taifa1_fit"] = LT.fit_B_to_taifa1()
    res = []
    for alt in alts:
        o = analyse(alt)
        o["lifetime_yr"] = {}
        for k, B in B_CASES.items():
            dte, _ = LT.decay(alt, B, EPOCH0, inc_deg=sso_inclination(alt), ltdn_h=LTDN, max_years=40)
            o["lifetime_yr"][k] = (dte - EPOCH0).days / 365.25 if dte else ">40"
        print(alt, round(o["mean_revisit_d"], 2), round(o["worst_gap_d"], 2),
              {k: round(v["contact_min_per_day"], 1) for k, v in o["stations"].items()},
              round(o["eclipse_frac_max"], 3), o["lifetime_yr"], flush=True)
        res.append(o)
    json.dump(dict(B_cases=B_CASES, ltdn_h=LTDN, epoch=EPOCH0.isoformat(), sim_days=SIM_DAYS,
                   off_nadir_max=OFF_NADIR_MAX, sun_el_min=SUN_EL_MIN, gs_el_min=GS_EL_MIN,
                   payload=dict(pixel_um=PIXEL_UM, focal_m=FOCAL_M, npix=NPIX_X), trade=res),
              open(os.path.join(OUT, "orbit_trade.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
