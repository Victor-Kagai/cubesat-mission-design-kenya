"""Formal technical report (.docx). Usage: python build_report.py <out.docx>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import mission_numbers as MN
import budgets as BU
import links as LK
import orbit_trade as OT
import lifetime as LT
import detumble as DTM
from common import TARGETS, STATIONS, sso_inclination, period_min

OUT = sys.argv[1]
FIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "figures")
N = MN.load()
row, val, dt, lk = N["row"], N["val"], N["dt"], N["lk"]
tv = val["taifa1"]
NAVY = RGBColor(0x1F, 0x38, 0x64); GREY = RGBColor(0x59, 0x59, 0x59)
TITLE = "Kenyan Earth-Observation CubeSat: Mission Design"

doc = Document()
doc.core_properties.author = "Victor Kagai"
doc.core_properties.last_modified_by = "Victor Kagai"
doc.core_properties.title = TITLE
sec = doc.sections[0]
sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Cm(2.2)
st = doc.styles
st["Normal"].font.name = "Arial"; st["Normal"].font.size = Pt(10.5)
st["Normal"].element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
st["Normal"].paragraph_format.space_after = Pt(6); st["Normal"].paragraph_format.line_spacing = 1.15
for lvl, size, before in ((1, 15, 18), (2, 12, 12)):
    s = st[f"Heading {lvl}"]
    s.font.name = "Arial"; s.font.size = Pt(size); s.font.bold = True; s.font.color.rgb = NAVY
    rf = s.element.rPr.find(qn("w:rFonts"))
    for a in list(rf.attrib):
        del rf.attrib[a]
    for a in ("w:ascii", "w:hAnsi", "w:cs"):
        rf.set(qn(a), "Arial")
    s.paragraph_format.space_before = Pt(before); s.paragraph_format.space_after = Pt(6); s.paragraph_format.keep_with_next = True
for nm in ("List Bullet", "List Number"):
    st[nm].font.name = "Arial"; st[nm].font.size = Pt(10.5)


def runs(p, text, bold=False, italic=False, size=None, color=None):
    for i, part in enumerate(text.split("**")):
        if part:
            r = p.add_run(part); r.bold = bold or i % 2 == 1; r.italic = italic
            if size: r.font.size = Pt(size)
            if color: r.font.color.rgb = color
    return p


def P(text="", bold=False, italic=False, size=None, color=None, after=None, style=None, align=None):
    p = doc.add_paragraph(style=style)
    if text: runs(p, text, bold, italic, size, color)
    if after is not None: p.paragraph_format.space_after = Pt(after)
    if align: p.alignment = align
    return p


def B(text): return P(text, style="List Bullet", after=3)
def Hd(text, lvl=1): return doc.add_heading(text, level=lvl)
def cap(text): P(text, italic=True, size=9, color=GREY, after=8)


def shade(cell, hexc):
    tcPr = cell._tc.get_or_add_tcPr(); shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hexc); tcPr.append(shd)


def table(headers, data, widths, size=8.5):
    t = doc.add_table(rows=1, cols=len(headers)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER; t.autofit = False
    tr = t.rows[0]._tr.get_or_add_trPr(); el = OxmlElement("w:tblHeader"); el.set(qn("w:val"), "true"); tr.append(el)
    for i, h in enumerate(headers):
        c = t.rows[0].cells[i]; c.text = ""
        r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(size); r.font.color.rgb = RGBColor(255, 255, 255); shade(c, "1F3864")
    for n, rw in enumerate(data):
        cells = t.add_row().cells
        for i, v in enumerate(rw):
            cells[i].text = ""; para = cells[i].paragraphs[0]; para.paragraph_format.space_after = Pt(0)
            runs(para, "" if v is None else str(v), size=size)
            if n % 2: shade(cells[i], "F2F2F2")
    for rw in t.rows:
        for i, w in enumerate(widths): rw.cells[i].width = Cm(w)
    P("", after=2)


def figure(name, width_cm, caption):
    doc.add_picture(os.path.join(FIG, name), width=Cm(width_cm)); doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap(caption)


def page_break(): doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def field(p, instr, placeholder):
    r = p.add_run()
    for tag, attr in (("w:fldChar", "begin"), ("w:instrText", None), ("w:fldChar", "separate"), ("w:t", None), ("w:fldChar", "end")):
        e = OxmlElement(tag)
        if tag == "w:fldChar": e.set(qn("w:fldCharType"), attr)
        elif tag == "w:instrText": e.set(qn("xml:space"), "preserve"); e.text = instr
        else: e.text = placeholder
        r._r.append(e)


fp = sec.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
fr = fp.add_run("Kenyan EO CubeSat: Mission Design  ·  Victor Kagai  ·  Independent study  ·  Page "); fr.font.size = Pt(8); fr.font.color.rgb = GREY
field(fp, "PAGE", "1")

ALT = int(BU.ALT)
lt = row["lifetime_yr"]
c3 = dt["cases"]["3 k*"]; c1 = dt["cases"]["k*"]
fixed_best = max((v, k) for k, v in lk["xband_volume_gbit_per_day"].items() if k.startswith("fixed"))
pred = {p["mass_kg"]: p for p in tv["predictions"]}
err_lo = pred[3.0]["days"] / tv["actual_days"] - 1
err_hi = pred[4.5]["days"] / tv["actual_days"] - 1
n_ok = sum(1 for r_ in N["req"] if r_[4])

# ---------------- title page
P("", after=60)
P("Kenyan Earth-Observation CubeSat", bold=True, size=26, color=NAVY, after=4)
P("Mission design study", bold=True, size=18, color=NAVY, after=14)
P("Orbit selection, orbital lifetime validated against Taifa-1, ground-station contacts, power, link, data and mass budgets, "
  "and B-dot detumbling for a 3U crop- and flood-monitoring satellite", size=12, color=GREY, after=40)
table(["", ""], [["Author", "Victor Kagai, BSc Aerospace Engineering student, Kenyatta University"],
                 ["Date", "December 2026"], ["Revision", "1.0"],
                 ["Type", "Independent study. Generic spacecraft, not affiliated with the Kenya Space Agency or any operator."],
                 ["Files", "CubeSat_Mission_Design.xlsx (budgets with live formulas), Python tools in tools/, figures in figures/"]],
      [3.5, 12.5], size=9.5)
page_break()

# ---------------- summary
Hd("Summary")
P(f"This study designs the mission for a 3U CubeSat that images Kenya's farmland, rangelands and flood plains. "
  f"The recommended design is a **{ALT} km sun-synchronous orbit with a 10:30 descending node**, body-mounted solar panels, "
  f"UHF commanding from Nairobi and an X-band image downlink with adaptive data rate at the Malindi ground station. "
  f"It meets **{n_ok} of {len(N['req'])}** mission requirements, and each one is checked by a live formula in the workbook.")
B(f"**Lifetime is what fixes the altitude.** Below about 450 km a light CubeSat re-enters before its 3-year mission ends; above about 500 km "
  f"a heavy, low-drag one stays up more than 5 years after the mission. At {ALT} km the life is {lt['light_tumbling']:.1f} to "
  f"{lt['heavy_lowdrag']:.1f} years for a June 2027 launch, inside both limits.")
B(f"**The lifetime model was tested on Kenya's own satellite.** Started from Taifa-1's early orbit with no tuning, it predicted re-entry "
  f"{-err_hi*100:.0f} to {-err_lo*100:.0f} % early for masses of 4.5 to 3 kg. Taifa-1 actually re-entered on 24 April 2025, 740 days after launch. "
  f"A drag parameter fitted to the real date (B = {tv['B_fit']:.4f} m²/kg) is carried as the central case.")
B(f"**Revisit** to ten Kenyan targets with ±{OT.OFF_NADIR_MAX:.0f}° off-nadir pointing averages {row['mean_revisit_d']:.1f} days, worst gap "
  f"{row['worst_gap_d']:.0f} days, at {N['gsd']:.1f} m resolution.")
B(f"**A fixed 50 Mbps X-band link does not close at the 10° horizon mask** ({N['x10_50']:.1f} dB margin). Stepping the rate between 10 and "
  f"100 Mbps with elevation keeps 3 dB everywhere and brings down {N['cap']:.1f} Gbit/day, about twice the best fixed rate "
  f"({fixed_best[0]:.1f} Gbit/day). That is {N['ratio']:.1f} times what imaging Kenya needs.")
B(f"**Deployable solar wings are not needed.** Body-mounted panels give a {N['p_margin']*100:.0f} % end-of-life power margin, and the battery "
  f"never goes below {100 - N['dod_sim']*100:.1f} % charge in a 60-day simulation with real eclipse and pass timing.")
B(f"**Detumbling:** the textbook B-dot gain stops a 10 °/s tumble in {c1['max_h']:.1f} h at worst; three times that gain does it in "
  f"{c3['max_h']:.1f} h with the magnetorquers saturated only {c3['sat_frac_first_orbit']*100:.0f} % of the first orbit.")
P("Compliance against all requirements is in Table 1.", after=4)
table(["ID", "Requirement", "Threshold", "Achieved", "Status"],
      [[r_[0], r_[1], r_[2], r_[3], "Comply" if r_[4] else "Non-comply"] for r_ in N["req"]], [1.4, 7.2, 2.4, 2.6, 2.2])
cap("Table 1. Mission requirements and compliance (workbook sheet 1_Requirements).")
page_break()

# ---------------- 1 mission
Hd("1. Mission need and concept")
P("Kenya's economy and food security depend on rain-fed farming, and the country sees both droughts in its northern and eastern drylands "
  "and floods along the Tana River and the Lake Victoria basin. Regular, cloud-free optical images at a few metres' resolution help "
  "agencies estimate crop condition, map flooded land and watch rangeland vegetation. Free satellites such as Sentinel-2 already cover "
  "Kenya at 10 m, so a national CubeSat earns its place by being directed: imaging the places Kenyan users ask for, at finer resolution, "
  "with data and skills held in the country.")
P("Kenya has flown two satellites. 1KUNS-PF, a 1U CubeSat from the University of Nairobi, was deployed from the International Space "
  "Station in 2018. Taifa-1, a 3U Earth-observation CubeSat designed by Kenyan engineers and built by EnduroSat, launched on 15 April 2023 "
  "on SpaceX Transporter-7 and re-entered on 24 April 2025. This study uses Taifa-1's real orbital history to test its lifetime model "
  "(section 4).")
Hd("1.1 Concept of operations", 2)
B("**Targets:** ten sites chosen to span Kenya's farming, flood and drought zones (Table 2). The satellite images a site when it passes "
  f"within ±{OT.OFF_NADIR_MAX:.0f}° of nadir in daylight (Sun at least {OT.SUN_EL_MIN:.0f}° above the site's horizon).")
B("**Strip mode:** whenever the ground track crosses Kenya in daylight, the camera records a nadir strip. Kenya's outline is the Natural "
  "Earth 1:50 m border.")
B("**Ground segment:** a UHF station in Nairobi for commands and housekeeping, and an X-band dish at the Luigi Broglio Space Centre, "
  "Malindi, for images. Malindi is operated by the Italian Space Agency under an agreement with Kenya; access for a Kenyan mission is "
  "assumed here, not confirmed.")
B("**Life:** 3 years of operation, then natural re-entry within 5 years (the 5-year post-mission rule the US FCC adopted in 2022, "
  "which is becoming the expected norm).")
table(["Target", "Lat (°)", "Lon (°)", "Mean revisit (d)", "Worst gap (d)"],
      [[k, f"{v[0]:.2f}", f"{v[1]:.2f}", f"{row['revisit'][k]['mean_gap_d']:.1f}", f"{row['revisit'][k]['max_gap_d']:.0f}"] for k, v in TARGETS.items()],
      [6.2, 1.8, 1.8, 3.0, 3.0])
cap(f"Table 2. Imaging targets and revisit at {ALT} km over 60 days.")

# ---------------- 2 method
Hd("2. Method and tools")
P("All analysis is in Python and can be rerun on a laptop. The workbook takes the simulation results and does every budget with formulas.")
table(["Topic", "Method", "Source / check"],
      [["Orbit propagation", "SGP4 with mean elements built for each candidate orbit", "python-sgp4 2.27; Vallado et al. (2006)"],
       ["Frames", "TEME treated as inertial; Earth rotation by GMST (IAU-82)", "error < 0.5° in longitude, negligible for pass counts"],
       ["Sun position", "Astronomical Almanac low-precision formula (~0.01°)", "used for eclipse, imaging sunlight and SSO node"],
       ["Eclipse", "Cylindrical Earth shadow", "matches the closed-form result to 0.05 percentage points (section 2.1)"],
       ["Atmosphere", "NRLMSIS 2.1 density averaged over 12 points per orbit", "pymsis 0.13; Emmert et al. (2021)"],
       ["Solar activity", "Observed to Dec 2026, NOAA forecast to Dec 2030, then cycle 25 replayed", "CelesTrak SW-All; NOAA SWPC"],
       ["Lifetime", "King-Hele orbit-averaged decay, adaptive step, re-entry at 120 km", "validated on Taifa-1 (section 4)"],
       ["Detumbling", "Rigid body, RK4 at 1 s, tilted-dipole field, gravity gradient, noisy magnetometer", "40 random tip-off cases per gain"]],
      [3.2, 7.2, 5.6], size=8.3)
cap("Table 3. Methods and checks.")
Hd("2.1 Checks against closed-form results", 2)
ev = val["eclipse"]
P(f"The sun-synchronous orbit was propagated for a year and the local time of the descending node read at each crossing. It stays "
  f"between {min(x[1] for x in val['sso']):.2f} h and {max(x[1] for x in val['sso']):.2f} h. The ±10-minute wander is the equation of time "
  f"(the true Sun runs ahead of and behind the mean Sun), so the node is following the mean Sun as intended.")
table(["Month", "Beta angle (°)", "Eclipse, simulated", "Eclipse, formula"],
      [[str(e_["month"] + 1), f"{e_['beta_deg']:.1f}", f"{e_['sim']*100:.2f} %", f"{e_['analytic']*100:.2f} %"] for e_ in ev], [3, 3.5, 4, 4])
cap("Table 4. Eclipse fraction from the simulation against f = acos(√(h²+2Rh) / ((R+h)·cos β)) / π.")
pg = val["pass_geometry"]
_o = OT.analyse(BU.ALT, days=14, keep_passes=True)
_longest = max(p_["dur_s"] for st_ in _o["stations"].values() for p_ in st_["passes"]) / 60
_maxrng = max(st_["max_range_km"] for st_ in _o["stations"].values())
P(f"For an overhead pass with a 10° mask the closed-form limit is {pg['max_pass_min_analytic']:.1f} min and the slant range at the mask is "
  f"{pg['slant_range_km_analytic']:.0f} km. The longest simulated pass in 14 days is {_longest:.1f} min (10 s sampling) and the largest "
  f"simulated range above the mask is {_maxrng:.0f} km, both consistent with the formulas.")

# ---------------- 3 orbit
Hd("3. Orbit design")
Hd("3.1 Why sun-synchronous at 10:30", 2)
P("A sun-synchronous orbit keeps the angle between the orbit plane and the Sun fixed, so every image of a site is taken at the same "
  "local time and lighting. This makes images from different weeks comparable, which matters for crop monitoring. The plane must turn "
  "0.9856° per day to follow the Sun; Earth's equatorial bulge (J2) supplies that turn when the inclination is chosen as")
P("cos i = −(2 ω☉ a² / (3 J2 R² n)) (1 − e²)²", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)
P(f"which gives {sso_inclination(ALT):.2f}° at {ALT} km. Taifa-1 flew at 97.4°, which is this orbit class. A 10:30 descending node is the "
  "standard morning slot for optical Earth observation (Landsat and Sentinel-2 use it). Tropical convection builds through the day, so "
  "morning passes see less cloud, and the Sun is still high enough for good contrast.")
Hd("3.2 Altitude trade", 2)
P(f"Nine altitudes from 400 to 600 km were propagated for {N['trade']['sim_days']} days each. Table 5 and Figure 2 show the results.")
tr = N["trade"]["trade"]
table(["Alt (km)", "Incl (°)", "GSD (m)", "Mean revisit (d)", "Worst gap (d)", "Malindi (min/d)", "Eclipse", "Life 3 kg (yr)", "Life fit (yr)", "Life 5 kg (yr)"],
      [[x["alt_km"], f"{x['inc_deg']:.2f}", f"{x['gsd_m']:.2f}", f"{x['mean_revisit_d']:.1f}", f"{x['worst_gap_d']:.0f}",
        f"{x['stations']['Malindi']['contact_min_per_day']:.1f}", f"{x['eclipse_frac_max']*100:.1f} %",
        *[(f"{x['lifetime_yr'][k]:.1f}" if not isinstance(x['lifetime_yr'][k], str) else x['lifetime_yr'][k]) for k in ("light_tumbling", "taifa1_fit", "heavy_lowdrag")]]
       for x in tr], [1.3, 1.3, 1.3, 1.7, 1.6, 1.7, 1.4, 1.6, 1.6, 1.6], size=7.8)
cap("Table 5. Orbit trade (workbook sheet 2_Orbit_Trade).")
figure("fig2_orbit_trade.png", 15.5, "Figure 2. Altitude trade. The shaded band in the lifetime panel is the selected altitude.")
P("Three things stand out.")
B("**Revisit hardly depends on altitude, and it is not smooth.** A wider pointing footprint higher up helps a little, but the pattern "
  "is dominated by how the ground track repeats. At 575 km the track nearly repeats every few days: the mean revisit looks good, but "
  f"some targets wait {[x for x in tr if x['alt_km']==575][0]['worst_gap_d']:.0f} days. Worst gap is the honest measure.")
_t425 = [x_ for x_ in tr if x_["alt_km"] == 425][0]; _t600 = [x_ for x_ in tr if x_["alt_km"] == 600][0]
B(f"**Resolution and contact time pull in opposite directions,** but only gently: {_t425['gsd_m']:.1f} m and "
  f"{_t425['stations']['Malindi']['contact_min_per_day']:.0f} min/day at 425 km against {_t600['gsd_m']:.1f} m and "
  f"{_t600['stations']['Malindi']['contact_min_per_day']:.0f} min/day at 600 km.")
B("**Lifetime is the hard constraint.** It must be at least 3 years for a light, high-drag satellite and at most 8 years for a heavy, "
  f"low-drag one. Only {ALT} km meets both in this trade.")
figure("fig1_groundtrack.png", 12.5, f"Figure 1. Three days of ground tracks at {ALT} km with the 10° visibility circles of the two ground stations.")

# ---------------- 4 lifetime
Hd("4. Orbital lifetime and the Taifa-1 test")
P("Drag at these heights depends strongly on solar activity: a busy Sun heats and puffs up the thermosphere, and density at 500 km can "
  "rise tenfold between solar minimum and maximum. The model integrates the orbit-averaged decay rate")
P("da/dt = −B · ρ · √(μ a),   with B = C_D A / m", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)
P("with ρ from NRLMSIS 2.1 driven by the real daily solar flux (F10.7) and geomagnetic index (Ap).")
Hd("4.1 Test on Taifa-1", 2)
P(f"Taifa-1 started in a 489 × 506 km orbit at 97.4° in April 2023, just as solar cycle 25 climbed to its peak. Its mass is not published, "
  f"so four masses from 3.0 to 4.5 kg were run with a tumbling 3U drag area (0.039 m², the surface area divided by four) and C_D = 2.2. "
  f"Nothing was tuned.")
table(["Assumed mass", "B (m²/kg)", "Predicted re-entry", "Predicted life", "Error vs actual"],
      [[f"{p_['mass_kg']:.1f} kg", f"{p_['B']:.4f}", p_["reentry"], f"{p_['days']} d", f"{(p_['days']/tv['actual_days']-1)*100:+.0f} %"] for p_ in tv["predictions"]]
      + [["Actual", "", "24 Apr 2025", "740 d", ""]], [3, 3, 3.6, 3, 3])
cap("Table 6. Taifa-1 re-entry, predicted from its early orbit against the CelesTrak catalogue date.")
figure("fig3_taifa1_validation.png", 15, "Figure 3. Taifa-1 decay. The fitted curve uses the single drag parameter that reproduces the real re-entry date.")
P(f"Every untuned prediction re-enters early, by {-err_hi*100:.0f} to {-err_lo*100:.0f} %. The fitted parameter, "
  f"B = {tv['B_fit']:.4f} m²/kg, equals a {tv['equiv_mass_tumbling_kg']:.1f} kg tumbling 3U. That points to Taifa-1 having been "
  "heavier, or flying with less area into the airflow, than the tumbling assumption, which is plausible for a satellite with attitude control. "
  "Errors of this size are normal for drag-lifetime work, because density models and solar forecasts are both uncertain. The design "
  "therefore uses a band: a short bound (3 kg, tumbling), the fitted value, and a long bound (5 kg, low-drag attitude, B = 0.0110).")
Hd("4.2 Design lifetime", 2)
figure("fig4_design_lifetime.png", 15, f"Figure 4. Decay from {ALT} km for a June 2027 launch.")
P(f"Launching in 2027, on the declining side of cycle 25, gives a gentle first few years and a long life for the altitude. "
  "The same satellite launched near the next maximum (around 2035) would come down much sooner. Launch date is therefore a design "
  "input, and the altitude choice should be rechecked once a launch slot is known.")

# ---------------- 5 ground segment & links
Hd("5. Ground segment and radio links")
ms = row["stations"]
P(f"At {ALT} km the satellite sees Malindi for {ms['Malindi']['contact_min_per_day']:.1f} min a day ({ms['Malindi']['passes_per_day']:.1f} passes, "
  f"mean {ms['Malindi']['mean_pass_min']:.1f} min) and Nairobi for {ms['Nairobi']['contact_min_per_day']:.1f} min "
  f"({ms['Nairobi']['passes_per_day']:.1f} passes). Being near the equator, both stations get two pass groups a day, one in the morning and "
  "one late in the evening; a station at high latitude would see more.")
x, u = BU.LINKS["xband"], BU.LINKS["uhf_down"]
xr = {r_["el"]: r_ for r_ in lk["xband"]}; ur = {r_["el"]: r_ for r_ in lk["uhf_down"]}
table(["Item", "X-band, 50 Mbps", "UHF, 9.6 kbps"],
      [["Frequency", "8.2 GHz (EESS band)", "437 MHz"],
       ["Transmit power / antenna", f"{x['p_w']:.0f} W / {x['g_tx_dbi']:.0f} dBi patch", f"{u['p_w']:.0f} W / {u['g_tx_dbi']:.0f} dBi dipole"],
       ["EIRP", f"{xr[10]['eirp']:.1f} dBW", f"{ur[10]['eirp']:.1f} dBW"],
       ["Slant range at 10°", f"{N['range10']:.0f} km", f"{N['range10']:.0f} km"],
       ["Free-space loss at 10°", f"{xr[10]['fspl']:.1f} dB", f"{ur[10]['fspl']:.1f} dB"],
       ["Other losses", f"{x['l_pol_db']+x['l_point_db']+x['l_atm_db']:.1f} dB (incl. 3 dB rain)", f"{u['l_pol_db']+u['l_point_db']+u['l_atm_db']:.1f} dB"],
       ["Ground antenna / G/T", f"{x['dish_m']} m dish, {xr[10]['gt']:.1f} dB/K", f"{u['g_rx_dbi']:.0f} dBi Yagi, {ur[10]['gt']:.1f} dB/K"],
       ["Required Eb/N0 + implementation", f"{x['ebn0_req_db']+x['impl_db']:.1f} dB", f"{u['ebn0_req_db']+u['impl_db']:.1f} dB"],
       ["Margin at 10° / 30° / 90°", f"{xr[10]['margin']:.1f} / {xr[30]['margin']:.1f} / {xr[90]['margin']:.1f} dB",
        f"{ur[10]['margin']:.1f} / {ur[30]['margin']:.1f} / {ur[90]['margin']:.1f} dB"]],
      [5.2, 5.4, 5.4], size=8.5)
cap("Table 7. Link budgets (workbook sheet 5_Link, which recalculates at any elevation).")
figure("fig6_link_margin.png", 14.5, "Figure 6. Margin against elevation. The UHF link closes everywhere; 50 Mbps X-band only above about 25°.")
P(f"The X-band link at a fixed 50 Mbps fails below about {N['acm_min_el'][50]:.0f}° elevation, and the low-elevation part of a pass is most "
  "of its duration because the satellite spends longest near the horizon. Adaptive coding and modulation (ACM, as in DVB-S2) solves this: "
  f"the radio steps between 10, 25, 50 and 100 Mbps, choosing the fastest rate that keeps 3 dB margin. The thresholds are 10° (10 Mbps), "
  f"{N['acm_min_el'][25]:.0f}° (25), {N['acm_min_el'][50]:.0f}° (50) and {N['acm_min_el'][100]:.0f}° (100).")
vol = lk["xband_volume_gbit_per_day"]
table(["Scheme", "Daily volume (Gbit)"], [["Fixed 10 Mbps", f"{vol['fixed_10M']:.1f}"], ["Fixed 25 Mbps", f"{vol['fixed_25M']:.1f}"],
      ["Fixed 50 Mbps", f"{vol['fixed_50M']:.1f}"], ["Fixed 100 Mbps", f"{vol['fixed_100M']:.1f}"], ["Adaptive (ACM)", f"**{vol['acm']:.1f}**"]], [6, 4])
cap("Table 8. Daily X-band volume at Malindi over 60 days, 85 % protocol efficiency.")

# ---------------- 6 data
Hd("6. Data budget")
P(f"A scene is {BU.IMG['px_x']} × {BU.IMG['px_y']} pixels in {BU.IMG['bands']} bands (blue, green, red, near-infrared) at {BU.IMG['bits']} bits, "
  f"compressed losslessly 2:1: {N['scene']:.0f} Mbit, covering {N['swath']:.1f} km square. In strip mode the camera produces "
  f"{N['strip_rate']:.0f} Mbit/s.")
table(["Item", "Value"],
      [["Strip imaging over Kenya in daylight", f"{N['energy']['body_mounted_only']['strip_min_per_day']:.2f} min/day"],
       ["Strip data", f"{N['strip_gb']:.1f} Gbit/day"],
       ["Target accesses (10 targets)", f"{N['acc']:.2f} per day, {BU.SCENES_PER_ACCESS} scenes each"],
       ["Target data", f"{N['tgt_gb']:.1f} Gbit/day"],
       ["Total demand, Kenya", f"**{N['dem']:.1f} Gbit/day**"],
       ["Capacity, adaptive X-band at Malindi", f"**{N['cap']:.1f} Gbit/day** ({N['ratio']:.1f} × demand)"],
       ["Demand if imaging all of East Africa (×6 strip area)", f"{N['dem_reg']:.1f} Gbit/day ({N['ratio_reg']:.2f} × capacity ratio)"],
       ["On-board storage", f"{BU.STORAGE_GB} GB = {N['storage_days']:.0f} days of Kenya demand"]], [9, 7])
cap("Table 9. Data budget (workbook sheet 6_Data).")
P("A single satellite crosses Kenya in daylight only about once every two to three days, for up to about two minutes, so imaging Kenya alone uses a "
  "small part of the link. The headroom is a business case: the same satellite could sell images of the wider region. Doing so would "
  f"need {'a second X-band station (for example in Nairobi) or ' if N['ratio_reg'] < 1 else ''}careful tasking, and the deployable wings of section 7.")

# ---------------- 7 power
Hd("7. Power budget")
P(f"Generation assumes triple-junction GaAs cells at {BU.CELL_EFF*100:.1f} % efficiency, {BU.PACKING*100:.0f} % packing, and losses for pointing, "
  f"temperature, three years of radiation damage and power conversion. One sun-pointed 3U face then gives {N['gen_sun']:.1f} W in sunlight "
  f"at end of life, or {N['gen_avg']:.1f} W averaged over an orbit with the worst {row['eclipse_frac_max']*100:.1f} % eclipse.")
table(["Load", "Power (W)", "Duty", "Orbit average (W)"],
      [[n, f"{w:.2f}", f"{N['duty'][m]*100:.1f} %", f"{w*N['duty'][m]:.2f}"] for n, w, m in BU.LOADS]
      + [["**Total**", "", "", f"**{N['load']:.2f}**"]], [7.6, 2.4, 2.4, 3.2], size=8.3)
cap("Table 10. Loads by mode. Duty cycles come from the 60-day simulation (workbook sheet 4_Power).")
P(f"The margin is {N['p_margin']*100:.0f} %, above the usual 20 % at end of life. A time-stepped simulation over 60 days, with the panels turned "
  f"half away from the Sun while imaging or downlinking, gives a deepest discharge of {N['dod_sim']*100:.1f} %, against a 20 % limit for "
  f"long battery life. A hand calculation (whole eclipse plus a 7-minute X-band pass in shadow) gives {N['dod_hand']*100:.1f} %.")
figure("fig5_energy_balance.png", 14.5, "Figure 5. Battery charge around the deepest discharge of the 60-day run, which is an X-band pass in eclipse.")
import numpy as _np
_z = _np.load(os.path.join(FIG, "..", "data", "energy_sim_body_mounted_only.npz"))
_dark = (_z["xb"].astype(bool) & _z["ecl"].astype(bool)).sum() / _z["xb"].astype(bool).sum()
P(f"The deepest discharge comes from a Malindi pass at night. The orbit crosses Kenya at about 10:30 going south and about 22:30 going "
  f"north, so {_dark*100:.0f} % of the downlink time is in darkness. The battery has to carry the transmitter then.")
Hd("7.1 Deployable wings: not needed", 2)
P(f"Two deployable 3U wings would give three face-equivalents of panel and a {N['p_margin_wings']*100:.0f} % margin. They cost a deployment "
  "mechanism (a classic CubeSat failure point), more drag (shorter life), more mass and more money, and the baseline does not need the power. "
  "They become worth it only if the mission grows to regional imaging.")

# ---------------- 8 mass
Hd("8. Mass budget")
groups = {}
for n, s_, m in BU.MASS:
    groups[s_] = groups.get(s_, 0) + m
table(["Subsystem", "Mass (kg)", "Share"], [[k, f"{v:.2f}", f"{v/N['mass_cbe']*100:.0f} %"] for k, v in groups.items()]
      + [["Current best estimate", f"{N['mass_cbe']:.2f}", ""], ["With 10 % system margin", f"**{N['mass_total']:.2f}**", ""],
         ["3U limit (CDS Rev. 14.1)", "6.00", ""]], [6, 3, 3])
cap("Table 11. Mass by subsystem (item list in workbook sheet 3_Mass).")
P("The masses are typical of commercial CubeSat parts, not one supplier's datasheets. The camera (a 4-band imager with a 0.58 m focal length "
  "folded telescope) is the largest item, as in most Earth-observation CubeSats.")

# ---------------- 9 detumble
Hd("9. Detumbling after deployment")
P(f"A CubeSat leaves its deployer spinning, typically up to 10 °/s. Before it can point its panels or camera it must stop. The B-dot law "
  "uses only a magnetometer and three magnetorquer coils: it measures how fast the Earth's field appears to rotate in the body and drives "
  "a magnetic moment against that rotation, which removes kinetic energy.")
P("m = −(k / |B|) · d(B/|B|)/dt,   k* = 2 n (1 + sin ξ) J_min", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)
P(f"Here n is the orbital rate, ξ the orbit's inclination to the geomagnetic equator and J_min the smallest moment of inertia (Avanzini and "
  f"Giulietti, 2012). For this 4 kg 3U, k* = {dt['k_ref']:.2e} N·m·s. The simulation uses a tilted-dipole field, gravity-gradient torque, "
  f"{DTM.MAG_NOISE_T*1e9:.0f} nT magnetometer noise, {DTM.M_MAX} A·m² coils at {DTM.DUTY*100:.0f} % duty, and 40 random tip-off directions per gain.")
table(["Gain", "Median (h)", "Worst (h)", "Not done in 8 h", "Coils saturated, 1st orbit"],
      [[k_, (f"{v['median_h']:.2f}" if v['median_h'] < 99 else "> 8"), (f"{v['max_h']:.2f}" if v['max_h'] < 99 else "> 8"),
        f"{v['not_done']} of {v['n_runs']}", f"{v['sat_frac_first_orbit']*100:.1f} %"] for k_, v in dt["cases"].items()], [2.4, 2.6, 2.6, 3.2, 4.2])
cap("Table 12. Detumbling time from 10 °/s to below 0.5 °/s.")
figure("fig7_detumble.png", 15.5, "Figure 7. Body rate for 40 tip-off cases at k*, and worst-case time for each gain.")
P(f"The reference gain works (worst case {c1['max_h']:.1f} h, about two orbits) but is cautious for these coils. Three times k* finishes in "
  f"{c3['max_h']:.1f} h and saturates the coils only briefly. Ten times k* is barely faster, saturates more and leaves a higher residual rate, "
  "because a high gain also amplifies magnetometer noise. All cases settle near twice the orbital rate, which is the known end state of B-dot "
  "control; the reaction wheels take over from there. **3 k* is selected.**")

# ---------------- 10 limitations
Hd("10. Limitations")
for t in ("Spacecraft equipment is generic: masses, powers and efficiencies are class-typical values, not from one supplier.",
          "Taifa-1's starting orbit (489 × 506 km) comes from a secondary tracking site, and its mass and attitude history are not public, so the validation tests the method rather than calibrating it exactly.",
          "Solar activity after 2030 is a replay of cycle 25. The next cycle's real strength is unknown and is the largest single uncertainty in lifetime.",
          "Revisit counts geometric access only. Cloud cover, which is heavy over western Kenya in the long rains, would reduce usable images; a cloud-climatology model would be the next step.",
          "Link budgets use a fixed 3 dB rain allowance at X-band rather than an ITU-R P.618 calculation for Malindi.",
          "Use of the Malindi station and the radio frequencies would need agreements and an ITU filing; neither is addressed here.",
          "The detumble model uses a tilted dipole, not the full IGRF field, and omits aerodynamic and solar-pressure torques (small at this stage).",
          "Thermal design, radiation dose and structural loads are not analysed."):
    B(t)

# ---------------- 11 conclusions
Hd("11. Conclusions")
P(f"A 3U CubeSat at {ALT} km in a 10:30 sun-synchronous orbit can give Kenyan users {N['gsd']:.1f} m multispectral images of any of ten "
  f"sites at least every {row['worst_gap_d']:.0f} days, downlink everything it collects over Kenya through one X-band station, and run on "
  "body-mounted panels. The altitude is set by lifetime rules, not by image quality, and the lifetime model behind that choice has been tested "
  "against the real decay of Taifa-1. Two design decisions came out of the analysis rather than being assumed: adaptive-rate X-band, "
  "because a fixed-rate link does not close at the horizon, and no deployable wings, because the power is not needed.")
Hd("11.1 Next steps", 2)
for t in ("Add cloud climatology (e.g. from MODIS cloud fraction) to turn geometric revisit into usable-image revisit.",
          "Replace the rain allowance with ITU-R P.618 for Malindi.",
          "Recheck the lifetime once a launch date is known, and add a drag-sail option if a later launch moves the design outside the 5-year rule.",
          "Design the pointing controller (reaction wheels) that takes over after detumbling, and size the wheels for the imaging slews."):
    B(t)

# ---------------- refs
Hd("References")
for t in ("Avanzini, G. and Giulietti, F. (2012). Magnetic detumbling of a rigid spacecraft. Journal of Guidance, Control, and Dynamics, 35(4), 1326-1334.",
          "Cal Poly CubeSat Program (2022). CubeSat Design Specification, Rev. 14.1.",
          "CelesTrak. Satellite catalogue (SATCAT) entry for NORAD 56208, and space-weather data SW-All.csv. celestrak.org.",
          "Emmert, J. T. et al. (2021). NRLMSIS 2.0: A whole-atmosphere empirical model of temperature and neutral species densities. Earth and Space Science, 8.",
          "King-Hele, D. (1987). Satellite Orbits in an Atmosphere: Theory and Applications. Blackie.",
          "Natural Earth. 1:50m Cultural Vectors, Admin 0 – Countries. naturalearthdata.com (public domain).",
          "NOAA Space Weather Prediction Center. Predicted solar cycle (F10.7). services.swpc.noaa.gov.",
          "US Federal Communications Commission (2022). Second Report and Order on mitigation of orbital debris (5-year rule), FCC 22-74.",
          "Vallado, D. A., Crawford, P., Hujsak, R. and Kelso, T. S. (2006). Revisiting Spacetrack Report #3. AIAA 2006-6753.",
          "Wertz, J. R., Everett, D. F. and Puschell, J. J. (eds.) (2011). Space Mission Engineering: The New SMAD. Microcosm Press."):
    P(t, size=9.5, after=3)

doc.save(OUT)
print("saved", OUT)
