# Kenyan Earth-Observation CubeSat: Mission Design

Mission design for a 3U CubeSat that images Kenya's farmland, rangelands and flood plains. The study covers the orbit choice, orbital
lifetime, ground-station contacts, and the power, radio-link, data and mass budgets, plus detumbling after deployment. The lifetime model
is **tested against the real decay of Taifa-1**, Kenya's first operational Earth-observation satellite.

**Full project report (every decision, number and mistake):** [PROJECT_REPORT.md](PROJECT_REPORT.md)

**Gallery of 27 plots and an animation:** [GALLERY.md](GALLERY.md)

![Ground tracks over Kenya](figures/fig1_groundtrack.png)

| | |
|---|---|
| **Type** | Independent study (generic spacecraft; not affiliated with the Kenya Space Agency or any operator) |
| **Date** | December 2026 |
| **Tools** | Python (SGP4, NRLMSIS 2.1, numpy, matplotlib), Excel with live formulas, Word |

## Results

- **Orbit:** 475 km sun-synchronous, 10:30 descending node, 97.31 deg. It meets **11 of 11** requirements, each checked by a formula in the workbook.
- **Lifetime sets the altitude:** 4.2 to 7.5 years from a June 2027 launch. That fits between a 3-year mission and the 5-year post-mission disposal rule. Of the nine altitudes from 400 to 600 km, only 475 km satisfies both limits.
- **Taifa-1 test:** started from Taifa-1's early orbit with no tuning, the model predicted re-entry 8–30 % early. Taifa-1 actually re-entered on 24 April 2025. A drag parameter fitted to the real date is carried as the central case.
- **Imaging:** 4.5 m resolution. Revisit to ten Kenyan sites averages 7.3 days, with a worst gap of 10 days.
- **Downlink:** a fixed 50 Mbps X-band link fails at the horizon (-1.4 dB). Stepping the rate between 10 and 100 Mbps with elevation brings down **21.9 Gbit/day** at Malindi, twice the best fixed rate and 3.6 times the Kenya demand.
- **Power:** body-mounted panels give a 44 % end-of-life margin, so deployable wings were dropped. The deepest battery discharge in a 60-day simulation is 7.5 %, during an X-band pass in darkness.
- **Detumbling:** B-dot control at 3 × the reference gain takes 40 random tip-off cases from 10 deg/s to below 0.5 deg/s in at most 1.2 h.

![Taifa-1 validation](figures/fig3_taifa1_validation.png)

## What's here

| Path | Contents |
|---|---|
| [`report/Kagai_2026_CubeSat_Mission_Design.pdf`](report/Kagai_2026_CubeSat_Mission_Design.pdf) | Formal report, 14 pages (also as `.docx`) |
| [`workbook/CubeSat_Mission_Design.xlsx`](workbook/CubeSat_Mission_Design.xlsx) | Requirements with compliance checks, orbit trade (change the altitude), mass, power, link, data, lifetime, detumble, pass list |
| [`PROJECT_REPORT.md`](PROJECT_REPORT.md) | Long-form report: method, checks, every trade, mistakes caught, limitations, next steps |
| `tools/` | Python analysis; `run_all.py` rebuilds everything |
| `data/` | Inputs (CelesTrak space weather, NOAA solar forecast, Natural Earth borders) and result files |
| `figures/` | The seven report figures |
| [`figures/gallery/`](GALLERY.md) | 27 more plots and an orbit animation, with captions |

## Rebuilding

```bash
pip install sgp4 pymsis numpy scipy matplotlib openpyxl python-docx
python tools/run_all.py           # about 15 minutes
python tools/run_all.py --quick   # reuse the orbit-trade and detumble results
python tools/build_gallery.py     # the gallery (uses data/gallery_cache/ where present)
```

## Data sources

CelesTrak (satellite catalogue, space-weather data) · NOAA SWPC (predicted solar cycle) · Natural Earth (borders, public domain).
