"""Release layouts first met at Charter Communications (CHTR)."""
import json
import os
import subprocess
import sys

import openpyxl

SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "scripts")

RELEASE = """UNAUDITED RECONCILIATION OF NON-GAAP MEASURES TO GAAP MEASURES
(dollars in millions)

|  | Three Months Ended June 30, |  | Six Months Ended June 30, |
| --- | --- | --- | --- |
|  | 2017 |  | 2016 |  | 2017 |  | 2016 |
| Consolidated net income | $ | 195 |  |  | $ | 3,114 |  |  | $ | 406 |  |  | $ | 2,926 |  |
| Plus: Interest expense, net | 749 |  |  | 593 |  |  | 1,462 |  |  | 1,047 |  |
| Income tax (benefit) expense | 48 |  |  | (3,179 | ) |  | 73 |  |  | (3,151 | ) |
| Depreciation and amortization | 2,595 |  |  | 1,436 |  |  | 5,145 |  |  | 1,975 |  |
| Stock compensation expense | 65 |  |  | 63 |  |  | 134 |  |  | 87 |  |
| Other, net | 195 |  |  | 193 |  |  | 281 |  |  | 219 |  |
| Adjusted EBITDA (a) | 3,847 |  |  | 2,220 |  |  | 7,501 |  |  | 3,103 |  |
"""


def test_a_walk_from_consolidated_net_income_is_read(tmp_path):
    # CHTR 2016-17 releases: the Adjusted EBITDA reconciliation starts from 'Consolidated net income' (net income before
    # noncontrolling interests). The word 'Consolidated' hid the starting line, so the block was reported as 'items do not
    # add up' and nine periods (Q2 2016 to FY 2017) had no Adjusted EBITDA at all.
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    (src / "2017 Q2 TEST release 2017-07-27.md").write_text(RELEASE)
    m = str(tmp_path / "TEST_model.xlsx")
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    for i, h in enumerate(["Q1 16", "Q2 16", "Q3 16", "Q4 16", 2016, None, "Q1 17", "Q2 17", "Q3 17", "Q4 17", 2017]):
        ws.cell(1, 3 + i, h)
    ws["A2"] = "INCOME STATEMENT"; ws["B5"] = "Net income"
    ws.cell(5, 4, 3114); ws.cell(5, 10, 195)
    ws["A8"] = "BALANCE SHEET"; wb.save(m)
    w = str(tmp_path / "w")
    subprocess.run([sys.executable, os.path.join(SCRIPTS, "ng_extract.py"), "--src", str(tmp_path / "src"), "--model", m, "--work", w],
                   check=True, capture_output=True)
    C = json.load(open(os.path.join(w, "candidates.json")))["candidates"]
    by = {(c["metric"], c["period"], c["basis"]): c for c in C}
    e = by[("adjusted ebitda", "Q2 17", "3M")]
    assert e["start"] == 195 and e["end"] == 3847 and e["start_matches_model"] is True
    assert abs(e["start"] + sum(x[1] for x in e["items"]) - 3847) < 0.001 and len(e["items"]) == 5
    assert by[("adjusted ebitda", "Q2 16", "3M")]["end"] == 2220
