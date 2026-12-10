"""Statement shapes first met at Waters (WAT). Each test is the real filing pattern."""
from extract import map_is, tot, IS_SUM
from mdtables import _rows, find_tables, shares_from_release


def test_total_costs_and_operating_expenses_is_a_subtotal_and_purchased_intangibles_amortization_has_its_row():
    # WAT from Q3 2016: no gross profit line; every cost sits under 'Costs and operating expenses:' and ends at 'Total
    # costs and operating expenses'. The total was read as one more expense (operating income -223 against 152
    # reported), and 'Purchased intangibles amortization' went to Other Operating Expense.
    rows = [("Revenues:", []), ("Product sales", [349934]), ("Service sales", [176896]), ("Total net sales", [526830]),
            ("Costs and operating expenses:", []), ("Cost of product sales", [145623]), ("Cost of service sales", [72721]),
            ("Selling and administrative expenses", [123861]), ("Research and development expenses", [30418]),
            ("Purchased intangibles amortization", [2476]), ("Total costs and operating expenses", [375099]),
            ("Operating income", [151731]), ("Interest expense", [-11707]), ("Interest income", [5426]),
            ("Income from operations before income taxes", [145450]), ("Provision for income taxes", [20594]),
            ("Net income", [124856])]
    I, Ic = map_is(rows, [])
    assert tot(I, *IS_SUM) == 151731 and Ic["OI"] == 151731
    assert tot(I, "AMORT") == -2476 and not I.get("OTHOPEX")
    assert tot(I, "COGS") == -(145623 + 72721)


def test_per_basic_common_share_is_a_per_share_amount_not_scaled_with_the_dollars():
    # WAT: 'Net income per basic common share' in a statement in thousands was scaled to 0.0016
    lines = ["| Net income |  | $ | 124,856 |  |", "| Net income per basic common share |  | $ | 1.55 |  |",
             "| Weighted-average number of basic common shares |  |  | 80,677 |  |",
             "| Net income per diluted common share |  | $ | 1.53 |  |"]
    got = dict(_rows(lines, 0, 0.001, 0.001, 0)[0])
    assert got["Net income per basic common share"] == [1.55] and got["Net income per diluted common share"] == [1.53]
    assert got["Weighted-average number of basic common shares"] == [80.677]


def test_a_label_wrapped_onto_the_next_row_is_one_line():
    # WAT cash flows: '| Decrease in accounts payable and other current | | |' then '| liabilities | (23,066 | ) |'.
    # The second row was read as a line called 'liabilities' (and 'capitalization', 'step-uprecognized').
    lines = ["| Increase in other assets |  |  | (2,370 | ) |",
             "| Decrease in accounts payable and other current |  |  |  |  |",
             "| liabilities |  |  | (23,066 | ) |",
             "| Cash flows from investing activities: |  |  |  |  |",
             "| Additions to property, plant, equipment and software |  |  |  |  |",
             "| capitalization |  |  | (55,257 | ) |"]
    rows = _rows(lines, 0, 1.0, 1.0, 0)[0]
    assert ("Decrease in accounts payable and other current liabilities", [-23066.0]) in rows
    assert ("Additions to property, plant, equipment and software capitalization", [-55257.0]) in rows
    assert not any(lab in ("liabilities", "capitalization") for lab, _ in rows)
    assert ("Cash flows from investing activities:", []) in rows          # a heading stays a heading


def test_a_heading_followed_by_a_capitalised_line_is_not_joined():
    rows = _rows(["| Adjustments to reconcile net income to net cash |  |  |", "| Depreciation |  | 100 |"], 0, 1.0, 1.0, 0)[0]
    assert ("Depreciation", [100.0]) in rows


def test_q4_release_share_rows_written_weighted_hyphen_average_are_read():
    # WAT releases: 'Weighted-average number of basic common shares'. With the hyphen the rows were not seen, so all
    # ten Q4 share counts were derived (approximate) although every release prints them.
    text = "\n".join(["| Net income |  | $ | 231,398 |  |  | $ | 216,205 |  |",
                      "| Net income per basic common share |  | $ | 3.90 |  |  | $ | 3.66 |  |",
                      "| Weighted-average number of basic common shares |  |  | 59,386 |  |  |  | 59,142 |  |",
                      "| Net income per diluted common share |  | $ | 3.88 |  |  | $ | 3.65 |  |",
                      "| Weighted-average number of diluted common shares and equivalents |  |  | 59,645 |  |  |  | 59,311 |  |"])
    sb, sd, ni = shares_from_release(text)
    assert sb[0] == 59386 and sd[0] == 59645 and ni[0] == 231398


def test_the_comprehensive_income_statement_is_not_taken_for_the_income_statement():
    # WAT 2018 10-K: the income statement's heading is a row of its own table ('| CONSOLIDATED STATEMENTS OF
    # OPERATIONS | |'); the statement of comprehensive income after it has a plain heading, 14 rows and the word
    # 'expense', so it was taken first and the year had no revenue, operating income or share counts.
    IS = ["| WATERS CORPORATION AND SUBSIDIARIES |  |", "| --- | --- |", "| CONSOLIDATED STATEMENTS OF OPERATIONS |  |",
          "|  |  | (In thousands, except per share data) |  |", "| Revenues: |  |  |", "| Product sales |  | $ | 1,604,993 |  |",
          "| Service sales |  | 814,936 |  |", "| Total net sales |  | 2,419,929 |  |", "| Costs and operating expenses: |  |  |",
          "| Cost of product sales |  | 656,275 |  |", "| Cost of service sales |  | 336,744 |  |",
          "| Selling and administrative expenses |  | 536,902 |  |", "| Research and development expenses |  | 143,403 |  |",
          "| Purchased intangibles amortization |  | 7,712 |  |", "| Litigation provision |  | 924 |  |",
          "| Total costs and operating expenses |  | 1,681,960 |  |", "| Operating income |  | 737,969 |  |",
          "| Interest expense |  | (48,641 | ) |", "| Income from operations before income taxes |  | 689,328 |  |",
          "| Provision for income taxes |  | 95,534 |  |", "| Net income |  | $ | 593,794 |  |"]
    OCI = ["**CONSOLIDATED STATEMENTS OF COMPREHENSIVE INCOME**", "", "|  |  | Year Ended December 31, |", "| --- | --- | --- |",
           "| Net income |  | $ | 593,794 |  |", "| Other comprehensive (loss) income: |  |  |", "| Foreign currency translation |  | (36,279 | ) |",
           "| Unrealized gains (losses) on investments before income taxes |  | 698 |  |", "| Income tax benefit |  | 443 |  |",
           "| Unrealized gains (losses) on investments, net of tax |  | 1,141 |  |",
           "| Retirement liability adjustment before reclassifications |  | (6,722 | ) |",
           "| Amounts reclassified to other expense |  | 48,792 |  |", "| Retirement liability adjustment before income taxes |  | 42,070 |  |",
           "| Income tax (expense) benefit |  | (14,836 | ) |", "| Retirement liability adjustment, net of tax |  | 27,234 |  |",
           "| Other comprehensive (loss) income |  | (7,904 | ) |", "| Comprehensive income |  | $ | 585,890 |  |",
           "| Comprehensive income attributable |  | $ | 585,890 |  |"]
    t = find_tables("\n".join(IS + ["", "", "", "", "", ""] + OCI))
    assert ("Total net sales", [2419.929]) in t["IS"]


def test_eps_rows_worded_per_basic_common_share_are_read_as_eps():
    # WAT: 'Net income per basic common share' / 'per diluted common share' were not seen as EPS rows, so no filing's
    # EPS was read: the basic-EPS check never ran and a share count in the wrong unit could not be caught by EPS
    rows = [("Total net sales", [526830]), ("Cost of sales", [218344]), ("Selling and administrative expenses", [123861]),
            ("Research and development expenses", [32894]), ("Operating income", [151731]),
            ("Income from operations before income taxes", [151731]), ("Provision for income taxes", [26875]),
            ("Net income", [124856]), ("Net income per basic common share", [1.55]),
            ("Weighted-average number of basic common shares", [80677]), ("Net income per diluted common share", [1.53]),
            ("Weighted-average number of diluted common shares and equivalents", [81388])]
    I, Ic = map_is(rows, [])
    assert Ic["EPSB"] == 1.55 and Ic["EPSD"] == 1.53 and Ic["NI"] == 124856
    assert Ic["SB"] == 80677 and Ic["SD"] == 81388


def test_the_eps_check_allows_for_net_income_rounded_to_whole_millions():
    # WAT Q1 26 (reports whole $ millions from 2026): net loss (72) over 82.139 million shares is -0.877, the filing
    # prints -0.87 from the unrounded loss. Half a million of rounding is 0.006 a share here, more than the cent the
    # check allowed. A company reporting in thousands keeps the cent.
    from verify import eps_tol
    whole_millions = eps_tol({"SB": 82.139}, {"_RTOL": 3 * 1 + 0.15}, 1)
    assert abs(-72 / 82.139 - (-0.87)) <= whole_millions < 0.02
    thousands = eps_tol({"SB": 59.5}, {"_RTOL": 3 * 0.001 + 0.15}, 1)
    assert 0.0056 <= thousands < 0.0057                       # a real one-cent miss still fails
    assert abs(eps_tol({"SB": 59.5}, {"_RTOL": 0.153}, 4) - (0.0051 / 4 + 0.0005)) < 1e-4   # pre-split periods: the cent is divided by the split factor
