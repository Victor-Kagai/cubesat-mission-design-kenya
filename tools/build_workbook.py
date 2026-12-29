"""Mission design workbook: requirements, orbit trade, mass, power, link, data,
lifetime and detumble budgets with live formulas. Simulation results from the
Python tools enter as clearly marked data cells (grey); inputs are blue on
yellow; everything else is a formula."""
import json, os, sys
import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.chart import ScatterChart, Reference, Series
from common import *
import budgets as BU
import links as LK
import orbit_trade as OT
import detumble as DT
import lifetime as LT

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "data")
OUTF = os.path.join(HERE, "..", "workbook", "CubeSat_Mission_Design.xlsx")

F = "Arial"
NAVY = "1F3864"
f_title = Font(name=F, size=16, bold=True, color=NAVY)
f_sub = Font(name=F, size=10, italic=True, color="595959")
f_h = Font(name=F, size=10, bold=True, color="FFFFFF")
f_b = Font(name=F, size=10)
f_bb = Font(name=F, size=10, bold=True)
f_in = Font(name=F, size=10, color="0000FF")
f_link = Font(name=F, size=10, color="008000")
f_note = Font(name=F, size=9, italic=True, color="595959")
fill_h = PatternFill("solid", fgColor=NAVY)
fill_in = PatternFill("solid", fgColor="FFF2CC")
fill_data = PatternFill("solid", fgColor="EDEDED")
fill_sec = PatternFill("solid", fgColor="D9E2F3")
thin = Side(style="thin", color="BFBFBF")
box = Border(left=thin, right=thin, top=thin, bottom=thin)
OK_FILL = PatternFill("solid", fgColor="C6EFCE")
BAD_FILL = PatternFill("solid", fgColor="FFC7CE")

trade = json.load(open(os.path.join(D, "orbit_trade.json")))
val = json.load(open(os.path.join(D, "validation.json")))
energy = json.load(open(os.path.join(D, "energy_sim.json")))
lk = json.load(open(os.path.join(D, "links.json")))
dt = json.load(open(os.path.join(D, "detumble.json")))
REF = {}

wb = Workbook()


def title(ws, t, sub, widths):
    ws["A1"] = t; ws["A1"].font = f_title
    ws["A2"] = sub; ws["A2"].font = f_sub
    for i, w in enumerate(widths):
        ws.column_dimensions[chr(65 + i)].width = w
    ws.sheet_view.showGridLines = False


def header(ws, row, cols):
    for i, c in enumerate(cols):
        x = ws.cell(row=row, column=i + 1, value=c)
        x.font = f_h; x.fill = fill_h; x.border = box
        x.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 30


def section(ws, row, text, span=5):
    for i in range(span):
        ws.cell(row=row, column=i + 1).fill = fill_sec
    c = ws.cell(row=row, column=1, value=text); c.font = f_bb


class KV:
    """Label | value | unit | note rows, recording named references."""
    def __init__(self, ws, sheet):
        self.ws, self.sheet, self.row = ws, sheet, 4

    def put(self, key, label, value, unit="", note="", kind="calc", fmt="0.00"):
        ws, r = self.ws, self.row
        ws.cell(row=r, column=1, value=label).font = f_b
        c = ws.cell(row=r, column=2, value=value)
        c.number_format = fmt; c.border = box; c.alignment = Alignment(horizontal="right")
        if kind == "input":
            c.font = f_in; c.fill = fill_in
        elif kind == "data":
            c.font = f_b; c.fill = fill_data
        elif kind == "link":
            c.font = f_link
        else:
            c.font = f_b
        ws.cell(row=r, column=3, value=unit).font = f_b
        ws.cell(row=r, column=4, value=note).font = f_note
        if key:
            REF[key] = f"'{self.sheet}'!$B${r}"
        self.row += 1
        return f"B{r}"

    def sec(self, text):
        self.row += 1
        section(self.ws, self.row, text, 4)
        self.row += 1

    def note(self, text):
        self.ws.cell(row=self.row, column=1, value=text).font = f_note
        self.row += 1


def R(k):
    return REF[k]


# ============================== 0 Cover ======================================
cv = wb.active; cv.title = "0_Cover"
cv.sheet_view.showGridLines = False
cv.column_dimensions["A"].width = 3; cv.column_dimensions["B"].width = 28; cv.column_dimensions["C"].width = 90
cv["B2"] = "Kenyan Earth-Observation CubeSat: Mission Design"; cv["B2"].font = Font(name=F, size=20, bold=True, color=NAVY)
cv["B3"] = "3U CubeSat for crop and flood monitoring over Kenya: orbit, budgets, lifetime and detumbling"
cv["B3"].font = Font(name=F, size=12, italic=True, color="595959")
info = [("Author", "Victor Kagai"), ("Date", "December 2026"), ("Revision", "1.0"),
        ("Status", "Independent study. Generic spacecraft; not affiliated with the Kenya Space Agency or any operator."),
        ("Selected design", f"{BU.ALT:.0f} km sun-synchronous orbit, 10:30 descending node, body-mounted solar panels, "
                            "UHF TT&C at Nairobi, X-band downlink with adaptive rate at Malindi")]
r = 5
for k, v in info:
    cv.cell(row=r, column=2, value=k).font = f_bb
    c = cv.cell(row=r, column=3, value=v); c.font = f_b; c.alignment = Alignment(wrap_text=True)
    r += 1
r += 1
cv.cell(row=r, column=2, value="Sheets").font = Font(name=F, size=12, bold=True, color=NAVY); r += 1
sheets = [("1_Requirements", "Mission requirements with live compliance checks against every budget"),
          ("2_Orbit_Trade", "Altitude trade 400-600 km: revisit, resolution, contacts, eclipse, lifetime; select an altitude"),
          ("3_Mass", "Mass budget with 10 % system margin against the 3U limit"),
          ("4_Power", "Solar generation, orbit-average load by mode, margin and battery depth of discharge"),
          ("5_Link", "UHF and X-band link budgets at any elevation; adaptive-rate table"),
          ("6_Data", "Image and strip data volumes against daily X-band capacity"),
          ("7_Lifetime", "Drag-lifetime results and the Taifa-1 validation against its real re-entry"),
          ("8_Detumble", "B-dot gain calculation and Monte Carlo detumbling results"),
          ("9_Passes", "Malindi and Nairobi pass list for the first 14 days")]
for s, d in sheets:
    cv.cell(row=r, column=2, value=s).font = f_b
    cv.cell(row=r, column=3, value=d).font = f_b
    r += 1
r += 1
cv.cell(row=r, column=2, value="Cell colours").font = Font(name=F, size=12, bold=True, color=NAVY); r += 1
for txt, fill, font in (("Input (change me)", fill_in, f_in), ("Simulation result from the Python tools", fill_data, f_b),
                        ("Formula", None, f_b), ("Link to another sheet", None, f_link)):
    c = cv.cell(row=r, column=2, value=txt); c.font = font
    if fill: c.fill = fill
    r += 1
r += 1
cv.cell(row=r, column=2, value="Sources").font = Font(name=F, size=12, bold=True, color=NAVY); r += 1
for s in ("Orbit propagation: SGP4 (Vallado et al. 2006, python-sgp4 2.27); frames and Sun position per the Astronomical Almanac low-precision formulae.",
          "Atmosphere: NRLMSIS 2.1 (Emmert et al. 2021) via pymsis 0.13; space weather: CelesTrak SW-All.csv; forecast: NOAA SWPC predicted solar cycle.",
          "Taifa-1 (NORAD 56208): CelesTrak SATCAT (launch 15 Apr 2023, decay 24 Apr 2025); early orbit 489 x 506 km, 97.4 deg.",
          "Borders: Natural Earth 1:50m admin-0 countries (public domain).",
          "B-dot gain: Avanzini & Giulietti, J. Guidance, Control and Dynamics 35(4), 2012.",
          "3U mass limit: CubeSat Design Specification Rev. 14.1, Cal Poly, 2022."):
    c = cv.cell(row=r, column=3, value=s); c.font = f_b; c.alignment = Alignment(wrap_text=True); r += 1

# ============================== 2 Orbit trade ================================
ot = wb.create_sheet("2_Orbit_Trade")
title(ot, "Orbit trade: sun-synchronous circular orbits, 10:30 descending node",
      f"SGP4 over {trade['sim_days']} days from 1 June 2027. Imaging access: off-nadir <= {trade['off_nadir_max']:.0f} deg and Sun >= {trade['sun_el_min']:.0f} deg at the target. Contacts: elevation >= {trade['gs_el_min']:.0f} deg.",
      [10, 10, 10, 10, 10, 11, 11, 11, 11, 10, 12, 12, 12, 12, 12, 12, 12])
ot["A3"] = "Payload: pixel (um)"; ot["A3"].font = f_b
ot["C3"] = trade["payload"]["pixel_um"]; ot["C3"].font = f_in; ot["C3"].fill = fill_in
ot["D3"] = "focal length (m)"; ot["D3"].font = f_b
ot["F3"] = trade["payload"]["focal_m"]; ot["F3"].font = f_in; ot["F3"].fill = fill_in
ot["G3"] = "cross-track pixels"; ot["G3"].font = f_b
ot["I3"] = trade["payload"]["npix"]; ot["I3"].font = f_in; ot["I3"].fill = fill_in
cols = ["Altitude (km)", "Inclination (deg)", "Period (min)", "GSD (m)", "Swath (km)", "Mean revisit (d)",
        "Worst gap (d)", "Malindi contact (min/d)", "Nairobi contact (min/d)", "Max eclipse (%)",
        "Life, 3 kg tumbling (yr)", "Life, Taifa-1 fit (yr)", "Life, 5 kg low-drag (yr)",
        "Lifetime OK", "Revisit OK", "GSD OK", "All OK"]
header(ot, 5, cols)
r0 = 6
for i, x in enumerate(trade["trade"]):
    r = r0 + i
    life = [x["lifetime_yr"][k] if not isinstance(x["lifetime_yr"][k], str) else 40 for k in ("light_tumbling", "taifa1_fit", "heavy_lowdrag")]
    vals = [x["alt_km"], x["inc_deg"], x["period_min"], f"=A{r}*1000*$C$3*0.000001/$F$3", f"=D{r}*$I$3/1000",
            x["mean_revisit_d"], x["worst_gap_d"], x["stations"]["Malindi"]["contact_min_per_day"],
            x["stations"]["Nairobi"]["contact_min_per_day"], x["eclipse_frac_max"], *life,
            None, None, None, None]
    fmts = ["0", "0.00", "0.00", "0.00", "0.0", "0.0", "0.0", "0.0", "0.0", "0.0%", "0.0", "0.0", "0.0"]
    for j, v in enumerate(vals[:13]):
        c = ot.cell(row=r, column=j + 1, value=v); c.number_format = fmts[j]; c.border = box
        c.fill = fill_data if not (isinstance(v, str) and v.startswith("=")) else PatternFill()
        c.font = f_b
    REF.setdefault("trade_first", r0)
last = r0 + len(trade["trade"]) - 1
REF["trade_last"] = last
for r in range(r0, last + 1):
    ot.cell(row=r, column=14, value=f'=IF(AND(K{r}>=\'1_Requirements\'!$C$7,M{r}<=\'1_Requirements\'!$C$8),"Yes","No")')
    ot.cell(row=r, column=15, value=f'=IF(G{r}<=\'1_Requirements\'!$C$5,"Yes","No")')
    ot.cell(row=r, column=16, value=f'=IF(D{r}<=\'1_Requirements\'!$C$6,"Yes","No")')
    ot.cell(row=r, column=17, value=f'=IF(AND(N{r}="Yes",O{r}="Yes",P{r}="Yes"),"Yes","No")')
    for cc in range(14, 18):
        c = ot.cell(row=r, column=cc); c.border = box; c.font = f_b; c.alignment = Alignment(horizontal="center")
ot.conditional_formatting.add(f"N{r0}:Q{last}", CellIsRule(operator="equal", formula=['"Yes"'], fill=OK_FILL))
ot.conditional_formatting.add(f"N{r0}:Q{last}", CellIsRule(operator="equal", formula=['"No"'], fill=BAD_FILL))
sel = last + 2
ot.cell(row=sel, column=1, value="Selected altitude (km)").font = f_bb
c = ot.cell(row=sel, column=4, value=BU.ALT); c.font = f_in; c.fill = fill_in; c.border = box
REF["alt"] = f"'2_Orbit_Trade'!$D${sel}"
ot.cell(row=sel + 1, column=1, value="Row of selected altitude").font = f_b
ot.cell(row=sel + 1, column=4, value=f"=MATCH(D{sel},A{r0}:A{last},0)")
REF["alt_row"] = f"'2_Orbit_Trade'!$D${sel + 1}"
for j, (lab, col, fmt) in enumerate((("Period (min)", "C", "0.00"), ("GSD (m)", "D", "0.00"), ("Worst gap (d)", "G", "0.0"),
                                     ("Mean revisit (d)", "F", "0.0"), ("Max eclipse fraction", "J", "0.0%"),
                                     ("Life, short bound (yr)", "K", "0.0"), ("Life, fitted (yr)", "L", "0.0"),
                                     ("Life, long bound (yr)", "M", "0.0"), ("Malindi contact (min/d)", "H", "0.0"),
                                     ("Inclination (deg)", "B", "0.00"))):
    rr = sel + 2 + j
    ot.cell(row=rr, column=1, value=lab).font = f_b
    c = ot.cell(row=rr, column=4, value=f"=INDEX({col}{r0}:{col}{last},$D${sel + 1})"); c.number_format = fmt; c.font = f_bb
    REF["sel_" + col] = f"'2_Orbit_Trade'!$D${rr}"
nr = sel + 13
for t in ("Reading the trade:",
          "- Revisit is not monotonic in altitude: near-repeating ground tracks (e.g. 575 km) give a good mean but long worst gaps.",
          "- Lifetime is the binding constraint: low orbits decay before 3 years; high orbits stay up more than 5 years after the mission.",
          "- Lifetimes assume launch in June 2027, after the cycle-25 maximum; a launch near the cycle-26 maximum (~2035) would shorten them."):
    ot.cell(row=nr, column=1, value=t).font = f_note; nr += 1

# ============================== 3 Mass =======================================
ms = wb.create_sheet("3_Mass")
title(ms, "Mass budget", "Generic COTS-class 3U equipment; masses are class-typical estimates, not a specific vendor's datasheet.",
      [48, 12, 12, 40])
header(ms, 4, ["Item", "Subsystem", "Mass (kg)", "Note"])
for i, (n, s, m) in enumerate(BU.MASS):
    r = 5 + i
    ms.cell(row=r, column=1, value=n).font = f_b
    ms.cell(row=r, column=2, value=s).font = f_b
    c = ms.cell(row=r, column=3, value=m); c.font = f_in; c.fill = fill_in; c.number_format = "0.00"
    for cc in range(1, 5): ms.cell(row=r, column=cc).border = box
mlast = 5 + len(BU.MASS) - 1
r = mlast + 2
rows = [("Dry mass, current best estimate", f"=SUM(C5:C{mlast})", "0.00", "mass_cbe"),
        ("System margin", BU.MASS_MARGIN, "0%", "mass_margin"),
        ("Mass with margin", f"=C{r}*(1+C{r + 1})", "0.00", "mass_total"),
        ("3U limit (CDS Rev. 14.1)", BU.MASS_LIMIT, "0.00", "mass_limit"),
        ("Remaining allowance", f"=C{r + 3}-C{r + 2}", "0.00", None)]
for i, (lab, v, fmt, key) in enumerate(rows):
    ms.cell(row=r + i, column=1, value=lab).font = f_bb
    c = ms.cell(row=r + i, column=3, value=v); c.number_format = fmt; c.border = box
    c.font = f_in if not str(v).startswith("=") else f_bb
    if not str(v).startswith("="): c.fill = fill_in
    if key: REF[key] = f"'3_Mass'!$C${r + i}"
r += 6
section(ms, r, "By subsystem", 4); r += 1
for s in ("Structure", "Power", "C&DH", "ADCS", "Comms", "Payload"):
    ms.cell(row=r, column=1, value=s).font = f_b
    c = ms.cell(row=r, column=3, value=f'=SUMIF($B$5:$B${mlast},A{r},$C$5:$C${mlast})'); c.number_format = "0.00"
    c2 = ms.cell(row=r, column=4, value=f"=C{r}/SUM($C$5:$C${mlast})"); c2.number_format = "0%"
    r += 1
ms.cell(row=r + 1, column=1, value="Option not taken: two deployable 3U wings (0.45 kg) instead of two extra body faces (0.30 kg): +0.15 kg and a deployment mechanism.").font = f_note

# ============================== 4 Power ======================================
pw = wb.create_sheet("4_Power"); title(pw, "Power budget (end of life)",
      "Orbit-average balance by mode, checked against a 60-day time-stepped simulation with real eclipse and pass timing.",
      [46, 12, 10, 70])
k = KV(pw, "4_Power")
k.sec("Orbit")
k.put("p_period", "Orbit period", f"={R('sel_C')}", "min", "from 2_Orbit_Trade", "link")
k.put("p_ecl", "Eclipse fraction (worst month)", f"={R('sel_J')}", "", "from 2_Orbit_Trade", "link", "0.0%")
k.sec("Generation")
k.put("p_s", "Solar constant", SOLAR_FLUX, "W/m2", "", "input", "0")
k.put("p_eff", "Cell efficiency (BOL, 28 C)", BU.CELL_EFF, "", "triple-junction GaAs", "input", "0.0%")
k.put("p_pack", "Packing factor", BU.PACKING, "", "cell area / panel area", "input", "0%")
k.put("p_face", "Area of one 3U face", BU.FACE_AREA, "m2", "0.10 x 0.34 m", "input", "0.0000")
k.put("p_nf", "Face-equivalents toward the Sun", BU.N_FACES_SUN, "", "baseline: body-mounted, one long face sun-pointed", "input", "0.0")
k.put("p_cos", "Cosine / pointing loss", BU.COS_LOSS, "", "", "input", "0%")
k.put("p_temp", "Temperature loss", BU.TEMP_LOSS, "", "", "input", "0%")
k.put("p_deg", "Degradation after 3 years", BU.DEGRADATION_EOL, "", "radiation + UV", "input", "0%")
k.put("p_path", "Path efficiency (MPPT, regulation, battery)", BU.PATH_EFF, "", "", "input", "0%")
k.put("p_gen_sun", "Power while sunlit (EOL)", "=" + "*".join(R(x) for x in ("p_s", "p_eff", "p_pack", "p_face", "p_nf", "p_cos", "p_temp", "p_deg", "p_path")), "W", "", "calc", "0.00")
k.put("p_gen_avg", "Orbit-average generation", f"={R('p_gen_sun')}*(1-{R('p_ecl')})", "W", "", "calc", "0.00")
k.sec("Mode durations (from the 60-day simulation)")
e = energy["body_mounted_only"]
k.put("p_img", "Imaging, incl. slew (min/day)", e["img_min_per_day"], "min/day", "Kenya strips + target accesses", "data", "0.0")
k.put("p_xb", "X-band contact at Malindi (min/day)", e["xb_min_per_day"], "min/day", "", "data", "0.0")
k.put("p_uhf", "UHF contact at Nairobi (min/day)", trade["trade"][[x["alt_km"] for x in trade["trade"]].index(BU.ALT)]["stations"]["Nairobi"]["contact_min_per_day"], "min/day", "", "data", "0.0")
k.sec("Loads")
r = k.row
header(pw, r, ["Load", "Power (W)", "Duty", "Mode / basis"]); r += 1
first_load = r
duty_map = {"always": "1", "imaging": f"{R('p_img')}/1440", "xband": f"{R('p_xb')}/1440",
            "uhf_tx": f"0.3*{R('p_uhf')}/1440", "eclipse": R('p_ecl')}
for n, w, mode in BU.LOADS:
    pw.cell(row=r, column=1, value=n).font = f_b
    c = pw.cell(row=r, column=2, value=w); c.font = f_in; c.fill = fill_in; c.number_format = "0.00"
    c = pw.cell(row=r, column=3, value="=" + duty_map[mode]); c.number_format = "0.0%"; c.font = f_b
    pw.cell(row=r, column=4, value=mode + (" (TX keyed 30 % of pass)" if mode == "uhf_tx" else "")).font = f_note
    r += 1
last_load = r - 1
k.row = r + 1
k.put("p_load", "Orbit-average load", f"=SUMPRODUCT(B{first_load}:B{last_load},C{first_load}:C{last_load})", "W", "", "calc", "0.00")
k.put("p_margin", "Power margin", f"={R('p_gen_avg')}/{R('p_load')}-1", "", "requirement >= 20 %", "calc", "0%")
k.sec("Battery")
k.put("p_batt", "Battery capacity", BU.BATT_WH, "Wh", "4 x 18650, 3.6 V, 3.2 Ah", "input", "0.0")
k.put("p_ecl_min", "Eclipse duration (worst)", f"={R('p_period')}*{R('p_ecl')}", "min", "", "calc", "0.0")
k.put("p_ecl_load", "Eclipse load (bus + heater)", f"=SUMIF(D{first_load}:D{last_load},\"always\",B{first_load}:B{last_load})+B{last_load}", "W", "", "calc", "0.00")
k.put("p_pass_wh", "One full X-band pass in eclipse", f"=B{first_load + 7}*7/60", "Wh", "7-min pass", "calc", "0.00")
k.put("p_dod_calc", "Depth of discharge, worst orbit (hand calc)", f"=({R('p_ecl_load')}*{R('p_ecl_min')}/60+{R('p_pass_wh')})/{R('p_batt')}", "", "eclipse + one full X-band pass in shadow", "calc", "0.0%")
k.put("p_dod_sim", "Depth of discharge, 60-day simulation", e["max_dod"], "", "from budgets.py energy_sim", "data", "0.0%")
k.put("p_dod_max", "DoD limit", BU.DOD_MAX, "", "> 15,000 LEO cycles", "input", "0%")
k.sec("Option: two deployable wings")
k.put(None, "Face-equivalents with wings", 3, "", "", "input", "0")
k.put("p_wing_avg", "Orbit-average generation with wings", f"={R('p_gen_avg')}/{R('p_nf')}*B{k.row - 1}", "W", "", "calc", "0.00")
k.put(None, "Margin with wings", f"={R('p_wing_avg')}/{R('p_load')}-1", "", "useful only if the mission grows to regional imaging", "calc", "0%")

# ============================== 5 Link =======================================
lw = wb.create_sheet("5_Link"); title(lw, "Link budgets", "Slant range from geometry at the chosen elevation; free-space loss, G/T and Eb/N0 by formula.",
      [40, 14, 14, 10, 60])
header(lw, 4, ["Parameter", "X-band (Malindi)", "UHF (Nairobi)", "Unit", "Note"])
x, u = BU.LINKS["xband"], BU.LINKS["uhf_down"]
rows = [
    ("el", "Elevation", 10, 10, "deg", "input: try 10, 30, 90", "input", "0"),
    ("alt", "Altitude", f"={R('alt')}", f"={R('alt')}", "km", "", "link", "0"),
    ("rng", "Slant range", "=SQRT((6378.137+B6)^2-(6378.137*COS(RADIANS(B5)))^2)-6378.137*SIN(RADIANS(B5))",
     "=SQRT((6378.137+C6)^2-(6378.137*COS(RADIANS(C5)))^2)-6378.137*SIN(RADIANS(C5))", "km", "", "calc", "0"),
    ("f", "Frequency", x["f_hz"] / 1e6, u["f_hz"] / 1e6, "MHz", "X: EESS 8025-8400 MHz; UHF: amateur-satellite 435-438 MHz", "input", "0"),
    ("lam", "Wavelength", "=299.792458/B8", "=299.792458/C8", "m", "", "calc", "0.0000"),
    ("p", "Transmit power", x["p_w"], u["p_w"], "W", "RF output", "input", "0.0"),
    ("gt", "Transmit antenna gain", x["g_tx_dbi"], u["g_tx_dbi"], "dBi", "X: patch; UHF: dipole", "input", "0.0"),
    ("lt", "Transmit line loss", x["l_tx_db"], u["l_tx_db"], "dB", "", "input", "0.0"),
    ("eirp", "EIRP", "=10*LOG10(B10)+B11-B12", "=10*LOG10(C10)+C11-C12", "dBW", "", "calc", "0.0"),
    ("fspl", "Free-space path loss", "=20*LOG10(4*PI()*B7*1000/B9)", "=20*LOG10(4*PI()*C7*1000/C9)", "dB", "", "calc", "0.0"),
    ("lpol", "Polarisation loss", x["l_pol_db"], u["l_pol_db"], "dB", "UHF: linear-to-circular / Faraday", "input", "0.0"),
    ("lpt", "Pointing loss", x["l_point_db"], u["l_point_db"], "dB", "", "input", "0.0"),
    ("latm", "Atmospheric + rain loss", x["l_atm_db"], u["l_atm_db"], "dB", "X: tropical coastal rain allowance at low elevation", "input", "0.0"),
    ("dish", "Ground antenna: dish diameter", x["dish_m"], None, "m", "Malindi-class X-band dish", "input", "0.0"),
    ("eta", "Dish efficiency", x["eff"], None, "", "", "input", "0.00"),
    ("grx", "Ground antenna gain", "=10*LOG10(B19*(PI()*B18/B9)^2)", u["g_rx_dbi"], "dBi", "UHF: crossed Yagi", "calc", "0.0"),
    ("tsys", "System noise temperature", x["t_sys_k"], u["t_sys_k"], "K", "UHF: urban noise in Nairobi", "input", "0"),
    ("gt_", "G/T", "=B20-10*LOG10(B21)", "=C20-10*LOG10(C21)", "dB/K", "", "calc", "0.0"),
    ("cn0", "C/N0", "=B13-B14-B15-B16-B17+B22+228.6", "=C13-C14-C15-C16-C17+C22+228.6", "dBHz", "k = -228.6 dBW/K/Hz", "calc", "0.0"),
    ("rate", "Data rate", x["rate_bps"] / 1e6, u["rate_bps"] / 1e6, "Mbps", "", "input", "0.0000"),
    ("ebn0", "Eb/N0", "=B23-10*LOG10(B24*1000000)", "=C23-10*LOG10(C24*1000000)", "dB", "", "calc", "0.0"),
    ("req", "Required Eb/N0", x["ebn0_req_db"], u["ebn0_req_db"], "dB", "X: QPSK + FEC class; UHF: GMSK, BER 1e-5", "input", "0.0"),
    ("impl", "Implementation loss", x["impl_db"], u["impl_db"], "dB", "", "input", "0.0"),
    ("marg", "Link margin", "=B25-B26-B27", "=C25-C26-C27", "dB", "requirement >= 3 dB", "calc", "0.0"),
]
for i, (key, lab, xv, uv, unit, note, kind, fmt) in enumerate(rows):
    r = 5 + i
    lw.cell(row=r, column=1, value=lab).font = f_b
    for col, v in ((2, xv), (3, uv)):
        if v is None: continue
        c = lw.cell(row=r, column=col, value=v); c.number_format = fmt; c.border = box
        isf = isinstance(v, str) and v.startswith("=")
        if kind == "input" and not isf: c.font = f_in; c.fill = fill_in
        elif kind == "link": c.font = f_link
        else: c.font = f_bb if key == "marg" else f_b
    lw.cell(row=r, column=4, value=unit).font = f_b
    lw.cell(row=r, column=5, value=note).font = f_note
    REF["l_" + key] = (f"'5_Link'!$B${r}", f"'5_Link'!$C${r}")
lw.conditional_formatting.add("B28:C28", CellIsRule(operator="lessThan", formula=["3"], fill=BAD_FILL))
lw.conditional_formatting.add("B28:C28", CellIsRule(operator="greaterThanOrEqual", formula=["3"], fill=OK_FILL))
r = 31
section(lw, r, "Adaptive coding and modulation (ACM): X-band rate steps", 5); r += 1
header(lw, r, ["Rate step", "Rate (Mbps)", "Min. elevation for 3 dB (deg)", "Share of pass time", "Note"]); r += 1
el = np.linspace(10, 90, 801); rk = LK.slant_range_km(el)
for rate in LK.ACM_RATES:
    m = LK.margin_db(x, rk, rate)
    emin = float(el[np.argmax(m >= LK.MARGIN_REQ_DB)]) if np.any(m >= LK.MARGIN_REQ_DB) else None
    lw.cell(row=r, column=1, value=f"{rate/1e6:.0f} Mbps").font = f_b
    lw.cell(row=r, column=2, value=rate / 1e6).font = f_b
    c = lw.cell(row=r, column=3, value=emin); c.fill = fill_data; c.number_format = "0.0"
    c = lw.cell(row=r, column=4, value=lk["xband_volume_gbit_per_day"]["acm_time_share"][f"{int(rate/1e6)}M"]); c.fill = fill_data; c.number_format = "0%"
    r += 1
lw.cell(row=r + 1, column=1, value="A fixed 50 Mbps link fails at the 10 deg mask (margin -1.4 dB); stepping the rate with elevation keeps 3 dB everywhere and doubles the daily volume.").font = f_note

# ============================== 6 Data =======================================
da = wb.create_sheet("6_Data"); title(da, "Data budget", "Payload data generated per day against what the adaptive X-band link can bring down at Malindi.", [46, 14, 12, 60])
k = KV(da, "6_Data")
k.sec("Image product")
k.put("d_px", "Pixels cross-track", BU.IMG["px_x"], "", "", "input", "0")
k.put("d_py", "Lines per scene", BU.IMG["px_y"], "", "square scene", "input", "0")
k.put("d_b", "Spectral bands", BU.IMG["bands"], "", "blue, green, red, near-infrared", "input", "0")
k.put("d_bits", "Bits per sample", BU.IMG["bits"], "", "", "input", "0")
k.put("d_cr", "Lossless compression ratio", BU.IMG["compression"], "", "CCSDS 123.0 class", "input", "0.0")
k.put("d_scene", "Scene size", f"={R('d_px')}*{R('d_py')}*{R('d_b')}*{R('d_bits')}/{R('d_cr')}/1000000", "Mbit", "", "calc", "0")
k.put("d_gsd", "GSD at selected altitude", f"={R('sel_D')}", "m", "", "link", "0.00")
k.put("d_vg", "Ground speed", f"=SQRT(398600.4418/(6378.137+{R('alt')}))*6378.137/(6378.137+{R('alt')})", "km/s", "", "calc", "0.000")
k.put("d_strip_rate", "Strip-mode data rate (compressed)", f"={R('d_vg')}*1000/{R('d_gsd')}*{R('d_px')}*{R('d_b')}*{R('d_bits')}/{R('d_cr')}/1000000", "Mbps", "", "calc", "0.0")
k.sec("Demand")
dm = lk["demand_gbit_per_day"]
k.put("d_strip_min", "Strip imaging over Kenya in daylight", energy["body_mounted_only"]["strip_min_per_day"], "min/day", "60-day simulation, Natural Earth outline", "data", "0.00")
k.put("d_acc", "Target accesses (10 targets)", dm["target_accesses_per_day"], "per day", "from the orbit trade", "data", "0.00")
k.put("d_spa", "Scenes per target access", BU.SCENES_PER_ACCESS, "", "", "input", "0")
k.put("d_dem_strip", "Strip data", f"={R('d_strip_min')}*60*{R('d_strip_rate')}/1000", "Gbit/day", "", "calc", "0.0")
k.put("d_dem_tgt", "Target data", f"={R('d_acc')}*{R('d_spa')}*{R('d_scene')}/1000", "Gbit/day", "", "calc", "0.0")
k.put("d_dem", "Total demand (Kenya)", f"={R('d_dem_strip')}+{R('d_dem_tgt')}", "Gbit/day", "", "calc", "0.0")
k.put("d_reg", "Regional factor (East Africa area / Kenya)", LK.REGIONAL_FACTOR, "", "growth case", "input", "0.0")
k.put("d_dem_reg", "Demand, regional growth case", f"={R('d_dem_strip')}*{R('d_reg')}+{R('d_dem_tgt')}", "Gbit/day", "", "calc", "0.0")
k.sec("Capacity (Malindi, el >= 10 deg, 85 % protocol efficiency)")
vol = lk["xband_volume_gbit_per_day"]
k.put("d_cap_acm", "Adaptive rate (10/25/50/100 Mbps)", vol["acm"], "Gbit/day", "links.py over 60 days", "data", "0.0")
k.put(None, "Fixed 25 Mbps (best fixed rate)", vol["fixed_25M"], "Gbit/day", "", "data", "0.0")
k.put(None, "Fixed 50 Mbps", vol["fixed_50M"], "Gbit/day", "only above 25 deg elevation", "data", "0.0")
k.put("d_ratio", "Capacity / demand (Kenya)", f"={R('d_cap_acm')}/{R('d_dem')}", "x", "requirement >= 1.5", "calc", "0.0")
k.put("d_ratio_reg", "Capacity / demand (regional)", f"={R('d_cap_acm')}/{R('d_dem_reg')}", "x", "< 1 means a second X-band station is needed", "calc", "0.00")
k.put(None, "Days of storage at demand", f"={BU.STORAGE_GB}*8/{R('d_dem')}", "days", f"{BU.STORAGE_GB} GB on board", "calc", "0")

# ============================== 7 Lifetime ===================================
lt = wb.create_sheet("7_Lifetime"); title(lt, "Orbital lifetime and Taifa-1 validation",
      "King-Hele orbit-averaged decay with NRLMSIS 2.1 density, observed and forecast solar activity. Re-entry declared at 120 km.",
      [34, 14, 14, 14, 14, 50])
k = KV(lt, "7_Lifetime")
k.sec("Validation: Taifa-1 (NORAD 56208), Kenya's first operational EO satellite")
k.put(None, "Launch", "15 Apr 2023", "", "SpaceX Transporter-7", "data", "@")
k.put(None, "Early orbit", "489 x 506 km, 97.4 deg", "", "", "data", "@")
k.put("v_act", "Actual life (days)", val["taifa1"]["actual_days"], "days", "re-entry 24 Apr 2025, CelesTrak SATCAT", "data", "0")
r = k.row + 1
header(lt, r, ["Assumed mass (kg)", "B = CdA/m (m2/kg)", "Predicted re-entry", "Predicted life (d)", "Error", "Note"]); r += 1
for p in val["taifa1"]["predictions"]:
    vals = [p["mass_kg"], p["B"], p["reentry"], p["days"], f"=D{r}/{R('v_act')}-1"]
    for j, v in enumerate(vals):
        c = lt.cell(row=r, column=j + 1, value=v); c.border = box; c.font = f_b
        c.number_format = ["0.0", "0.0000", "@", "0", "0%"][j]
        if j < 4: c.fill = fill_data
    lt.cell(row=r, column=6, value="tumbling 3U, Cd 2.2, A 0.039 m2, no tuning").font = f_note
    r += 1
lt.cell(row=r, column=1, value="Fitted B").font = f_bb
c = lt.cell(row=r, column=2, value=val["taifa1"]["B_fit"]); c.fill = fill_data; c.number_format = "0.0000"
lt.cell(row=r, column=6, value=f"reproduces the actual re-entry; equals a {val['taifa1']['equiv_mass_tumbling_kg']:.1f} kg tumbling 3U").font = f_note
r += 2
section(lt, r, f"Design lifetimes from 1 June 2027 (years)", 6); r += 1
header(lt, r, ["Altitude (km)", "3 kg tumbling", "Taifa-1 fit", "5 kg low-drag", "", "Note"]); r += 1
for x_ in trade["trade"]:
    lt.cell(row=r, column=1, value=x_["alt_km"]).font = f_b
    for j, kk in enumerate(("light_tumbling", "taifa1_fit", "heavy_lowdrag")):
        v = x_["lifetime_yr"][kk]
        c = lt.cell(row=r, column=2 + j, value=v if not isinstance(v, str) else ">40"); c.fill = fill_data; c.number_format = "0.0"; c.border = box
    r += 1

# ============================== 8 Detumble ===================================
de = wb.create_sheet("8_Detumble"); title(de, "Detumbling with B-dot", "Gain from Avanzini & Giulietti (2012); results from 40 random tip-off cases per gain (detumble.py).",
      [40, 14, 12, 14, 14, 14, 40])
k = KV(de, "8_Detumble")
k.sec("Spacecraft")
k.put("m", "Mass", DT.MASS, "kg", "", "input", "0.0")
k.put("lx", "Length x", DT.DIM[0], "m", "", "input", "0.00")
k.put("ly", "Length y", DT.DIM[1], "m", "", "input", "0.00")
k.put("lz", "Length z (long axis)", DT.DIM[2], "m", "", "input", "0.00")
k.put("jx", "Jxx", f"={R('m')}/12*({R('ly')}^2+{R('lz')}^2)", "kg m2", "", "calc", "0.00000")
k.put("jz", "Jzz (minimum)", f"={R('m')}/12*({R('lx')}^2+{R('ly')}^2)", "kg m2", "", "calc", "0.00000")
k.put("n", "Orbital mean motion", f"=SQRT(398600.4418/(6378.137+{R('alt')})^3)", "rad/s", "", "calc", "0.000000")
k.put("xi", "Orbit inclination to geomagnetic equator", f"=MIN(RADIANS({R('sel_B')}+9.2),PI()-RADIANS({R('sel_B')}+9.2))", "rad", "dipole tilt ~9.2 deg", "calc", "0.000")
k.put("kstar", "Reference gain k*", f"=2*{R('n')}*(1+SIN({R('xi')}))*{R('jz')}", "N m s", "", "calc", "0.000E+00")
k.put(None, "Magnetorquer limit", DT.M_MAX, "A m2", "per axis", "input", "0.00")
k.put(None, "Tip-off rate", DT.W0_DEG, "deg/s", "random direction", "input", "0")
k.put(None, "Hand-over threshold", DT.W_DONE_DEG, "deg/s", "", "input", "0.0")
r = k.row + 1
header(de, r, ["Gain", "k (N m s)", "Median (h)", "Worst (h)", "Not done in 8 h", "Saturated (1st orbit)", "Note"]); r += 1
for lab, cdict in dt["cases"].items():
    vals = [lab, cdict["k"], cdict["median_h"] if np.isfinite(cdict["median_h"]) else "> 8", cdict["max_h"] if np.isfinite(cdict["max_h"]) else "> 8",
            cdict["not_done"], cdict["sat_frac_first_orbit"]]
    for j, v in enumerate(vals):
        c = de.cell(row=r, column=j + 1, value=v); c.border = box; c.font = f_b
        c.number_format = ["@", "0.00E+00", "0.00", "0.00", "0", "0.0%"][j]
        if j > 0: c.fill = fill_data
    de.cell(row=r, column=7, value="selected" if lab == "3 k*" else "").font = f_bb
    r += 1
de.cell(row=r + 1, column=1, value="All gains settle near twice the orbital rate (~0.1-0.2 deg/s), the known B-dot end state; 3 k* halves the worst case with little saturation.").font = f_note

# ============================== 9 Passes =====================================
pa = wb.create_sheet("9_Passes"); title(pa, "Ground-station passes, first 14 days", "Elevation mask 10 deg.", [12, 14, 12, 12, 14, 14])
header(pa, 4, ["Station", "Start (day)", "Duration (min)", "Max el. (deg)", "Min range (km)", "Mean range (km)"])
o = OT.analyse(BU.ALT, days=14, keep_passes=True)
r = 5
for st in ("Malindi", "Nairobi"):
    for p in o["stations"][st]["passes"]:
        vals = [st, p["start_d"], p["dur_s"] / 60, p["max_el"], p["min_range_km"], p["mean_range_km"]]
        for j, v in enumerate(vals):
            c = pa.cell(row=r, column=j + 1, value=v); c.font = f_b; c.fill = fill_data if j else PatternFill()
            c.number_format = ["@", "0.000", "0.0", "0.0", "0", "0"][j]
        r += 1
pl = r - 1
pa["H4"] = "Summary"; pa["H4"].font = f_bb
pa["H5"] = "Malindi passes/day"; pa["J5"] = f'=COUNTIF(A5:A{pl},"Malindi")/14'
pa["H6"] = "Malindi mean pass (min)"; pa["J6"] = f'=AVERAGEIF(A5:A{pl},"Malindi",C5:C{pl})'
pa["H7"] = "Nairobi passes/day"; pa["J7"] = f'=COUNTIF(A5:A{pl},"Nairobi")/14'
pa["H8"] = "Longest pass (min)"; pa["J8"] = f"=MAX(C5:C{pl})"
for rr in range(5, 9):
    pa[f"H{rr}"].font = f_b; pa[f"J{rr}"].font = f_bb; pa[f"J{rr}"].number_format = "0.00"
pa.column_dimensions["H"].width = 24

# ============================== 1 Requirements ===============================
rq = wb.create_sheet("1_Requirements", 1)
title(rq, "Mission requirements and compliance", "Thresholds in column C are inputs; achieved values link to the budgets; status is a formula.",
      [9, 52, 12, 14, 12, 14, 40])
header(rq, 4, ["ID", "Requirement", "Threshold", "Achieved", "Unit", "Status", "Verified in"])
req = [
    ("MR-01", "Worst revisit gap to every Kenyan target", 14, f"={R('sel_G')}", "days", "<=", "2_Orbit_Trade"),
    ("MR-02", "Ground sample distance at nadir", 5, f"={R('sel_D')}", "m", "<=", "2_Orbit_Trade"),
    ("MR-03", "Orbital life, short bound (mission length)", 3, f"={R('sel_K')}", "years", ">=", "7_Lifetime"),
    ("MR-04", "Re-entry, long bound (mission + 5-year disposal)", 8, f"={R('sel_M')}", "years", "<=", "7_Lifetime"),
    ("MR-05", "Launch mass with margin within 3U limit", f"={R('mass_limit')}", f"={R('mass_total')}", "kg", "<=", "3_Mass"),
    ("MR-06", "Orbit-average power margin at end of life", 0.2, f"={R('p_margin')}", "", ">=", "4_Power"),
    ("MR-07", "Battery depth of discharge (60-day simulation)", f"={R('p_dod_max')}", f"={R('p_dod_sim')}", "", "<=", "4_Power"),
    ("MR-08", "X-band margin at 10 deg with the lowest ACM step", 3, None, "dB", ">=", "5_Link"),
    ("MR-09", "UHF TT&C margin at 10 deg elevation", 3, None, "dB", ">=", "5_Link"),
    ("MR-10", "Daily downlink capacity / Kenya demand", 1.5, f"={R('d_ratio')}", "x", ">=", "6_Data"),
    ("MR-11", "Detumble from 10 deg/s, worst case (selected gain)", 4.7, dt["cases"]["3 k*"]["max_h"], "hours", "<=", "8_Detumble (3 orbits)"),
]
x10 = float(LK.margin_db(x, LK.slant_range_km(10), LK.ACM_RATES[0]))
for i, (rid, text, thr, ach, unit, op, where) in enumerate(req):
    r = 5 + i
    if rid == "MR-08":
        ach = x10
    if rid == "MR-09":
        ach = "='5_Link'!C28"
    vals = [rid, text, thr, ach, unit, f'=IF(D{r}{op}C{r},"Comply","Non-comply")', where]
    for j, v in enumerate(vals):
        c = rq.cell(row=r, column=j + 1, value=v); c.border = box; c.font = f_b
        if j == 2 and not (isinstance(v, str) and v.startswith("=")): c.font = f_in; c.fill = fill_in
        if j == 3:
            c.font = f_link if isinstance(v, str) else f_b
            if not isinstance(v, str): c.fill = fill_data
        if j in (2, 3):
            c.number_format = "0%" if rid in ("MR-06", "MR-07") else "0.00"
    rq.cell(row=r, column=6).alignment = Alignment(horizontal="center")
rq.conditional_formatting.add("F5:F15", CellIsRule(operator="equal", formula=['"Comply"'], fill=OK_FILL))
rq.conditional_formatting.add("F5:F15", CellIsRule(operator="equal", formula=['"Non-comply"'], fill=BAD_FILL))
rq["B17"] = "Requirements complied"; rq["B17"].font = f_bb
rq["D17"] = '=COUNTIF(F5:F15,"Comply")&" of "&COUNTA(F5:F15)'; rq["D17"].font = f_bb
rq["A19"] = "Note: thresholds MR-01 (C5), MR-02 (C6), MR-03 (C7) and MR-04 (C8) also drive the Yes/No columns of 2_Orbit_Trade."; rq["A19"].font = f_note

os.makedirs(os.path.dirname(OUTF), exist_ok=True)
wb.save(OUTF)
print("saved", OUTF)
