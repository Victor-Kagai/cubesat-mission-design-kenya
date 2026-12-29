"""Link budgets vs elevation and daily data volume with adaptive coding and
modulation (ACM) over the real Malindi pass geometry. Writes data/links.json."""
import json, os
import numpy as np
from common import *
import budgets as BU
import orbit_trade as OT

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "data")
K_DB = -228.6                     # Boltzmann constant, dBW/K/Hz
C = 299792458.0
ACM_RATES = [10e6, 25e6, 50e6, 100e6]   # selectable X-band rates, bit/s
MARGIN_REQ_DB = 3.0
PROTOCOL_EFF = 0.85               # framing, coding overhead already in Eb/N0; this is CCSDS/file overhead
REGIONAL_FACTOR = 6.0             # East Africa (Kenya + neighbours) imaging area relative to Kenya alone


def db(x):
    return 10 * np.log10(x)


def slant_range_km(el_deg, alt=BU.ALT):
    e = np.asarray(el_deg) * DEG
    return np.sqrt((RE + alt) ** 2 - (RE * np.cos(e)) ** 2) - RE * np.sin(e)


def ebn0_db(link, range_km, rate):
    lam = C / link["f_hz"]
    eirp = db(link["p_w"]) + link["g_tx_dbi"] - link["l_tx_db"]
    fspl = 20 * np.log10(4 * np.pi * range_km * 1e3 / lam)
    if "dish_m" in link:
        g_rx = db(link["eff"] * (np.pi * link["dish_m"] / lam) ** 2)
    else:
        g_rx = link["g_rx_dbi"]
    gt = g_rx - db(link["t_sys_k"])
    cn0 = eirp - fspl - link["l_pol_db"] - link["l_point_db"] - link["l_atm_db"] + gt - K_DB
    return cn0 - db(rate), dict(eirp=eirp, fspl=fspl, g_rx=g_rx, gt=gt, cn0=cn0)


def margin_db(link, range_km, rate):
    e, _ = ebn0_db(link, range_km, rate)
    return e - link["ebn0_req_db"] - link["impl_db"]


def daily_volume(days=60, step=5.0):
    sat = make_satrec(BU.ALT, OT.LTDN)
    t = np.arange(0, days * 86400, step)
    r, v, jd = propagate(sat, EPOCH0, t)
    rf = eci_to_ecef(r, jd)
    s = STATIONS["Malindi"]
    el, rng = elevation(rf, geodetic_to_ecef(s["lat"], s["lon"], s["alt_km"]), s["lat"], s["lon"])
    vis = el >= OT.GS_EL_MIN
    x = BU.LINKS["xband"]
    res = {}
    for fixed in ACM_RATES:
        ok = vis & (margin_db(x, rng, fixed) >= MARGIN_REQ_DB)
        res[f"fixed_{int(fixed/1e6)}M"] = float(np.sum(ok) * step * fixed * PROTOCOL_EFF / days / 1e9)
    best = np.zeros_like(t)
    for rate in ACM_RATES:
        best = np.where(vis & (margin_db(x, rng, rate) >= MARGIN_REQ_DB), rate, best)
    res["acm"] = float(np.sum(best) * step * PROTOCOL_EFF / days / 1e9)
    res["acm_time_share"] = {f"{int(r_/1e6)}M": float(np.mean(best[vis] == r_)) for r_ in ACM_RATES}
    res["acm_time_share"]["none"] = float(np.mean(best[vis] == 0))
    return res


def demand_gbit_per_day():
    e = json.load(open(os.path.join(OUT, "energy_sim.json")))["body_mounted_only"]
    strip = e["strip_min_per_day"] * 60 * BU.strip_rate_bps() / 1e9
    tr = json.load(open(os.path.join(OUT, "orbit_trade.json")))
    row = [x for x in tr["trade"] if x["alt_km"] == BU.ALT][0]
    acc_per_day = row["accesses_per_target_per_day"] * len(TARGETS)
    targets = acc_per_day * BU.SCENES_PER_ACCESS * BU.scene_mbit() / 1e3
    return dict(strip=strip, targets=targets, total=strip + targets, target_accesses_per_day=acc_per_day,
                regional_total=strip * REGIONAL_FACTOR + targets)


if __name__ == "__main__":
    out = {}
    els = np.array([10, 20, 30, 45, 60, 90])
    for name, link in BU.LINKS.items():
        rows = []
        for e in els:
            rk = float(slant_range_km(e))
            m, parts = ebn0_db(link, rk, link["rate_bps"])
            rows.append(dict(el=int(e), range_km=rk, ebn0=float(m), margin=float(margin_db(link, rk, link["rate_bps"])),
                             **{k: float(v) for k, v in parts.items()}))
        out[name] = rows
        print(name, [(r_["el"], round(r_["range_km"]), round(r_["margin"], 2)) for r_ in rows])
    out["xband_volume_gbit_per_day"] = daily_volume()
    out["demand_gbit_per_day"] = demand_gbit_per_day()
    print(out["xband_volume_gbit_per_day"])
    print(out["demand_gbit_per_day"])
    json.dump(out, open(os.path.join(OUT, "links.json"), "w"), indent=1)
