"""Spacecraft design parameters (single source of truth for the workbook) and a
time-stepped energy-balance simulation over 60 days of real pass geometry."""
import json, os
import numpy as np
from common import *
import orbit_trade as OT
from matplotlib.path import Path as MPath

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "data")

ALT = 475.0     # selected altitude, km (see orbit trade)

# --- Mass budget (kg): generic COTS-class 3U equipment -----------------------
MASS = [
    ("Structure (3U frame, rails)", "Structure", 0.35),
    ("EPS board", "Power", 0.15),
    ("Battery, 4 x 18650 Li-ion (2S2P)", "Power", 0.27),
    ("Body-mounted solar panels (4 x 3U faces)", "Power", 0.60),
    ("On-board computer", "C&DH", 0.10),
    ("Payload data processor + 64 GB storage", "C&DH", 0.12),
    ("ADCS: 3 reaction wheels, 3 magnetorquers, sensors", "ADCS", 0.45),
    ("Star tracker", "ADCS", 0.10),
    ("GNSS receiver + antenna", "ADCS", 0.06),
    ("UHF transceiver + deployable antenna", "Comms", 0.18),
    ("X-band transmitter", "Comms", 0.27),
    ("X-band patch antenna", "Comms", 0.05),
    ("Multispectral camera (4-band, 0.58 m focal length)", "Payload", 1.20),
    ("Harness, fasteners, thermal tape", "Structure", 0.20),
]
MASS_MARGIN = 0.10      # system-level growth margin
MASS_LIMIT = 6.00       # kg, 3U limit in CubeSat Design Specification Rev. 14.1

# --- Power -------------------------------------------------------------------
CELL_EFF = 0.295        # triple-junction GaAs, BOL at 28 C
PACKING = 0.80          # cell area / panel area
FACE_AREA = 0.10 * 0.34 # m^2, one 3U face
N_FACES_SUN = 1         # baseline: body-mounted only, one long face toward the Sun
                        # (option studied: 2 deployable wings -> 3 face-equivalents, +0.15 kg net)
COS_LOSS = 0.90         # average cosine/pointing loss in sun-pointing mode
TEMP_LOSS = 0.92        # hot-cell efficiency loss
DEGRADATION_EOL = 0.92  # radiation + UV after 3 years at ~475 km
PATH_EFF = 0.85         # MPPT + regulation + battery round-trip
BATT_WH = 4 * 3.6 * 3.2 # 4 cells x 3.6 V x 3.2 Ah = 46 Wh
DOD_MAX = 0.20          # depth-of-discharge limit for > 15,000 LEO cycles

LOADS = [  # (name, W, mode) mode in {always, imaging, xband, uhf_tx, eclipse}
    ("On-board computer", 0.40, "always"),
    ("EPS overhead", 0.20, "always"),
    ("UHF receiver (always listening)", 0.25, "always"),
    ("ADCS: wheels + sensors (fine pointing)", 1.30, "always"),
    ("GNSS receiver", 0.30, "always"),
    ("Payload data processor (idle)", 0.30, "always"),
    ("Camera + processor (imaging)", 6.50, "imaging"),
    ("X-band transmitter (2 W RF)", 12.00, "xband"),
    ("UHF transmitter (1 W RF)", 3.00, "uhf_tx"),
    ("Battery heater (eclipse, thermostat duty)", 0.50, "eclipse"),
]
IMAGING_MARGIN_S = 60       # slew + settle before and after each imaging access
SCENES_PER_ACCESS = 2

# --- Links -------------------------------------------------------------------
LINKS = dict(
    xband=dict(f_hz=8.2e9, p_w=2.0, g_tx_dbi=6.0, l_tx_db=1.0, dish_m=3.7, eff=0.55, t_sys_k=200.0,
               l_pol_db=0.5, l_point_db=1.0, l_atm_db=3.0, ebn0_req_db=4.5, impl_db=1.5,
               rate_bps=50e6, station="Malindi"),
    uhf_down=dict(f_hz=437e6, p_w=1.0, g_tx_dbi=0.0, l_tx_db=1.0, g_rx_dbi=14.0, t_sys_k=1000.0,
                  l_pol_db=3.0, l_point_db=1.0, l_atm_db=1.0, ebn0_req_db=10.5, impl_db=2.0,
                  rate_bps=9600, station="Nairobi"),
)

# --- Data ---------------------------------------------------------------------
IMG = dict(px_x=4096, px_y=4096, bands=4, bits=12, compression=2.0)
STORAGE_GB = 64


def scene_mbit():
    return IMG["px_x"] * IMG["px_y"] * IMG["bands"] * IMG["bits"] / IMG["compression"] / 1e6


def solar_gen_w(n_faces=N_FACES_SUN):
    return (SOLAR_FLUX * CELL_EFF * PACKING * FACE_AREA * n_faces * COS_LOSS * TEMP_LOSS
            * DEGRADATION_EOL * PATH_EFF)


def kenya_path():
    gj = json.load(open(os.path.join(OUT, "east_africa_ne50m.geojson")))
    f = [x for x in gj["features"] if x["properties"]["iso"] == "KEN"][0]
    polys = f["geometry"]["coordinates"]
    main = max(polys, key=lambda p: len(p[0]))[0]
    return MPath(np.array(main))


def ground_speed_kms(alt=ALT):
    a = RE + alt
    return np.sqrt(MU / a) * RE / a


def strip_rate_bps(alt=ALT):
    """Raw-to-compressed payload data rate while strip imaging at nadir."""
    lines_per_s = ground_speed_kms(alt) * 1e3 / OT.gsd_m(alt)
    return lines_per_s * IMG["px_x"] * IMG["bands"] * IMG["bits"] / IMG["compression"]


def energy_sim(days=60, step=10.0, n_faces=N_FACES_SUN):
    """Battery state-of-charge with real eclipse, imaging and pass timelines."""
    sat = make_satrec(ALT, OT.LTDN)
    t = np.arange(0, days * 86400, step)
    r, v, jd = propagate(sat, EPOCH0, t)
    rf = eci_to_ecef(r, jd)
    sun, _ = sun_eci(jd)
    sunf = eci_to_ecef(sun, jd)
    ecl = in_eclipse(r, sun)
    # imaging windows (any target accessible) padded with slew time
    img = np.zeros_like(ecl)
    for name, (lat, lon) in TARGETS.items():
        g = geodetic_to_ecef(lat, lon, 0.0)
        d = g[:, None] - rf
        up = g / np.linalg.norm(g)
        nadir = -rf / np.linalg.norm(rf, axis=0)
        off = np.degrees(np.arccos(np.clip(np.sum(nadir * d, 0) / np.linalg.norm(d, axis=0), -1, 1)))
        ok = ((up @ (-d)) > 0) & (off <= OT.OFF_NADIR_MAX) & (np.degrees(np.arcsin(up @ sunf)) >= OT.SUN_EL_MIN)
        img |= ok
    tgt = img.copy()
    # strip mode: nadir imaging whenever the sub-satellite point is over Kenya in daylight
    lat, lon = sub_point(rf)
    up_s = rf / np.linalg.norm(rf, axis=0)
    sun_el_sub = np.degrees(np.arcsin(np.sum(up_s * sunf, 0)))
    strip = kenya_path().contains_points(np.c_[lon, lat]) & (sun_el_sub >= OT.SUN_EL_MIN)
    img |= strip
    pad = int(IMAGING_MARGIN_S / step)
    img = np.convolve(img.astype(int), np.ones(2 * pad + 1), "same") > 0
    links = {}
    for key, st in (("xband", "Malindi"), ("uhf_tx", "Nairobi")):
        s = STATIONS[st]
        el, rng = elevation(rf, geodetic_to_ecef(s["lat"], s["lon"], s["alt_km"]), s["lat"], s["lon"])
        links[key] = el >= OT.GS_EL_MIN
    load = np.zeros_like(t)
    for name, w, mode in LOADS:
        if mode == "always":
            load += w
        elif mode == "imaging":
            load += w * img
        elif mode == "xband":
            load += w * links["xband"]
        elif mode == "uhf_tx":
            load += w * links["uhf_tx"] * 0.3   # TX keyed ~30 % of a TT&C pass
        elif mode == "eclipse":
            load += w * ecl
    gen = np.where(ecl, 0.0, solar_gen_w(n_faces))
    # pointing penalty: while imaging or downlinking the panels are off-Sun (assume 50 % of gen)
    gen = np.where(img | links["xband"], gen * 0.5, gen)
    soc = np.empty_like(t)
    e = BATT_WH
    for i in range(len(t)):
        e = min(BATT_WH, e + (gen[i] - load[i]) * step / 3600)
        soc[i] = e / BATT_WH
    per_orbit = int(period_min(ALT) * 60 / step)
    return dict(t=t, soc=soc, gen=gen, load=load, ecl=ecl, img=img, xb=links["xband"],
                min_soc=float(soc.min()), max_dod=float(1 - soc.min()),
                avg_load=float(load.mean()), avg_gen=float(gen.mean()),
                img_min_per_day=float(img.mean() * 1440), xb_min_per_day=float(links["xband"].mean() * 1440),
                strip_min_per_day=float(strip.mean() * 1440), target_min_per_day=float(tgt.mean() * 1440),
                strip=strip, tgt=tgt)


if __name__ == "__main__":
    print("scene Mbit", scene_mbit(), "solar W (sunlit, EOL)", solar_gen_w())
    tot = sum(m for _, _, m in MASS)
    print("dry mass", tot, "with margin", tot * (1 + MASS_MARGIN))
    print("strip rate Mbps", strip_rate_bps() / 1e6, "ground speed", ground_speed_kms())
    res = {}
    for nf, label in ((3, "deployable_wings"), (1, "body_mounted_only")):
        s = energy_sim(n_faces=nf)
        res[label] = {k: v for k, v in s.items() if isinstance(v, float)}
        res[label]["sunlit_gen_w"] = solar_gen_w(nf)
        print(label, {k: round(v, 3) for k, v in res[label].items()})
        np.savez_compressed(os.path.join(OUT, f"energy_sim_{label}.npz"),
                            **{k: s[k] for k in ("t", "soc", "gen", "load", "ecl", "img", "xb", "strip", "tgt")})
    json.dump(res, open(os.path.join(OUT, "energy_sim.json"), "w"), indent=1)
