"""Reconciliation layout first met at Universal Health Services (UHS): a 'Schedule of Non-GAAP Supplemental Information'
with one two-column table per period length. EBITDA is walked from a plain 'Net income attributable to UHS' row;
adjusted net income is walked in alternating 'Amount | Per Diluted Share' columns whose header is split over two rows,
with a printed 'Subtotal adjustments' row. Nothing was read from any of its 46 releases."""
import json, os, subprocess, sys

import openpyxl

from ng_extract import blocks, interleaved_tables, interleaved_candidates

SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "scripts")
S = {"path": "Press Releases/_md/2025 Q2 TEST release 2025-07-28.md", "type": "release"}

EBITDA = """| Test Health, Inc. |  |
| --- | --- |
| Schedule of Non-GAAP Supplemental Information ("Supplemental Schedule") |  |
| For the {N} Months ended June 30, 2025 and 2024 |  |
| (in thousands, except per share amounts) |  |
| (unaudited) |  |
| Calculation of Earnings/Adjusted Earnings Before Interest, Taxes, Depreciation and Amortization ("EBITDA/Adjusted EBITDA net of NCI") |  |
|  | {N} months ended |  |  | % Net |  |  | {N} months ended |  |  | % Net |  |
|  | June 30, 2025 |  |  | revenues |  |  | June 30, 2024 |  |  | revenues |  |
| Net income attributable to THI | $ | {a0} |  |  |  |  |  | $ | {b0} |  |  |  |  |
| Depreciation and amortization |  | 150,000 |  |  |  |  |  |  | 140,000 |  |  |  |  |
| Interest expense, net |  | 40,000 |  |  |  |  |  |  | 45,000 |  |  |  |  |
| Provision for income taxes |  | 110,000 |  |  |  |  |  |  | 90,000 |  |  |  |  |
| EBITDA net of NCI | $ | {a1} |  |  |  | 15.6 | % |  | $ | {b1} |  |  |  | 14.9 | % |
| Other (income) expense, net |  | (5,000 | ) |  |  |  |  |  | 2,000 |  |  |  |  |
| Adjusted EBITDA net of NCI | $ | {a2} |  |  |  | 15.5 | % |  | $ | {b2} |  |  |  | 15.0 | % |
| Net revenues | $ | 4,284,000 |  |  |  |  |  | $ | 3,908,000 |  |  |  |  |
"""
NET = """| Calculation of Adjusted Net Income Attributable to THI |  |
|  | {N} months ended |  |  | {N} months ended |  |
|  | June 30, 2025 |  |  | June 30, 2024 |  |
|  |  |  |  | Per |  |  |  |  |  | Per |  |
|  | Amount |  |  | Diluted Share |  |  | Amount |  |  | Diluted Share |  |
| Net income attributable to THI | $ | {a0} |  |  | $ | 5.43 |  |  | $ | 4.26 |  |
| Plus/minus after-tax adjustments: |  |  |  |  |  |  |  |  |  |  |  |
| (Gain) loss on marketable equity securities |  | (2,000 | ) |  |  | (0.03 | ) |  |  | 1,500 |  |  |  | 0.02 |  |
| Impact of ASU 2016-09, net |  | (1,000 | ) |  |  | (0.02 | ) |  |  | - |  |  |  | - |  |
| Subtotal adjustments |  | (3,000 | ) |  |  | (0.05 | ) |  |  | 1,500 |  |  |  | 0.02 |  |
| Adjusted net income attributable to THI | $ | {a3} |  |  | $ | 5.38 |  |  | $ | {b3} |  |  | $ | 4.28 |  |
"""
NET = NET.replace("| $ | 4.26 |  |", "| $ | {b0} |  |  | $ | 4.26 |  |")
Q = dict(N="Three", a0="350,000", b0="290,000", a1="650,000", b1="565,000", a2="645,000", b2="567,000", a3="347,000", b3="291,500")
H = dict(N="Six", a0="670,000", b0="550,000", a1="970,000", b1="825,000", a2="965,000", b2="827,000", a3="667,000", b3="551,500")
RELEASE = EBITDA.format(**Q) + NET.format(**Q) + "\n* * *\n\n" + EBITDA.format(**H) + NET.format(**H)


def test_a_plain_net_income_attributable_to_the_company_row_starts_the_ebitda_walk():
    # the income statement above prints 'Net income', the minority share and 'Net income attributable to UHS'; the EBITDA
    # table further down starts again from 'Net income attributable to UHS'. The walk used to run from the income
    # statement's 'Net income' through every table between, so nothing footed (172 tables set aside).
    rows = [(10, "Net income", [360.0, 300.0]), (11, "Less: Net income attributable to noncontrolling interests", [10.0, 10.0]),
            (12, "Net income attributable to THI", [350.0, 290.0]), (13, "Diluted earnings per share attributable to THI", [5.43, 4.26]),
            (40, "Net income attributable to THI", [350.0, 290.0]), (41, "Depreciation and amortization", [150.0, 140.0]),
            (42, "Interest expense, net", [40.0, 45.0]), (43, "Provision for income taxes", [110.0, 90.0]),
            (44, "EBITDA net of NCI", [650.0, 565.0]), (45, "Other (income) expense, net", [-5.0, 2.0]),
            (46, "Adjusted EBITDA net of NCI", [645.0, 567.0]), (47, "Net revenues", [4284.0, 3908.0])]
    got = [r for k, r in blocks(rows) if k == "adjusted ebitda"]
    assert len(got) == 1 and got[0][0][0] == 40 and got[0][-1][0] == 46
    # the minority holders' own line is not a start
    assert not any(r[0][0] == 11 for k, r in blocks(rows))


def test_amount_and_per_diluted_share_columns_with_the_header_on_two_rows_are_interleaved():
    # '| Per |' on one header row and '| Amount | Diluted Share |' on the next: the same alternating layout as a
    # 'per diluted share' header in one cell. Read as plain columns, 5.43 a share became a period's net income.
    assert len(interleaved_tables(RELEASE)) == 2
    cands, unresolved = interleaved_candidates(RELEASE, S, "Q2 25")
    ni = {(c["period"], c["basis"]): c for c in cands if c["metric"] == "non-gaap net income"}
    assert set(ni) == {("Q2 25", "3M"), ("Q2 24", "3M")}            # the six-month table is not the quarter's
    q = ni[("Q2 25", "3M")]
    assert q["start"] == 350.0 and q["end"] == 347.0                # thousands to millions
    # the printed 'Subtotal adjustments' is not an adjustment: the two lines alone foot to the total
    assert [lab for lab, _, _ in q["items"]] == ["(Gain) loss on marketable equity securities", "Impact of ASU 2016-09, net"]
    assert abs(q["start"] + sum(v for _, v, _ in q["items"]) - q["end"]) < 1e-6
    assert ("Impact of ASU 2016-09, net", 0.0) in [(lab, v) for lab, v, _ in ni[("Q2 24", "3M")]["items"]]   # a hyphen is zero and keeps its place
    eps = {(c["period"], c["basis"]): c["value"] for c in cands if c["metric"] == "reported non-gaap eps"}
    assert eps == {("Q2 25", "3M"): 5.38, ("Q2 24", "3M"): 4.28}     # per share, never scaled


def test_the_release_is_read_against_the_model_and_the_six_month_tables_are_left_out(tmp_path):
    # end to end: the model's net income is consolidated (360) and its minority row -10; the walks start from the
    # shareholders' 350. Each bridge starts at the model's net income and takes the minority share out first. The six-month
    # EBITDA table has the same two columns as the quarter's: read as the quarter it would not match the model and would
    # mark the quarter's real figures as being on another basis.
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    for i, h in enumerate(["Q1 24", "Q2 24", "Q3 24", "Q4 24", 2024, None, "Q1 25", "Q2 25", "Q3 25", "Q4 25", 2025]): ws.cell(1, 3 + i, h)
    ws["A2"] = "INCOME STATEMENT"; ws["B5"] = "Net Income"; ws["B6"] = "(-) Net Income to Noncontrolling Interests"
    ws.cell(5, 10, 360.0); ws.cell(6, 10, -10.0); ws.cell(5, 4, 300.0); ws.cell(6, 4, -10.0); ws["A8"] = "BALANCE SHEET"
    m = str(tmp_path / "TEST_model.xlsx"); wb.save(m)
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    (src / "2025 Q2 TEST release 2025-07-28.md").write_text("Adjusted EBITDA and adjusted net income are non-GAAP measures.\n\n" + RELEASE)
    w = str(tmp_path / "w")
    subprocess.run([sys.executable, os.path.join(SCRIPTS, "ng_extract.py"), "--src", str(tmp_path / "src"), "--model", m, "--work", w], check=True, capture_output=True)
    out = json.load(open(os.path.join(w, "candidates.json")))
    for metric, end in (("adjusted ebitda", 645.0), ("non-gaap net income", 347.0)):
        C = [c for c in out["candidates"] if c["metric"] == metric and c["period"] == "Q2 25"]
        assert len(C) == 1, (metric, C)
        c = C[0]
        assert c["start"] == 360.0 and c["start_matches_model"] is True and c["end"] == end
        assert c["items"][0][0].startswith("Net income attributable to noncontrolling interests") and abs(c["items"][0][1] + 10.0) < 1e-6
        assert abs(c["start"] + sum(v for _, v, _ in c["items"]) - end) < 1e-6
        assert not any(lab.lower().startswith(("ebitda", "subtotal")) for lab, _, _ in c["items"])
    assert {(c["period"], c["basis"]) for c in out["candidates"] if c["metric"] in ("adjusted ebitda", "non-gaap net income")} == {("Q2 25", "3M"), ("Q2 24", "3M")}
    assert not any(c.get("start_matches_model") is False for c in out["candidates"] if c["period"] == "Q2 25")
    assert out["unresolved"] == []


def test_a_holders_row_restarts_a_walk_only_when_the_next_adjusted_total_is_ebitda():
    # a summary table prints 'Net income attributable to <company>' above 'Adjusted net income' (and 10-Qs print that walk
    # in '$ | EPS' columns): started as a plain walk, per-share figures became a period's net income and marked the
    # period's real figures as off the model's basis. Those walks belong to the readers that know their columns.
    rows = [(10, "Net income", [360.0, 300.0]), (20, "Net income attributable to THI", [350.0, 1.3]), (21, "Some adjustment", [5.0, 0.02]),
            (22, "Adjusted net income", [355.0, 1.32])]
    assert [r[0][0] for k, r in blocks(rows) if k == "non-gaap net income"] == [10]
    # the common holders' share (after preferred dividends) is not one main() can bridge to the model's net income
    rows = [(20, "Net income attributable to THI common shareholders", [350.0, 290.0]), (21, "Depreciation", [5.0, 6.0]), (22, "Adjusted EBITDA", [355.0, 296.0])]
    assert not blocks(rows)


def test_the_forecast_table_under_its_title_rows_is_not_a_periods_bridge():
    # the year-ahead forecast is laid out like the EBITDA walk, with 'Low | High' columns under four title rows. Read as
    # the quarter and the prior-year quarter, its start matched no model figure and marked the quarter's real adjusted
    # EPS and share count as being on another basis.
    from mdtable import table_rows
    from ng_extract import low_high_lines
    F = """| Test Health, Inc. |
| --- |
| Supplemental Non-GAAP Disclosures |
| 2026 Operating Results Forecast |
| (in thousands, except per share amounts) |
|  |  |  | Forecast For The Year Ending December 31, 2026 |  |  |
|  |  |  | Low |  |  | revenues |  |  | High |  |  | revenues |  |  |
| Net income attributable to THI | $ | 1,366,000 |  |  |  |  |  | $ | 1,479,000 |  |  |  |  |  |
| Depreciation and amortization |  |  |  | 671,000 |  |  |  |  |  |  | 671,000 |  |  |  |  |  |
| Adjusted EBITDA net of NCI | $ | 2,037,000 |  |  |  | 14.3 | % |  | $ | 2,150,000 |  |  |  | 14.8 | % |  |
"""
    assert not blocks(table_rows(F), outlook=low_high_lines(F))
    assert blocks(table_rows(F))                                     # without the outlook lines it would be a walk


def test_an_after_tax_subtotal_under_pre_tax_lines_is_not_an_adjustment():
    # the older wording: pre-tax lines with no per-share figure, then 'After-tax impact of ...' (their sum) with one.
    # Counted with its parts the walk did not add up and the quarter was set aside.
    old = NET.format(**Q).replace("| Subtotal adjustments |", "| After-tax impact of the items above |")
    cands, unresolved = interleaved_candidates(EBITDA.format(**Q) + old, S, "Q2 25")
    q = next(c for c in cands if c["metric"] == "non-gaap net income" and c["period"] == "Q2 25")
    assert len(q["items"]) == 2 and abs(q["start"] + sum(v for _, v, _ in q["items"]) - q["end"]) < 1e-6


def test_the_diluted_count_printed_on_its_own_row_stands_in_for_the_adjusted_count():
    # the release prints no count for adjusted EPS: 347,000 / 64,500 = 5.38, the GAAP diluted count from the earnings-per-
    # share footnote. Thousands of shares become millions; the six-month columns are not the quarter's.
    from ng_extract import interleaved_shares
    T = ("| (a) Earnings per share calculation: |  |  |  |  |  |  |  |  |  |  |  |  |\n"
         "| Weighted average number of common shares - basic |  |  | 63,900 |  |  |  | 67,100 |  |  |  | 64,200 |  |  |  | 67,300 |  |\n"
         "| Weighted average number of common shares and equiv. - diluted |  |  | 64,500 |  |  |  | 68,100 |  |  |  | 64,900 |  |  |  | 68,200 |  |\n")
    got = {(c["period"], c["basis"]): c["value"] for c in interleaved_shares(T, S, "Q2 25")}
    assert got == {("Q2 25", "3M"): 64.5, ("Q2 24", "3M"): 68.1}
