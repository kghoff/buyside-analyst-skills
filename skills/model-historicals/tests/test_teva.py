"""Statement shapes first met at Teva. 34 of 36 filings failed on the first read: the currency line is worded
'Translation adjustment on cash', amounts are whole millions (gross profit a unit off its lines), a '§' or '*' stands in
a value column for an amount under half a million, the converter glues words ('atendof period', 'endedJune 30'), one
heading is broken into fragments, and the company name ends 'Limited'. Each test is the real filing pattern."""
from extract import map_cf, map_is, map_bs, tie_out, tot
from mdtables import find_tables

CF_ROWS = [("Operating activities:", []), ("Net income (loss)", [1418.0]), ("Net cash provided by operating activities", [1649.0 - 231.0 + 0.0]),
           ("Investing activities:", []), ("Purchases of property, plant and equipment and intangible assets", [-501.0]),
           ("Net cash provided by (used in) investing activities", [-501.0]),
           ("Financing activities:", []), ("Repayment of senior notes and loans and other long-term liabilities", [-682.0]),
           ("Net cash provided by (used in) financing activities", [-682.0]),
           ("Translation adjustment on cash, cash equivalents and restricted cash", [21.0]),
           ("Net change in cash, cash equivalents and restricted cash", [256.0]),
           ("Balance of cash, cash equivalents and restricted cash at beginning of year", [3300.0]),
           ("Balance of cash, cash equivalents and restricted cash atendof year", [3556.0])]


def test_translation_adjustment_on_cash_is_the_exchange_rate_line():
    # Teva: 'Translation adjustment on cash, cash equivalents and restricted cash'. It was not read as the currency
    # effect, so the cash roll-forward failed in 31 filings.
    C, Cc = map_cf(CF_ROWS, [])
    assert Cc["FX"] == 21.0
    assert abs(Cc["BEG"] + Cc["CFO"] + Cc["CFI"] + Cc["CFF"] + Cc["FX"] - Cc["END"]) < 0.01


def test_ending_cash_is_found_when_the_converter_glues_the_words():
    # Teva Q1 22: '... restricted cash atendof period' (the spaces are lost in conversion); beginning cash was found and
    # ending cash was not
    C, Cc = map_cf(CF_ROWS, [])
    assert Cc["END"] == 3556.0 and Cc["BEG"] == 3300.0


def test_gross_profit_a_unit_off_its_lines_is_rounding_for_a_whole_million_reporter():
    # Teva FY 19: revenue 16,887 less cost of sales 9,351 is 7,536; the filing prints gross profit 7,537. Every amount
    # is a whole million, so a unit of difference is rounding, as it already is for operating income and the balance sheet.
    rows = [("Net revenues", [16887.0]), ("Cost of sales", [9351.0]), ("Gross profit", [7537.0]),
            ("Research and development expenses", [1010.0]), ("Selling and marketing expenses", [2614.0]),
            ("Operating income", [3913.0]), ("Financial expenses - net", [822.0]), ("Income before income taxes", [3091.0]),
            ("Income taxes", [91.0]), ("Net income", [3000.0])]
    I, Ic = map_is(rows, [], 3.15, 0.15)
    Ic["SB"] = Ic["SD"] = 1000.0
    B, Bc = map_bs([("Cash and cash equivalents", [10.0]), ("Total current assets", [10.0]), ("Total assets", [10.0]),
                    ("Total current liabilities", [0.0]), ("Total liabilities", [0.0]), ("Total equity", [10.0]),
                    ("Total liabilities and equity", [10.0])], [])
    errs = tie_out("FY 19", I, Ic, B, Bc, {}, {"_RTOL": 3.15})
    assert "gross profit" not in errs
    errs = tie_out("FY 19", I, dict(Ic, GP=7545.0), B, Bc, {}, {"_RTOL": 3.15})     # eight off is not rounding
    assert "gross profit" in errs
    errs = tie_out("FY 19", I, dict(Ic, GP=7537.0), B, Bc, {}, {"_RTOL": 0.153})    # nor is one off when the filing prints thousands
    assert "gross profit" in errs


IS_HEAD = "TEVA PHARMACEUTICAL INDUSTRIES\n\nLIMITED CONSOLIDATED STATEMENTS OF INCOME\n\n(U.S. dollars in millions)\n\n"
IS_TABLE = """|  |  | Three months ended March 31, |  |
| --- | --- | --- | --- |
|  |  | 2023 |  |  | 2022 |  |
| Net revenues |  | $ | 3,661 |  |  | $ | 3,661 |  |
| Cost of sales |  |  | 2,079 |  |  |  | 1,921 |  |
| Gross profit |  |  | 1,582 |  |  |  | 1,740 |  |
| Research and development expenses |  |  | 234 |  |  |  | 225 |  |
| Selling and marketing expenses |  |  | 546 |  |  |  | 594 |  |
| General and administrative expenses |  |  | 298 |  |  |  | 296 |  |
| Legal settlements and loss contingencies |  |  | 233 |  |  |  | 1,124 |  |
| Other asset impairments, restructuring and other items |  |  | 269 |  |  |  | 214 |  |
| Operating income (loss) |  |  | 2 |  |  |  | (713 | ) |
| Financial expenses, net |  |  | 260 |  |  |  | 258 |  |
| Income (loss) before income taxes |  |  | (258 | ) |  |  | (971 | ) |
| Income taxes (benefit) |  |  | (19 | ) |  |  | 2 |  |
| Share in (profits) losses of associated companies, net |  |  | § |  |  |  | (21 | ) |
| Net income (loss) |  |  | (238 | ) |  |  | (952 | ) |
"""


def test_a_placeholder_symbol_in_a_value_column_keeps_the_columns_in_place():
    # Teva Q1 23: 'Share in (profits) losses of associated companies, net | § | (21)': '§' is this year's amount (under
    # half a million) and (21) is last year's. The symbol was dropped, so last year's (21) was read as this year's and
    # the tax line no longer tied. The same with '*' in the cash flow ('Proceeds from exercise of options | * | * | 35').
    t = find_tables(IS_HEAD + IS_TABLE)
    assert ("Share in (profits) losses of associated companies, net", [0.0, -21.0]) in t["IS"]
    text = IS_HEAD.replace("STATEMENTS OF INCOME", "STATEMENTS OF CASH FLOWS") + \
        "| Operating activities: |  |  |  |\n" + "\n".join(f"| Line {i} |  | {i} |  |  | {i + 1} |  |  | {i + 2} |  |" for i in range(1, 12)) + \
        "\n| Net cash provided by operating activities |  | 66 |  |  | 77 |  |  | 88 |  |\n| Financing activities: |  |  |  |\n" \
        "| Proceeds from exercise of options by employees |  |  | * |  |  |  | * |  |  |  | 35 |  |\n" \
        "| Net cash provided by (used in) financing activities |  |  | (3,351 | ) |  |  | (5,750 | ) |  |  | 25,217 |  |\n"
    t = find_tables(text)
    assert ("Proceeds from exercise of options by employees", [0.0, 0.0, 35.0]) in t["CF"]


def test_a_footnote_marker_after_a_label_is_still_not_a_value():
    # a '*' cell is a zero only when the row would otherwise be short of the table's columns; a marker beside a full
    # row of values stays a marker
    t = find_tables(IS_HEAD + IS_TABLE.replace("| Financial expenses, net |  |  | 260 |", "| Financial expenses, net | * |  | 260 |"))
    assert ("Financial expenses, net", [260.0, 258.0]) in t["IS"]


def test_limited_is_a_company_suffix_in_a_heading():
    # 'TEVA PHARMACEUTICAL INDUSTRIES' on one line and 'LIMITED CONSOLIDATED STATEMENTS OF INCOME' on the next: the
    # statement was not found in the 2017 10-K
    t = find_tables(IS_HEAD + IS_TABLE)
    assert ("Net revenues", [3661.0, 3661.0]) in t["IS"]


CF_TABLE = """|  |  | Three months endedJune 30, |  |  | Six months endedJune 30, |  |
| --- | --- | --- | --- | --- | --- | --- |
|  |  | 2023 |  |  | 2022 |  |  | 2023 |  |  | 2022 |  |
| Operating activities: |  |  |  |  |  |  |  |  |
| Net income (loss) |  | $ | (898 | ) |  |  | (259 | ) |  | $ | (1,136 | ) |  |  | (1,211 | ) |
""" + "\n".join(f"| Adjustment {i} |  | {i} |  |  | {i} |  |  | {2 * i} |  |  | {2 * i} |  |" for i in range(1, 12)) + """
| Net cash provided by (used in) operating activities |  | (832 | ) |  | (193 | ) |  | (1,004 | ) |  | (1,079 | ) |
| Financing activities: |  |  |  |  |  |  |  |  |
| Net cash provided by (used in) financing activities |  | 5 |  |  | 6 |  |  | 7 |  |  | 8 |  |
| Balance of cash at end of period |  | 9 |  |  | 9 |  |  | 9 |  |  | 9 |  |
"""


def test_a_cash_flow_with_the_quarter_then_the_year_to_date_is_read_when_words_are_glued():
    # Teva 2023 Q2: header 'Three months endedJune 30, | Six months endedJune 30,'. The model's cash flow is year to
    # date; the three-month column was taken, so cash-flow net income (898) did not match the six months (1,136).
    t = find_tables("CONSOLIDATED STATEMENTS OF CASH FLOWS\n\n(U.S. dollars in millions)\n\n" + CF_TABLE)
    assert ("Net income (loss)", [-1136.0, -1211.0]) in t["CF"]


def test_a_heading_broken_into_fragments_is_found():
    # Teva 2026 Q1 10-Q: 'CONSOLIDATED STATEMENTS OF CASH F', 'L', 'OWS' on three lines (the converter split the
    # heading where the font changed); the cash flow statement was not found and the filing could not be read
    head = "CONSOLIDATED STATEMENTS OF CASH F\n\nL\n\nOWS\n\n(U.S. dollars in millions)\n\n(Unaudited)\n\n"
    t = find_tables(head + CF_TABLE)
    assert "CF" in t and any(lab == "Net cash provided by (used in) financing activities" for lab, _ in t["CF"])


def test_q4_release_share_counts_with_the_heading_and_basic_on_one_row():
    # Teva's releases put the heading and the first sub-label on one row: '| Weighted average number of shares (in
    # millions): | Basic | 1,149 | ...' and then '|  | Diluted | 1,173 | ...'. Neither count was read, so every Q4 share
    # count in the model was derived (4 x year - three quarters) instead of the printed figure.
    from mdtables import shares_from_release
    text = "\n".join([
        "| Net income (loss) |  | 481 |  | (275) |  |  | 1,418 |  | (1,959) |",
        "| Earnings (loss) per share attributable to Teva: | Basic ($) | 0.42 |  | (0.19) |  |  | 1.23 |  | (1.45) |",
        "|  | Diluted ($) | 0.41 |  | (0.19) |  |  | 1.21 |  | (1.45) |",
        "| Weighted average number of shares (in millions): | Basic | 1,149 |  | 1,133 |  |  | 1,145 |  | 1,131 |",
        "|  | Diluted | 1,173 |  | 1,133 |  |  | 1,163 |  | 1,131 |",
        "| Non-GAAP average number of shares (in millions): | Diluted | 1,180 |  | 1,157 |  |  | 1,170 |  | 1,150 |"])
    sb, sd, ni = shares_from_release(text)
    assert sb[:2] == [1149, 1133] and sd[:2] == [1173, 1133] and ni[0] == 481     # per-share rows and the non-GAAP count are not taken


def test_financial_expenses_net_is_the_interest_line():
    # Teva: 'Financial expenses - net' between operating income and pre-tax income is the cost of its debt (interest,
    # with hedging and currency items). It went to Other Income, so the model showed no interest expense for a company
    # with 17 billion of debt, and interest coverage was blank.
    rows = [("Net revenues", [17258.0]), ("Cost of sales", [8320.0]), ("Gross profit", [8938.0]),
            ("Selling and marketing expenses", [6781.0]), ("Operating income (loss)", [2157.0]),
            ("Financial expenses – net", [934.0]), ("Income (loss) before income taxes", [1223.0]),
            ("Income taxes (benefit)", [-180.0]), ("Net income (loss)", [1403.0])]
    I, Ic = map_is(rows, [])
    assert tot(I, "INTEXP") == -934.0 and not I.get("OTHINC")
    rows[5] = ("Finance costs, net", [934.0])
    I, Ic = map_is(rows, [])
    assert tot(I, "INTEXP") == -934.0


def test_a_revision_table_in_a_release_is_not_the_quarters_net_income():
    # Teva's 2023 Q4 release opens with a table walking LAST year's figures from 'As previously reported' through
    # 'Adjustment' to 'As revised'. Its 'Net income (loss)' row came first, so the Q4 check compared this year's Q4
    # (433) with last year's as-reported loss (1,254).
    from mdtables import shares_from_release
    text = "\n".join([
        "|  | Three months ended |  | Year ended, |",
        "| --- | --- | --- | --- |",
        "|  | December 31, 2022 |  | December 31, 2022 |",
        "|  | Aspreviouslyreported | Adjustment | As revised |  | Aspreviouslyreported | Adjustment | As revised |",
        "| Net income (loss) | (1,254 | ) | (80 | ) | (1,333 | ) |  | (2,406 | ) | (93 | ) | (2,499 | ) |",
        "",
        "|  |  | Three months ended |  | Year ended |",
        "|  |  | 2023 |  | 2022 |  |  | 2023 |  | 2022 |",
        "| Net income (loss) |  | 433 |  | (1,333) |  |  | (615) |  | (2,499) |",
        "| Weighted average number of shares (in millions): | Basic | 1,121 |  | 1,111 |  |  | 1,119 |  | 1,110 |",
        "|  | Diluted | 1,137 |  | 1,111 |  |  | 1,119 |  | 1,110 |"])
    sb, sd, ni = shares_from_release(text)
    assert ni[0] == 433 and sb[0] == 1121 and sd[0] == 1137
