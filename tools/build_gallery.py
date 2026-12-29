"""Extended figure gallery for the CubeSat mission study -> figures/gallery/.

Slow calculations (lifetime maps, launch-year sweep, coverage grid, detumble
history) are cached in data/gallery_cache/ so the plots can be restyled quickly.

    python tools/build_gallery.py            # everything
    python tools/build_gallery.py orbit3d    # one plot (function name without g_)
"""
import json, os, sys
from datetime import datetime, timedelta, timezone
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.colors import LinearSegmentedColormap
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from common import *
import lifetime as LT
import budgets as BU
import links as LK
import orbit_trade as OT
import detumble as DTM
import mission_numbers as MN
from build_figures import BLUE, ORANGE, GREEN, NAVY, GREY, draw_borders

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "data")
C = os.path.join(D, "gallery_cache")
G = os.path.join(HERE, "..", "figures", "gallery")
os.makedirs(C, exist_ok=True); os.makedirs(G, exist_ok=True)
ALT = BU.ALT
SEQ = LinearSegmentedColormap.from_list("seq", ["#eef4fc", "#9cc3ef", "#257de0", "#1F3864"])
CAPTIONS = {}


def save(fig, name, caption):
    fig.savefig(os.path.join(G, name), dpi=170, bbox_inches="tight")
    plt.close(fig)
    CAPTIONS[name] = caption
    print("wrote", name, flush=True)


def cached(name, fn):
    p = os.path.join(C, name + ".json")
    if os.path.exists(p):
        return json.load(open(p))
    v = fn()
    json.dump(v, open(p, "w"))
    return v


def world(ax, lw=0.4):
    gj = json.load(open(os.path.join(D, "world_ne110m.geojson")))
    for f in gj["features"]:
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for p in polys:
            c = np.array(p[0])
            ken = f["properties"]["iso"] == "KEN"
            ax.fill(c[:, 0], c[:, 1], color="#cfe0f6" if ken else "#eceef1", zorder=0, lw=0)
            ax.plot(c[:, 0], c[:, 1], color=NAVY if ken else "#b9bec7", lw=0.9 if ken else lw, zorder=1)


def track(days, step=10.0, t0=0.0):
    sat = make_satrec(ALT, OT.LTDN)
    t = t0 + np.arange(0, days * 86400, step)
    r, v, jd = propagate(sat, EPOCH0, t)
    return sat, t, r, v, jd, eci_to_ecef(r, jd)


def split_lon(lon, lat):
    brk = np.where(np.abs(np.diff(lon)) > 180)[0]
    return np.insert(lon, brk + 1, np.nan), np.insert(lat, brk + 1, np.nan)


def az_el(rf, st):
    site = geodetic_to_ecef(st["lat"], st["lon"], st["alt_km"])
    d = rf - site[:, None]
    la, lo = st["lat"] * DEG, st["lon"] * DEG
    e = np.array([-np.sin(lo), np.cos(lo), 0])
    n = np.array([-np.sin(la) * np.cos(lo), -np.sin(la) * np.sin(lo), np.cos(la)])
    u = np.array([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])
    E, Nn, U = e @ d, n @ d, u @ d
    rng = np.linalg.norm(d, axis=0)
    return np.degrees(np.arctan2(E, Nn)) % 360, np.degrees(np.arcsin(U / rng)), rng


def runs_of(mask):
    d = np.diff(mask.astype(int), prepend=0, append=0)
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0] - 1))


# =============================== ORBIT ======================================
def g_orbit3d():
    sat, t, r, v, jd, rf = track(3, step=20)
    klat, klon = 0.5, 38.0
    lat_s, lon_s = sub_point(rf)
    sun_all, _ = sun_eci(jd); sunf = eci_to_ecef(sun_all, jd)
    day = np.sum(rf * sunf, 0) > 0
    dist = np.hypot(lat_s - klat, (lon_s - klon) * np.cos(klat * DEG)); dist[~day] = 1e9
    k0 = int(np.argmin(dist))                      # first-3-days daylight pass closest to Kenya
    th = gmst(jd[k0])
    n_orb = int(period_min(ALT) * 60 / 20)
    sl = slice(max(k0 - n_orb // 2, 0), k0 + n_orb // 2)
    azim, elev = np.degrees(klon * DEG + th) % 360 + 25, 20.0
    V = np.array([np.cos(elev * DEG) * np.cos(azim * DEG), np.cos(elev * DEG) * np.sin(azim * DEG), np.sin(elev * DEG)])

    def front(P, surface=True):
        # visible if on the near hemisphere (surface points) or not behind the Earth's disc (points in space)
        d = V @ P
        if surface:
            return d > 0
        perp = P - np.outer(V, d)
        return (d > 0) | (np.linalg.norm(perp, axis=0) > RE)

    def masked(P, ok):
        Q = P.astype(float).copy(); Q[:, ~ok] = np.nan
        return Q

    fig = plt.figure(figsize=(7, 7)); ax = fig.add_subplot(projection="3d")
    s = sun_all[:, k0] / np.linalg.norm(sun_all[:, k0])
    u, w = np.mgrid[0:2 * np.pi:120j, 0:np.pi:60j]
    X, Y, Z = RE * np.cos(u) * np.sin(w), RE * np.sin(u) * np.sin(w), RE * np.cos(w)
    lit = (X * s[0] + Y * s[1] + Z * s[2]) / RE
    cols = np.where((lit > 0)[..., None], plt.cm.Blues(0.10 + 0.08 * np.clip(lit, 0, 1)), plt.cm.Greys(0.55))
    ax.plot_surface(X, Y, Z, facecolors=cols, lw=0, shade=False, alpha=1.0, zorder=0)
    gj = json.load(open(os.path.join(D, "world_ne110m.geojson")))
    for f in gj["features"]:
        gg = f["geometry"]
        for poly in (gg["coordinates"] if gg["type"] == "MultiPolygon" else [gg["coordinates"]]):
            c = np.array(poly[0]) * DEG
            lo = c[:, 0] + th
            P = 1.003 * RE * np.vstack([np.cos(c[:, 1]) * np.cos(lo), np.cos(c[:, 1]) * np.sin(lo), np.sin(c[:, 1])])
            ken = f["properties"]["iso"] == "KEN"
            ax.plot(*masked(P, front(P)), color=ORANGE if ken else "#6b7686", lw=1.8 if ken else 0.5, zorder=5 if ken else 3)
    P = r[:, sl]
    ok = front(P, surface=False)
    ax.plot(*masked(P, ok), color=BLUE, lw=1.8, zorder=6)
    ax.scatter(*r[:, k0], s=60, color=ORANGE, edgecolor="white", lw=1, zorder=9, depthshade=False)
    right = np.cross([0, 0, 1], V); right /= np.linalg.norm(right)
    ax.text(*(r[:, k0] + right * RE * 0.12), "satellite over Kenya\n(10:30 local time)", fontsize=8.5, color=NAVY, weight="bold", ha="left", va="center", zorder=9)
    h = np.cross(r[:, k0], v[:, k0]); h = h / np.linalg.norm(h)
    for vec, col, lab, L in ((h, NAVY, "orbit normal", 1.45),):
        if V @ vec < -0.2:   # pointing away from the viewer: start it on the visible limb side is impossible, so skip
            continue
        a0 = vec * RE * 1.02
        ax.quiver(*a0, *(vec * RE * (L - 1.02)), color=col, lw=2, arrow_length_ratio=0.12, zorder=7)
        ax.text(*(vec * RE * L + np.array([0, 0, 0.12 * RE])), lab, color=col, fontsize=9, weight="bold", ha="center", zorder=8)
    lim = RE * 1.45
    ax.set_xlim(-lim, lim); ax.set_ylim(-lim, lim); ax.set_zlim(-lim, lim); ax.set_box_aspect((1, 1, 1), zoom=1.45)
    ax.set_axis_off(); ax.view_init(elev=elev, azim=azim)
    ax.computed_zorder = False
    ax.set_title(f"The {ALT:.0f} km sun-synchronous orbit (Kenya in orange)", fontsize=11, weight="bold")
    fig.text(0.5, 0.11, "Viewed from close to the Sun's direction at the moment of the pass, so the whole visible side is in daylight.\nThe orbit plane keeps this angle to the Sun all year (sun-synchronous).",
             ha="center", fontsize=8.5, color="#444")
    save(fig, "g01_orbit_3d.png", "One revolution of the orbit, at the moment the satellite passes over Kenya in the late morning. The near-polar plane keeps a fixed angle to the Sun all year (sun-synchronous); Kenya is outlined in orange.")


def g_world_track():
    sat, t, r, v, jd, rf = track(1, step=20)
    lat, lon = sub_point(rf)
    fig, ax = plt.subplots(figsize=(10, 5.2))
    world(ax)
    lo, la = split_lon(lon, lat)
    ax.plot(lo, la, color=BLUE, lw=0.9)
    sun, _ = sun_eci(jd); sunf = eci_to_ecef(sun, jd)
    day = np.sum(rf / np.linalg.norm(rf, axis=0) * sunf, 0) > 0
    ax.scatter(lon[day][::6], lat[day][::6], s=4, color=ORANGE, zorder=3, label="Daylight (descending, ~10:30 local)")
    ax.scatter(lon[~day][::6], lat[~day][::6], s=4, color=NAVY, zorder=3, label="Night (ascending, ~22:30 local)")
    ax.set_xlim(-180, 180); ax.set_ylim(-90, 90); ax.set_aspect(1)
    ax.set_xlabel("Longitude (deg)"); ax.set_ylabel("Latitude (deg)")
    ax.set_title(f"One day of ground track: {86400/(period_min(ALT)*60):.1f} orbits, each shifted {period_min(ALT)*0.25:.1f} deg west", fontsize=11, weight="bold")
    ax.legend(loc="lower left", fontsize=8, markerscale=3)
    save(fig, "g02_world_groundtrack.png", "One day of ground track. Orange dots are the daylight (imaging) half of each orbit; navy dots are the night half.")


def g_skyplot():
    sat, t, r, v, jd, rf = track(7, step=10)
    fig, axs = plt.subplots(1, 2, subplot_kw=dict(projection="polar"), figsize=(10, 5))
    for ax, (name, st), col in zip(axs, STATIONS.items(), (GREEN, ORANGE)):
        az, el, rng = az_el(rf, st)
        vis = el >= OT.GS_EL_MIN
        for a, b in runs_of(vis):
            ax.plot(np.radians(az[a:b + 1]), 90 - el[a:b + 1], color=col, lw=1.1, alpha=0.85)
        ax.set_theta_zero_location("N"); ax.set_theta_direction(-1)
        ax.set_rlim(0, 90 - OT.GS_EL_MIN); ax.set_rticks([0, 30, 60, 80]); ax.set_yticklabels(["90", "60", "30", "10"], fontsize=7)
        ax.set_title(f"{name}: {len(runs_of(vis))} passes in 7 days", fontsize=10, weight="bold", pad=14)
    fig.suptitle("Sky plots: every pass above 10 deg elevation over one week (centre = overhead)", fontsize=11, weight="bold", y=1.06)
    save(fig, "g03_skyplots.png", "Sky plots of all passes in one week. Tracks run roughly north-south because the orbit is near-polar.")


def g_elevation_day():
    sat, t, r, v, jd, rf = track(1, step=10)
    fig, ax = plt.subplots(figsize=(9, 3.4))
    for (name, st), col in zip(STATIONS.items(), (GREEN, ORANGE)):
        az, el, rng = az_el(rf, st)
        e = np.where(el > -5, el, np.nan)
        ax.plot(t / 3600, e, color=col, lw=1.2, label=name)
    ax.axhline(OT.GS_EL_MIN, color="#c0392b", lw=0.8, ls="--"); ax.text(23.8, 11.5, "10 deg mask", ha="right", fontsize=7.5, color="#c0392b")
    ax.set_xlim(0, 24); ax.set_ylim(-5, 90); ax.set_xlabel("Hours UTC, 1 June 2027"); ax.set_ylabel("Elevation (deg)")
    ax.set_title("Satellite elevation seen from each station over one day", fontsize=11, weight="bold"); ax.legend(fontsize=8)
    save(fig, "g04_elevation_one_day.png", "Elevation over one day: two groups of passes, one in the morning (UTC+3 local ~10:30) and one late evening.")


def g_pass_stats():
    o = OT.analyse(ALT, days=60, keep_passes=True)
    fig, axs = plt.subplots(1, 3, figsize=(11, 3.4))
    for (name, st), col in zip(o["stations"].items(), (GREEN, ORANGE)):
        p = st["passes"]
        axs[0].hist([x["dur_s"] / 60 for x in p], bins=np.arange(0, 8.5, 0.5), color=col, alpha=0.6, label=name, edgecolor="white")
        axs[1].hist([x["max_el"] for x in p], bins=np.arange(10, 91, 5), color=col, alpha=0.6, label=name, edgecolor="white")
        axs[2].scatter([x["max_el"] for x in p], [x["dur_s"] / 60 for x in p], s=10, color=col, alpha=0.7, label=name)
    axs[0].set_xlabel("Pass duration (min)"); axs[0].set_ylabel("Passes in 60 days")
    axs[1].set_xlabel("Maximum elevation (deg)")
    axs[2].set_xlabel("Maximum elevation (deg)"); axs[2].set_ylabel("Duration (min)")
    for a, tt in zip(axs, ("Duration", "Peak elevation", "Duration vs peak")):
        a.set_title(tt, fontsize=10, weight="bold"); a.legend(fontsize=7)
    fig.suptitle("Ground-station pass statistics, 60 days", fontsize=11, weight="bold", y=1.03)
    fig.tight_layout()
    save(fig, "g05_pass_statistics.png", "Pass statistics over 60 days. Most passes are low; long passes need high elevation.")


def g_revisit_timeline():
    o = OT.analyse(ALT, days=60)
    sat, t, r, v, jd, rf = track(60, step=10)
    sun, _ = sun_eci(jd); sunf = eci_to_ecef(sun, jd)
    fig, ax = plt.subplots(figsize=(10, 4.6))
    names = list(TARGETS)
    for i, name in enumerate(names):
        lat, lon = TARGETS[name]
        g = geodetic_to_ecef(lat, lon, 0.0); d = g[:, None] - rf; up = g / np.linalg.norm(g)
        nadir = -rf / np.linalg.norm(rf, axis=0)
        off = np.degrees(np.arccos(np.clip(np.sum(nadir * d, 0) / np.linalg.norm(d, axis=0), -1, 1)))
        ok = ((up @ (-d)) > 0) & (off <= OT.OFF_NADIR_MAX) & (np.degrees(np.arcsin(up @ sunf)) >= OT.SUN_EL_MIN)
        for a, b in runs_of(ok):
            offmin = off[a:b + 1].min()
            ax.scatter(t[a] / 86400, i, s=40, color=SEQ(1 - offmin / 25), edgecolor=NAVY, lw=0.4, zorder=3)
        ax.text(61.0, i, f"worst gap {o['revisit'][name]['max_gap_d']:.1f} d", va="center", fontsize=7, color="#555")
    ax.set_yticks(range(len(names)), [n.split(" (")[0] for n in names]); ax.set_xlim(-0.5, 67)
    ax.set_xlabel("Days after 1 June 2027"); ax.invert_yaxis()
    sm = plt.cm.ScalarMappable(cmap=SEQ.reversed(), norm=plt.Normalize(0, 25)); cb = fig.colorbar(sm, ax=ax, pad=0.02, fraction=0.03)
    cb.set_label("Off-nadir angle (deg)")
    ax.set_title("Every imaging opportunity for the ten targets over 60 days", fontsize=11, weight="bold")
    save(fig, "g06_revisit_timeline.png", "Each dot is one daylight imaging opportunity; darker dots need less off-nadir pointing (sharper images).")


def g_coverage_map():
    def compute():
        sat, t, r, v, jd, rf = track(60, step=10)
        sun, _ = sun_eci(jd); sunf = eci_to_ecef(sun, jd)
        lat, lon = sub_point(rf)
        keep = (lat > -9) & (lat < 10) & (lon > 29) & (lon < 47)
        idx = np.where(keep)[0]
        rk, sk = rf[:, idx], sunf[:, idx]
        lats = np.arange(-5.0, 5.75, 0.25); lons = np.arange(33.5, 42.75, 0.25)
        cnt = np.zeros((len(lats), len(lons)))
        nadir = -rk / np.linalg.norm(rk, axis=0)
        for i, la in enumerate(lats):
            for j, lo in enumerate(lons):
                g = geodetic_to_ecef(la, lo, 0.0); d = g[:, None] - rk; up = g / np.linalg.norm(g)
                off = np.degrees(np.arccos(np.clip(np.sum(nadir * d, 0) / np.linalg.norm(d, axis=0), -1, 1)))
                ok = ((up @ (-d)) > 0) & (off <= OT.OFF_NADIR_MAX) & (np.degrees(np.arcsin(up @ sk)) >= OT.SUN_EL_MIN)
                k = idx[ok]
                cnt[i, j] = 0 if len(k) == 0 else 1 + np.sum(np.diff(k) > 1)
        return dict(lats=lats.tolist(), lons=lons.tolist(), cnt=cnt.tolist())
    c = cached("coverage", compute)
    cnt = np.array(c["cnt"])
    fig, ax = plt.subplots(figsize=(7, 7))
    im = ax.pcolormesh(np.array(c["lons"]) - 0.125, np.array(c["lats"]) - 0.125, cnt, cmap=SEQ, shading="auto", zorder=0)
    gj = json.load(open(os.path.join(D, "east_africa_ne50m.geojson")))
    for f in gj["features"]:
        gg = f["geometry"]
        for p in (gg["coordinates"] if gg["type"] == "MultiPolygon" else [gg["coordinates"]]):
            a = np.array(p[0]); ax.plot(a[:, 0], a[:, 1], color=NAVY if f["properties"]["iso"] == "KEN" else "#8a93a3", lw=1.3 if f["properties"]["iso"] == "KEN" else 0.6)
    for name, (la, lo) in TARGETS.items():
        ax.plot(lo, la, "o", ms=3.5, color=ORANGE, markeredgecolor="white", markeredgewidth=0.5)
    ax.set_xlim(33.5, 42.5); ax.set_ylim(-5, 5.5); ax.set_aspect(1)
    cb = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.02); cb.set_label("Imaging opportunities in 60 days")
    ax.set_title(f"Every part of Kenya gets {cnt[cnt>0].min():.0f}-{cnt.max():.0f} imaging chances in 60 days\n(daylight, off-nadir <= 20 deg; stripes follow the ground tracks)", fontsize=10, weight="bold")
    ax.set_xlabel("Longitude (deg E)"); ax.set_ylabel("Latitude (deg)")
    save(fig, "g07_coverage_heatmap_kenya.png", f"Number of daylight imaging opportunities per 0.25 deg cell over 60 days (range {cnt[cnt>0].min():.0f}-{cnt.max():.0f}). Orange dots: the ten targets.")


def g_kenya_strips():
    z = np.load(os.path.join(D, "energy_sim_body_mounted_only.npz"))
    sat, t, r, v, jd, rf = track(60, step=10)
    lat, lon = sub_point(rf)
    strip = z["strip"].astype(bool)
    fig, ax = plt.subplots(figsize=(6.6, 7))
    draw_borders(ax)
    for k, (a, b) in enumerate(runs_of(strip)):
        ax.plot(lon[a:b + 1], lat[a:b + 1], color=plt.cm.viridis(t[a] / 86400 / 60), lw=2.2)
    ax.set_xlim(32, 43.5); ax.set_ylim(-6, 6.5); ax.set_aspect(1)
    sm = plt.cm.ScalarMappable(cmap="viridis", norm=plt.Normalize(0, 60)); cb = fig.colorbar(sm, ax=ax, fraction=0.035)
    cb.set_label("Day of the 60-day run")
    ax.set_title(f"Daylight strips recorded over Kenya in 60 days ({len(runs_of(strip))} crossings)", fontsize=10.5, weight="bold")
    ax.set_xlabel("Longitude (deg E)"); ax.set_ylabel("Latitude (deg)")
    save(fig, "g08_kenya_strip_passes.png", "Every daylight strip the camera records over Kenya in 60 days. Tracks drift west day by day and fill in the country.")


def g_beta_eclipse():
    sat = make_satrec(ALT, OT.LTDN)
    days = np.arange(0, 366, 3)
    beta, ecl = [], []
    for d in days:
        tt = d * 86400 + np.arange(0, period_min(ALT) * 60, 2.0)
        r, v, jd = propagate(sat, EPOCH0, tt)
        h = np.cross(r[:, 0], v[:, 0]); h /= np.linalg.norm(h)
        s, _ = sun_eci(jd)
        beta.append(np.degrees(np.arcsin(h @ s[:, 0])))
        ecl.append(np.mean(in_eclipse(r, s)) * period_min(ALT))
    dates = [EPOCH0 + timedelta(days=int(d)) for d in days]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 4.8), sharex=True)
    a1.plot(dates, beta, color=BLUE, lw=1.6); a1.set_ylabel("Beta angle (deg)")
    a1.set_title("Sun angle to the orbit plane (beta) and eclipse length over a year", fontsize=11, weight="bold")
    a2.plot(dates, ecl, color=NAVY, lw=1.6); a2.set_ylabel("Eclipse per orbit (min)")
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    save(fig, "g09_beta_and_eclipse_year.png", "Beta angle and eclipse duration over the first year. A 10:30 orbit never escapes eclipse: about 35 minutes of every orbit are dark.")


def g_ltan_drift():
    v = json.load(open(os.path.join(D, "validation.json")))["sso"]
    fig, ax = plt.subplots(figsize=(8, 3.2))
    d = [EPOCH0 + timedelta(days=x[0]) for x in v]
    ax.plot(d, [x[1] for x in v], "o-", color=BLUE)
    ax.axhline(10.5, color=GREY, ls="--", lw=0.8)
    ax.set_ylabel("Local time of descending node (h)"); ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.set_title("Node local time stays at 10:30 +/- 17 min all year (the wiggle is the equation of time)", fontsize=10.5, weight="bold")
    save(fig, "g10_node_local_time.png", "Check that the orbit is sun-synchronous: the descending node keeps a steady local time for a year.")


# =============================== LIFETIME ===================================
def g_solar_input():
    sw = LT.SpaceWeather()
    d0 = datetime(2019, 1, 1).date()
    days = [d0 + timedelta(days=i) for i in range(0, int(365.25 * 21), 5)]
    f = [sw.get(x)[1] for x in days]
    fig, ax = plt.subplots(figsize=(10, 3.6))
    obs = [x <= sw.last_obs for x in days]
    fcst_end = datetime(sw.fc_end[0], sw.fc_end[1], 28).date()
    dd = np.array(days); ff = np.array(f)
    m1 = np.array(obs); m2 = (~m1) & (dd <= fcst_end); m3 = dd > fcst_end
    ax.plot(dd[m1], ff[m1], color=ORANGE, lw=1.3, label="Observed (CelesTrak)")
    ax.plot(dd[m2], ff[m2], color=BLUE, lw=1.6, label="NOAA forecast")
    ax.plot(dd[m3], ff[m3], color=GREY, lw=1.3, ls="--", label="Cycle 25 replayed (assumption)")
    ax.axvspan(datetime(2023, 4, 15), datetime(2025, 4, 24), color=ORANGE, alpha=0.08)
    ax.text(datetime(2024, 4, 20), 60, "Taifa-1\nin orbit", ha="center", fontsize=8, color="#a04a1a")
    ax.axvline(EPOCH0, color=NAVY, lw=0.8); ax.text(EPOCH0, 60, "  design launch", fontsize=8, color=NAVY)
    ax.set_ylabel("F10.7, 81-day (sfu)"); ax.set_title("Solar activity driving the drag model, 2019-2040", fontsize=11, weight="bold")
    ax.legend(fontsize=8, loc="upper left")
    save(fig, "g11_solar_activity_input.png", "The solar-flux input to the drag model: observed data, NOAA's forecast to 2030, then cycle 25 replayed as an assumption.")


def g_density_profiles():
    alts = np.arange(150, 801, 10)
    fig, ax = plt.subplots(figsize=(6, 5.5))
    for f107, col, lab in ((70, BLUE, "Solar minimum (F10.7 = 70)"), (150, GREY, "Moderate (150)"), (220, ORANGE, "Solar maximum (220)")):
        import pymsis
        n = len(alts)
        r = pymsis.calculate(np.array([np.datetime64("2027-06-01T07:30")] * n), np.full(n, 37.0), np.full(n, 0.0), alts.astype(float),
                             f107s=np.full(n, f107), f107as=np.full(n, f107), aps=np.full((n, 7), 12.0))
        ax.semilogx(r[:, pymsis.Variable.MASS_DENSITY], alts, color=col, lw=1.8, label=lab)
    ax.axhline(ALT, color=NAVY, ls="--", lw=0.8); ax.text(2e-15, ALT + 8, f"design orbit {ALT:.0f} km", fontsize=8, color=NAVY)
    ax.set_xlabel("Air density (kg/m^3)"); ax.set_ylabel("Altitude (km)")
    ax.set_title("NRLMSIS 2.1 density over Kenya:\nthe Sun changes it about tenfold at 475 km", fontsize=10.5, weight="bold")
    ax.legend(fontsize=8)
    save(fig, "g12_density_profiles.png", "Air density against altitude at solar minimum, moderate and maximum activity (NRLMSIS 2.1).")


B_GRID = [0.010, 0.0125, 0.015, 0.0175, 0.020, 0.025, 0.030]
A_GRID = [400, 425, 450, 475, 500, 525, 550, 575, 600]


def g_lifetime_map():
    def compute():
        out = []
        for a in A_GRID:
            row = []
            for b in B_GRID:
                dte, _ = LT.decay(a, b, EPOCH0, inc_deg=sso_inclination(a), max_years=40)
                row.append((dte - EPOCH0).days / 365.25 if dte else 40.0)
            out.append(row)
            print("  lifetime map", a, [round(x, 1) for x in row], flush=True)
        return out
    L = np.array(cached("lifetime_map", compute))
    fig, ax = plt.subplots(figsize=(8, 5.4))
    lev = [0, 1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 30, 40]
    cf = ax.contourf(B_GRID, A_GRID, L, levels=lev, cmap=SEQ)
    cs = ax.contour(B_GRID, A_GRID, L, levels=[3, 8], colors=["#c0392b", "#c0392b"], linewidths=1.8, linestyles=["-", "--"])
    ax.clabel(cs, fmt={3: "3 yr", 8: "8 yr"}, fontsize=8)
    bf = json.load(open(os.path.join(D, "validation.json")))["taifa1"]["B_fit"]
    for b, lab in ((B_GRID[-1] - 0.0014, "3 kg tumbling"), (bf, "Taifa-1 fit"), (0.011, "5 kg low-drag")):
        ax.axvline(b, color="#555", lw=0.7, ls=":"); ax.text(b + 0.0002, 404, lab, rotation=90, fontsize=7.5, va="bottom", ha="left", color="#333")
    ax.plot([0.011, B_GRID[-1] - 0.0014], [ALT, ALT], color=ORANGE, lw=3, solid_capstyle="round")
    ax.text(0.0205, ALT - 9, "design band", color=ORANGE, fontsize=8, weight="bold")
    cb = fig.colorbar(cf, ax=ax); cb.set_label("Orbital life (years, launch June 2027)")
    ax.set_xlabel("Ballistic coefficient B = Cd A / m (m^2/kg)"); ax.set_ylabel("Altitude (km)")
    ax.set_title("Where the design works: between the 3-year (solid) and 8-year (dashed) lines", fontsize=10.5, weight="bold")
    save(fig, "g13_lifetime_map.png", "Lifetime over altitude and ballistic coefficient. The orange bar (475 km, all plausible B) sits between the 3-year and 8-year limits.")


def g_launch_year():
    years = list(range(2024, 2037))
    bf = json.load(open(os.path.join(D, "validation.json")))["taifa1"]["B_fit"]
    cases = {"3 kg tumbling": LT.ballistic(LT.CD, LT.A_3U_TUMBLE, 3.0), "Taifa-1 fit": bf, "5 kg low-drag": LT.ballistic(LT.CD, 0.025, 5.0)}

    def compute():
        out = {}
        for k, b in cases.items():
            out[k] = []
            for y in years:
                st = datetime(y, 6, 1, tzinfo=timezone.utc)
                dte, _ = LT.decay(ALT, b, st, inc_deg=sso_inclination(ALT), max_years=30)
                out[k].append((dte - st).days / 365.25 if dte else 30)
            print("  launch year", k, [round(x, 1) for x in out[k]], flush=True)
        return out
    L = cached("launch_year", compute)
    fig, ax = plt.subplots(figsize=(9, 4))
    for (k, v), col in zip(L.items(), (ORANGE, BLUE, GREEN)):
        ax.plot(years, v, "o-", color=col, label=k)
    ax.axhline(3, color="#c0392b", lw=0.8); ax.axhline(8, color="#c0392b", lw=0.8, ls="--")
    ax.text(2036.3, 3.1, "3-yr mission", fontsize=7.5, color="#c0392b", ha="right")
    ax.text(2036.3, 8.1, "8-yr disposal limit", fontsize=7.5, color="#c0392b", ha="right")
    ax.axvline(2027, color=NAVY, lw=0.8, ls=":"); ax.text(2027.1, 0.5, "design launch", fontsize=8, color=NAVY)
    ax.set_xlabel("Launch year (June)"); ax.set_ylabel(f"Life from {ALT:.0f} km (years)")
    ax.set_title("Launch date matters: the same satellite at 475 km, launched in different years", fontsize=10.5, weight="bold")
    ax.legend(fontsize=8)
    ok = [y for y, v in zip(years, L["3 kg tumbling"]) if v >= 3]
    save(fig, "g14_launch_year_sensitivity.png", f"Lifetime from 475 km against launch year. Even the light, high-drag case lasts 3 years only for launches in {min(ok)}-{max(ok)}; launching towards the next solar maximum would need a higher orbit.")


def g_taifa_error():
    tv = json.load(open(os.path.join(D, "validation.json")))["taifa1"]
    p = tv["predictions"]
    fig, ax = plt.subplots(figsize=(7, 3.4))
    x = [q["mass_kg"] for q in p]; y = [q["days"] for q in p]
    ax.bar([f"{m:.1f} kg" for m in x], y, color="#9cc3ef", width=0.6)
    for i, q in enumerate(p):
        ax.text(i, q["days"] + 12, f"{q['days']} d\n({(q['days']/740-1)*100:+.0f} %)", ha="center", fontsize=8)
    ax.axhline(740, color=NAVY, lw=1.4); ax.text(-0.45, 755, "actual: 740 days", ha="left", fontsize=8.5, color=NAVY, weight="bold")
    ax.set_ylim(0, 900); ax.set_ylabel("Predicted life (days)"); ax.set_xlabel("Assumed Taifa-1 mass (tumbling, no tuning)")
    ax.set_title("Taifa-1: untuned predictions against the real 740 days", fontsize=11, weight="bold")
    save(fig, "g15_taifa1_prediction_error.png", "Taifa-1 lifetime predicted for four assumed masses, against the real 740 days in orbit.")


# =============================== POWER ======================================
def g_power_day():
    z = np.load(os.path.join(D, "energy_sim_body_mounted_only.npz"))
    t_all = z["t"] / 3600
    dd = (t_all // 24).astype(int)
    best = int(np.argmax(np.bincount(dd, weights=z["img"].astype(float))))
    w = dd == best; t = t_all - best * 24
    fig, axs = plt.subplots(3, 1, figsize=(10, 6.4), sharex=True, gridspec_kw=dict(height_ratios=[1.2, 1, 0.6]))
    axs[0].fill_between(t[w], 0, z["gen"][w], color=GREEN, alpha=0.35, step="mid", label="Solar generation")
    axs[0].plot(t[w], z["load"][w], color=ORANGE, lw=1, drawstyle="steps-mid", label="Load")
    axs[0].set_ylabel("Power (W)"); axs[0].legend(fontsize=8, loc="upper right", ncol=2)
    axs[1].plot(t[w], z["soc"][w] * 100, color=BLUE, lw=1.4); axs[1].set_ylabel("Battery (%)"); axs[1].set_ylim(88, 101)
    for k, (key, col, lab) in enumerate((("ecl", NAVY, "Eclipse"), ("img", GREEN, "Imaging"), ("xb", ORANGE, "X-band downlink"))):
        tw = t[w]
        for a, b in runs_of(z[key][w].astype(bool)):
            axs[2].broken_barh([(tw[a], max(tw[b] - tw[a], 0.08))], (k - 0.35, 0.7), color=col)
    axs[2].set_yticks([0, 1, 2], ["Eclipse", "Imaging", "X-band"]); axs[2].set_xlabel(f"Hours UTC, day {best + 1} of the run (busiest imaging day)")
    axs[2].set_xlim(0, 24); axs[2].grid(False)
    axs[0].set_title("Busiest imaging day: power, battery and operating modes", fontsize=11, weight="bold")
    save(fig, "g16_power_busiest_day.png", "Power and battery over the busiest imaging day, with eclipse, imaging and downlink periods marked.")


def g_soc_hist():
    fig, ax = plt.subplots(figsize=(8, 3.4))
    for lab, col in (("body_mounted_only", BLUE), ("deployable_wings", GREEN)):
        z = np.load(os.path.join(D, f"energy_sim_{lab}.npz"))
        ax.hist(z["soc"] * 100, bins=np.arange(90, 100.6, 0.5), color=col, alpha=0.55, edgecolor="white",
                label=lab.replace("_", " ").capitalize(), weights=np.full(len(z["soc"]), 100 / len(z["soc"])))
    ax.set_xlabel("Battery state of charge (%)"); ax.set_ylabel("Share of time (%)")
    ax.set_title("Battery charge over 60 days: both panel options stay above 92 %", fontsize=11, weight="bold"); ax.legend(fontsize=8)
    save(fig, "g17_battery_soc_distribution.png", "How long the battery spends at each charge level over 60 days, for both solar-panel options.")


def g_power_loads():
    N = MN.load()
    items = sorted([(n, w * N["duty"][m]) for n, w, m in BU.LOADS], key=lambda x: x[1])
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.barh([n for n, _ in items], [v for _, v in items], color=BLUE, height=0.6)
    for i, (n, v) in enumerate(items):
        ax.text(v + 0.02, i, f"{v:.2f} W", va="center", fontsize=8)
    ax.axvline(0, color="#333", lw=0.6)
    ax.set_xlabel("Orbit-average power (W)")
    ax.set_title(f"Where the power goes: {N['load']:.2f} W average load vs {N['gen_avg']:.2f} W generated", fontsize=10.5, weight="bold")
    ax.set_xlim(0, max(v for _, v in items) * 1.25)
    save(fig, "g18_power_by_load.png", "Orbit-average power by load. The X-band transmitter draws 12 W but runs only ~1 % of the time.")


def g_panel_trade():
    N = MN.load()
    fig, ax = plt.subplots(figsize=(7, 3.4))
    opts = ["Body-mounted only\n(baseline)", "Two deployable wings"]
    gen = [N["gen_avg"], N["gen_avg_wings"]]
    ax.bar(opts, gen, color=[BLUE, "#9cc3ef"], width=0.5)
    ax.axhline(N["load"], color=ORANGE, lw=1.6); ax.text(0.5, N["load"] - 0.75, f"load {N['load']:.2f} W", color=ORANGE, ha="center", fontsize=8.5)
    ax.axhline(N["load"] * 1.2, color=ORANGE, lw=0.8, ls="--"); ax.text(0.5, N["load"] * 1.2 + 0.25, "load + 20 % margin", color=ORANGE, ha="center", fontsize=8)
    for i, g in enumerate(gen):
        ax.text(i, g + 0.25, f"{g:.1f} W\n(+{(g/N['load']-1)*100:.0f} %)", ha="center", fontsize=8.5)
    ax.set_ylabel("Orbit-average generation, EOL (W)"); ax.set_ylim(0, max(gen) * 1.25)
    ax.set_title("Solar panel trade: the wings are not needed", fontsize=11, weight="bold")
    save(fig, "g19_solar_panel_trade.png", "Orbit-average generation for both panel options against the load and the 20 % margin line.")


def g_mass():
    groups = {}
    for n, s, m in BU.MASS:
        groups[s] = groups.get(s, 0) + m
    items = sorted(groups.items(), key=lambda x: x[1])
    tot = sum(groups.values())
    fig, ax = plt.subplots(figsize=(8, 3.6))
    left = 0
    cols = [GREY, "#9cc3ef", GREEN, ORANGE, BLUE, NAVY]
    for (k, v), c in zip(items, cols):
        ax.barh(0, v, left=left, color=c, edgecolor="white", height=0.5)
        if v >= 0.45:
            ax.text(left + v / 2, 0, f"{k}\n{v:.2f} kg", ha="center", va="center", fontsize=7.5, color="white" if c in (NAVY, BLUE) else "#222")
        else:
            ax.annotate(f"{k} {v:.2f} kg", (left + v / 2, 0.25), xytext=(left + v / 2, 0.42 if k == "C&DH" else 0.55),
                        ha="center", fontsize=7.5, arrowprops=dict(arrowstyle="-", color="#777", lw=0.6))
        left += v
    ax.barh(0, tot * 0.10, left=left, color="white", edgecolor=GREY, hatch="///", height=0.5)
    ax.text(left + tot * 0.05, -0.36, "10 % margin", ha="center", fontsize=7.5)
    ax.axvline(6.0, color="#c0392b", lw=1.4); ax.text(5.95, -0.36, "3U limit 6.00 kg", ha="right", fontsize=8, color="#c0392b")
    ax.set_xlim(0, 6.3); ax.set_ylim(-0.45, 0.7); ax.set_yticks([]); ax.set_xlabel("Mass (kg)"); ax.grid(axis="y", visible=False)
    ax.set_title(f"Mass budget: {tot:.2f} kg + margin = {tot*1.1:.2f} kg", fontsize=11, weight="bold")
    save(fig, "g20_mass_budget.png", "Mass by subsystem, the 10 % margin, and the 6.00 kg 3U limit.")


# =============================== LINKS & DATA ===============================
def g_acm_pass():
    sat, t, r, v, jd, rf = track(60, step=5)
    st = STATIONS["Malindi"]
    az, el, rng = az_el(rf, st)
    vis = el >= OT.GS_EL_MIN
    passes = runs_of(vis)
    a, b = max(passes, key=lambda p: el[p[0]:p[1] + 1].max())
    pad = 40
    s = slice(a - pad, b + pad)
    tm = (t[s] - t[a]) / 60
    x = BU.LINKS["xband"]
    best = np.zeros(len(tm))
    for rate in LK.ACM_RATES:
        best = np.where((el[s] >= OT.GS_EL_MIN) & (LK.margin_db(x, rng[s], rate) >= LK.MARGIN_REQ_DB), rate / 1e6, best)
    fig, axs = plt.subplots(3, 1, figsize=(8, 6), sharex=True)
    axs[0].plot(tm, el[s], color=NAVY); axs[0].axhline(10, color="#c0392b", lw=0.8, ls="--"); axs[0].set_ylabel("Elevation (deg)")
    axs[1].plot(tm, rng[s], color=GREY); axs[1].set_ylabel("Range (km)")
    axs[2].step(tm, best, where="mid", color=ORANGE, lw=1.8); axs[2].set_ylabel("Data rate (Mbps)"); axs[2].set_yticks([0, 10, 25, 50, 100])
    axs[2].set_xlabel("Minutes from start of pass")
    vol = np.sum(best) * 5 / 1000
    axs[0].set_title(f"Best Malindi pass in 60 days: adaptive rate steps up as the satellite rises ({vol:.1f} Gbit raw)", fontsize=10.5, weight="bold")
    save(fig, "g21_adaptive_rate_one_pass.png", "One overhead Malindi pass: elevation, range, and the X-band rate chosen at each moment.")


def g_daily_volume():
    N = MN.load()
    sat, t, r, v, jd, rf = track(60, step=5)
    az, el, rng = az_el(rf, STATIONS["Malindi"])
    x = BU.LINKS["xband"]
    best = np.zeros(len(t))
    for rate in LK.ACM_RATES:
        best = np.where((el >= OT.GS_EL_MIN) & (LK.margin_db(x, rng, rate) >= LK.MARGIN_REQ_DB), rate, best)
    day = (t // 86400).astype(int)
    vol = np.bincount(day, weights=best * 5 * LK.PROTOCOL_EFF / 1e9)
    fig, ax = plt.subplots(figsize=(10, 3.6))
    ax.bar(np.arange(len(vol)) + 1, vol, color="#9cc3ef", width=0.8, label="Adaptive X-band capacity")
    ax.axhline(N["dem"], color=ORANGE, lw=1.6, label=f"Kenya demand {N['dem']:.1f} Gbit/day")
    ax.axhline(N["dem_reg"], color=NAVY, lw=1.2, ls="--", label=f"East Africa growth case {N['dem_reg']:.1f}")
    ax.set_xlabel("Day"); ax.set_ylabel("Gbit"); ax.set_xlim(0, 61); ax.set_ylim(0, vol.max() * 1.35)
    ax.set_title(f"Daily downlink at Malindi over 60 days (min {vol.min():.1f}, mean {vol.mean():.1f} Gbit)", fontsize=10.5, weight="bold")
    ax.legend(fontsize=8, loc="upper left", ncol=3)
    save(fig, "g22_daily_downlink_vs_demand.png", "Downlink capacity day by day against what imaging Kenya needs, and the regional growth case.")


def g_range_fspl():
    el = np.linspace(0, 90, 181)
    rk = LK.slant_range_km(el)
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.4))
    axs[0].plot(el, rk, color=NAVY); axs[0].set_xlabel("Elevation (deg)"); axs[0].set_ylabel("Slant range (km)")
    axs[0].set_title("Range to the satellite", fontsize=10, weight="bold")
    for f, col, lab in ((437e6, GREY, "UHF 437 MHz"), (2.2e9, GREEN, "S-band 2.2 GHz"), (8.2e9, ORANGE, "X-band 8.2 GHz")):
        axs[1].plot(el, 20 * np.log10(4 * np.pi * rk * 1e3 * f / 299792458), color=col, label=lab)
    axs[1].set_xlabel("Elevation (deg)"); axs[1].set_ylabel("Free-space loss (dB)"); axs[1].legend(fontsize=8)
    axs[1].set_title("Free-space path loss", fontsize=10, weight="bold")
    fig.tight_layout()
    save(fig, "g23_range_and_path_loss.png", "Slant range and free-space loss against elevation: the horizon costs about 10 dB compared with overhead.")


# =============================== ADCS =======================================
def g_detumble_detail():
    def compute():
        s = DTM.simulate(DTM.gain_reference() * 3, n_runs=1, hours=3.0, seed=11, record=True)
        return dict(t=(s["t_h"][::5] / 3600).tolist(), w=(s["w"][::5, 0, :] / DEG).tolist(), m=s["m"][::5, 0, :].tolist())
    d = cached("detumble_one", compute)
    t = np.array(d["t"]); w = np.array(d["w"]); m = np.array(d["m"])
    fig, axs = plt.subplots(2, 1, figsize=(9, 5.4), sharex=True)
    for i, (col, lab) in enumerate(zip((BLUE, ORANGE, GREEN), ("x", "y", "z (long axis)"))):
        axs[0].plot(t, w[:, i], color=col, lw=1, label=f"w_{lab}")
        axs[1].plot(t[:len(m)], m[:, i], color=col, lw=0.6, alpha=0.85, label=f"m_{lab}")
    axs[0].set_ylabel("Body rate (deg/s)"); axs[0].legend(fontsize=8, ncol=3)
    axs[1].axhline(DTM.M_MAX, color="#c0392b", lw=0.8, ls="--"); axs[1].axhline(-DTM.M_MAX, color="#c0392b", lw=0.8, ls="--")
    axs[1].set_ylabel("Magnetic moment (A m^2)"); axs[1].set_xlabel("Hours after deployment")
    axs[0].set_title("One tip-off case at 3 k*: spin components and magnetorquer commands", fontsize=10.5, weight="bold")
    save(fig, "g24_detumble_one_case.png", "One detumbling case: the three spin components die away while the coils push against them, saturating (dashed) at first.")


def g_field_map():
    lats = np.linspace(-89, 89, 120); lons = np.linspace(-180, 180, 240)
    LO, LA = np.meshgrid(lons, lats)
    r = geodetic_to_ecef(LA.ravel(), LO.ravel(), ALT)
    jd = np.full(r.shape[1], jd_from_datetime(EPOCH0))
    th = gmst(jd)
    r_eci = np.array([np.cos(th) * r[0] - np.sin(th) * r[1], np.sin(th) * r[0] + np.cos(th) * r[1], r[2]])
    B = np.linalg.norm(DTM.field_eci(r_eci, jd), axis=0).reshape(LA.shape) * 1e9
    fig, ax = plt.subplots(figsize=(10, 5))
    im = ax.contourf(LO, LA, B / 1000, levels=14, cmap=SEQ)
    world(ax, lw=0.3)
    for c in ax.collections[-400:]:
        pass
    sat, t, rr, v, jdd, rf = track(period_min(ALT) * 2 / 1440, step=20)
    la, lo = sub_point(rf); lo, la = split_lon(lo, la)
    ax.plot(lo, la, color=ORANGE, lw=1.3, label="Two orbits")
    ax.set_xlim(-180, 180); ax.set_ylim(-90, 90); ax.set_aspect(1)
    cb = fig.colorbar(im, ax=ax, fraction=0.025); cb.set_label("|B| at 475 km (microtesla)")
    ax.set_title("Tilted-dipole magnetic field strength at 475 km, used by the detumble model", fontsize=10.5, weight="bold")
    ax.legend(fontsize=8, loc="lower left")
    save(fig, "g25_magnetic_field_map.png", "Field strength the magnetorquers work against: about twice as strong near the poles as at the equator.")


# =============================== SYSTEM =====================================
def g_requirements():
    N = MN.load()
    rows = [("MR-01 Worst revisit gap", N["row"]["worst_gap_d"], 14, "le"), ("MR-02 GSD", N["gsd"], 5, "le"),
            ("MR-03 Life, short bound", N["row"]["lifetime_yr"]["light_tumbling"], 3, "ge"), ("MR-04 Life, long bound", N["row"]["lifetime_yr"]["heavy_lowdrag"], 8, "le"),
            ("MR-05 Mass", N["mass_total"], 6, "le"), ("MR-06 Power margin", N["p_margin"], 0.2, "ge"), ("MR-07 Depth of discharge", N["dod_sim"], 0.2, "le"),
            ("MR-08 X-band margin", N["x10_lowest"], 3, "ge"), ("MR-09 UHF margin", N["uhf10"], 3, "ge"), ("MR-10 Capacity / demand", N["ratio"], 1.5, "ge"),
            ("MR-11 Detumble time", N["dt"]["cases"]["3 k*"]["max_h"], 4.7, "le")]
    # headroom: how far inside the limit, as a fraction of the limit
    head = [((th - v) / th if op == "le" else (v - th) / th) * 100 for _, v, th, op in rows]
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    y = np.arange(len(rows))[::-1]
    ax.barh(y, head, color=[GREEN if h >= 0 else "#c0392b" for h in head], height=0.6)
    for yy, h in zip(y, head):
        ax.text(h + 2, yy, f"{h:.0f} %", va="center", fontsize=8)
    ax.set_yticks(y, [r[0] for r in rows]); ax.axvline(0, color="#333", lw=0.8)
    ax.set_xlabel("Headroom inside the requirement limit (%)"); ax.set_xlim(-5, max(head) * 1.15)
    ax.set_title("All 11 requirements met: how much room each one has", fontsize=11, weight="bold")
    save(fig, "g26_requirement_headroom.png", "Headroom for each requirement. The long-life bound (MR-04, 6 %) and ground resolution (MR-02, 10 %) are the tightest; data capacity and power have the most room.")


def g_spacecraft():
    fig = plt.figure(figsize=(7.5, 7)); ax = fig.add_subplot(projection="3d")
    X, Y, Z = 0.10, 0.10, 0.34

    def face(pts, col, a=1.0, ec="#444"):
        ax.add_collection3d(Poly3DCollection([pts], facecolors=col, edgecolors=ec, linewidths=0.6, alpha=a))
    # long faces with solar cells
    for (p0, du, dv, nrm) in (((0, 0, 0), (X, 0, 0), (0, 0, Z), (0, -1, 0)), ((X, 0, 0), (0, Y, 0), (0, 0, Z), (1, 0, 0)),
                              ((0, Y, 0), (X, 0, 0), (0, 0, Z), (0, 1, 0)), ((0, 0, 0), (0, Y, 0), (0, 0, Z), (-1, 0, 0))):
        p0, du, dv, nrm = map(np.array, (p0, du, dv, nrm))
        # frame rails along the long edges instead of an opaque face (keeps cells visible in 3D sorting)
        for e0 in (p0, p0 + du):
            ax.plot(*np.c_[e0, e0 + dv], color="#555", lw=1.0)
        for i in range(2):
            for j in range(7):
                q = p0 + du * (0.08 + i * 0.44) + dv * (0.02 + j * 0.138)
                face([q, q + du * 0.40, q + du * 0.40 + dv * 0.125, q + dv * 0.125], "#1d3d7a", ec="#7f9bd1")
    # top (camera end) and bottom
    top = np.array([(0, 0, Z), (X, 0, Z), (X, Y, Z), (0, Y, Z), (0, 0, Z)])
    ax.plot(top[:, 0], top[:, 1], top[:, 2], color="#555", lw=1.0)
    face([(0, 0, 0), (X, 0, 0), (X, Y, 0), (0, Y, 0)], "#d6dae0")
    th = np.linspace(0, 2 * np.pi, 40)
    ax.add_collection3d(Poly3DCollection([list(zip(X / 2 + 0.035 * np.cos(th), Y / 2 + 0.035 * np.sin(th), np.full(40, Z + 0.004)))], facecolors="#111", edgecolors="#555"))
    ax.add_collection3d(Poly3DCollection([list(zip(X / 2 + 0.02 * np.cos(th), Y / 2 + 0.02 * np.sin(th), np.full(40, Z + 0.006)))], facecolors="#2a4f8f", edgecolors="#555"))
    # x-band patch on bottom, UHF whips
    face([(0.03, 0.03, -0.0005), (0.07, 0.03, -0.0005), (0.07, 0.07, -0.0005), (0.03, 0.07, -0.0005)], "#d4a017")
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        x0, y0 = X / 2 + dx * X / 2, Y / 2 + dy * Y / 2
        ax.plot([x0, x0 + dx * 0.16], [y0, y0 + dy * 0.16], [0.01, 0.01], color="#555", lw=1.2)
    notes = [((X / 2, Y / 2, Z + 0.02), "Camera aperture\n(4-band imager)"), ((X + 0.01, Y, Z * 0.6), "Body-mounted GaAs cells\non 4 long faces"),
             ((X + 0.02, -0.02, -0.03), "X-band patch\n(bottom face)"), ((X + 0.17, Y / 2, 0.0), "UHF antennas")]
    for (x, y, z), txt in notes:
        ax.text(x, y, z, txt, fontsize=8, color=NAVY)
    ax.set_xlim(-0.15, 0.25); ax.set_ylim(-0.15, 0.25); ax.set_zlim(-0.05, 0.35); ax.set_box_aspect((1, 1, 1))
    ax.set_axis_off(); ax.view_init(elev=22, azim=-58)
    ax.set_title("Baseline 3U spacecraft concept (10 x 10 x 34 cm, 4.5 kg)", fontsize=11, weight="bold")
    save(fig, "g27_spacecraft_concept.png", "Concept sketch of the baseline 3U: camera on one end, body-mounted cells on four sides, X-band patch and UHF antennas on the other end. Not to engineering detail.")


def g_anim():
    from matplotlib.animation import FuncAnimation, PillowWriter
    sat, t, r, v, jd, rf = track(10, step=20)
    lat, lon = sub_point(rf)
    sun, _ = sun_eci(jd); sunf = eci_to_ecef(sun, jd)
    day = np.sum(rf / np.linalg.norm(rf, axis=0) * sunf, 0) > 0
    box = (lon > 26) & (lon < 50) & (lat > -14) & (lat < 12)
    idx = np.where(box)[0]
    e = OT.OFF_NADIR_MAX * DEG
    lam = np.degrees(np.arcsin((RE + ALT) / RE * np.sin(e)) - e)
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    draw_borders(ax)
    for name, st in STATIONS.items():
        ax.plot(st["lon"], st["lat"], "^", ms=7, color=ORANGE if name == "Malindi" else GREEN, markeredgecolor="white", zorder=5)
    ax.set_xlim(26, 50); ax.set_ylim(-14, 12); ax.set_aspect(1); ax.set_xticks([]); ax.set_yticks([])
    dot, = ax.plot([], [], "o", ms=7, color=ORANGE, markeredgecolor="white", zorder=6)
    ring, = ax.plot([], [], color=ORANGE, lw=1.2, zorder=6)
    txt = ax.text(26.5, -13.3, "", fontsize=9, color=NAVY, weight="bold")
    ax.set_title(f"10 days over East Africa, {ALT:.0f} km SSO\norange ring = +/-20 deg imaging reach; orange track = daylight", fontsize=9.5, weight="bold")
    segs = []
    k0 = 0
    for k in range(1, len(idx) + 1):
        if k == len(idx) or idx[k] != idx[k - 1] + 1:
            segs.append(idx[k0:k]); k0 = k
    frames = [(si, n) for si, sg in enumerate(segs) for n in range(0, len(sg), 2)]
    lines = []

    def upd(f):
        si, n = f
        sg = segs[si]
        if n == 0:
            ln, = ax.plot([], [], color=ORANGE if day[sg[0]] else "#8aa4c8", lw=1.6 if day[sg[0]] else 0.9, zorder=3)
            lines.append(ln)
        k = sg[: n + 1]
        lines[-1].set_data(lon[k], lat[k])
        i = sg[n]
        dot.set_data([lon[i]], [lat[i]])
        th = np.linspace(0, 2 * np.pi, 60)
        ring.set_data(lon[i] + lam * np.sin(th) / np.cos(lat[i] * DEG), lat[i] + lam * np.cos(th))
        txt.set_text(f"Day {t[i]/86400 + 1:.0f}   {'daylight' if day[i] else 'night'}")
        return lines + [dot, ring, txt]
    anim = FuncAnimation(fig, upd, frames=frames, blit=False)
    anim.save(os.path.join(G, "g28_orbit_animation.gif"), writer=PillowWriter(fps=10), dpi=80)
    plt.close(fig)
    CAPTIONS["g28_orbit_animation.gif"] = "Animation: ten days of passes over East Africa. Daylight tracks (orange) are imaging chances; night tracks are still used for downlink."
    print("wrote g28_orbit_animation.gif", len(frames), "frames", flush=True)


ORDER = ["orbit3d", "world_track", "skyplot", "elevation_day", "pass_stats", "revisit_timeline", "coverage_map", "kenya_strips",
         "beta_eclipse", "ltan_drift", "solar_input", "density_profiles", "lifetime_map", "launch_year", "taifa_error",
         "power_day", "soc_hist", "power_loads", "panel_trade", "mass", "acm_pass", "daily_volume", "range_fspl",
         "detumble_detail", "field_map", "requirements", "spacecraft", "anim"]

if __name__ == "__main__":
    which = sys.argv[1:] or ORDER
    capf = os.path.join(G, "captions.json")
    old = json.load(open(capf)) if os.path.exists(capf) else {}
    for w in which:
        globals()["g_" + w]()
    old.update(CAPTIONS)
    json.dump(old, open(capf, "w"), indent=1)
