"""Statement shapes first met at HEICO (HEI). None of its 33 10-Qs could be read (the headings end '- UNAUDITED'), their
income statements print the year-to-date columns before the quarter, and net income before noncontrolling interests is
'Net income from consolidated operations'. Each test is the real filing pattern."""
from extract import map_is, map_cf, tot
from mdtables import find_tables

IS_ROWS = """| Net sales | $2,128,042 |  |  | $1,851,758 |  |  | $1,097,820 |  |  | $955,395 |  |
| Operating costs and expenses: |  |  |  |  |  |  |  |
| Cost of sales | 1,284,576 |  |  | 1,133,194 |  |  | 660,016 |  |  | 583,600 |  |
| Selling, general and administrative expenses | 368,509 |  |  | 329,201 |  |  | 189,652 |  |  | 162,642 |  |
| Total operating costs and expenses | 1,653,085 |  |  | 1,462,395 |  |  | 849,668 |  |  | 746,242 |  |
| Operating income | 474,957 |  |  | 389,363 |  |  | 248,152 |  |  | 209,153 |  |
| Interest expense | (66,746) |  |  | (77,671) |  |  | (32,481) |  |  | (38,807) |  |
| Other income | 1,455 |  |  | 1,414 |  |  | 630 |  |  | 620 |  |
| Income before income taxes and noncontrolling interests | 409,666 |  |  | 313,106 |  |  | 216,301 |  |  | 170,966 |  |
| Income tax expense | 73,300 |  |  | 59,000 |  |  | 46,000 |  |  | 36,700 |  |
| Net income from consolidated operations | 336,366 |  |  | 254,106 |  |  | 170,301 |  |  | 134,266 |  |
| Less: Net income attributable to noncontrolling interests | 11,671 |  |  | 16,222 |  |  | 13,514 |  |  | 11,135 |  |
| Net income attributable to HEICO | $324,695 |  |  | $237,884 |  |  | $156,787 |  |  | $123,131 |  |
| Weighted average number of common shares outstanding: |  |  |  |  |  |  |  |
| Basic | 138,946 |  |  | 138,385 |  |  | 139,001 |  |  | 138,443 |  |
| Diluted | 140,784 |  |  | 140,146 |  |  | 140,815 |  |  | 140,212 |  |
"""
Q2 = ("HEICO CORPORATION AND SUBSIDIARIES\n\nCONDENSED CONSOLIDATED STATEMENTS OF OPERATIONS – UNAUDITED\n\n"
      "(in thousands, except per share data)\n\n"
      "|  | Six months ended April 30, |  | Three months ended April 30, |\n| --- | --- | --- | --- |\n"
      "|  | 2025 |  | 2024 |  | 2025 |  | 2024 |\n" + IS_ROWS)


def test_a_heading_that_ends_in_unaudited_after_a_dash_is_found():
    # HEI 10-Qs: 'CONDENSED CONSOLIDATED STATEMENTS OF OPERATIONS – UNAUDITED' (a dash, not brackets). The suffix kept all
    # three statements of all 33 10-Qs from being found, so no quarter could be built.
    t = find_tables(Q2)
    assert "IS" in t and any(lab == "Operating income" for lab, _ in t["IS"])
    bs = Q2.replace("STATEMENTS OF OPERATIONS – UNAUDITED", "STATEMENTS OF OPERATIONS - UNAUDITED")   # the hyphen form, on its balance sheet
    assert "IS" in find_tables(bs)


def test_year_to_date_columns_printed_before_the_quarter_are_reordered():
    # HEI Q2 and Q3 10-Qs print 'Six months ended' before 'Three months ended'. The model reads the first column as the
    # quarter: six-month sales of 2,128.0 would have been typed as Q2's 1,097.8.
    t = find_tables(Q2)
    row = dict(t["IS"])
    assert row["Net sales"][:2] == [1097.82, 955.395] and row["Net sales"][2:] == [2128.042, 1851.758]
    assert row["Basic"][0] == 139.001
    I, Ic = map_is(t["IS"], [])
    assert Ic["NI"] == 170.301 and Ic["NI_YTD"] == 336.366


def test_net_income_from_consolidated_operations_is_net_income():
    # HEI: 'Net income from consolidated operations' (before noncontrolling interests), then 'Net income attributable to
    # HEICO'. Unread, it became an after-tax item and the tax row took pre-tax less the parent's share: 277.0 against a
    # printed 80.9 in fiscal 2016.
    t = find_tables(Q2)
    I, Ic = map_is(t["IS"], [])
    assert Ic["NI"] == 170.301 and Ic["NI_PARENT"] == 156.787 and "TAX_MISMATCH" not in Ic
    assert tot(I, "TAX") == -46.0 and not I.get("EQAFF_AT")
    rows = [("Operating Activities:", []), ("Net income from consolidated operations", [336.366]),
            ("Depreciation and amortization", [93.5]), ("Net cash provided by operating activities", [429.866])]
    C, Cc = map_cf(rows, [])
    assert tot(C, "NI_CF") == 336.366 and not C.get("OTHNC")


def test_a_five_for_four_split_is_seen():
    # HEI split 5-for-4 three times in fifteen months. Only ratios above 1.5 counted as a split, so a single 5-for-4
    # (Q2 2017's 84.2 million shares restated as 105.2 a year later) went unseen.
    import diagnose
    assert abs(diagnose.split_ratio(84.221, 105.276) - 1.25) < 0.01
    assert abs(diagnose.split_ratio(67.314, 105.178) - 1.5625) < 0.01
    assert diagnose.split_ratio(100.0, 112.0) is None            # 12% is not a split fraction
    assert diagnose.split_ratio(100.0, 101.0) is None


def test_stacked_splits_are_suggested_step_by_step_with_their_real_factors():
    # the suggestion used to be one entry with the first ratio rounded to a whole number: 'factor 2' for HEI's 1.56.
    # Applied, every per-share figure before 2018 would have been wrong and the EPS check would still have passed,
    # because it scales the reported EPS by the same factor. Each period's factor is its own restatement ratio times
    # the factor of the filing that restated it; steps are the points where that product changes.
    import diagnose
    keys = [f"Q{q} {y}" for y in (16, 17, 18, 19) for q in (1, 2, 3)] + [f"FY {y}" for y in (16, 17, 18, 19)]
    own = {"Q2 16": 1.25, "Q3 16": 1.25, "FY 16": 1.25, "Q1 17": 1.5625, "Q2 17": 1.25, "Q3 17": 1.5625, "FY 17": 1.5625,
           "Q1 18": 1.25, "Q2 18": 1.25}                         # period -> ratio of the next year's comparative to the count as filed
    steps = diagnose.split_steps(keys, own)
    assert [(s["through_period"], s["factor"]) for s in steps] == [("Q1 17", 1.25), ("FY 17", 1.25), ("Q2 18", 1.25)]
