"""Reconciliation shapes first met at Valvoline (VVV). From fiscal 2023 its releases reconcile from 'income from
continuing operations' (the business it sold is a discontinued operation), with lettered footnote marks on the totals;
none of those tables was read, so the model had no adjusted EBITDA after fiscal 2022. Each test is the real pattern."""
from ng_extract import blocks, clean, from_continuing

# VVV Q4 2025 release, Table 7 (line number, label, values)
EBITDA = [(1, "Reported net revenues (a)", [453.8, 435.5, 1710.3, 1619.0]),
          (2, "Income from continuing operations", [25.6, 89.1, 214.8, 214.5]),
          (3, "Add:", []),
          (4, "Income tax expense", [11.6, 26.2, 77.5, 69.1]),
          (5, "Net interest and other financing expenses", [21.0, 18.0, 74.0, 71.9]),
          (6, "Depreciation and amortization", [32.8, 28.8, 119.4, 105.9]),
          (7, "EBITDA from continuing operations (b) (c)", [91.0, 162.1, 485.7, 461.4]),
          (8, "Key items:", []),
          (9, "Net pension and other postretirement plan expenses", [26.3, 1.3, 23.6, 11.7]),
          (10, "Net legacy and separation-related (income) expenses", [-0.2, -0.9, 1.4, -0.7]),
          (11, "Information technology transition costs", [3.0, 2.7, 11.5, 10.4]),
          (12, "Investment and divestiture-related costs (income)", [10.0, -41.1, -55.4, -40.2]),
          (13, "Key items - subtotal", [39.1, -38.0, -18.9, -18.8]),
          (14, "Adjusted EBITDA from continuing operations (b) (c)", [130.1, 124.1, 466.8, 442.6]),
          (15, "Net profit margin (d)", [5.6, 20.5, 12.6, 13.2])]
# Table 6
NET = [(20, "Reported income from continuing operations", [25.6, 89.1, 214.8, 214.5]),
       (21, "Adjustments:", []),
       (22, "Net pension and other postretirement plan expenses (a)", [26.3, 1.3, 23.6, 11.7]),
       (23, "Information technology transition costs", [3.0, 2.7, 11.5, 10.4]),
       (24, "Total adjustments, pre-tax", [29.3, 4.0, 35.1, 22.1]),
       (25, "Income tax (benefit) expense of adjustments", [-7.2, -1.0, -8.6, -5.4]),
       (26, "Total adjustments, after tax", [22.1, 3.0, 26.5, 16.7]),
       (27, "Adjusted income from continuing operations (b) (c)", [47.7, 92.1, 241.3, 231.2]),
       (28, "Reported diluted earnings per share from continuing operations", [0.20, 0.68, 1.67, 1.63]),
       (29, "Adjusted diluted earnings per share from continuing operations (c) (d)", [0.37, 0.71, 1.88, 1.76])]


def test_lettered_footnote_marks_are_not_part_of_a_label():
    # '(b) (c)' after a total kept it from matching its own start line; a word in parentheses is still part of the label
    assert clean("Adjusted EBITDA from continuing operations (b) (c)") == "Adjusted EBITDA from continuing operations"
    assert clean("Net legacy and separation-related (income) expenses") == "Net legacy and separation-related (income) expenses"


def test_an_ebitda_walk_from_income_from_continuing_operations_is_read():
    # the walk starts at the plain 'Income from continuing operations' row (not at the revenue row above it) and ends
    # at 'Adjusted EBITDA from continuing operations'; without it the model has no adjusted EBITDA from fiscal 2023
    got = [(k, r) for k, r in blocks(EBITDA) if k == "adjusted ebitda"]
    assert len(got) == 1
    rows = got[0][1]
    assert rows[0][0] == 2 and rows[-1][0] == 14 and rows[-1][2][0] == 130.1


def test_adjusted_income_from_continuing_operations_is_the_non_gaap_net_income_walk():
    got = [(k, r) for k, r in blocks(NET) if k == "non-gaap net income"]
    assert len(got) == 1 and got[0][1][0][0] == 20 and got[0][1][-1][2][0] == 47.7
    assert [r[0][2][0] for k, r in blocks(NET) if k == "reported non-gaap eps"] == [0.37]


def test_a_walk_from_continuing_operations_starts_at_the_models_net_income():
    # the model's net income includes discontinued operations (fiscal 2023: 1,419.7, of which 1,220.3 discontinued);
    # the walk starts at 199.4. The bridge starts from the model's row and takes its discontinued-operations row out
    # first, so the column is not thrown away as 'on another basis'. A start that is not explained that way is left alone.
    start, pre = from_continuing("Income from continuing operations", 199.4, 1419.7, 1220.3, 2, 0.15)
    assert start == 1419.7 and len(pre) == 1 and abs(pre[0][1] + 1220.3) < 1e-9 and "iscontinued" in pre[0][0]
    assert from_continuing("Income from continuing operations", 199.4, 1419.7, 900.0, 2, 0.15) == (199.4, [])
    assert from_continuing("Net income", 199.4, 1419.7, 1220.3, 2, 0.15) == (199.4, [])
    assert from_continuing("Income from continuing operations", 214.8, 214.8, None, 2, 0.15) == (214.8, [])


def test_totals_before_and_after_tax_are_not_adjustments():
    # Table 6 as printed (Q4 2025 column): the adjustments, 'Total adjustments, pre-tax', the tax on them, then
    # 'Total adjustments, after tax' = the pre-tax total + the tax line. Counting either total doubles the adjustments
    from ng_extract import drop_subtotals
    items = [("Net pension and other postretirement plan expenses", 26.3, 22), ("Net legacy and separation-related (income) expenses", -0.2, 23),
             ("Information technology transition costs", 3.0, 24), ("Debt extinguishment and modification costs", 0.0, 25),
             ("Investment and divestiture-related costs (income)", 13.8, 26), ("Total adjustments, pre-tax", 42.9, 27),
             ("Income tax (benefit) expense of adjustments", -10.5, 28), ("Total adjustments, after tax", 32.4, 29)]
    kept = drop_subtotals(25.6, items)
    assert [x[0] for x in kept if x[0].startswith("Total")] == [] and len(kept) == 6
    assert abs(25.6 + sum(x[1] for x in kept) - 58.0) < 1e-9


RELEASE = """| Summary | Three months ended | |
|---|---|---|
| Income from continuing operations (a) | 25.6 | 89.1 |
| EPS (a) | 0.20 | 0.68 |
| Adjusted EPS (b) | 0.45 | 0.46 |
| Adjusted EBITDA (b) | 130.1 | 124.1 |

| Segment | Three months ended | |
|---|---|---|
| Operating income (c) | 40.0 | 35.0 |
| Key items | 1.0 | 0.0 |
| Adjusted operating income (c) | 41.0 | 35.0 |

| | Three months ended | |
|---|---|---|
| Reported income from continuing operations | 25.6 | 89.1 |
| Information technology transition costs | 3.0 | 2.7 |
| Total adjustments, pre-tax | 3.0 | 2.7 |
| Income tax (benefit) expense of adjustments | (0.7) | (0.6) |
| Total adjustments, after tax | 2.3 | 2.1 |
| Adjusted income from continuing operations (b) (c) | 27.9 | 91.2 |
| Adjusted diluted earnings per share from continuing operations (c) (d) | 0.22 | 0.70 |
"""


def test_the_release_is_read_against_a_model_whose_net_income_includes_the_sold_business(tmp_path):
    import json, os, subprocess, sys
    import openpyxl
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    for i, h in enumerate(["Q1 24", "Q2 24", "Q3 24", "Q4 24", 2024, None, "Q1 25", "Q2 25", "Q3 25", "Q4 25", 2025]): ws.cell(1, 3 + i, h)
    ws["A2"] = "INCOME STATEMENT"; ws["B4"] = "Operating income"; ws["B5"] = "Income from discontinued operations, net of tax"; ws["B6"] = "Net income"
    ws.cell(4, 11, 60.0); ws.cell(5, 11, -4.0); ws.cell(6, 11, 21.6)      # Q3 25: 21.6 = 25.6 continuing - 4.0 discontinued
    ws.cell(4, 5, 55.0); ws.cell(6, 5, 89.1)                             # Q3 24: nothing discontinued
    ws["A8"] = "BALANCE SHEET"
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    (src / "2025 Q3 TEST release 2025-08-06.md").write_text(RELEASE)
    m = str(tmp_path / "TEST_model.xlsx"); wb.save(m); w = str(tmp_path / "w")
    subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "..", "scripts", "ng_extract.py"), "--src", str(tmp_path / "src"), "--model", m, "--work", w],
                   check=True, capture_output=True)
    out = json.load(open(os.path.join(w, "candidates.json")))
    ni = {c["period"]: c for c in out["candidates"] if c["metric"] == "non-gaap net income"}
    # the bridge starts at the model's net income and takes discontinued operations out first; the two totals are not items
    assert ni["Q3 25"]["start"] == 21.6 and ni["Q3 25"]["start_matches_model"] is True and ni["Q3 25"]["end"] == 27.9
    assert [(round(v, 1)) for _, v, _ in ni["Q3 25"]["items"]] == [4.0, 3.0, -0.7]
    assert ni["Q3 24"]["start"] == 89.1 and ni["Q3 24"]["start_matches_model"] is True
    # the segment's operating income is not the model's row, but adjusted EPS belongs to the net income walk, which is
    eps = {c["period"]: c for c in out["candidates"] if c["metric"] == "reported non-gaap eps"}
    assert eps["Q3 25"]["value"] == 0.22 and eps["Q3 25"]["start_matches_model"] is None
    # the summary table (income, EPS, adjusted EPS, adjusted EBITDA) is not a walk: nothing to check by hand
    assert out["unresolved"] == []


def test_an_adjusted_eps_row_with_growth_percent_columns_is_not_the_reported_eps(tmp_path):
    # VVV releases from 2021: the highlights table prints 'Adjusted EPS (a)(b) | 0.45 | 0.46 | 0.43 | (2 %) | 5 %': results,
    # recast results and growth rates in one row. Read as period columns it gave fiscal 2025 an adjusted EPS of 0.43
    # (printed 1.59). A row with percent cells is a highlights row; the reconciliation's own EPS row is the source.
    import json, os, subprocess, sys
    import openpyxl
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    for i, h in enumerate(["Q1 24", "Q2 24", "Q3 24", "Q4 24", 2024, None, "Q1 25", "Q2 25", "Q3 25", "Q4 25", 2025]): ws.cell(1, 3 + i, h)
    ws["A2"] = "INCOME STATEMENT"; ws["B6"] = "Net income"; ws.cell(6, 11, 25.6); ws.cell(6, 5, 89.1); ws["A8"] = "BALANCE SHEET"
    text = "\n".join(["| (In millions) | Q3 results | YoY growth |", "|---|---|---|",
                      "| Adjusted EPS (a)(b) | $ | 0.45 |  |  | $ | 0.46 |  | $ | 0.43 |  |  | (2 | %) | 5 | % |", "",
                      "| | Three months ended | |", "|---|---|---|", "| Reported net income | 25.6 | 89.1 |",
                      "| Information technology transition costs | 3.0 | 2.7 |", "| Adjusted net income (b) | 28.6 | 91.8 |",
                      "| Adjusted diluted earnings per share (c) | 0.22 | 0.70 |"])
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    (src / "2025 Q3 TEST release 2025-08-06.md").write_text(text)
    m = str(tmp_path / "TEST_model.xlsx"); wb.save(m); w = str(tmp_path / "w")
    subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "..", "scripts", "ng_extract.py"), "--src", str(tmp_path / "src"),
                    "--model", m, "--work", w], check=True, capture_output=True)
    eps = [(c["period"], c["value"]) for c in json.load(open(os.path.join(w, "candidates.json")))["candidates"] if c["metric"] == "reported non-gaap eps"]
    assert sorted(eps) == [("Q3 24", 0.70), ("Q3 25", 0.22)]


def test_an_outlook_range_printed_across_cells_is_not_reported_eps(tmp_path):
    # VVV 2021-2024 releases: the outlook table prints 'Adjusted EPS | $2.06 | — | $2.18' (the range's two ends in separate
    # cells), which was read as fiscal 2021's reported adjusted EPS of 2.06 (the company reported 1.95). Only that row is
    # dropped: RH prints the quarter's actual EPS in the same table as its outlook ranges, and that row must stay.
    import json, os, subprocess, sys
    import openpyxl
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    for i, h in enumerate(["Q1 24", "Q2 24", "Q3 24", "Q4 24", 2024, None, "Q1 25", "Q2 25", "Q3 25", "Q4 25", 2025]): ws.cell(1, 3 + i, h)
    ws["A2"] = "INCOME STATEMENT"; ws["B6"] = "Net income"; ws.cell(6, 11, 25.6); ws.cell(6, 5, 89.1); ws["A8"] = "BALANCE SHEET"
    text = "\n".join(["| | Updated | Previous |", "|---|---|---|", "| Adjusted EPS | $2.07 | — | $2.20 | $2.06 |  | — | $2.18 |", "",
                      "| | Actual | Outlook |", "|---|---|---|", "| Adjusted diluted EPS |  | $0.22 |  | $1.70 - $1.77 |"])
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    (src / "2025 Q3 TEST release 2025-08-06.md").write_text(text)
    m = str(tmp_path / "TEST_model.xlsx"); wb.save(m); w = str(tmp_path / "w")
    subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "..", "scripts", "ng_extract.py"), "--src", str(tmp_path / "src"),
                    "--model", m, "--work", w], check=True, capture_output=True)
    eps = [(c["period"], c["value"]) for c in json.load(open(os.path.join(w, "candidates.json")))["candidates"] if c["metric"] == "reported non-gaap eps"]
    assert eps == [("Q3 25", 0.22)]


def test_continuing_operations_adjusted_earnings_per_share_is_the_adjusted_eps_row():
    # VVV Q1 2023 release words it 'Continuing operations adjusted earnings per share (c)'; unread, the restated Q1 2022
    # figure (0.16, continuing operations) was missing and the check compared the model with the 0.48 first reported
    rows = [(1, "Reported income from continuing operations", [27.0, 34.2]), (2, "Suspended operations", [1.4, -4.3]),
            (3, "Adjusted income from continuing operations (b)", [28.4, 29.9]),
            (4, "Continuing operations diluted earnings per share", [0.15, 0.19]),
            (5, "Continuing operations adjusted earnings per share (c)", [0.16, 0.16]),
            (6, "Weighted average diluted common shares outstanding", [176.3, 182.0])]
    got = blocks(rows)
    assert [r[0][0] for k, r in got if k == "reported non-gaap eps"] == [5]
    assert [r[0][2] for k, r in got if k == "non-gaap diluted shares"] == [[176.3, 182.0]]


def test_net_income_from_continuing_operations_net_of_tax_is_left_alone():
    # THC words its walk 'Net loss from continuing operations, net of tax': the shareholders' share, after noncontrolling
    # interests, which the model's net income row is not. Read as a net-income walk it did not match the model and took
    # four quarters of adjusted EPS with it. Only the plain 'income from continuing operations' is the net-income family.
    from ng_extract import metric_of
    assert metric_of("Reported income from continuing operations") == "net income"
    assert metric_of("Income (loss) from continuing operations") == "net income"
    assert metric_of("Net loss from continuing operations, net of tax") != "net income"
    assert metric_of("Net income (loss) from continuing operations, net of tax") != "net income"


def test_an_eps_row_with_one_percent_change_column_is_kept():
    # USFD: 'Adjusted Diluted EPS (Non-GAAP) | 0.48 | 0.19 | 0.29 | 152.6 %' is the quarter's own row (this year, last
    # year, the change and its percent); another table prints a plain EPS row. Only a row with several growth-rate
    # columns (VVV's highlights: results, recast results, two growth rates) is not read as period columns.
    from ng_extract import growth_row
    assert growth_row("| Adjusted EPS (a)(b) | $ | 0.45 |  |  | $ | 0.46 |  | $ | 0.43 |  |  | (2 | %) | 5 | % |")
    assert not growth_row("| Adjusted Diluted EPS (Non-GAAP) (10) |  | $ | 0.48 |  |  | $ | 0.19 |  |  | $ | 0.29 |  |  | 152.6 | % |")
    assert not growth_row("| Adjusted diluted earnings per share | 0.22 | 0.70 |")
