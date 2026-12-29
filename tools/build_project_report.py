"""Writes PROJECT_REPORT.md: the long-form project report, every number pulled
from the data files so the text cannot drift from the analysis."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import mission_numbers as MN
import budgets as BU
import links as LK
import orbit_trade as OT
import lifetime as LT
import detumble as DTM
from common import TARGETS, STATIONS, sso_inclination, period_min

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "PROJECT_REPORT.md")
N = MN.load()
row, val, dt, lk, tr = N["row"], N["val"], N["dt"], N["lk"], N["trade"]["trade"]
tv = val["taifa1"]
ALT = int(BU.ALT)
lt = row["lifetime_yr"]
c1, c3, c10, c03 = dt["cases"]["k*"], dt["cases"]["3 k*"], dt["cases"]["10 k*"], dt["cases"]["0.3 k*"]
pred = {p["mass_kg"]: p for p in tv["predictions"]}
err = {m: pred[m]["days"] / tv["actual_days"] - 1 for m in pred}
vol = lk["xband_volume_gbit_per_day"]
xr = {r["el"]: r for r in lk["xband"]}; ur = {r["el"]: r for r in lk["uhf_down"]}
ms = row["stations"]
e = N["energy"]["body_mounted_only"]
n_ok = sum(1 for r in N["req"] if r[4])
t575 = [x for x in tr if x["alt_km"] == 575][0]
t425 = [x for x in tr if x["alt_km"] == 425][0]
t600 = [x for x in tr if x["alt_km"] == 600][0]
_z = np.load(os.path.join(HERE, "..", "data", "energy_sim_body_mounted_only.npz"))
_xb, _ecl, _st = _z["xb"].astype(bool), _z["ecl"].astype(bool), _z["strip"].astype(bool)
dark_share = (_xb & _ecl).sum() / _xb.sum()
_d = np.diff(_st.astype(int)); _s0 = np.where(_d == 1)[0]; _s1 = np.where(_d == -1)[0]
n_cross = len(_s0); cross_mean = (_s1 - _s0).mean() * 10 / 60; cross_max = (_s1 - _s0).max() * 10 / 60


def tbl(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def life(x, k):
    v = x["lifetime_yr"][k]
    return v if isinstance(v, str) else f"{v:.1f}"


md = []
A = md.append

A(f"""# Kenyan Earth-Observation CubeSat: Mission Design

**Project report**

| | |
|---|---|
| Author | Victor Kagai |
| Date | December 2026 |
| Revision | 1.0 |
| Type | Independent study. Generic spacecraft, not affiliated with the Kenya Space Agency or any operator. |
| Deliverables | Python analysis tools, Excel design workbook with live formulas, formal PDF report, seven figures |

---

## Contents

1. What this project is
2. Why this project, and why Kenya
3. The mission in one page
4. Requirements
5. How the analysis is built
6. Checking the tools before trusting them
7. Orbit design
8. Orbital lifetime, and the test on Taifa-1
9. Ground stations and radio links
10. Data budget
11. Power budget
12. Mass budget
13. Detumbling after deployment
14. Compliance
15. Mistakes I made and caught
16. Limitations
17. What I would do next
18. What I learned
19. Files in this repository
20. How to rerun everything
21. References

---

## 1. What this project is

This is the mission design for a small Earth-observation satellite for Kenya: a 3U CubeSat, about the size of a loaf of bread, that
takes 4-band multispectral pictures of Kenyan farmland, rangelands and flood plains. "Mission design" means the work a satellite team does
before any hardware is bought: choosing the orbit, checking that the satellite will stay up long enough (and come down soon enough),
working out when it can talk to the ground, and proving that power, radio links, data storage and mass all close with margin.

The project produces:

- **Python tools** that propagate the orbit with SGP4, compute ground-station passes, target revisits, eclipse, orbital decay with the
  NRLMSIS 2.1 atmosphere and real solar-activity data, a 60-day battery simulation, link budgets with adaptive data rate, and a
  Monte Carlo simulation of B-dot detumbling.
- **An Excel workbook** (`workbook/CubeSat_Mission_Design.xlsx`) where every budget is a live formula, the altitude can be changed, and an
  11-line requirements sheet shows Comply / Non-comply.
- **A formal report** (`report/Kagai_2026_CubeSat_Mission_Design.pdf`).
- **This document**, which explains every decision, the numbers behind it, the mistakes I made on the way, and what I would do next.

The headline result: a **{ALT} km sun-synchronous orbit with a 10:30 descending node** meets **{n_ok} of {len(N['req'])}** requirements,
and the lifetime model behind that choice was **tested against the real decay of Taifa-1**, Kenya's first operational Earth-observation
satellite.

## 2. Why this project, and why Kenya

My CV so far is UAVs, guidance and control, and aircraft maintenance planning. Space was missing, even though aerospace engineering covers
both. I wanted a space project that:

1. could be done properly on a laptop, with no hardware;
2. used real data and could be checked against something that actually happened, rather than only against my own assumptions;
3. connected to Kenya, where I study and where the space sector is small but growing.

Kenya has flown two satellites. **1KUNS-PF**, a 1U CubeSat built at the University of Nairobi, was deployed from the International Space
Station in 2018. **Taifa-1**, a 3U Earth-observation CubeSat designed by Kenyan engineers and built by EnduroSat, launched on SpaceX
Transporter-7 on 15 April 2023 and re-entered on 24 April 2025 (CelesTrak satellite catalogue, NORAD 56208). Taifa-1's short life, just
over two years, happened while the Sun was near the peak of solar cycle 25. That made it a natural test case: if my lifetime model could
predict Taifa-1's re-entry from its early orbit, I could trust it more for a new design.

Earth observation fits Kenya's needs. Most farming is rain-fed, the northern and eastern drylands suffer drought, and the Tana River and
Lake Victoria basin flood in heavy long rains. Free satellites like Sentinel-2 already image Kenya at 10 m, so a national CubeSat has to
add something: finer resolution, tasking on the sites Kenyan users choose, and data and skills held in the country.

## 3. The mission in one page

{tbl(["Item", "Design"], [
    ["Spacecraft", "3U CubeSat, {:.2f} kg with 10 % margin".format(N['mass_total'])],
    ["Payload", f"4-band (blue, green, red, near-infrared) imager, 5.5 um pixels, 0.58 m focal length, 4096-pixel line"],
    ["Orbit", f"{ALT} km circular, sun-synchronous, {sso_inclination(ALT):.2f} deg inclination, 10:30 descending node, period {period_min(ALT):.1f} min"],
    ["Resolution", f"{N['gsd']:.2f} m ground sample distance at nadir, {N['swath']:.1f} km swath"],
    ["Imaging", f"Ten target sites with +/-{OT.OFF_NADIR_MAX:.0f} deg off-nadir pointing; nadir strips whenever the track crosses Kenya in daylight"],
    ["Revisit", f"Mean {row['mean_revisit_d']:.1f} days, worst gap {row['worst_gap_d']:.0f} days"],
    ["Ground stations", "Nairobi (UHF commands and housekeeping); Malindi, Luigi Broglio Space Centre (X-band images)"],
    ["Downlink", f"X-band 8.2 GHz, 2 W, adaptive 10/25/50/100 Mbps: {N['cap']:.1f} Gbit/day"],
    ["Power", f"Body-mounted GaAs panels; {N['gen_sun']:.1f} W sunlit at end of life; {N['p_margin']*100:.0f} % margin; 46 Wh battery"],
    ["Life", f"{lt['light_tumbling']:.1f} to {lt['heavy_lowdrag']:.1f} years from a June 2027 launch (3-year mission, then natural re-entry)"],
    ["Detumbling", f"B-dot at 3 x the reference gain: 10 deg/s to 0.5 deg/s in {c3['max_h']:.1f} h worst case"],
])}

![Ground tracks](figures/fig1_groundtrack.png)

*Figure 1. Three days of ground tracks at {ALT} km. The dashed circles show where each ground station can see the satellite above 10 deg elevation.*

## 4. Requirements

I wrote the requirements before choosing the design, so the design could fail them. Each requirement has a number, a threshold, and a
place in the workbook where it is checked by formula.

{tbl(["ID", "Requirement", "Threshold", "Why this threshold"], [
    ["MR-01", "Worst revisit gap to every target", "<= 14 days", "Crop condition changes over two to three weeks in the growing season; a fortnight is the slowest useful look."],
    ["MR-02", "Ground sample distance at nadir", "<= 5 m", "Must beat Sentinel-2's free 10 m data by a clear margin to justify the mission; 5 m resolves smallholder fields (often under 1 ha)."],
    ["MR-03", "Orbital life, short bound", ">= 3 years", "Three years covers several growing seasons and is a typical CubeSat design life."],
    ["MR-04", "Re-entry, long bound", "<= 8 years", "3-year mission plus the 5-year post-mission disposal rule (US FCC, 2022), now the expected norm."],
    ["MR-05", "Launch mass with margin", "<= 6.00 kg", "3U limit in the CubeSat Design Specification Rev. 14.1."],
    ["MR-06", "Power margin at end of life", ">= 20 %", "Common margin for a design at this stage."],
    ["MR-07", "Battery depth of discharge", "<= 20 %", "Keeps Li-ion cells healthy for more than 15,000 charge cycles (about 3 years in LEO)."],
    ["MR-08", "X-band margin at 10 deg", ">= 3 dB", "Standard minimum margin for a downlink."],
    ["MR-09", "UHF margin at 10 deg", ">= 3 dB", "Commanding must work across the whole pass."],
    ["MR-10", "Downlink capacity / demand", ">= 1.5", "Everything collected over Kenya must come down, with room for retransmissions and bad passes."],
    ["MR-11", "Detumble from 10 deg/s", "<= 4.7 h", "Three orbits: the satellite must be stable before its batteries run down on deployment day."],
])}

## 5. How the analysis is built

Everything runs in Python on a laptop. The main pieces:

{tbl(["File", "What it does"], [
    ["`tools/common.py`", "Constants, time and frame conversions (GMST), Sun position, building an SGP4 satellite for a given altitude and local time, eclipse test"],
    ["`tools/orbit_trade.py`", "Propagates nine altitudes for 60 days at 10 s steps; computes revisit, contacts, eclipse; calls the lifetime model"],
    ["`tools/lifetime.py`", "Orbit-averaged drag decay with NRLMSIS 2.1 and observed or forecast solar activity; Taifa-1 test; fitting the drag parameter"],
    ["`tools/validate.py`", "Checks against closed-form results and Taifa-1"],
    ["`tools/budgets.py`", "Mass and power parameters (one source of truth for the workbook) and a 60-day battery simulation"],
    ["`tools/links.py`", "Link budgets at any elevation and daily data volume with adaptive coding and modulation"],
    ["`tools/detumble.py`", "Rigid-body B-dot simulation, 40 tip-off cases per gain, vectorised RK4"],
    ["`tools/build_workbook.py`", "Writes the Excel workbook with formulas"],
    ["`tools/build_figures.py`, `build_report.py`, `report_to_pdf.py`, `build_project_report.py`", "Figures, Word report, PDF, this document"],
])}

**Orbit propagation.** I used SGP4, the propagator behind the public two-line element sets, through the `sgp4` Python package. For each
candidate orbit I build the satellite directly with `sgp4init`: altitude sets the mean motion, the sun-synchronous condition sets the
inclination, and the right ascension of the node is chosen so the descending node crosses at 10:30 local time on the start date (1 June 2027).

**Frames.** SGP4 gives positions in the TEME frame. I treat that as inertial and rotate to Earth-fixed coordinates with Greenwich mean
sidereal time. This ignores precession and nutation (under half a degree of longitude in 2027), which does not matter for counting passes.

**Sun.** The Astronomical Almanac's low-precision formula, good to about 0.01 deg, gives the Sun direction for eclipse, for checking the
target is lit, and for placing the orbit plane.

**Atmosphere and solar activity.** Density comes from NRLMSIS 2.1 through `pymsis`, averaged over 12 points around each orbit so the
day-side bulge is sampled at the right local times. The model needs daily F10.7 solar flux, its 81-day average, and the Ap geomagnetic
index. I used:

- observed (and CelesTrak-interpolated) values from CelesTrak's `SW-All.csv` up to the last observed day;
- NOAA's predicted solar cycle (monthly F10.7) from there to December 2030, with Ap = 12;
- after 2030, the observed 81-day F10.7 of eleven years earlier, which replays cycle 25 as cycle 26.

**Lifetime.** For a near-circular orbit the orbit-averaged decay is da/dt = -B rho sqrt(mu a), where B = C_D A / m is the ballistic
coefficient. The step size adapts so altitude falls by at most 0.5 km per step, and re-entry is declared at 120 km.

## 6. Checking the tools before trusting them

I did not want to build budgets on a simulation I had not tested. Three independent checks:

**6.1 The orbit is really sun-synchronous.** Propagated for a year, the descending node's local time stays between
{min(x[1] for x in val['sso']):.2f} h and {max(x[1] for x in val['sso']):.2f} h. The wander of about +/-10 minutes is the equation of time: my
node follows the *mean* Sun, and the true Sun runs up to 16 minutes ahead of or behind it during the year. So the drift is the expected
physics, not an error.

**6.2 Eclipse matches the textbook formula.** For a circular orbit, the fraction of each orbit in Earth's shadow is
f = acos( sqrt(h^2 + 2Rh) / ((R+h) cos beta) ) / pi, where beta is the angle between the Sun and the orbit plane.

{tbl(["Month", "Beta (deg)", "Simulated", "Formula", "Difference"], [
    [e_["month"] + 1, f"{e_['beta_deg']:.1f}", f"{e_['sim']*100:.2f} %", f"{e_['analytic']*100:.2f} %", f"{(e_['sim']-e_['analytic'])*100:+.2f} pp"] for e_ in val["eclipse"]])}

**6.3 Pass geometry.** The slant range at 10 deg elevation is {val['pass_geometry']['slant_range_km_analytic']:.0f} km by formula, and the longest
possible (overhead) pass is {val['pass_geometry']['max_pass_min_analytic']:.1f} min. No simulated pass is longer.

**6.4 Lifetime against Taifa-1.** This is the important one, and it gets its own section (8).

## 7. Orbit design

### 7.1 Sun-synchronous, 10:30

A sun-synchronous orbit turns its plane 0.9856 deg per day, the same rate as the Earth goes round the Sun, so the satellite passes over
each place at the same local time. Images from different weeks then have the same lighting and can be compared, which is the whole point
of monitoring crops. Earth's equatorial bulge (the J2 term) makes the plane turn; the inclination is chosen so the rate is exactly right:

cos i = -(2 omega_sun a^2 / (3 J2 R^2 n)) (1 - e^2)^2

At {ALT} km this gives **{sso_inclination(ALT):.2f} deg**, which is also the inclination Taifa-1 flew at. The 10:30 descending node is the standard
slot for optical Earth observation. In the tropics, clouds build through the day as the ground heats, so morning passes see less cloud,
and at 10:30 the Sun is high enough for good contrast.

### 7.2 Altitude trade

I propagated nine altitudes from 400 to 600 km for 60 days each, at 10-second steps. A target counts as "accessed" when the satellite is
above its horizon, within +/-{OT.OFF_NADIR_MAX:.0f} deg of nadir (the reaction wheels can slew that far), and the Sun is at least
{OT.SUN_EL_MIN:.0f} deg up at the target. A ground-station contact is any time the satellite is at least {OT.GS_EL_MIN:.0f} deg above the horizon.

{tbl(["Alt (km)", "Incl (deg)", "GSD (m)", "Swath (km)", "Mean revisit (d)", "Worst gap (d)", "Malindi (min/d)", "Nairobi (min/d)", "Max eclipse", "Life 3 kg", "Life fitted", "Life 5 kg"],
     [[x["alt_km"], f"{x['inc_deg']:.2f}", f"{x['gsd_m']:.2f}", f"{x['swath_km']:.1f}", f"{x['mean_revisit_d']:.1f}", f"{x['worst_gap_d']:.0f}",
       f"{x['stations']['Malindi']['contact_min_per_day']:.1f}", f"{x['stations']['Nairobi']['contact_min_per_day']:.1f}", f"{x['eclipse_frac_max']*100:.1f} %",
       life(x, "light_tumbling"), life(x, "taifa1_fit"), life(x, "heavy_lowdrag")] for x in tr])}

![Orbit trade](figures/fig2_orbit_trade.png)

*Figure 2. Altitude trade. Lifetimes are in years from a June 2027 launch; the dashed lines are the 3-year mission and the 8-year disposal limit.*

What the trade shows:

- **Revisit is almost flat with altitude, and not smooth.** Higher orbits see a slightly wider area, but the pattern is set by how the
  ground track repeats. At 575 km the track nearly repeats every few days, so the mean revisit looks best ({t575['mean_revisit_d']:.1f} days) while
  some targets wait {t575['worst_gap_d']:.0f} days. I use the worst gap as the requirement because it is what a user waiting for an image feels.
- **Resolution and contact time trade gently.** Going from 425 to 600 km costs {t600['gsd_m']-t425['gsd_m']:.1f} m of resolution and gains
  {t600['stations']['Malindi']['contact_min_per_day']-t425['stations']['Malindi']['contact_min_per_day']:.1f} minutes of Malindi contact a day.
- **Lifetime decides.** The short bound (light, tumbling) must last 3 years and the long bound (heavy, low-drag) must come down within 8.
  Lifetime grows very fast with altitude because density falls roughly exponentially. **Only {ALT} km satisfies both.**

### 7.3 The decision

**{ALT} km.** It meets both lifetime limits, gives a worst revisit gap of {row['worst_gap_d']:.0f} days (requirement 14) and {N['gsd']:.2f} m resolution
(requirement 5). Going lower would improve resolution but break the 3-year life for a light satellite; going higher would break the
disposal rule for a heavy one.

## 8. Orbital lifetime, and the test on Taifa-1

### 8.1 Why lifetime is hard

Drag depends on air density, and at 400-600 km the density depends mostly on the Sun. Extreme-ultraviolet light heats the thermosphere,
which expands; density at 500 km can be ten times higher at solar maximum than at minimum. So lifetime depends on the satellite's
ballistic coefficient (which depends on its mass, shape and attitude) and on solar activity years ahead. Both are uncertain. A lifetime
model that has never been checked against a real satellite is a guess.

### 8.2 The test

Taifa-1 (NORAD 56208) started in a 489 x 506 km orbit at 97.4 deg after launch on 15 April 2023. CelesTrak's catalogue gives its re-entry
as **24 April 2025, 740 days later**. (Another tracking site gives 28 April; I use CelesTrak.) Its mass is not published, so I ran four masses
from 3.0 to 4.5 kg, all with a tumbling 3U drag area and C_D = 2.2, and **tuned nothing**.

The tumbling area: for any convex body tumbling randomly, the average area facing the flow is a quarter of its surface area. A 3U is
10 x 10 x 34 cm, so its surface is 0.156 m^2 and its mean projected area 0.039 m^2.

{tbl(["Assumed mass", "B (m^2/kg)", "Predicted re-entry", "Predicted life", "Error"],
     [[f"{p['mass_kg']:.1f} kg", f"{p['B']:.4f}", p["reentry"], f"{p['days']} days", f"{err[p['mass_kg']]*100:+.0f} %"] for p in tv["predictions"]]
     + [["**Actual**", "", "**24 Apr 2025**", "**740 days**", ""]])}

![Taifa-1 validation](figures/fig3_taifa1_validation.png)

*Figure 3. Taifa-1 decay predicted from its early orbit, with observed solar activity below. The model knew nothing about the real re-entry date.*

### 8.3 What the test says

- **The model is biased short.** Every untuned run re-enters early, by {-err[4.5]*100:.0f} % (4.5 kg) to {-err[3.0]*100:.0f} % (3.0 kg).
- **The shape is right.** All curves show the slow decline through 2023, the sharp acceleration as cycle 25 peaked in late 2024 (F10.7
  81-day average above 220), and the final plunge. The model responds to solar activity the way the real satellite did.
- **The fitted value is physically reasonable.** The single ballistic coefficient that reproduces the real date is
  **B = {tv['B_fit']:.4f} m^2/kg**, which is a {tv['equiv_mass_tumbling_kg']:.1f} kg tumbling 3U. A 3U with a camera can easily weigh close to 5 kg, and a
  satellite with attitude control does not tumble randomly: if it flies end-on to the flow for part of the time, its effective area is
  smaller. Either explains the difference.

Errors of 10-30 % are normal in lifetime prediction; space agencies quote uncertainty bands, not single dates. So I did not pick one
number. I carried three cases through the whole design:

{tbl(["Case", "B (m^2/kg)", "Meaning"], [
    ["Short bound", f"{LT.ballistic(LT.CD, LT.A_3U_TUMBLE, 3.0):.4f}", "3 kg, tumbling: the fastest plausible decay"],
    ["Fitted to Taifa-1", f"{tv['B_fit']:.4f}", "What a real Kenyan 3U actually did"],
    ["Long bound", f"{LT.ballistic(LT.CD, 0.025, 5.0):.4f}", "5 kg, flying low-drag (0.025 m^2): the slowest plausible decay"],
])}

### 8.4 Design lifetime

![Design lifetime](figures/fig4_design_lifetime.png)

*Figure 4. Decay from {ALT} km for a June 2027 launch, for the three drag cases.*

From {ALT} km the satellite lasts **{lt['light_tumbling']:.1f} years** (short bound), **{lt['taifa1_fit']:.1f} years** (fitted) and **{lt['heavy_lowdrag']:.1f} years**
(long bound). All are between the 3-year mission and the 8-year disposal limit.

Taifa-1 lasted only two years from about 500 km, and my design lasts 4-7 years from 475 km. That looks contradictory, but it is the solar
cycle: Taifa-1 flew into the cycle-25 maximum, while a June 2027 launch flies into the declining phase and the 2030 minimum. **Launch date
is a design input.** The same satellite launched near the next maximum (around 2035) would come down much sooner, so the altitude must be
rechecked once a launch slot is known.

## 9. Ground stations and radio links

### 9.1 Stations and contact time

- **Nairobi**: UHF (437 MHz) for commands and housekeeping. Cheap, a crossed Yagi antenna, and near where the operators would work.
- **Malindi** (Luigi Broglio Space Centre, on the coast north of Mombasa): X-band dish for images. The centre is operated by the Italian
  Space Agency under an agreement with Kenya. I assume a Kenyan mission could use it; that would need to be negotiated.

At {ALT} km: Malindi {ms['Malindi']['contact_min_per_day']:.1f} min/day ({ms['Malindi']['passes_per_day']:.1f} passes, mean {ms['Malindi']['mean_pass_min']:.1f} min); Nairobi
{ms['Nairobi']['contact_min_per_day']:.1f} min/day ({ms['Nairobi']['passes_per_day']:.1f} passes). Near the equator a polar orbit gives two groups of passes a day, one around
10:30 and one around 22:30; a station in Norway would see the satellite on most orbits. This is the main ground-segment limitation of an
equatorial country, and it is why the link has to be efficient.

### 9.2 Link budgets

{tbl(["Item", "X-band (Malindi)", "UHF (Nairobi)"], [
    ["Frequency", "8.2 GHz (Earth-exploration-satellite band, 8025-8400 MHz)", "437 MHz (amateur-satellite band)"],
    ["Transmitter", f"{BU.LINKS['xband']['p_w']:.0f} W RF into a {BU.LINKS['xband']['g_tx_dbi']:.0f} dBi patch", f"{BU.LINKS['uhf_down']['p_w']:.0f} W RF into a dipole"],
    ["EIRP", f"{xr[10]['eirp']:.1f} dBW", f"{ur[10]['eirp']:.1f} dBW"],
    ["Free-space loss at 10 deg ({:.0f} km)".format(N['range10']), f"{xr[10]['fspl']:.1f} dB", f"{ur[10]['fspl']:.1f} dB"],
    ["Polarisation + pointing + atmosphere", f"{BU.LINKS['xband']['l_pol_db']+BU.LINKS['xband']['l_point_db']+BU.LINKS['xband']['l_atm_db']:.1f} dB (3 dB for tropical rain)", f"{BU.LINKS['uhf_down']['l_pol_db']+BU.LINKS['uhf_down']['l_point_db']+BU.LINKS['uhf_down']['l_atm_db']:.1f} dB"],
    ["Receive G/T", f"{xr[10]['gt']:.1f} dB/K (3.7 m dish, 200 K)", f"{ur[10]['gt']:.1f} dB/K (14 dBi Yagi, 1000 K urban noise)"],
    ["C/N0 at 10 deg", f"{xr[10]['cn0']:.1f} dBHz", f"{ur[10]['cn0']:.1f} dBHz"],
    ["Rate", "50 Mbps", "9.6 kbps"],
    ["Required Eb/N0 + implementation loss", f"{BU.LINKS['xband']['ebn0_req_db']+BU.LINKS['xband']['impl_db']:.1f} dB", f"{BU.LINKS['uhf_down']['ebn0_req_db']+BU.LINKS['uhf_down']['impl_db']:.1f} dB"],
    ["**Margin at 10 / 30 / 90 deg**", f"**{xr[10]['margin']:.1f} / {xr[30]['margin']:.1f} / {xr[90]['margin']:.1f} dB**", f"**{ur[10]['margin']:.1f} / {ur[30]['margin']:.1f} / {ur[90]['margin']:.1f} dB**"],
])}

The UHF link closes everywhere. **The X-band link at a fixed 50 Mbps does not close at the horizon.** That matters more than it sounds,
because a satellite spends most of each pass at low elevation, where it is far away.

### 9.3 Adaptive coding and modulation

Instead of one rate, the radio steps between 10, 25, 50 and 100 Mbps and uses the fastest one that keeps 3 dB margin at the current
range. This is what DVB-S2 ACM does on real Earth-observation satellites.

{tbl(["Rate", "Needs elevation above", "Share of pass time"],
     [[f"{r_} Mbps", f"{N['acm_min_el'][r_]:.0f} deg", f"{vol['acm_time_share'][f'{r_}M']*100:.0f} %"] for r_ in (10, 25, 50, 100)])}

{tbl(["Scheme", "Daily volume at Malindi (Gbit)"], [["Fixed 10 Mbps", f"{vol['fixed_10M']:.1f}"], ["Fixed 25 Mbps", f"{vol['fixed_25M']:.1f}"],
     ["Fixed 50 Mbps", f"{vol['fixed_50M']:.1f}"], ["Fixed 100 Mbps", f"{vol['fixed_100M']:.1f}"], ["**Adaptive**", f"**{vol['acm']:.1f}**"]])}

![Link margin](figures/fig6_link_margin.png)

*Figure 6. Link margin against elevation for each rate step.*

Adaptive rate brings down **{vol['acm']:.1f} Gbit/day, about twice the best fixed rate**. Interesting detail: a fixed 25 Mbps beats a fixed
50 Mbps, because 50 Mbps only works for the short high-elevation middle of each pass.

## 10. Data budget

A scene is 4096 x 4096 pixels x 4 bands x 12 bits, compressed losslessly 2:1 = **{N['scene']:.0f} Mbit**, covering {N['swath']:.1f} km square. While
strip imaging, the camera produces {N['strip_rate']:.0f} Mbit/s (ground speed {BU.ground_speed_kms():.2f} km/s divided by {N['gsd']:.2f} m per line).

{tbl(["Item", "Value"], [
    ["Strip imaging over Kenya in daylight", f"{e['strip_min_per_day']:.2f} min/day"],
    ["Strip data", f"{N['strip_gb']:.1f} Gbit/day"],
    ["Target accesses", f"{N['acc']:.2f} per day, {BU.SCENES_PER_ACCESS} scenes each"],
    ["Target data", f"{N['tgt_gb']:.1f} Gbit/day"],
    ["**Total demand (Kenya)**", f"**{N['dem']:.1f} Gbit/day**"],
    ["**Capacity**", f"**{N['cap']:.1f} Gbit/day = {N['ratio']:.1f} x demand**"],
    ["Regional growth case (strip area x 6)", f"{N['dem_reg']:.1f} Gbit/day = capacity / demand of {N['ratio_reg']:.2f}"],
    ["On-board storage", f"{BU.STORAGE_GB} GB = {N['storage_days']:.0f} days of demand"],
])}

The surprise for me was how little a single satellite actually sees of one country. The ground tracks are about 2,600 km apart at the
equator, and Kenya is about 800 km wide. In 60 days the satellite crossed Kenya in daylight {n_cross} times, about once every
{60/n_cross:.1f} days, for {cross_mean:.1f} minutes on average and {cross_max:.1f} minutes at most. The link
is therefore far bigger than Kenya alone needs. I kept it because it is the honest answer to "what if the customer base grows": the same
satellite could image the wider East African region and still fit through one station.

## 11. Power budget

### 11.1 Orbit-average balance

{tbl(["Load", "Power (W)", "Duty", "Average (W)"],
     [[n, f"{w:.2f}", f"{N['duty'][m]*100:.1f} %", f"{w*N['duty'][m]:.2f}"] for n, w, m in BU.LOADS] + [["**Total**", "", "", f"**{N['load']:.2f}**"]])}

Generation: triple-junction GaAs at {BU.CELL_EFF*100:.1f} %, {BU.PACKING*100:.0f} % packing, losses for pointing ({(1-BU.COS_LOSS)*100:.0f} %), temperature
({(1-BU.TEMP_LOSS)*100:.0f} %), three years of degradation ({(1-BU.DEGRADATION_EOL)*100:.0f} %) and conversion ({(1-BU.PATH_EFF)*100:.0f} %). One sun-pointed 3U face gives
**{N['gen_sun']:.2f} W** in sunlight at end of life, and **{N['gen_avg']:.2f} W** averaged over an orbit with {row['eclipse_frac_max']*100:.1f} % eclipse.

**Margin: {N['p_margin']*100:.0f} %** (requirement 20 %).

### 11.2 Battery, simulated

Averages can hide a bad orbit, so I also ran a battery simulation for 60 days at 10 s steps with the real eclipse times, real imaging
windows and real passes. While imaging or downlinking, the panels are assumed to be turned half away from the Sun.

![Energy balance](figures/fig5_energy_balance.png)

*Figure 5. Battery charge around the deepest discharge in 60 days.*

The deepest discharge is **{N['dod_sim']*100:.1f} %**, well inside the 20 % limit. A hand calculation (the full eclipse plus a whole 7-minute
X-band pass in shadow) gives {N['dod_hand']*100:.1f} %, which is consistent and slightly conservative.

The worst moment is an X-band pass **at night**. The descending pass over Kenya is at 10:30, so the ascending pass is at 22:30, in eclipse.
In the simulation {dark_share*100:.0f} % of all Malindi contact time is in eclipse. I had not expected that before the simulation showed it.

### 11.3 Deployable wings: a trade I expected to go the other way

I started with two deployable solar wings because most imaging CubeSats have them. The simulation showed the satellite does not need
them: body-mounted panels give {N['p_margin']*100:.0f} % margin, and wings would give {N['p_margin_wings']*100:.0f} %. Wings cost a deployment mechanism (a common
CubeSat failure), about 0.15 kg net, more drag (which shortens life), and money. **I removed them.** They come back only if the mission
grows to regional imaging.

## 12. Mass budget

{tbl(["Item", "Subsystem", "Mass (kg)"], [[n, s_, f"{m:.2f}"] for n, s_, m in BU.MASS]
     + [["**Current best estimate**", "", f"**{N['mass_cbe']:.2f}**"], ["**With 10 % margin**", "", f"**{N['mass_total']:.2f}**"], ["3U limit", "", "6.00"]])}

The masses are typical of commercial CubeSat parts, not one supplier's datasheets. The camera is the biggest item, as it is on most
imaging CubeSats.

## 13. Detumbling after deployment

### 13.1 The problem

A CubeSat leaves its deployer spinning, up to about 10 deg/s. It cannot point its panels or camera until it stops, and its battery is
running down meanwhile. The usual answer is **B-dot control**: measure the Earth's magnetic field in the body frame with a magnetometer.
If the satellite spins, the field appears to rotate. Drive the magnetorquer coils with a magnetic moment opposite to that rotation, and
the resulting torque removes spin energy. It needs no knowledge of attitude, which is why it is used straight after deployment.

### 13.2 Control law and gain

m = -(k / |B|) d(B/|B|)/dt, with each axis limited to {DTM.M_MAX} A m^2.

Avanzini and Giulietti (2012) derived a reference gain k* = 2 n (1 + sin xi) J_min, where n is the orbital rate, xi the inclination of the
orbit to the geomagnetic equator and J_min the smallest moment of inertia. For a 4 kg 3U at {ALT} km, **k* = {dt['k_ref']:.2e} N m s**.

### 13.3 Simulation

- Rigid-body dynamics (Euler's equations and quaternions), fourth-order Runge-Kutta at 1 s.
- Tilted-dipole geomagnetic field (pole near 80.8 N, 72.6 W) along the real SGP4 orbit; gravity-gradient torque.
- Magnetometer noise {DTM.MAG_NOISE_T*1e9:.0f} nT per axis; coils on {DTM.DUTY*100:.0f} % of each 1 s cycle (off while measuring).
- **40 random tip-off directions** at 10 deg/s per gain, all run at once as arrays.
- "Detumbled" = body rate below 0.5 deg/s and staying there.

{tbl(["Gain", "Median (h)", "Worst (h)", "Not done in 8 h", "Coils saturated, 1st orbit", "Final rate (deg/s)"],
     [[k_, (f"{v['median_h']:.2f}" if v['median_h'] < 99 else "> 8"), (f"{v['max_h']:.2f}" if v['max_h'] < 99 else "> 8"), f"{v['not_done']} of {v['n_runs']}",
       f"{v['sat_frac_first_orbit']*100:.1f} %", f"{v['final_rate_med']:.2f}"] for k_, v in dt["cases"].items()])}

![Detumble](figures/fig7_detumble.png)

*Figure 7. Left: body rate for 40 tip-off cases at k*. Right: worst-case time for each gain.*

### 13.4 Reading the results

- **0.3 k* is too weak:** {c03['not_done']} of 40 cases are still spinning after 8 hours.
- **k* works** (worst {c1['max_h']:.1f} h, about two orbits) but leaves the coils mostly idle: the reference gain is derived for an
  unsaturated, linear system, and these coils are strong for a 4 kg satellite.
- **3 k* halves the worst case to {c3['max_h']:.1f} h** with the coils saturated only {c3['sat_frac_first_orbit']*100:.1f} % of the first orbit.
- **10 k* is barely faster ({c10['max_h']:.1f} h)** and saturates more. It also leaves a higher residual rate ({c10['final_rate_med']:.2f} deg/s against
  {c3['final_rate_med']:.2f}), because a high gain amplifies magnetometer noise.
- Every case settles at about 0.1-0.2 deg/s, roughly twice the orbital rate. That is the known end state of B-dot (the field itself
  rotates twice per orbit in a polar orbit), so the simulation reproduces the textbook behaviour.

**3 k* is selected.**

## 14. Compliance

{tbl(["ID", "Requirement", "Threshold", "Achieved", "Status"], [[r[0], r[1], r[2], r[3], "Comply" if r[4] else "**Non-comply**"] for r in N["req"]])}

**{n_ok} of {len(N['req'])} comply.** The workbook recomputes all of these when an input changes; for example, setting the altitude to 450 km in
`2_Orbit_Trade` turns MR-03 to Non-comply.

## 15. Mistakes I made and caught

I am including these because finding them was a large part of the work, and because each one changed a number.

1. **Targets on the far side of the Earth.** My first revisit result was 0.26 days, four images a day of every target. That is impossible
   for one satellite, so I looked. The off-nadir test only checked the angle between "straight down" and "towards the target", and a
   target on the opposite side of the planet is also almost straight down. I added a check that the satellite is above the target's
   horizon. Revisit became about 7 days, which is realistic.
2. **The B-dot gain was a billion times too small.** The reference gain is defined for the law that uses the *direction* of the field
   (unit vector). I had first written the law with the raw field in tesla, so the commanded moment was about 1e-10 A m^2 and nothing
   happened. Switching to the normalised law fixed it.
3. **Missing space-weather days.** About 60 days in the CelesTrak file are flagged "interpolated" rather than "observed". My loader
   skipped them, and on those days the model silently fell back to the 11-year replay. I now accept interpolated values; Taifa-1's
   predictions moved by up to 3 days.
4. **I assumed deployable wings.** The simulation said they were not needed (section 11.3).
5. **A fixed-rate X-band link.** My first link budget at 50 Mbps looked fine at 30 deg, but it fails at the 10 deg mask. Checking the whole
   pass led to adaptive rate, which doubled the data.
6. **Naming a file `numbers.py`.** It hides Python's own `numbers` module, which numpy needs. Renamed.

## 16. Limitations

- **Generic hardware.** Masses, powers and efficiencies are typical values, not from a specific supplier.
- **Taifa-1's starting orbit** comes from a secondary tracking site, and its mass and attitude history are not public. The test checks the
  method; it is not an exact calibration.
- **Solar activity after 2030** is a replay of cycle 25. The real strength of cycle 26 is the biggest single uncertainty in lifetime.
- **Clouds are ignored.** Revisit is geometric. Western Kenya is cloudy in the long rains, so usable-image revisit will be worse.
- **Rain loss** at X-band is a flat 3 dB allowance, not an ITU-R P.618 calculation for Malindi.
- **Licensing:** Malindi access and the ITU frequency filing are assumed, not addressed.
- **Detumbling** uses a tilted dipole, not the full IGRF field, and leaves out aerodynamic and solar-pressure torques (small here).
- **Not analysed:** thermal, radiation dose, structural loads, the fine-pointing controller.
- **Frames:** TEME is treated as inertial and precession/nutation are ignored; fine for this purpose, not for precise pointing.

## 17. What I would do next

1. **Cloud climatology.** Use MODIS cloud-fraction data for each target and month to turn geometric revisit into usable-image revisit.
2. **ITU-R P.618 rain attenuation** for Malindi, replacing the 3 dB allowance.
3. **Launch-date sensitivity.** Rerun the lifetime for launches in 2027-2035 and add a drag-sail option for a launch near solar maximum.
4. **Fine-pointing controller.** Design the reaction-wheel controller that takes over after detumbling, and size the wheels for the
   +/-20 deg imaging slews.
5. **Full IGRF field** in the detumble simulation.

## 18. What I learned

- **Test the model on something real before trusting it.** The Taifa-1 test showed a 10-30 % bias I would never have found by checking my
  own code against itself.
- **Look at the worst case, not the mean.** Mean revisit, mean power and fixed-rate links all looked fine until I checked worst gaps,
  the deepest discharge and the horizon.
- **The orbit is chosen by rules, not by the camera.** I expected image resolution to drive altitude. It was the debris rule and solar
  activity.
- **An equatorial country sees a polar orbiter only twice a day.** That one fact shapes the ground segment and makes the link design matter.
- **Simulations find things spreadsheets miss**, like X-band passes at night; and spreadsheets make results checkable by someone else.
  The project needed both.

## 19. Files in this repository

{tbl(["Path", "Contents"], [
    ["`PROJECT_REPORT.md`", "This document"],
    ["`report/Kagai_2026_CubeSat_Mission_Design.pdf`", "Formal report"],
    ["`report/Kagai_2026_CubeSat_Mission_Design.docx`", "Formal report, editable"],
    ["`workbook/CubeSat_Mission_Design.xlsx`", "Requirements, orbit trade, mass, power, link, data, lifetime, detumble, passes"],
    ["`figures/`", "Seven figures used in the reports"],
    ["`tools/`", "Python analysis (see section 5)"],
    ["`data/SW-All.csv`", "CelesTrak space-weather data (downloaded 29 Dec 2026)"],
    ["`data/predicted-solar-cycle.json`", "NOAA SWPC solar-cycle forecast"],
    ["`data/east_africa_ne50m.geojson`", "Natural Earth borders for Kenya and neighbours"],
    ["`data/*.json`", "Results: orbit trade, validation, energy, links, detumble"],
])}

## 20. How to rerun everything

```bash
pip install sgp4 pymsis numpy scipy matplotlib openpyxl python-docx
python tools/run_all.py           # about 15 minutes
python tools/run_all.py --quick   # reuse the orbit-trade and detumble results
```

The PDF step uses headless Google Chrome.

## 21. References

1. Avanzini, G. and Giulietti, F. (2012). Magnetic detumbling of a rigid spacecraft. *Journal of Guidance, Control, and Dynamics*, 35(4), 1326-1334.
2. Cal Poly CubeSat Program (2022). *CubeSat Design Specification*, Rev. 14.1.
3. CelesTrak. Satellite catalogue entry for NORAD 56208 (Taifa-1); space-weather data SW-All.csv. celestrak.org.
4. Emmert, J. T. et al. (2021). NRLMSIS 2.0: A whole-atmosphere empirical model of temperature and neutral species densities. *Earth and Space Science*, 8.
5. King-Hele, D. (1987). *Satellite Orbits in an Atmosphere: Theory and Applications*. Blackie.
6. Natural Earth. 1:50m Admin 0 – Countries. naturalearthdata.com (public domain).
7. NOAA Space Weather Prediction Center. Predicted solar cycle. services.swpc.noaa.gov.
8. US Federal Communications Commission (2022). Second Report and Order on orbital debris mitigation (5-year rule), FCC 22-74.
9. Vallado, D. A., Crawford, P., Hujsak, R. and Kelso, T. S. (2006). Revisiting Spacetrack Report #3. AIAA 2006-6753.
10. Wertz, J. R., Everett, D. F. and Puschell, J. J. (eds.) (2011). *Space Mission Engineering: The New SMAD*. Microcosm Press.
""")

open(OUT, "w").write("\n".join(md))
print("wrote", OUT, len(open(OUT).read().split()), "words")
