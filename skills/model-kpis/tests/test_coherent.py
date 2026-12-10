"""Reconciliation layout first met at Coherent (COHR): the basis is a phrase at the end of the label ('Operating income
on GAAP basis' ... 'Operating income on non-GAAP basis'), and the table has five dated columns: this quarter, the PRIOR
quarter, the year-ago quarter, this year, last year. No release from fiscal 2020 on was read."""
import json, os, subprocess, sys

import openpyxl

from mdtable import table_rows
from ng_extract import blocks

SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "scripts")

TABLE = """**Reconciliation of GAAP Measures to Non-GAAP Measures**

|  |  | THREE MONTHS ENDED |  |  | YEAR ENDED |  |
| --- | --- | --- | --- | --- | --- | --- |
| $ Millions, except per share amounts (unaudited) |  | Jun 30,2026 |  |  | Mar 31,2026 |  |  | Jun 30,2025 |  |  | Jun 30,2026 |  |  | Jun 30,2025 (1) |  |
| Gross margin on GAAP basis |  | $ | 787.1 |  |  | $ | 679.9 |  |  | $ | 546.1 |  |  | $ | 2,669.0 |  |  | $ | 2,043.3 |  |
| Share-based compensation |  |  | 7.4 |  |  |  | 6.4 |  |  |  | 5.8 |  |  |  | 26.0 |  |  |  | 22.5 |  |
| Amortization of acquired intangibles |  |  | 28.1 |  |  |  | 27.9 |  |  |  | 30.3 |  |  |  | 111.5 |  |  |  | 136.5 |  |
| Gross margin on non-GAAP basis |  | $ | 822.6 |  |  | $ | 714.2 |  |  | $ | 582.2 |  |  | $ | 2,806.5 |  |  | $ | 2,202.3 |  |
| Research & development on GAAP basis |  | $ | 216.4 |  |  | $ | 186.0 |  |  | $ | 155.7 |  |  | $ | 723.0 |  |  | $ | 581.9 |  |
| Share-based compensation |  |  | (8.1 | ) |  |  | (7.6 | ) |  |  | (6.0 | ) |  |  | (29.7 | ) |  |  | (27.6 | ) |
| Research & development on non-GAAP basis |  | $ | 208.3 |  |  | $ | 178.4 |  |  | $ | 149.7 |  |  | $ | 693.3 |  |  | $ | 554.3 |  |
| Operating income on GAAP basis |  | $ | 253.9 |  |  | $ | 200.8 |  |  | $ | 6.1 |  |  | $ | 897.9 |  |  | $ | 289.9 |  |
| Share-based compensation |  |  | 53.9 |  |  |  | 50.6 |  |  |  | 44.3 |  |  |  | 193.8 |  |  |  | 161.0 |  |
| Restructuring charges(4) |  |  | 138.0 |  |  |  | 114.7 |  |  |  | 224.7 |  |  |  | 365.2 |  |  |  | 586.0 |  |
| Operating income on non-GAAP basis |  | $ | 445.8 |  |  | $ | 366.1 |  |  | $ | 275.1 |  |  | $ | 1,456.9 |  |  | $ | 1,036.9 |  |
| Net earnings attributable to Coherent Corp. on GAAP basis |  | $ | 240.5 |  |  | $ | 191.4 |  |  | $ | (95.6 | ) |  | $ | 805.0 |  |  | $ | 49.4 |  |
| Share-based compensation |  |  | 53.9 |  |  |  | 50.6 |  |  |  | 44.3 |  |  |  | 193.8 |  |  |  | 161.0 |  |
| Tax impact of non-GAAP measures(8) |  |  | 56.8 |  |  |  | 34.2 |  |  |  | 243.6 |  |  |  | 97.8 |  |  |  | 482.2 |  |
| Net earnings attributable to Coherent Corp. on non-GAAP basis |  | $ | 351.2 |  |  | $ | 276.2 |  |  | $ | 192.3 |  |  | $ | 1,096.6 |  |  | $ | 692.6 |  |
| Per share data: |  |  |  |  |  |  |  |  |  |  |
| Net earnings on GAAP basis |  |  |  |  |  |  |  |  |  |  |
| Basic Earnings Per Share |  | $ | 1.23 |  |  | $ | 1.01 |  |  | $ | (0.83 | ) |  | $ | 4.34 |  |  | $ | (0.52 | ) |
| Diluted Earnings Per Share |  | $ | 1.19 |  |  | $ | 0.97 |  |  | $ | (0.83 | ) |  | $ | 4.12 |  |  | $ | (0.52 | ) |
| Net earnings on non-GAAP basis |  |  |  |  |  |  |  |  |  |  |
| Basic Earnings Per Share |  | $ | 1.79 |  |  | $ | 1.45 |  |  | $ | 1.02 |  |  | $ | 5.99 |  |  | $ | 3.64 |  |
| Diluted Earnings Per Share |  | $ | 1.74 |  |  | $ | 1.41 |  |  | $ | 1.00 |  |  | $ | 5.61 |  |  | $ | 3.53 |  |
"""


def by_key(text):
    out = {}
    for key, rows in blocks(table_rows(text)): out.setdefault(key, []).append(rows)
    return out


def test_rows_tagged_on_gaap_basis_and_on_non_gaap_basis_are_walks():
    b = by_key(TABLE)
    gp, oi, ni = b["non-gaap gross profit"][0], b["non-gaap operating income"][0], b["non-gaap net income"][0]
    assert gp[0][2][0] == 787.1 and gp[-1][2][0] == 822.6 and len(gp) == 4      # 'Gross margin' is the model's gross profit
    assert oi[0][2][0] == 253.9 and oi[-1][2][0] == 445.8
    assert ni[0][2][0] == 240.5 and ni[-1][2][0] == 351.2                       # 'Net earnings' is net income
    for w in (gp, oi, ni): assert abs(sum(r[2][0] for r in w[:-1]) - w[-1][2][0]) < 0.05
    # the expense walks ('Research & development on GAAP basis' ...) are not earnings reconciliations
    assert len(b["non-gaap gross profit"]) == 1 and len(b["non-gaap operating income"]) == 1 and len(b["non-gaap net income"]) == 1
    assert not any("research" in k for k in b)


def test_diluted_eps_under_the_non_gaap_heading_is_the_reported_adjusted_eps():
    # two 'Diluted Earnings Per Share' rows, one under 'Net earnings on GAAP basis' and one under 'Net earnings on
    # non-GAAP basis': only the second is the adjusted figure
    eps = by_key(TABLE)["reported non-gaap eps"]
    assert len(eps) == 1 and eps[0][0][2] == [1.74, 1.41, 1.00, 5.61, 3.53]


def test_five_dated_columns_are_placed_by_their_dates(tmp_path):
    # read by position, the second column (the PRIOR quarter, March 2026) was taken as the year-ago quarter and the
    # third as this year's total
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    hdr = ["Q1 25", "Q2 25", "Q3 25", "Q4 25", 2025, None, "Q1 26", "Q2 26", "Q3 26", "Q4 26", 2026]
    for i, h in enumerate(hdr): ws.cell(1, 3 + i, h)
    ws["A2"] = "INCOME STATEMENT"; ws["B4"] = "Gross Profit"; ws["B5"] = "Operating Income"; ws["B6"] = "Net Income"
    for col, gp, oi, ni in ((6, 546.1, 6.1, -95.6), (7, 2043.3, 289.9, 49.4), (11, 679.9, 200.8, 191.4), (12, 787.1, 253.9, 240.5), (13, 2669.0, 897.9, 805.0)):
        ws.cell(4, col, gp); ws.cell(5, col, oi); ws.cell(6, col, ni)
    ws["A8"] = "BALANCE SHEET"
    m = str(tmp_path / "TEST_model.xlsx"); wb.save(m)
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    (src / "2026 Q4 TEST release 2026-08-12.md").write_text(TABLE)
    w = str(tmp_path / "w")
    subprocess.run([sys.executable, os.path.join(SCRIPTS, "ng_extract.py"), "--src", str(tmp_path / "src"), "--model", m, "--work", w], check=True, capture_output=True)
    C = json.load(open(os.path.join(w, "candidates.json")))["candidates"]
    oi = {(c["period"], c["basis"]): c for c in C if c["metric"] == "non-gaap operating income"}
    assert set(oi) == {("Q4 26", "3M"), ("Q3 26", "3M"), ("Q4 25", "3M"), ("FY 26", "FY"), ("FY 25", "FY")}
    assert oi[("Q4 26", "3M")]["end"] == 445.8 and oi[("Q4 26", "3M")]["vintage"] == "current"
    assert oi[("Q3 26", "3M")]["start"] == 200.8 and oi[("Q3 26", "3M")]["vintage"] == "comparative"
    assert oi[("Q4 25", "3M")]["end"] == 275.1 and oi[("FY 26", "FY")]["end"] == 1456.9 and oi[("FY 25", "FY")]["start"] == 289.9
    assert all(c["start_matches_model"] is True for c in oi.values())
    eps = {(c["period"], c["basis"]): c["value"] for c in C if c["metric"] == "reported non-gaap eps"}
    assert eps == {("Q4 26", "3M"): 1.74, ("Q3 26", "3M"): 1.41, ("Q4 25", "3M"): 1.00, ("FY 26", "FY"): 5.61, ("FY 25", "FY"): 3.53}
