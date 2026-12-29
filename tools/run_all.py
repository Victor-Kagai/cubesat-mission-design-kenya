"""Rebuild everything from the data files, in order (about 15 minutes on a laptop).

    python tools/run_all.py            # full rebuild
    python tools/run_all.py --quick    # skip the slow orbit trade and detumble runs
"""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
quick = "--quick" in sys.argv

steps = [
    ([] if quick else ["orbit_trade.py"]),
    ["validate.py"],
    ["budgets.py"],
    ["links.py"],
    ([] if quick else ["detumble.py"]),
    ["build_figures.py"],
    ["build_workbook.py"],
    ["build_report.py", os.path.join(ROOT, "report", "Kagai_2026_CubeSat_Mission_Design.docx")],
    ["report_to_pdf.py", os.path.join(ROOT, "report", "Kagai_2026_CubeSat_Mission_Design.docx"),
     os.path.join(ROOT, "report", "Kagai_2026_CubeSat_Mission_Design.pdf")],
    ["build_project_report.py"],
]
for s in steps:
    if not s:
        continue
    print(">>", " ".join(s), flush=True)
    subprocess.run([sys.executable, os.path.join(HERE, s[0]), *s[1:]], cwd=HERE, check=True)
