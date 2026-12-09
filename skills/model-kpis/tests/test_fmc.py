"""Reconciliation layout first met at FMC: no row starts with 'GAAP' or 'Non-GAAP'. The basis is a tag at the end of
the label ('Net income (loss) (GAAP)' ... 'Adjusted EBITDA (Non-GAAP)'), the release spells EBITDA out in words, and
adjusted net income is called 'Adjusted after-tax earnings'. None of FMC's reconciliations was read."""
from mdtable import table_rows
from ng_extract import blocks

EBITDA = """| (In millions) | 2025 |  | 2024 |
| --- | --- | --- | --- |
| Net income (loss) (GAAP) | $ | (1,721.0) |  |  | $ | (16.1) |  |
| Restructuring and other charges (income) (1) | 1,641.8 |  |  | 61.2 |  |
| Discontinued operations, net of income taxes | 32.6 |  |  | 45.6 |  |
| Interest expense, net | 64.4 |  |  | 51.8 |  |
| Depreciation and amortization | 43.1 |  |  | 43.1 |  |
| Provision (benefit) for income taxes | 219.5 |  |  | 153.3 |  |
| Adjusted earnings from continuing operations, before interest, income taxes, depreciation and amortization, and noncontrolling interests (non-GAAP) (3) | $ | 280.4 |  |  | $ | 338.9 |  |
"""

TENQ = """| Net income (loss) | $ | (3.1) |  |  | $ | 195.9 |  |
| Basic earnings per share | $ | (0.02) |  |  | $ | 1.56 |  |

| Net income (loss) (GAAP) | $ | (3.1) |  |  | $ | 195.9 |  |
| Adjustments to arrive at Adjusted EBITDA (Non-GAAP): |  |  |  |  |
| Restructuring and other charges (income) | 39.5 |  |  | 10.5 |  |
| Interest expense, net | 61.7 |  |  | 51.4 |  |
| Depreciation and amortization | 62.5 |  |  | 103.9 |  |
| Adjusted EBITDA (Non-GAAP)(2) | $ | 160.6 |  |  | $ | 361.7 |  |
"""

EARNINGS = """| Net income (loss) attributable to FMC stockholders (GAAP) | $ | (1,720.8) |  |  | $ | (16.3) |  |
| Corporate special charges (income): |  |  |  |  |
| Restructuring and other charges (income) (a) | 1,641.8 |  |  | 61.2 |  |
| Tax adjustment (f) | 229.5 |  |  | 179.7 |  |
| Adjusted after-tax earnings from continuing operations attributable to FMC stockholders (non-GAAP) (1) | $ | 150.5 |  |  | $ | 224.6 |  |
| Diluted earnings per common share (GAAP) | $ | (13.74) |  |  | $ | (0.13) |  |
| Restructuring and other charges (income) | 13.11 |  |  | 0.49 |  |
| Diluted adjusted after-tax earnings from continuing operations per share, attributable to FMC stockholders (non-GAAP) | $ | 1.20 |  |  | $ | 1.79 |  |
| Average number of shares outstanding used in diluted adjusted after-tax earnings from continuing operations per share computations (2) | 125.6 |  |  | 125.5 |  |
"""


def by_key(text):
    out = {}
    for key, rows in blocks(table_rows(text)): out.setdefault(key, []).append(rows)
    return out


def test_ebitda_spelled_out_between_gaap_and_non_gaap_tags_is_adjusted_ebitda():
    # the release never writes 'EBITDA' in the table: the total is 'Adjusted earnings ..., before interest, income
    # taxes, depreciation and amortization, and noncontrolling interests (non-GAAP)'
    b = by_key(EBITDA)["adjusted ebitda"]
    assert len(b) == 1
    rows = b[0]
    assert rows[0][2] == [-1721.0, -16.1] and rows[-1][2] == [280.4, 338.9]
    assert abs(sum(r[2][0] for r in rows[:-1]) - 280.4) < 0.05          # the walk adds up, so every line was kept


def test_a_gaap_tagged_net_income_row_starts_a_new_walk():
    # FMC 10-Q: the income statement's own 'Net income (loss)' opened a walk that ran through the whole filing to
    # 'Adjusted EBITDA (Non-GAAP)', so the items never added up. The tagged row is where the reconciliation starts.
    rows = by_key(TENQ)["adjusted ebitda"][0]
    assert [lab for _, lab, v in rows if v][0] == "Net income (loss) (GAAP)"
    assert not any("per share" in lab for _, lab, _ in rows)
    assert abs(sum(r[2][0] for r in rows[:-1] if r[2]) - 160.6) < 0.05


def test_adjusted_after_tax_earnings_is_non_gaap_net_income_with_its_eps_and_shares():
    b = by_key(EARNINGS)
    rows = b["non-gaap net income"][0]
    assert rows[0][2][0] == -1720.8 and rows[-1][2][0] == 150.5
    assert b["reported non-gaap eps"][0][0][2] == [1.20, 1.79]
    assert b["non-gaap diluted shares"][0][0][2] == [125.6, 125.5]


def test_other_gaap_tagged_rows_do_not_start_a_walk():
    # 'Total Revenue Change (GAAP)' / 'Organic Revenue Change (Non-GAAP)' and the cash-flow walk to free cash flow
    # carry the same tags; only a net income row starts an earnings reconciliation
    text = ("| Total Revenue Change (GAAP) | (32) | % |\n| Organic Revenue Change (Non-GAAP) | (31) | % |\n\n"
            "| Cash provided (required) by operating activities of continuing operations (GAAP) | $ | (142.9) |\n"
            "| Capital expenditures | (20.0) |\n| Free cash flow (Non-GAAP) | $ | (187.8) |\n")
    assert blocks(table_rows(text)) == []


def test_a_walk_from_the_shareholders_net_income_starts_at_the_models_net_income(tmp_path):
    # 'Net income (loss) attributable to FMC stockholders (GAAP)' is the model's consolidated net income less the
    # minority holders' share. The built bridge always starts at the model's Net Income row, so without a line for the
    # minority share every adjusted-earnings total would miss the reported figure by that amount (1.5 in FY 25).
    import json, os, subprocess, sys
    import openpyxl
    scripts = os.path.join(os.path.dirname(__file__), "..", "scripts")
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    for i, h in enumerate(["Q1 25", "Q2 25", "Q3 25", "Q4 25", 2025]): ws.cell(1, 3 + i, h)
    ws["A2"] = "INCOME STATEMENT"; ws["B5"] = "Net Income"; ws["B6"] = "(-) Net Income to Noncontrolling Interests"
    ws.cell(5, 3, 100.0); ws.cell(6, 3, -1.5)                 # Q1 25: consolidated 100.0, minority share 1.5
    ws["A8"] = "BALANCE SHEET"
    m = str(tmp_path / "TEST_model.xlsx"); wb.save(m)
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    (src / "2025 Q1 TEST release 2025-04-30.md").write_text(
        "RECONCILIATION OF NON-GAAP FINANCIAL MEASURES\n\n| (In millions) | 2025 |  | 2024 |\n| --- | --- | --- | --- |\n"
        "| Net income (loss) attributable to TEST stockholders (GAAP) | $ | 98.5 |  |  | $ | 50.0 |  |\n"
        "| Restructuring and other charges (income) (a) | 10.0 |  |  | 5.0 |  |\n"
        "| Adjusted after-tax earnings from continuing operations attributable to TEST stockholders (non-GAAP) | $ | 108.5 |  |  | $ | 55.0 |  |\n")
    w = str(tmp_path / "w")
    subprocess.run([sys.executable, os.path.join(scripts, "ng_extract.py"), "--src", str(tmp_path / "src"), "--model", m, "--work", w],
                   check=True, capture_output=True)
    C = [c for c in json.load(open(os.path.join(w, "candidates.json")))["candidates"] if c["metric"] == "non-gaap net income"]
    cur = next(c for c in C if c["period"] == "Q1 25")
    assert cur["start"] == 100.0 and cur["start_matches_model"] is True and cur["end"] == 108.5
    assert [(lab, v) for lab, v, _ in cur["items"]][0] == \
        ("Net income attributable to noncontrolling interests (the walk starts from the shareholders' share)", -1.5)
    assert abs(cur["start"] + sum(v for _, v, _ in cur["items"]) - cur["end"]) < 0.05
    old = next(c for c in C if c["period"] == "Q1 24")        # no model figures for Q1 24: left as printed
    assert old["start"] == 50.0 and len(old["items"]) == 1
