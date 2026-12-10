"""Statement shapes first met at Coherent (COHR, formerly II-VI). No filing tied on the first read: units written
'($000)', a single-step income statement whose one total includes interest and other income (no gross profit, no
operating income), share counts worded 'Weighted average shares', and a financing total printed without the word
'cash'. Each test is the real filing pattern."""
from extract import map_is, map_cf, shares_from_note, tot, IS_SUM, NONOP_ROLES, OPEX_ROLES
from mdtables import find_tables, shares_from_release

HEAD = "Coherent Corp. and Subsidiaries\n\nConsolidated Statements of Earnings (Loss)\n\n{units}\n\n"
IS_TABLE = """| Year Ended June 30, |  | 2026 |  | 2025 |  |
| --- | --- | --- | --- | --- | --- |
| Revenues |  | $ | 7,118,181 |  |  | $ | 5,810,115 |  |  |
| Costs, Expenses and Other Expense |  |  |  |  |  |
| Cost of goods sold |  | 4,449,141 |  |  | 3,766,793 |  |  |
| Research and development |  | 722,952 |  |  | 581,924 |  |  |
| Selling, general and administrative |  | 1,044,566 |  |  | 926,451 |  |  |
| Restructuring charges |  | 63,390 |  |  | 160,081 |  |  |
| Impairment of assets held-for-sale |  | 64,404 |  |  | 84,988 |  |  |
| Gain on sale of business |  | (124,133) |  |  | — |  |  |
| Interest expense |  | 190,267 |  |  | 243,251 |  |  |
| Other income, net |  | (140,139) |  |  | (47,554) |  |  |
| Total Costs, Expenses and Other Expense |  | 6,270,448 |  |  | 5,715,934 |  |  |
| Earnings (Loss) Before Income Taxes |  | 847,733 |  |  | 94,181 |  |  |
| Income Tax Expense |  | 60,849 |  |  | 64,124 |  |  |
| Net Earnings (Loss) |  | $ | 786,884 |  |  | $ | 30,057 |  |  |
| Basic Earnings (Loss) Per Share |  | $ | 4.34 |  |  | $ | (0.52) |  |  |
"""


def test_units_written_as_dollar_000_are_thousands():
    # '($000, except per share data)' above the table (2017: '(000, except per share data)' as the table's own row).
    # Neither was read as thousands, so revenue came out as 7,118,181 million.
    for units in ("($000, except per share data)", "(000, except per share data)", "($000)"):
        t = find_tables(HEAD.format(units=units) + IS_TABLE)
        assert ("Revenues", [7118.181, 5810.115]) in t["IS"], units
        assert ("Basic Earnings (Loss) Per Share", [4.34, -0.52]) in t["IS"], units    # per-share figures are never scaled
        assert t["_units"]["IS"] == "thousands"


IS_ROWS = [("Revenues", [7118.181]), ("Costs, Expenses and Other Expense", []), ("Cost of goods sold", [4449.141]),
           ("Research and development", [722.952]), ("Selling, general and administrative", [1044.566]),
           ("Restructuring charges", [63.39]), ("Impairment of assets held-for-sale", [64.404]),
           ("Gain on sale of business", [-124.133]), ("Interest expense", [190.267]), ("Other income, net", [-140.139]),
           ("Total Costs, Expenses and Other Expense", [6270.448]), ("Earnings (Loss) Before Income Taxes", [847.733]),
           ("Income Tax Expense", [60.849]), ("Net Earnings (Loss)", [786.884]),
           ("Net Loss Attributable to Noncontrolling Interests", [-18.114]),
           ("Net Earnings (Loss) Attributable to Coherent Corp.", [804.998]), ("Less: Dividends on Preferred Stock", [35.102]),
           ("Net Earnings (Loss) Available to the Common Shareholders", [769.896]),
           ("Basic Earnings (Loss) Per Share", [4.34]), ("Diluted Earnings (Loss) Per Share", [4.12])]


def test_a_single_step_statement_keeps_interest_and_other_income_out_of_operating_income():
    # one list of costs down to 'Total Costs, Expenses and Other Expense', then earnings before income taxes: no gross
    # profit and no operating income line. Interest expense, other income and the total itself all went to Other
    # Operating Expense. Operating income is revenue less the operating lines of the list; interest and other income,
    # net sit below it, and together they give the printed pre-tax figure.
    I, Ic = map_is(IS_ROWS, [])
    assert tot(I, "COGS") == -4449.141 and tot(I, "RD") == -722.952 and tot(I, "SGA") == -1044.566
    assert abs(tot(I, "GAINOP") - 124.133) < 1e-6                  # a gain printed in parentheses in a list of costs
    assert tot(I, "INTEXP") == -190.267 and abs(tot(I, "OTHINC") - 140.139) < 1e-6
    assert not I.get("OTHOPEX")                                    # neither the two non-operating lines nor the total
    oi = 7118.181 - (4449.141 + 722.952 + 1044.566 + 63.39 + 64.404 - 124.133)
    assert abs(Ic["OI"] - oi) < 0.001 and Ic.get("OI_DERIVED") and abs(tot(I, *IS_SUM) - oi) < 0.001
    assert abs(Ic["OI"] + tot(I, *NONOP_ROLES) - 847.733) < 0.001
    assert abs(Ic["NI"] + tot(I, "NCI_IS", "PREFDIV") - 769.896) < 0.001


def test_other_expense_income_net_printed_as_income_in_the_cost_list():
    # II-VI 2017: 'Other expense (income), net (10,056)' is income of 10.056; the total's label ends '(Income)'
    rows = [("Revenues", [972.046]), ("Costs, Expenses and Other Expense (Income)", []), ("Cost of goods sold", [583.693]),
            ("Internal research and development", [96.81]), ("Selling, general and administrative", [176.002]),
            ("Interest expense", [6.809]), ("Other expense (income), net", [-10.056]),
            ("Total Costs, Expenses and Other Expense (Income)", [853.258]), ("Earnings Before Income Taxes", [118.788]),
            ("Income Taxes", [23.514]), ("Net Earnings", [95.274])]
    I, Ic = map_is(rows, [])
    assert tot(I, "RD") == -96.81 and tot(I, "INTEXP") == -6.809 and abs(tot(I, "OTHINC") - 10.056) < 1e-6
    assert abs(Ic["OI"] - (972.046 - 583.693 - 96.81 - 176.002)) < 0.001
    assert abs(Ic["OI"] + tot(I, *NONOP_ROLES) - 118.788) < 0.001 and not I.get("OTHOPEX")


def test_share_counts_in_the_eps_note_worded_weighted_average_shares():
    # COHR's EPS note: 'Weighted average shares' is the basic count, 'Diluted weighted average common shares' the diluted
    text = "\n".join([
        "| Denominator |  |  |  |  |  |",
        "| Weighted average shares |  |  |  |  | 177,269 |  |  | 154,755 |  |  |",
        "| Effect of dilutive securities: |  |  |  |  |  |",
        "| Common stock equivalents |  |  |  |  | 5,699 |  |  | — |  |  |",
        "| Diluted weighted average common shares |  |  |  |  | 195,387 |  |  | 154,755 |  |  |"])
    assert shares_from_note(text) == (177269, 195387)


def test_q4_release_share_counts_worded_average_shares_outstanding():
    text = "\n".join([
        "| Net Earnings (Loss) |  | $ | 240.9 |  |  | $ | 197.5 |  |",
        "| Basic Earnings (Loss) Per Share |  | $ | 1.23 |  |  | $ | 1.01 |  |",
        "| Average Shares Outstanding - Basic |  |  | 195.7 |  |  |  | 190.2 |  |",
        "| Average Shares Outstanding - Diluted |  |  | 202.2 |  |  |  | 196.4 |  |"])
    sb, sd, ni = shares_from_release(text)
    assert sb == [195.7, 190.2] and sd == [202.2, 196.4] and ni[0] == 240.9


def test_a_financing_total_printed_without_the_word_cash():
    # II-VI Q1 18 and Q1 19: 'Net provided by financing activities'. The financing total was not found, so the
    # financing lines had nothing to tie to and the cash roll-forward failed.
    rows = [("Cash Flows from Operating Activities", []), ("Net earnings", [100.0]), ("Net cash provided by operating activities", [100.0]),
            ("Cash Flows from Investing Activities", []), ("Additions to property, plant & equipment", [-40.0]),
            ("Net cash used in investing activities", [-40.0]),
            ("Cash Flows from Financing Activities", []), ("Proceeds from borrowings under Credit Facility", [40.0]),
            ("Payments on borrowings under Credit Facility", [-25.0]), ("Net provided by financing activities", [15.0]),
            ("Effect of exchange rate changes on cash and cash equivalents", [5.0]),
            ("Net increase in cash and cash equivalents", [80.0]),
            ("Cash and Cash Equivalents at Beginning of Period", [200.0]), ("Cash and Cash Equivalents at End of Period", [280.0])]
    C, Cc = map_cf(rows, [])
    assert Cc["CFF"] == 15.0 and tot(C, "DEBT") == 15.0 and Cc["FX"] == 5.0 and Cc["END"] == 280.0


def test_available_to_the_common_shareholders_is_income_to_common():
    # 'Net Earnings (Loss) Available to the Common Shareholders': the word 'the' hid it, so share counts printed in
    # thousands were scaled against consolidated net income; with preferred dividends of 130 against earnings of 49
    # nothing fitted and the count stayed at 154,755 'million'.
    I, Ic = map_is(IS_ROWS, [])
    assert Ic["NI_COMMON"] == 769.896


def test_one_denominator_row_serves_basic_and_diluted_when_both_per_share_rows_follow():
    # COHR loss periods: the EPS note prints a single count, 'Diluted weighted average common shares', then 'Basic loss
    # per common share' and 'Diluted loss per common share'. With no basic row the filing had no share count at all.
    text = "\n".join([
        "| Basic loss available to the common shareholders |  | $ | (80,562) |  |  | $ | (279,511) |  |",
        "| Diluted loss available to the common shareholders |  | $ | (80,562) |  |  | $ | (279,511) |  |",
        "| Denominator |  |  |  |  |",
        "| Diluted weighted average common shares |  | 154,755 |  |  | 151,642 |  |",
        "| Basic loss per common share |  | $ | (0.52) |  |  | $ | (1.84) |  |",
        "| Diluted loss per common share |  | $ | (0.52) |  |  | $ | (1.84) |  |"])
    assert shares_from_note(text) == (154755, 154755)
    # a lone diluted count with no basic per-share row after it is still not a basic count
    assert shares_from_note("| Diluted weighted average common shares | 154,755 |  | 151,642 |\n| Other row | 1 |  | 2 |") == (None, None)


def test_denominator_for_basic_and_diluted_income_per_share():
    # II-VI Q3 18 / Q3 19: 'Denominator for basic income per share - weighted average shares' and 'Denominator for
    # diluted income per share'
    text = "\n".join([
        "| Numerator for diluted income per share |  | $ | 32,618 |  |  | $ | 22,430 |  |",
        "| Denominator: |  |  |  |  |",
        "| Denominator for basic income per share - weighted average shares |  |  | 62,427 |  |  |  | 62,807 |  |",
        "| Dilutive potential common shares |  |  | 9,955 |  |  |  | 2,203 |  |",
        "| Denominator for diluted income per share |  |  | 72,382 |  |  |  | 65,010 |  |"])
    assert shares_from_note(text) == (62427, 72382)


RELEASE_3COL = """|  |  |  | Three Months Ended |  |  |  |  | Year Ended |  |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|  |  | June 30, |  |  |  | March 31, |  |  |  | June 30, |  |  |  | June 30, |  |  |  | June 30, |  |
|  |  | 2019 |  |  |  | 2019 |  |  |  | 2018 |  |  |  | 2019 |  |  |  | 2018 |  |
| Net Earnings |  | $ |  | 28,094 |  |  | $ |  | 24,731 |  |  | $ |  | 27,640 |  |  | $ |  | 107,517 |  |  | $ |  | 88,002 |  |
| Basic Earnings Per Share |  | $ |  | 0.44 |  |  | $ |  | 0.39 |  |  | $ |  | 0.44 |  |
| Average Shares Outstanding - Diluted |  |  |  | 65,686 |  |  |  |  | 65,701 |  |  |  |  | 65,158 |  |
| Average Shares Outstanding - Basic |  |  |  | 63,719 |  |  |  |  | 63,612 |  |  |  |  | 62,521 |  |
"""


def test_the_prior_year_column_is_found_by_its_date_not_by_being_second():
    # II-VI's Q4 releases print this quarter, the PRIOR QUARTER, then the year-ago quarter. The 2018 Q4 release has no
    # share counts, so Q4 18 is taken from the 2019 release's prior-year column: the second column gave March 2019's
    # count (63,612) as June 2018's (62,521).
    sb, sd, ni = shares_from_release(RELEASE_3COL)
    assert sb[:2] == [63719, 62521] and sd[:2] == [65686, 65158]
    assert ni[:2] == [28094, 27640]


def test_a_two_column_release_keeps_its_order():
    # this quarter and the year-ago quarter (the usual layout): nothing changes, with or without a dated header
    text = ("|  | Three Months Ended |  |\n| --- | --- | --- |\n|  | June 30, 2019 |  | June 30, 2018 |\n"
            "| Net Earnings | 28,094 |  | 27,640 |\n| Average Shares Outstanding - Basic | 63,719 |  | 62,521 |\n"
            "| Average Shares Outstanding - Diluted | 65,686 |  | 65,158 |\n")
    sb, sd, ni = shares_from_release(text)
    assert sb == [63719, 62521] and sd == [65686, 65158]


def test_the_release_net_income_is_the_consolidated_line_not_the_parents_share():
    # COHR's Q4 releases open with a highlights table that prints 'Net Loss Attributable to Coherent Corp.' (48), in
    # whole millions; the statement further down prints 'Net Loss' (47.0) and then the noncontrolling interests. The
    # model's Q4 net income is consolidated (full year less three quarters), so the check compared it with the wrong line.
    text = "\n".join([
        "| Net Loss Attributable to Coherent Corp. |  | $ | (48) |  |  | $ | (13) |  |",
        "",
        "| Net Loss |  |  | (47.0 | ) |  |  | (15.7 | ) |",
        "| Net Earnings (Loss) Attributable to Noncontrolling Interests |  |  | 1.4 |  |  |  | (2.5 | ) |",
        "| Net Loss Attributable to Coherent Corp. |  | $ | (48.4 | ) |  | $ | (13.2 | ) |",
        "| Average Shares Outstanding - Basic |  |  | 152.6 |  |  |  | 152.1 |  |",
        "| Average Shares Outstanding - Diluted |  |  | 152.6 |  |  |  | 152.1 |  |"])
    sb, sd, ni = shares_from_release(text)
    assert ni[0] == -47.0
    # a release that prints only the parent's line still returns it
    sb, sd, ni = shares_from_release("| Net income attributable to Acme Inc. | 12.5 |  | 10.0 |\n| Weighted average shares - basic | 96.7 |  | 99.8 |\n| Weighted average shares - diluted | 97.5 |  | 101.0 |")
    assert ni[0] == 12.5
