"""Figures for the report (matplotlib, PNG 200 dpi)."""
import json, os
from datetime import datetime, timedelta, timezone
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from common import *
import lifetime as LT
import budgets as BU
import links as LK
import orbit_trade as OT

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "data")
F = os.path.join(HERE, "..", "figures")
os.makedirs(F, exist_ok=True)

BLUE, ORANGE, GREEN, NAVY, GREY = "#257de0", "#f47230", "#00b894", "#1F3864", "#8a93a3"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.color": "#e3e6ea",
                     "grid.linewidth": 0.6, "axes.edgecolor": "#5b6578", "axes.titlesize": 10,
                     "axes.titleweight": "bold", "legend.frameon": False})


def save(fig, name):
    fig.savefig(os.path.join(F, name), dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)


def draw_borders(ax):
    gj = json.load(open(os.path.join(D, "east_africa_ne50m.geojson")))
    for f in gj["features"]:
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for p in polys:
            c = np.array(p[0])
            ken = f["properties"]["iso"] == "KEN"
            ax.fill(c[:, 0], c[:, 1], color="#eef3fb" if ken else "#f6f6f6", zorder=0)
            ax.plot(c[:, 0], c[:, 1], color=NAVY if ken else "#b9bec7", lw=1.0 if ken else 0.6, zorder=1)


def fig_groundtrack():
    sat = make_satrec(BU.ALT, OT.LTDN)
    t = np.arange(0, 3 * 86400, 20.0)
    r, v, jd = propagate(sat, EPOCH0, t)
    rf = eci_to_ecef(r, jd)
    lat, lon = sub_point(rf)
    fig, ax = plt.subplots(figsize=(6.6, 6.0))
    draw_borders(ax)
    day = (t // 86400).astype(int)
    cols = [BLUE, ORANGE, GREEN]
    for d in range(3):
        m = (day == d)
        lo, la = lon[m].copy(), lat[m].copy()
        brk = np.where(np.abs(np.diff(lo)) > 5)[0]
        lo = np.insert(lo, brk + 1, np.nan); la = np.insert(la, brk + 1, np.nan)
        ax.plot(lo, la, color=cols[d], lw=1.1, label=f"Day {d + 1} ground track", zorder=2)
    for name, (la, lo) in TARGETS.items():
        ax.plot(lo, la, "o", ms=4, color=NAVY, zorder=4)
        off = {"Kisumu": (-30, -10), "Eldoret": (-12, 6), "Nakuru": (4, -9), "Meru": (4, 4), "Narok": (-30, -6),
               "Mombasa": (-46, -4), "Kitui": (5, -6)}.get(name.split(" (")[0], (4, 3))
        ax.annotate(name.split(" (")[0], (lo, la), xytext=off, textcoords="offset points", fontsize=7, color="#333")
    # station visibility circles at 10 deg elevation
    e = OT.GS_EL_MIN * DEG
    eta = np.arcsin(RE / (RE + BU.ALT) * np.cos(e))
    lam = (np.pi / 2 - e - eta) / DEG
    for name, s in STATIONS.items():
        az = np.linspace(0, 2 * np.pi, 200)
        la2 = s["lat"] + lam * np.cos(az)
        lo2 = s["lon"] + lam * np.sin(az) / np.cos(s["lat"] * DEG)
        ax.plot(lo2, la2, ls="--", lw=0.9, color=GREY, zorder=2)
        ax.plot(s["lon"], s["lat"], "^", ms=7, color=ORANGE if name == "Malindi" else GREEN, zorder=5,
                markeredgecolor="white")
        ax.annotate(f"{name} GS", (s["lon"], s["lat"]), xytext=(6, 2) if name == "Malindi" else (-28, -15),
                    textcoords="offset points", fontsize=8, weight="bold")
    ax.set_xlim(28, 50); ax.set_ylim(-14, 12); ax.set_aspect(1.0)
    ax.set_xlabel("Longitude (deg E)"); ax.set_ylabel("Latitude (deg)")
    ax.set_title(f"Three days of ground tracks, {BU.ALT:.0f} km SSO, 10:30 descending node")
    ax.legend(loc="lower left", fontsize=7.5)
    ax.text(49.6, 11.6, "Dashed: 10 deg elevation visibility of each ground station\nBorders: Natural Earth 1:50m",
            ha="right", va="top", fontsize=6.5, color="#555", backgroundcolor="white")
    save(fig, "fig1_groundtrack.png")


def fig_trade():
    tr = json.load(open(os.path.join(D, "orbit_trade.json")))["trade"]
    alt = np.array([x["alt_km"] for x in tr])
    fig, axs = plt.subplots(2, 2, figsize=(7.4, 5.6))
    ax = axs[0, 0]
    ax.plot(alt, [x["mean_revisit_d"] for x in tr], "o-", color=BLUE, label="Mean revisit")
    ax.plot(alt, [x["worst_gap_d"] for x in tr], "s-", color=ORANGE, label="Worst gap")
    ax.set_title("Revisit over 10 Kenyan targets"); ax.set_ylabel("days"); ax.legend(fontsize=7.5)
    ax = axs[0, 1]
    for k, c, lab in (("light_tumbling", ORANGE, "3 kg tumbling (short bound)"),
                      ("taifa1_fit", BLUE, "Fitted to Taifa-1"),
                      ("heavy_lowdrag", GREEN, "5 kg low-drag (long bound)")):
        y = [x["lifetime_yr"][k] if not isinstance(x["lifetime_yr"][k], str) else 40 for x in tr]
        ax.plot(alt, y, "o-", color=c, label=lab, ms=4)
    ax.axhline(3, color=GREY, ls="--", lw=0.8); ax.axhline(8, color=GREY, ls="--", lw=0.8)
    ax.text(402, 3.3, "3-yr mission", fontsize=7, color="#555"); ax.text(402, 8.3, "mission + 5-yr disposal", fontsize=7, color="#555")
    ax.axvspan(462, 488, color=BLUE, alpha=0.08)
    ax.set_ylim(0, 20); ax.set_title("Orbital lifetime (launch June 2027)"); ax.set_ylabel("years"); ax.legend(fontsize=6.8, loc="upper left")
    ax = axs[1, 0]
    ax.plot(alt, [x["gsd_m"] for x in tr], "o-", color=NAVY)
    ax.set_title("Ground sample distance at nadir"); ax.set_ylabel("m"); ax.set_xlabel("Altitude (km)")
    ax = axs[1, 1]
    ax.plot(alt, [x["stations"]["Malindi"]["contact_min_per_day"] for x in tr], "o-", color=ORANGE, label="Malindi")
    ax.plot(alt, [x["stations"]["Nairobi"]["contact_min_per_day"] for x in tr], "s--", color=GREEN, label="Nairobi", ms=4)
    ax.set_title("Ground-station contact (el >= 10 deg)"); ax.set_ylabel("min/day"); ax.set_xlabel("Altitude (km)"); ax.legend(fontsize=7.5)
    fig.tight_layout()
    save(fig, "fig2_orbit_trade.png")


def fig_taifa():
    v = json.load(open(os.path.join(D, "validation.json")))["taifa1"]
    start = datetime(2023, 4, 15, 12, tzinfo=timezone.utc)
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(7.0, 5.4), sharex=True, gridspec_kw=dict(height_ratios=[2.2, 1]))
    cols = {3.0: ORANGE, 4.0: GREY, 4.5: GREEN}
    for m, c in cols.items():
        _, h = LT.decay(497.5, LT.ballistic(LT.CD, LT.A_3U_TUMBLE, m), start)
        ax.plot([x for x, _ in h], [y for _, y in h], color=c, lw=1.3, label=f"Predicted, {m:.1f} kg tumbling (no tuning)")
    _, h = LT.decay(497.5, v["B_fit"], start)
    ax.plot([x for x, _ in h], [y for _, y in h], color=BLUE, lw=2, label=f"Fitted B = {v['B_fit']:.4f} m²/kg")
    act = datetime(2025, 4, 24, tzinfo=timezone.utc)
    ax.axvline(act, color=NAVY, lw=1.2, ls="--")
    ax.text(act, 470, "  Actual re-entry\n  24 Apr 2025", fontsize=7.5, color=NAVY, va="top")
    ax.set_ylabel("Mean altitude (km)"); ax.set_ylim(100, 520)
    ax.set_title("Taifa-1 (NORAD 56208): predicted vs actual orbital decay"); ax.legend(fontsize=7.2, loc="lower left")
    sw = LT.SW or LT.SpaceWeather()
    days = [start.date() + timedelta(days=i) for i in range(0, 760)]
    ax2.plot([datetime(d.year, d.month, d.day, tzinfo=timezone.utc) for d in days], [sw.obs[d][1] for d in days], color=ORANGE, lw=1.2)
    ax2.set_ylabel("F10.7, 81-day\n(sfu)"); ax2.set_title("Observed solar activity (CelesTrak space-weather data)", fontsize=8.5)
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    fig.tight_layout()
    save(fig, "fig3_taifa1_validation.png")


def fig_lifetime():
    B_fit = json.load(open(os.path.join(D, "validation.json")))["taifa1"]["B_fit"]
    fig, ax = plt.subplots(figsize=(7.0, 3.6))
    for B, c, lab in ((LT.ballistic(LT.CD, LT.A_3U_TUMBLE, 3.0), ORANGE, "3 kg tumbling"),
                      (B_fit, BLUE, "Fitted to Taifa-1"),
                      (LT.ballistic(LT.CD, 0.025, 5.0), GREEN, "5 kg low-drag")):
        dte, h = LT.decay(BU.ALT, B, EPOCH0, inc_deg=sso_inclination(BU.ALT))
        ax.plot([x for x, _ in h], [y for _, y in h], color=c, lw=1.5, label=f"{lab}: re-entry {dte:%b %Y}" if dte else lab)
    ax.axvline(EPOCH0 + timedelta(days=3 * 365.25), color=GREY, ls="--", lw=0.8)
    ax.axvline(EPOCH0 + timedelta(days=8 * 365.25), color=GREY, ls="--", lw=0.8)
    ax.text(EPOCH0 + timedelta(days=3 * 365.25), 125, " end of 3-yr mission", fontsize=7, color="#555")
    ax.text(EPOCH0 + timedelta(days=8 * 365.25), 125, " +5-yr disposal limit", fontsize=7, color="#555")
    ax.set_ylabel("Mean altitude (km)"); ax.set_title(f"Design orbit {BU.ALT:.0f} km: decay from June 2027 launch")
    ax.legend(fontsize=7.5, loc="lower left")
    save(fig, "fig4_design_lifetime.png")


def fig_energy():
    z = np.load(os.path.join(D, "energy_sim_body_mounted_only.npz"))
    t = z["t"] / 3600
    i0 = np.argmin(z["soc"])
    w = (t > t[i0] - 6) & (t < t[i0] + 3)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(7.0, 4.4), sharex=True, gridspec_kw=dict(height_ratios=[1, 1.2]))
    a1.plot(t[w] - t[i0], z["soc"][w] * 100, color=BLUE, lw=1.5)
    a1.axhline(80, color=GREY, ls="--", lw=0.8); a1.text(-5.9, 81, "20 % depth-of-discharge limit", fontsize=7, color="#555")
    a1.set_ylabel("Battery charge (%)"); a1.set_ylim(75, 101)
    a1.set_title("Body-mounted panels: worst 9 h of 60 days (around the deepest discharge)")
    a2.fill_between(t[w] - t[i0], 0, z["gen"][w], color=GREEN, alpha=0.35, step="mid", label="Solar generation")
    a2.plot(t[w] - t[i0], z["load"][w], color=ORANGE, lw=1.1, drawstyle="steps-mid", label="Load")
    a2.set_ylabel("Power (W)"); a2.set_xlabel("Hours relative to minimum charge"); a2.legend(fontsize=7.5, loc="upper left")
    fig.tight_layout()
    save(fig, "fig5_energy_balance.png")


def fig_links():
    el = np.linspace(10, 90, 161)
    rk = LK.slant_range_km(el)
    fig, ax = plt.subplots(figsize=(7.0, 3.6))
    x = BU.LINKS["xband"]
    for rate, c in zip(LK.ACM_RATES, [GREEN, BLUE, ORANGE, NAVY]):
        ax.plot(el, LK.margin_db(x, rk, rate), color=c, lw=1.5, label=f"X-band {rate/1e6:.0f} Mbps")
    ax.plot(el, LK.margin_db(BU.LINKS["uhf_down"], rk, 9600), color=GREY, ls="--", lw=1.3, label="UHF 9.6 kbps (TT&C)")
    ax.axhline(LK.MARGIN_REQ_DB, color="#c0392b", lw=0.8)
    ax.text(88, LK.MARGIN_REQ_DB + 0.4, "3 dB required margin", ha="right", fontsize=7, color="#c0392b")
    ax.set_xlabel("Elevation at ground station (deg)"); ax.set_ylabel("Link margin (dB)")
    ax.set_title(f"Downlink margin vs elevation at {BU.ALT:.0f} km")
    ax.legend(fontsize=7.2, loc="lower right", ncol=2)
    save(fig, "fig6_link_margin.png")


def fig_detumble():
    z = np.load(os.path.join(D, "detumble_ref.npz"))
    dj = json.load(open(os.path.join(D, "detumble.json")))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.4, 3.4), gridspec_kw=dict(width_ratios=[1.6, 1]))
    for j in range(z["rate"].shape[1]):
        a1.plot(z["t_h"], z["rate"][:, j], color=BLUE, lw=0.5, alpha=0.45)
    a1.axhline(dj["w_done_deg"], color="#c0392b", lw=0.8)
    a1.text(7.9, 0.6, "0.5 deg/s hand-over", ha="right", fontsize=7, color="#c0392b")
    a1.set_yscale("log"); a1.set_xlabel("Hours after deployment"); a1.set_ylabel("Body rate (deg/s)")
    a1.set_title("B-dot detumbling, gain k*, 40 tip-off cases")
    labels = list(dj["cases"].keys())
    med = [dj["cases"][k]["median_h"] for k in labels]
    mx = [dj["cases"][k]["max_h"] for k in labels]
    nd = [dj["cases"][k]["not_done"] for k in labels]
    xpos = np.arange(len(labels))
    for i in range(len(labels)):
        if np.isfinite(mx[i]):
            a2.bar(i, mx[i], color=BLUE if labels[i] == "k*" else "#9cc3ef", width=0.6)
            a2.text(i, mx[i] + 0.15, f"{mx[i]:.1f} h", ha="center", fontsize=7.5)
        else:
            a2.bar(i, 8, color="#f5c6a5", width=0.6)
            a2.text(i, 8.15, f"{nd[i]}/40 not\ndone in 8 h", ha="center", fontsize=6.8)
    a2.set_xticks(xpos, labels); a2.set_ylabel("Worst-case detumble time (h)"); a2.set_ylim(0, 10)
    a2.set_title("Effect of gain")
    fig.tight_layout()
    save(fig, "fig7_detumble.png")


if __name__ == "__main__":
    import sys
    which = sys.argv[1:] or ["groundtrack", "trade", "taifa", "lifetime", "energy", "links", "detumble"]
    for w in which:
        globals()["fig_" + w]()
