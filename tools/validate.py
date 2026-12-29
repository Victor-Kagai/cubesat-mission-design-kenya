"""Independent checks of the simulation against closed-form results and real data.
Writes data/validation.json."""
import json, os
from datetime import datetime, timezone
import numpy as np
from common import *
import lifetime as LT

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "data")


def check_sso(alt=475, ltdn=10.5):
    """Local time of the descending node, sampled over one year with SGP4."""
    sat = make_satrec(alt, ltdn)
    rows = []
    for d in range(0, 366, 30):
        t = d * 86400 + np.arange(0, 6200, 1.0)
        r, v, jd = propagate(sat, EPOCH0, t)
        k = np.where((r[2][:-1] > 0) & (r[2][1:] <= 0))[0][0]
        _, sra = sun_eci(jd[k])
        ra = np.arctan2(r[1][k], r[0][k])
        rows.append((d, float((12 + (ra - sra) / DEG / 15) % 24)))
    return rows


def beta_angle(sat, jd):
    r, v, _ = propagate(sat, EPOCH0, [(jd - jd_from_datetime(EPOCH0)) * 86400])
    h = np.cross(r[:, 0], v[:, 0]); h /= np.linalg.norm(h)
    s, _ = sun_eci(np.array([jd]))
    return float(np.arcsin(h @ s[:, 0]) / DEG)


def check_eclipse(alt=475):
    """Simulated eclipse fraction vs the analytic circular-orbit formula
    f = acos( sqrt(h^2 + 2 R h) / ((R + h) cos beta) ) / pi."""
    sat = make_satrec(alt)
    rows = []
    for mth in (0, 3, 6, 9):
        t0 = mth * 30.44 * 86400
        tt = t0 + np.arange(0, period_min(alt) * 60, 1.0)
        r, _, jd = propagate(sat, EPOCH0, tt)
        s, _ = sun_eci(jd)
        sim = float(np.mean(in_eclipse(r, s)))
        b = beta_angle(sat, jd[0]) * DEG
        h = alt
        arg = np.sqrt(h**2 + 2 * RE * h) / ((RE + h) * np.cos(b))
        ana = float(np.arccos(arg) / np.pi) if arg < 1 else 0.0
        rows.append(dict(month=mth, beta_deg=b / DEG, sim=sim, analytic=ana))
    return rows


def check_pass_geometry(alt=475, el_min=10.0):
    """Maximum pass duration and slant range at the elevation mask, analytic."""
    e = el_min * DEG
    eta = np.arcsin(RE / (RE + alt) * np.cos(e))            # nadir angle
    lam = np.pi / 2 - e - eta                               # Earth central angle
    rng = RE * np.sin(lam) / np.sin(eta)
    # ground station rotates with Earth: relative angular rate ~ n - omega_e cos i (small correction)
    n = 2 * np.pi / (period_min(alt) * 60)
    i = sso_inclination(alt) * DEG
    w_rel = n - OMEGA_E * np.cos(i)
    tmax = 2 * lam / w_rel / 60
    return dict(max_pass_min_analytic=float(tmax), slant_range_km_analytic=float(rng))


def check_taifa1():
    v = LT.taifa1_validation()
    B_fit = LT.fit_B_to_taifa1()
    return dict(start="2023-04-15", start_orbit_km="489 x 506 (mean 497.5)", actual_reentry="2025-04-24",
                actual_days=740, predictions=[{k: r[k] for k in ("mass_kg", "B", "reentry", "days")} for r in v],
                hist_4kg=v[2]["hist"], B_fit=B_fit,
                equiv_mass_tumbling_kg=LT.CD * LT.A_3U_TUMBLE / B_fit)


if __name__ == "__main__":
    out = dict(sso=check_sso(), eclipse=check_eclipse(), pass_geometry=check_pass_geometry(),
               taifa1=check_taifa1())
    for k, v in out.items():
        if k != "taifa1":
            print(k, v)
    print({k: v for k, v in out["taifa1"].items() if k != "hist_4kg"})
    json.dump(out, open(os.path.join(OUT, "validation.json"), "w"), indent=1)
