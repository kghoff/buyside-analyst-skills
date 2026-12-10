"""Release layouts first met at HEICO (HEI)."""
import json
import os
import subprocess
import sys

import openpyxl

SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "scripts")

RELEASE = """Non-GAAP Financial Measures (Unaudited)

(in thousands, except ratios)

|  | Three Months Ended July 31, |
| --- | --- |
| EBITDA Calculation | 2025 |  | 2024 |
| Net income attributable to HEICO | $177,341 |  |  | $136,577 |  |
| Plus: Depreciation and amortization | 49,767 |  |  | 44,310 |  |
| Plus: Net income attributable to noncontrolling interests | 13,339 |  |  | 11,240 |  |
| Plus: Interest expense | 31,701 |  |  | 36,788 |  |
| Plus: Income tax expense | 44,300 |  |  | 32,500 |  |
| EBITDA (a) | $316,448 |  |  | $261,415 |  |
|  | Nine Months Ended July 31, |
| EBITDA Calculation | 2025 |  | 2024 |
| Net income attributable to HEICO | $502,089 |  |  | $374,421 |  |
| Plus: Depreciation and amortization | 144,869 |  |  | 130,646 |  |
| Plus: Net income attributable to noncontrolling interests | 40,680 |  |  | 33,779 |  |
| Plus: Interest expense | 97,024 |  |  | 113,907 |  |
| Plus: Income tax expense | 103,400 |  |  | 85,500 |  |
| EBITDA (a) | $888,062 |  |  | $738,253 |  |
"""


def test_an_ebitda_walk_from_the_shareholders_net_income_to_plain_ebitda_is_read(tmp_path):
    # HEI: 'Net income attributable to HEICO' ... 'EBITDA (a)'. A walk from the shareholders' net income was only taken
    # when its total is an *adjusted* EBITDA (UHS); HEICO's total is plain 'EBITDA', so no period of its EBITDA was read.
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    (src / "2025 Q3 TEST release 2025-08-25.md").write_text(RELEASE)
    m = str(tmp_path / "TEST_model.xlsx")
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    for i, h in enumerate(["Q1 24", "Q2 24", "Q3 24", "Q4 24", 2024, None, "Q1 25", "Q2 25", "Q3 25", "Q4 25", 2025]):
        ws.cell(1, 3 + i, h)
    ws["A2"] = "INCOME STATEMENT"; ws["B5"] = "Net income"
    ws.cell(5, 5, 147.817); ws.cell(5, 11, 190.68)          # consolidated net income, before noncontrolling interests
    ws["A8"] = "BALANCE SHEET"; wb.save(m)
    w = str(tmp_path / "w")
    subprocess.run([sys.executable, os.path.join(SCRIPTS, "ng_extract.py"), "--src", str(tmp_path / "src"), "--model", m, "--work", w],
                   check=True, capture_output=True)
    C = json.load(open(os.path.join(w, "candidates.json")))["candidates"]
    by = {(c["metric"], c["period"], c["basis"]): c for c in C}
    e = by[("adjusted ebitda", "Q3 25", "3M")]
    assert e["end"] == 316.448
    assert abs(e["start"] + sum(x[1] for x in e["items"]) - 316.448) < 0.001
    assert by[("adjusted ebitda", "Q3 24", "3M")]["end"] == 261.415
    assert ("adjusted ebitda", "Q3 25", "YTD") not in by                  # the nine-month table is not a quarter


def test_a_number_printed_without_a_leading_zero_is_read_whole(tmp_path):
    # HEI prints leverage ratios below one as '.98' and '.25'. The check read '.98' as 98, so 22 correctly cited
    # values were rejected ('value 0.98 != 98 x 1').
    from kpi_check import check_entry
    d = tmp_path / "Press Releases" / "_md"; d.mkdir(parents=True)
    (d / "2019 Q2 TEST release 2019-05-28.md").write_text("| Net debt to EBITDA ratio (a) | .98 |  |  | 1.04 |  |\n")
    e = {"period": "Q2 19", "value": 0.98, "raw": ".98", "scale": 1, "file": "Press Releases/_md/2019 Q2 TEST release 2019-05-28.md", "line": 1}
    assert check_entry(e, str(tmp_path), None) is None
    e2 = dict(e, value=98.0)                                     # and 98 is still not what the line prints
    assert check_entry(e2, str(tmp_path), None) is not None
