"""Release layouts first met at Schneider National (SNDR): its results table carries the units in the header row's
first cell and, from 2019, a 'Change' column after each pair of periods. Each test is the real release pattern."""
import json
import os
import subprocess
import sys

import openpyxl

from mdtable import table_rows
from ng_extract import scale_rows

SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "scripts")

THOUSANDS = """The following table sets forth, for the periods indicated, the Company's results of operations:

| (in thousands, except per share amounts) |  | Three Months Ended June 30, |  | Six Months Ended June 30, |
| --- | --- | --- | --- | --- |
|  |  | 2017 |  | 2016 |  | 2017 |  | 2016 |
| Net income |  | $ | 46,473 |  |  | $ | 44,167 |  |  | $ | 69,042 |  |  | $ | 72,306 |  |
| Adjusted net income |  | $ | 39,693 |  |  | $ | 44,167 |  |  | $ | 63,042 |  |  | $ | 72,306 |  |
| Adjusted diluted earnings per share |  | $ | 0.23 |  |  | $ | 0.28 |  |  | $ | 0.38 |  |  | $ | 0.46 |  |
| Weighted average diluted shares outstanding |  | 174,453 |  |  | 156,425 |  |  | 165,436 |  |  | 156,160 |  |
"""


def test_units_in_the_header_rows_first_cell_beside_a_date():
    # SNDR 2017 releases: '(in thousands, ...)' shares the header row with 'Three Months Ended June 30,'. The digits of
    # the date made the row look like data, so the table was read in millions: adjusted net income of 39,693 and
    # 174,453 million diluted shares (adjusted EPS of 0.0002 against a printed 0.23).
    rows, used = scale_rows(table_rows(THOUSANDS), THOUSANDS)
    by = {lab: v for _, lab, v in rows}
    assert by["Adjusted net income"][0] == 39.693
    assert by["Weighted average diluted shares outstanding"][0] == 174.453
    assert by["Adjusted diluted earnings per share"][0] == 0.23          # per-share amounts are never scaled


CHANGE = """The following table summarizes the Company's results of operations for the periods indicated.

|  |  | Three Months EndedDecember 31, |  | Year EndedDecember 31, |
| --- | --- | --- | --- | --- |
| (in millions, except ratios & per share amounts) |  | 2025 |  | 2024 |  | Change |  | 2025 |  | 2024 |  | Change |
| Net income |  | $ | 22.1 |  |  | $ | 32.6 |  |  | (32)% |  | $ | 103.6 |  |  | $ | 117.0 |  |  | (11)% |
| Adjusted net income |  | 23.4 |  |  | 34.5 |  |  | (32)% |  | 110.2 |  |  | 122.3 |  |  | (10)% |
| Adjusted diluted earnings per share |  | 0.13 |  |  | 0.20 |  |  | (35)% |  | 0.63 |  |  | 0.69 |  |  | (9)% |
| Weighted average diluted shares outstanding |  | 175.9 |  |  | 176.2 |  |  | (0.3) |  | 175.9 |  |  | 176.1 |  |  | (0.2) |
"""


def test_a_change_column_is_not_a_period(tmp_path):
    # SNDR Q4 releases from 2019: quarter, prior-year quarter, Change, year, prior year, Change. On most rows the change
    # is a percentage and drops out; on the share-count row it is a plain number (0.3 million fewer shares), which was
    # read as the full year's diluted share count: adjusted EPS of -367 for FY 2025 against a printed 0.63.
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    (src / "2025 Q4 TEST release 2026-01-29.md").write_text(CHANGE)
    m = str(tmp_path / "TEST_model.xlsx")
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    for i, h in enumerate(["Q1 24", "Q2 24", "Q3 24", "Q4 24", 2024, None, "Q1 25", "Q2 25", "Q3 25", "Q4 25", 2025]):
        ws.cell(1, 3 + i, h)
    ws["A2"] = "INCOME STATEMENT"; ws["B5"] = "Net income"
    ws.cell(5, 12, 22.1); ws.cell(5, 13, 103.6); ws.cell(5, 6, 32.6); ws.cell(5, 7, 117.0)
    ws["A8"] = "BALANCE SHEET"; wb.save(m)
    w = str(tmp_path / "w")
    subprocess.run([sys.executable, os.path.join(SCRIPTS, "ng_extract.py"), "--src", str(tmp_path / "src"), "--model", m, "--work", w],
                   check=True, capture_output=True)
    C = json.load(open(os.path.join(w, "candidates.json")))["candidates"]
    sh = {c["period"]: c["value"] for c in C if c["metric"] == "non-gaap diluted shares"}
    assert sh == {"Q4 25": 175.9, "Q4 24": 176.2, "FY 25": 175.9, "FY 24": 176.1}
