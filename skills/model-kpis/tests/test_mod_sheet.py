"""model-kpis edits the MOD tab only, wherever it sits. model-summary puts a SUM tab first (the PM's one-page view), so a
kpis rerun on a finished model that picked the first sheet would read and insert rows into SUM. These tests build a
workbook whose first sheet is SUM and prove SUM is left alone; a workbook with no MOD tab must stop with a clear
message rather than guess."""
import glob
import os
import re
import subprocess
import sys

import openpyxl
import pytest

SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "scripts")


def run(script, *args):
    return subprocess.run([sys.executable, os.path.join(SCRIPTS, script), *args], capture_output=True, text=True)


def _model(path, with_mod=True):
    wb = openpyxl.Workbook(); summ = wb.active; summ.title = "SUM"
    summ["B4"] = "Non-GAAP Gross Profit"; summ["D4"] = 999            # a SUM line with the same label as MOD's
    ws = wb.create_sheet("MOD" if with_mod else "Other")
    for i, h in enumerate(["Q1 24", "Q2 24", "Q3 24", "Q4 24", 2024, "Q1 25", "Q2 25", "Q3 25", "Q4 25", 2025]):
        ws.cell(1, 4 + i, h)
    ws["A2"] = "INCOME STATEMENT"; ws["B4"] = "Revenue"
    ws["A6"] = "NON-GAAP METRICS"; ws["B8"] = "Non-GAAP Gross Profit"
    for i in range(10):
        ws.cell(4, 4 + i, 100 + i); ws.cell(8, 4 + i, 60 + i)
    ws["A10"] = "BALANCE SHEET"; ws["B11"] = "Cash"; ws["D11"] = 5
    wb.save(path)
    return path


SPEC = '[{"row": "Non-GAAP Gross Profit", "section": "NON-GAAP METRICS", "macro": "M"}]'


def test_analysis_rows_go_into_mod_not_the_first_sheet(tmp_path):
    model = _model(str(tmp_path / "m.xlsx")); out = str(tmp_path / "out.xlsx")
    r = run("analysis_rows.py", "--model", model, "--out", out, "--spec", SPEC)
    assert r.returncode == 0, r.stderr
    wb = openpyxl.load_workbook(out)
    assert wb.sheetnames[0] == "SUM"
    summ, mod = wb["SUM"], wb["MOD"]
    assert {c.coordinate: c.value for row in summ.iter_rows() for c in row if c.value is not None} == \
        {"B4": "Non-GAAP Gross Profit", "D4": 999}, "SUM was edited"
    assert mod["B9"].value == "% margin"


def test_no_mod_tab_stops_with_a_clear_message(tmp_path):
    model = _model(str(tmp_path / "m.xlsx"), with_mod=False); out = str(tmp_path / "out.xlsx")
    r = run("analysis_rows.py", "--model", model, "--out", out, "--spec", SPEC)
    assert r.returncode != 0 and "MOD" in (r.stdout + r.stderr)
    assert not os.path.exists(out)


def test_no_script_picks_a_sheet_by_position():
    """Every script that opens the user's model must find MOD by name (a SUM tab, or any tab the user adds, can sit
    first)."""
    bad = []
    for p in glob.glob(os.path.join(SCRIPTS, "*.py")):
        if os.path.basename(p) == "safe_save.py": continue      # shared copy; its one wb.active is a fresh blank workbook
        for i, line in enumerate(open(p), 1):
            if re.search(r"sheetnames\[0\]|worksheets\[0\]|wb\.active\b", line):
                bad.append(f"{os.path.basename(p)}:{i}")
    assert not bad, bad
