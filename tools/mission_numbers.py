"""Headline numbers, computed the same way the workbook formulas compute them.
Used by the report builders and cross-checked against the workbook."""
import json, os
import numpy as np
from common import *
import budgets as BU
import links as LK
import orbit_trade as OT

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "data")


def load():
    j = lambda n: json.load(open(os.path.join(D, n)))
    trade, val, energy, lk, dt = j("orbit_trade.json"), j("validation.json"), j("energy_sim.json"), j("links.json"), j("detumble.json")
    row = [x for x in trade["trade"] if x["alt_km"] == BU.ALT][0]
    e = energy["body_mounted_only"]
    N = dict(trade=trade, val=val, energy=energy, lk=lk, dt=dt, row=row)
    # power (mirror of 4_Power)
    ecl = row["eclipse_frac_max"]
    gen_sun = BU.solar_gen_w(BU.N_FACES_SUN)
    gen_avg = gen_sun * (1 - ecl)
    uhf = row["stations"]["Nairobi"]["contact_min_per_day"]
    duty = dict(always=1.0, imaging=e["img_min_per_day"] / 1440, xband=e["xb_min_per_day"] / 1440,
                uhf_tx=0.3 * uhf / 1440, eclipse=ecl)
    load = sum(w * duty[m] for _, w, m in BU.LOADS)
    N.update(gen_sun=gen_sun, gen_avg=gen_avg, load=load, p_margin=gen_avg / load - 1,
             gen_avg_wings=gen_avg / BU.N_FACES_SUN * 3, p_margin_wings=gen_avg / BU.N_FACES_SUN * 3 / load - 1,
             dod_sim=e["max_dod"], duty=duty)
    ecl_min = row["period_min"] * ecl
    ecl_load = sum(w for _, w, m in BU.LOADS if m == "always") + [w for _, w, m in BU.LOADS if m == "eclipse"][0]
    xw = [w for _, w, m in BU.LOADS if m == "xband"][0]
    N["dod_hand"] = (ecl_load * ecl_min / 60 + xw * 7 / 60) / BU.BATT_WH
    N["ecl_min"] = ecl_min
    # mass
    cbe = sum(m for _, _, m in BU.MASS)
    N.update(mass_cbe=cbe, mass_total=cbe * (1 + BU.MASS_MARGIN))
    # links
    x, u = BU.LINKS["xband"], BU.LINKS["uhf_down"]
    r10 = float(LK.slant_range_km(10))
    N.update(range10=r10, x10_lowest=float(LK.margin_db(x, r10, LK.ACM_RATES[0])),
             x10_50=float(LK.margin_db(x, r10, 50e6)), uhf10=float(LK.margin_db(u, r10, u["rate_bps"])))
    el = np.linspace(10, 90, 801)
    rk = LK.slant_range_km(el)
    N["acm_min_el"] = {int(rt / 1e6): float(el[np.argmax(LK.margin_db(x, rk, rt) >= LK.MARGIN_REQ_DB)]) for rt in LK.ACM_RATES}
    # data (mirror of 6_Data)
    scene = BU.scene_mbit()
    strip_rate = BU.strip_rate_bps() / 1e6
    strip_gb = e["strip_min_per_day"] * 60 * strip_rate / 1000
    acc = row["accesses_per_target_per_day"] * len(TARGETS)
    tgt_gb = acc * BU.SCENES_PER_ACCESS * scene / 1000
    dem = strip_gb + tgt_gb
    dem_reg = strip_gb * LK.REGIONAL_FACTOR + tgt_gb
    cap = lk["xband_volume_gbit_per_day"]["acm"]
    N.update(scene=scene, strip_rate=strip_rate, strip_gb=strip_gb, tgt_gb=tgt_gb, acc=acc, dem=dem, dem_reg=dem_reg,
             cap=cap, ratio=cap / dem, ratio_reg=cap / dem_reg, storage_days=BU.STORAGE_GB * 8 / dem)
    N["gsd"] = OT.gsd_m(BU.ALT)
    N["swath"] = OT.gsd_m(BU.ALT) * OT.NPIX_X / 1e3
    # compliance list mirrors 1_Requirements
    c = dt["cases"]
    N["req"] = [
        ("MR-01", "Worst revisit gap to every Kenyan target", "<= 14 days", f"{row['worst_gap_d']:.1f} days", row["worst_gap_d"] <= 14),
        ("MR-02", "Ground sample distance at nadir", "<= 5 m", f"{N['gsd']:.2f} m", N["gsd"] <= 5),
        ("MR-03", "Orbital life, short bound", ">= 3 years", f"{row['lifetime_yr']['light_tumbling']:.1f} years", row["lifetime_yr"]["light_tumbling"] >= 3),
        ("MR-04", "Re-entry, long bound (mission + 5-yr disposal)", "<= 8 years", f"{row['lifetime_yr']['heavy_lowdrag']:.1f} years", row["lifetime_yr"]["heavy_lowdrag"] <= 8),
        ("MR-05", "Launch mass with 10 % margin", "<= 6.00 kg", f"{N['mass_total']:.2f} kg", N["mass_total"] <= 6),
        ("MR-06", "Orbit-average power margin, end of life", ">= 20 %", f"{N['p_margin']*100:.0f} %", N["p_margin"] >= 0.2),
        ("MR-07", "Battery depth of discharge (60-day simulation)", "<= 20 %", f"{N['dod_sim']*100:.1f} %", N["dod_sim"] <= 0.2),
        ("MR-08", "X-band margin at 10 deg, lowest ACM step", ">= 3 dB", f"{N['x10_lowest']:.1f} dB", N["x10_lowest"] >= 3),
        ("MR-09", "UHF TT&C margin at 10 deg", ">= 3 dB", f"{N['uhf10']:.1f} dB", N["uhf10"] >= 3),
        ("MR-10", "Downlink capacity / Kenya demand", ">= 1.5", f"{N['ratio']:.1f}", N["ratio"] >= 1.5),
        ("MR-11", "Detumble from 10 deg/s, worst case", "<= 4.7 h", f"{c['3 k*']['max_h']:.1f} h", c["3 k*"]["max_h"] <= 4.7),
    ]
    return N


if __name__ == "__main__":
    N = load()
    for k, v in N.items():
        if isinstance(v, (int, float)):
            print(f"{k:16s} {v:.4f}")
    for r in N["req"]:
        print(r)
