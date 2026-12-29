# Kenyan Earth-Observation CubeSat: Mission Design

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

The headline result: a **475 km sun-synchronous orbit with a 10:30 descending node** meets **11 of 11** requirements,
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

| Item | Design |
|---|---|
| Spacecraft | 3U CubeSat, 4.51 kg with 10 % margin |
| Payload | 4-band (blue, green, red, near-infrared) imager, 5.5 um pixels, 0.58 m focal length, 4096-pixel line |
| Orbit | 475 km circular, sun-synchronous, 97.31 deg inclination, 10:30 descending node, period 94.1 min |
| Resolution | 4.50 m ground sample distance at nadir, 18.4 km swath |
| Imaging | Ten target sites with +/-20 deg off-nadir pointing; nadir strips whenever the track crosses Kenya in daylight |
| Revisit | Mean 7.3 days, worst gap 10 days |
| Ground stations | Nairobi (UHF commands and housekeeping); Malindi, Luigi Broglio Space Centre (X-band images) |
| Downlink | X-band 8.2 GHz, 2 W, adaptive 10/25/50/100 Mbps: 21.9 Gbit/day |
| Power | Body-mounted GaAs panels; 7.1 W sunlit at end of life; 44 % margin; 46 Wh battery |
| Life | 4.2 to 7.5 years from a June 2027 launch (3-year mission, then natural re-entry) |
| Detumbling | B-dot at 3 x the reference gain: 10 deg/s to 0.5 deg/s in 1.2 h worst case |

![Ground tracks](figures/fig1_groundtrack.png)

*Figure 1. Three days of ground tracks at 475 km. The dashed circles show where each ground station can see the satellite above 10 deg elevation.*

## 4. Requirements

I wrote the requirements before choosing the design, so the design could fail them. Each requirement has a number, a threshold, and a
place in the workbook where it is checked by formula.

| ID | Requirement | Threshold | Why this threshold |
|---|---|---|---|
| MR-01 | Worst revisit gap to every target | <= 14 days | Crop condition changes over two to three weeks in the growing season; a fortnight is the slowest useful look. |
| MR-02 | Ground sample distance at nadir | <= 5 m | Must beat Sentinel-2's free 10 m data by a clear margin to justify the mission; 5 m resolves smallholder fields (often under 1 ha). |
| MR-03 | Orbital life, short bound | >= 3 years | Three years covers several growing seasons and is a typical CubeSat design life. |
| MR-04 | Re-entry, long bound | <= 8 years | 3-year mission plus the 5-year post-mission disposal rule (US FCC, 2022), now the expected norm. |
| MR-05 | Launch mass with margin | <= 6.00 kg | 3U limit in the CubeSat Design Specification Rev. 14.1. |
| MR-06 | Power margin at end of life | >= 20 % | Common margin for a design at this stage. |
| MR-07 | Battery depth of discharge | <= 20 % | Keeps Li-ion cells healthy for more than 15,000 charge cycles (about 3 years in LEO). |
| MR-08 | X-band margin at 10 deg | >= 3 dB | Standard minimum margin for a downlink. |
| MR-09 | UHF margin at 10 deg | >= 3 dB | Commanding must work across the whole pass. |
| MR-10 | Downlink capacity / demand | >= 1.5 | Everything collected over Kenya must come down, with room for retransmissions and bad passes. |
| MR-11 | Detumble from 10 deg/s | <= 4.7 h | Three orbits: the satellite must be stable before its batteries run down on deployment day. |

## 5. How the analysis is built

Everything runs in Python on a laptop. The main pieces:

| File | What it does |
|---|---|
| `tools/common.py` | Constants, time and frame conversions (GMST), Sun position, building an SGP4 satellite for a given altitude and local time, eclipse test |
| `tools/orbit_trade.py` | Propagates nine altitudes for 60 days at 10 s steps; computes revisit, contacts, eclipse; calls the lifetime model |
| `tools/lifetime.py` | Orbit-averaged drag decay with NRLMSIS 2.1 and observed or forecast solar activity; Taifa-1 test; fitting the drag parameter |
| `tools/validate.py` | Checks against closed-form results and Taifa-1 |
| `tools/budgets.py` | Mass and power parameters (one source of truth for the workbook) and a 60-day battery simulation |
| `tools/links.py` | Link budgets at any elevation and daily data volume with adaptive coding and modulation |
| `tools/detumble.py` | Rigid-body B-dot simulation, 40 tip-off cases per gain, vectorised RK4 |
| `tools/build_workbook.py` | Writes the Excel workbook with formulas |
| `tools/build_figures.py`, `build_report.py`, `report_to_pdf.py`, `build_project_report.py` | Figures, Word report, PDF, this document |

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
10.22 h and 10.72 h. The wander of about +/-10 minutes is the equation of time: my
node follows the *mean* Sun, and the true Sun runs up to 16 minutes ahead of or behind it during the year. So the drift is the expected
physics, not an error.

**6.2 Eclipse matches the textbook formula.** For a circular orbit, the fraction of each orbit in Earth's shadow is
f = acos( sqrt(h^2 + 2Rh) / ((R+h) cos beta) ) / pi, where beta is the angle between the Sun and the orbit plane.

| Month | Beta (deg) | Simulated | Formula | Difference |
|---|---|---|---|---|
| 1 | 17.7 | 37.42 % | 37.45 % | -0.04 pp |
| 4 | 21.7 | 37.13 % | 37.12 % | +0.01 pp |
| 7 | 21.7 | 37.06 % | 37.12 % | -0.05 pp |
| 10 | 27.2 | 36.51 % | 36.51 % | +0.01 pp |

**6.3 Pass geometry.** The slant range at 10 deg elevation is 1633 km by formula, and the longest
possible (overhead) pass is 7.0 min. No simulated pass is longer.

**6.4 Lifetime against Taifa-1.** This is the important one, and it gets its own section (8).

## 7. Orbit design

### 7.1 Sun-synchronous, 10:30

A sun-synchronous orbit turns its plane 0.9856 deg per day, the same rate as the Earth goes round the Sun, so the satellite passes over
each place at the same local time. Images from different weeks then have the same lighting and can be compared, which is the whole point
of monitoring crops. Earth's equatorial bulge (the J2 term) makes the plane turn; the inclination is chosen so the rate is exactly right:

cos i = -(2 omega_sun a^2 / (3 J2 R^2 n)) (1 - e^2)^2

At 475 km this gives **97.31 deg**, which is also the inclination Taifa-1 flew at. The 10:30 descending node is the standard
slot for optical Earth observation. In the tropics, clouds build through the day as the ground heats, so morning passes see less cloud,
and at 10:30 the Sun is high enough for good contrast.

### 7.2 Altitude trade

I propagated nine altitudes from 400 to 600 km for 60 days each, at 10-second steps. A target counts as "accessed" when the satellite is
above its horizon, within +/-20 deg of nadir (the reaction wheels can slew that far), and the Sun is at least
15 deg up at the target. A ground-station contact is any time the satellite is at least 10 deg above the horizon.

| Alt (km) | Incl (deg) | GSD (m) | Swath (km) | Mean revisit (d) | Worst gap (d) | Malindi (min/d) | Nairobi (min/d) | Max eclipse | Life 3 kg | Life fitted | Life 5 kg |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 400 | 97.03 | 3.79 | 15.5 | 8.3 | 11 | 10.4 | 10.3 | 38.5 % | 0.6 | 1.0 | 1.8 |
| 425 | 97.12 | 4.03 | 16.5 | 9.6 | 13 | 11.3 | 11.2 | 38.1 % | 1.1 | 2.0 | 3.8 |
| 450 | 97.21 | 4.27 | 17.5 | 7.8 | 13 | 12.3 | 12.1 | 37.7 % | 2.0 | 4.2 | 6.3 |
| 475 | 97.31 | 4.50 | 18.4 | 7.3 | 10 | 13.1 | 13.0 | 37.5 % | 4.2 | 6.4 | 7.5 |
| 500 | 97.40 | 4.74 | 19.4 | 7.1 | 14 | 14.1 | 14.0 | 37.1 % | 6.3 | 7.5 | 8.6 |
| 525 | 97.50 | 4.98 | 20.4 | 6.7 | 8 | 15.0 | 14.9 | 37.0 % | 7.3 | 8.5 | 11.2 |
| 550 | 97.59 | 5.22 | 21.4 | 5.5 | 20 | 16.1 | 15.8 | 36.4 % | 8.3 | 10.4 | 18.6 |
| 575 | 97.69 | 5.45 | 22.3 | 3.9 | 25 | 16.8 | 17.0 | 36.3 % | 9.5 | 17.1 | 30.6 |
| 600 | 97.79 | 5.69 | 23.3 | 5.7 | 9 | 17.8 | 17.7 | 36.0 % | 14.6 | 28.2 | >40 |

![Orbit trade](figures/fig2_orbit_trade.png)

*Figure 2. Altitude trade. Lifetimes are in years from a June 2027 launch; the dashed lines are the 3-year mission and the 8-year disposal limit.*

What the trade shows:

- **Revisit is almost flat with altitude, and not smooth.** Higher orbits see a slightly wider area, but the pattern is set by how the
  ground track repeats. At 575 km the track nearly repeats every few days, so the mean revisit looks best (3.9 days) while
  some targets wait 25 days. I use the worst gap as the requirement because it is what a user waiting for an image feels.
- **Resolution and contact time trade gently.** Going from 425 to 600 km costs 1.7 m of resolution and gains
  6.5 minutes of Malindi contact a day.
- **Lifetime decides.** The short bound (light, tumbling) must last 3 years and the long bound (heavy, low-drag) must come down within 8.
  Lifetime grows very fast with altitude because density falls roughly exponentially. **Only 475 km satisfies both.**

### 7.3 The decision

**475 km.** It meets both lifetime limits, gives a worst revisit gap of 10 days (requirement 14) and 4.50 m resolution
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

| Assumed mass | B (m^2/kg) | Predicted re-entry | Predicted life | Error |
|---|---|---|---|---|
| 3.0 kg | 0.0286 | 2024-09-15 | 518 days | -30 % |
| 3.5 kg | 0.0245 | 2024-11-04 | 568 days | -23 % |
| 4.0 kg | 0.0215 | 2024-12-27 | 622 days | -16 % |
| 4.5 kg | 0.0191 | 2025-02-26 | 682 days | -8 % |
| **Actual** |  | **24 Apr 2025** | **740 days** |  |

![Taifa-1 validation](figures/fig3_taifa1_validation.png)

*Figure 3. Taifa-1 decay predicted from its early orbit, with observed solar activity below. The model knew nothing about the real re-entry date.*

### 8.3 What the test says

- **The model is biased short.** Every untuned run re-enters early, by 8 % (4.5 kg) to 30 % (3.0 kg).
- **The shape is right.** All curves show the slow decline through 2023, the sharp acceleration as cycle 25 peaked in late 2024 (F10.7
  81-day average above 220), and the final plunge. The model responds to solar activity the way the real satellite did.
- **The fitted value is physically reasonable.** The single ballistic coefficient that reproduces the real date is
  **B = 0.0174 m^2/kg**, which is a 4.9 kg tumbling 3U. A 3U with a camera can easily weigh close to 5 kg, and a
  satellite with attitude control does not tumble randomly: if it flies end-on to the flow for part of the time, its effective area is
  smaller. Either explains the difference.

Errors of 10-30 % are normal in lifetime prediction; space agencies quote uncertainty bands, not single dates. So I did not pick one
number. I carried three cases through the whole design:

| Case | B (m^2/kg) | Meaning |
|---|---|---|
| Short bound | 0.0286 | 3 kg, tumbling: the fastest plausible decay |
| Fitted to Taifa-1 | 0.0174 | What a real Kenyan 3U actually did |
| Long bound | 0.0110 | 5 kg, flying low-drag (0.025 m^2): the slowest plausible decay |

### 8.4 Design lifetime

![Design lifetime](figures/fig4_design_lifetime.png)

*Figure 4. Decay from 475 km for a June 2027 launch, for the three drag cases.*

From 475 km the satellite lasts **4.2 years** (short bound), **6.4 years** (fitted) and **7.5 years**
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

At 475 km: Malindi 13.1 min/day (2.4 passes, mean 5.5 min); Nairobi
13.0 min/day (2.3 passes). Near the equator a polar orbit gives two groups of passes a day, one around
10:30 and one around 22:30; a station in Norway would see the satellite on most orbits. This is the main ground-segment limitation of an
equatorial country, and it is why the link has to be efficient.

### 9.2 Link budgets

| Item | X-band (Malindi) | UHF (Nairobi) |
|---|---|---|
| Frequency | 8.2 GHz (Earth-exploration-satellite band, 8025-8400 MHz) | 437 MHz (amateur-satellite band) |
| Transmitter | 2 W RF into a 6 dBi patch | 1 W RF into a dipole |
| EIRP | 8.0 dBW | -1.0 dBW |
| Free-space loss at 10 deg (1633 km) | 175.0 dB | 149.5 dB |
| Polarisation + pointing + atmosphere | 4.5 dB (3 dB for tropical rain) | 5.0 dB |
| Receive G/T | 24.4 dB/K (3.7 m dish, 200 K) | -16.0 dB/K (14 dBi Yagi, 1000 K urban noise) |
| C/N0 at 10 deg | 81.6 dBHz | 57.1 dBHz |
| Rate | 50 Mbps | 9.6 kbps |
| Required Eb/N0 + implementation loss | 6.0 dB | 12.5 dB |
| **Margin at 10 / 30 / 90 deg** | **-1.4 / 4.1 / 9.3 dB** | **4.8 / 10.3 / 15.5 dB** |

The UHF link closes everywhere. **The X-band link at a fixed 50 Mbps does not close at the horizon.** That matters more than it sounds,
because a satellite spends most of each pass at low elevation, where it is far away.

### 9.3 Adaptive coding and modulation

Instead of one rate, the radio steps between 10, 25, 50 and 100 Mbps and uses the fastest one that keeps 3 dB margin at the current
range. This is what DVB-S2 ACM does on real Earth-observation satellites.

| Rate | Needs elevation above | Share of pass time |
|---|---|---|
| 10 Mbps | 10 deg | 31 % |
| 25 Mbps | 14 deg | 39 % |
| 50 Mbps | 25 deg | 19 % |
| 100 Mbps | 41 deg | 10 % |

| Scheme | Daily volume at Malindi (Gbit) |
|---|---|
| Fixed 10 Mbps | 6.7 |
| Fixed 25 Mbps | 11.5 |
| Fixed 50 Mbps | 9.9 |
| Fixed 100 Mbps | 6.7 |
| **Adaptive** | **21.9** |

![Link margin](figures/fig6_link_margin.png)

*Figure 6. Link margin against elevation for each rate step.*

Adaptive rate brings down **21.9 Gbit/day, about twice the best fixed rate**. Interesting detail: a fixed 25 Mbps beats a fixed
50 Mbps, because 50 Mbps only works for the short high-elevation middle of each pass.

## 10. Data budget

A scene is 4096 x 4096 pixels x 4 bands x 12 bits, compressed losslessly 2:1 = **403 Mbit**, covering 18.4 km square. While
strip imaging, the camera produces 155 Mbit/s (ground speed 7.10 km/s divided by 4.50 m per line).

| Item | Value |
|---|---|
| Strip imaging over Kenya in daylight | 0.53 min/day |
| Strip data | 5.0 Gbit/day |
| Target accesses | 1.37 per day, 2 scenes each |
| Target data | 1.1 Gbit/day |
| **Total demand (Kenya)** | **6.1 Gbit/day** |
| **Capacity** | **21.9 Gbit/day = 3.6 x demand** |
| Regional growth case (strip area x 6) | 30.8 Gbit/day = capacity / demand of 0.71 |
| On-board storage | 64 GB = 85 days of demand |

The surprise for me was how little a single satellite actually sees of one country. The ground tracks are about 2,600 km apart at the
equator, and Kenya is about 800 km wide. In 60 days the satellite crossed Kenya in daylight 25 times, about once every
2.4 days, for 1.3 minutes on average and 2.3 minutes at most. The link
is therefore far bigger than Kenya alone needs. I kept it because it is the honest answer to "what if the customer base grows": the same
satellite could image the wider East African region and still fit through one station.

## 11. Power budget

### 11.1 Orbit-average balance

| Load | Power (W) | Duty | Average (W) |
|---|---|---|---|
| On-board computer | 0.40 | 100.0 % | 0.40 |
| EPS overhead | 0.20 | 100.0 % | 0.20 |
| UHF receiver (always listening) | 0.25 | 100.0 % | 0.25 |
| ADCS: wheels + sensors (fine pointing) | 1.30 | 100.0 % | 1.30 |
| GNSS receiver | 0.30 | 100.0 % | 0.30 |
| Payload data processor (idle) | 0.30 | 100.0 % | 0.30 |
| Camera + processor (imaging) | 6.50 | 0.1 % | 0.01 |
| X-band transmitter (2 W RF) | 12.00 | 0.9 % | 0.11 |
| UHF transmitter (1 W RF) | 3.00 | 0.3 % | 0.01 |
| Battery heater (eclipse, thermostat duty) | 0.50 | 37.5 % | 0.19 |
| **Total** |  |  | **3.06** |

Generation: triple-junction GaAs at 29.5 %, 80 % packing, losses for pointing (10 %), temperature
(8 %), three years of degradation (8 %) and conversion (15 %). One sun-pointed 3U face gives
**7.07 W** in sunlight at end of life, and **4.42 W** averaged over an orbit with 37.5 % eclipse.

**Margin: 44 %** (requirement 20 %).

### 11.2 Battery, simulated

Averages can hide a bad orbit, so I also ran a battery simulation for 60 days at 10 s steps with the real eclipse times, real imaging
windows and real passes. While imaging or downlinking, the panels are assumed to be turned half away from the Sun.

![Energy balance](figures/fig5_energy_balance.png)

*Figure 5. Battery charge around the deepest discharge in 60 days.*

The deepest discharge is **7.5 %**, well inside the 20 % limit. A hand calculation (the full eclipse plus a whole 7-minute
X-band pass in shadow) gives 7.2 %, which is consistent and slightly conservative.

The worst moment is an X-band pass **at night**. The descending pass over Kenya is at 10:30, so the ascending pass is at 22:30, in eclipse.
In the simulation 50 % of all Malindi contact time is in eclipse. I had not expected that before the simulation showed it.

### 11.3 Deployable wings: a trade I expected to go the other way

I started with two deployable solar wings because most imaging CubeSats have them. The simulation showed the satellite does not need
them: body-mounted panels give 44 % margin, and wings would give 333 %. Wings cost a deployment mechanism (a common
CubeSat failure), about 0.15 kg net, more drag (which shortens life), and money. **I removed them.** They come back only if the mission
grows to regional imaging.

## 12. Mass budget

| Item | Subsystem | Mass (kg) |
|---|---|---|
| Structure (3U frame, rails) | Structure | 0.35 |
| EPS board | Power | 0.15 |
| Battery, 4 x 18650 Li-ion (2S2P) | Power | 0.27 |
| Body-mounted solar panels (4 x 3U faces) | Power | 0.60 |
| On-board computer | C&DH | 0.10 |
| Payload data processor + 64 GB storage | C&DH | 0.12 |
| ADCS: 3 reaction wheels, 3 magnetorquers, sensors | ADCS | 0.45 |
| Star tracker | ADCS | 0.10 |
| GNSS receiver + antenna | ADCS | 0.06 |
| UHF transceiver + deployable antenna | Comms | 0.18 |
| X-band transmitter | Comms | 0.27 |
| X-band patch antenna | Comms | 0.05 |
| Multispectral camera (4-band, 0.58 m focal length) | Payload | 1.20 |
| Harness, fasteners, thermal tape | Structure | 0.20 |
| **Current best estimate** |  | **4.10** |
| **With 10 % margin** |  | **4.51** |
| 3U limit |  | 6.00 |

The masses are typical of commercial CubeSat parts, not one supplier's datasheets. The camera is the biggest item, as it is on most
imaging CubeSats.

## 13. Detumbling after deployment

### 13.1 The problem

A CubeSat leaves its deployer spinning, up to about 10 deg/s. It cannot point its panels or camera until it stops, and its battery is
running down meanwhile. The usual answer is **B-dot control**: measure the Earth's magnetic field in the body frame with a magnetometer.
If the satellite spins, the field appears to rotate. Drive the magnetorquer coils with a magnetic moment opposite to that rotation, and
the resulting torque removes spin energy. It needs no knowledge of attitude, which is why it is used straight after deployment.

### 13.2 Control law and gain

m = -(k / |B|) d(B/|B|)/dt, with each axis limited to 0.2 A m^2.

Avanzini and Giulietti (2012) derived a reference gain k* = 2 n (1 + sin xi) J_min, where n is the orbital rate, xi the inclination of the
orbit to the geomagnetic equator and J_min the smallest moment of inertia. For a 4 kg 3U at 475 km, **k* = 2.89e-05 N m s**.

### 13.3 Simulation

- Rigid-body dynamics (Euler's equations and quaternions), fourth-order Runge-Kutta at 1 s.
- Tilted-dipole geomagnetic field (pole near 80.8 N, 72.6 W) along the real SGP4 orbit; gravity-gradient torque.
- Magnetometer noise 100 nT per axis; coils on 80 % of each 1 s cycle (off while measuring).
- **40 random tip-off directions** at 10 deg/s per gain, all run at once as arrays.
- "Detumbled" = body rate below 0.5 deg/s and staying there.

| Gain | Median (h) | Worst (h) | Not done in 8 h | Coils saturated, 1st orbit | Final rate (deg/s) |
|---|---|---|---|---|---|
| 0.3 k* | > 8 | > 8 | 25 of 40 | 0.0 % | 0.60 |
| k* | 2.66 | 3.08 | 0 of 40 | 0.0 % | 0.10 |
| 3 k* | 0.98 | 1.17 | 0 of 40 | 2.7 % | 0.12 |
| 10 k* | 0.77 | 0.89 | 0 of 40 | 8.2 % | 0.18 |

![Detumble](figures/fig7_detumble.png)

*Figure 7. Left: body rate for 40 tip-off cases at k*. Right: worst-case time for each gain.*

### 13.4 Reading the results

- **0.3 k* is too weak:** 25 of 40 cases are still spinning after 8 hours.
- **k* works** (worst 3.1 h, about two orbits) but leaves the coils mostly idle: the reference gain is derived for an
  unsaturated, linear system, and these coils are strong for a 4 kg satellite.
- **3 k* halves the worst case to 1.2 h** with the coils saturated only 2.7 % of the first orbit.
- **10 k* is barely faster (0.9 h)** and saturates more. It also leaves a higher residual rate (0.18 deg/s against
  0.12), because a high gain amplifies magnetometer noise.
- Every case settles at about 0.1-0.2 deg/s, roughly twice the orbital rate. That is the known end state of B-dot (the field itself
  rotates twice per orbit in a polar orbit), so the simulation reproduces the textbook behaviour.

**3 k* is selected.**

## 14. Compliance

| ID | Requirement | Threshold | Achieved | Status |
|---|---|---|---|---|
| MR-01 | Worst revisit gap to every Kenyan target | <= 14 days | 10.0 days | Comply |
| MR-02 | Ground sample distance at nadir | <= 5 m | 4.50 m | Comply |
| MR-03 | Orbital life, short bound | >= 3 years | 4.2 years | Comply |
| MR-04 | Re-entry, long bound (mission + 5-yr disposal) | <= 8 years | 7.5 years | Comply |
| MR-05 | Launch mass with 10 % margin | <= 6.00 kg | 4.51 kg | Comply |
| MR-06 | Orbit-average power margin, end of life | >= 20 % | 44 % | Comply |
| MR-07 | Battery depth of discharge (60-day simulation) | <= 20 % | 7.5 % | Comply |
| MR-08 | X-band margin at 10 deg, lowest ACM step | >= 3 dB | 5.6 dB | Comply |
| MR-09 | UHF TT&C margin at 10 deg | >= 3 dB | 4.8 dB | Comply |
| MR-10 | Downlink capacity / Kenya demand | >= 1.5 | 3.6 | Comply |
| MR-11 | Detumble from 10 deg/s, worst case | <= 4.7 h | 1.2 h | Comply |

**11 of 11 comply.** The workbook recomputes all of these when an input changes; for example, setting the altitude to 450 km in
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

| Path | Contents |
|---|---|
| `PROJECT_REPORT.md` | This document |
| `report/Kagai_2026_CubeSat_Mission_Design.pdf` | Formal report |
| `report/Kagai_2026_CubeSat_Mission_Design.docx` | Formal report, editable |
| `workbook/CubeSat_Mission_Design.xlsx` | Requirements, orbit trade, mass, power, link, data, lifetime, detumble, passes |
| `figures/` | Seven figures used in the reports |
| `tools/` | Python analysis (see section 5) |
| `data/SW-All.csv` | CelesTrak space-weather data (downloaded 29 Dec 2026) |
| `data/predicted-solar-cycle.json` | NOAA SWPC solar-cycle forecast |
| `data/east_africa_ne50m.geojson` | Natural Earth borders for Kenya and neighbours |
| `data/*.json` | Results: orbit trade, validation, energy, links, detumble |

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
