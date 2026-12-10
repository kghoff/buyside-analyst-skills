"""Statement shapes first met at WEX. No filing tied on the first read: a statement heading broken over two lines, a
cash flow statement that runs onto the next page with no heading, depreciation listed inside the cost-of-services block,
and (2016-17) a balance sheet with no current / long-term split. Each test is the real filing pattern."""
from extract import map_is, map_bs, tie_out, tot, IS_SUM
from mdtables import find_tables

IS_TABLE = """|  | Three months ended March 31, |
| --- | --- |
|  | 2016 |  | 2015 |
| Total revenues | 205,928 |  |  | 202,285 |  |
| Expenses |  |  |  |
| Salary and other personnel | 62,351 |  |  | 59,283 |  |
| Restructuring | 1,589 |  |  | 8,559 |  |
| Service fees | 36,655 |  |  | 32,993 |  |
| Provision for credit losses | 5,787 |  |  | 4,034 |  |
| Technology leasing and support | 11,198 |  |  | 9,348 |  |
| Occupancy and equipment | 6,020 |  |  | 4,875 |  |
| Advertising | 3,000 |  |  | 2,000 |  |
| Depreciation and amortization | 21,527 |  |  | 21,498 |  |
| Other | 10,000 |  |  | 9,000 |  |
| Total operating expenses | 158,127 |  |  | 151,590 |  |
| Operating income | 47,801 |  |  | 50,695 |  |
| Income before income taxes | 47,801 |  |  | 50,695 |  |
| Income taxes | 17,801 |  |  | 20,695 |  |
| Net income | 30,000 |  |  | 30,000 |  |
"""


def test_a_statement_heading_broken_over_two_lines_is_found():
    # WEX 2016 10-Qs: 'CONDENSED CONSOLIDATED STATEMENTS OF' on one line and 'INCOME' two lines below. The income
    # statement was not found, and the comprehensive income statement after it was read in its place.
    text = ("WEX INC.\n\nCONDENSED CONSOLIDATED STATEMENTS OF\n\nINCOME\n\n(in thousands, except per share data)\n\n(unaudited)\n\n"
            + IS_TABLE + "\nSee notes.\n\nCONDENSED CONSOLIDATED STATEMENTS OF COMPREHENSIVE INCOME\n\n(in thousands)\n\n"
            "| Net income | 30,000 |  | 30,000 |\n| Foreign currency translation | 10,774 |  | (29,066) |\n")
    t = find_tables(text)
    assert ("Total revenues", [205.928, 202.285]) in t["IS"]             # thousands, scaled to millions
    assert ("Operating income", [47.801, 50.695]) in t["IS"]


CF_PAGE_1 = """CONSOLIDATED STATEMENTS OF CASH FLOWS

(in thousands)

|  | Year ended December 31, |
| --- | --- |
|  | 2016 |  | 2015 |
| Cash flows from operating activities |  |  |  |
| Net income | $ | 57,476 |  |  | $ | 109,612 |  |
| Stock-based compensation | 19,742 |  |  | 12,420 |  |
| Depreciation and amortization | 141,651 |  |  | 83,077 |  |
| Accounts receivable | (436,071 | ) |  | 199,717 |  |
| Accounts payable | 66,071 |  |  | 40,274 |  |
| Net cash (used for) provided by operating activities | (151,131 | ) |  | 445,100 |  |
| Cash flows from investing activities |  |  |  |
| Purchases of property, equipment and capitalized software | (61,799 | ) |  | (63,491 | ) |
| Acquisitions and investment, net of cash | (1,098,640 | ) |  | (63,167 | ) |
| Net cash used for investing activities | (1,160,439 | ) |  | (126,658 | ) |
| Cash flows from financing activities |  |  |  |
| Net change in deposits | 248,926 |  |  | (107,345 | ) |
| Borrowings on term loans | 1,643,000 |  |  | — |  |
| Repayments on term loans | (675,845 | ) |  | (212,193 | ) |
| Net cash provided by (used for) financing activities | 1,216,081 |  |  | (319,538 | ) |
| Effect of exchange rates on cash and cash equivalents | 6,430 |  |  | (3,678 | ) |



67

* * *

[Table of Contents](#x)



"""
CF_PAGE_2 = """| Net change in cash and cash equivalents | (89,059 | ) |  | (4,774 | ) |
| --- | --- | --- | --- | --- |
| Cash and cash equivalents, beginning of year | 279,989 |  |  | 284,763 |  |
| Cash and cash equivalents, end of year | $ | 190,930 |  |  | $ | 279,989 |  |
| Supplemental cash flow information |  |  |  |
| Interest paid | $ | 116,272 |  |  | $ | 49,032 |  |

See notes to consolidated financial statements.
"""


def test_a_cash_flow_statement_runs_onto_the_next_page_without_a_heading():
    # WEX 2016 10-K: the statement stops at 'Effect of exchange rates', and the next page opens with 'Net change in
    # cash' as the first row of a new table, with no heading above it. Beginning and ending cash were never read.
    t = find_tables(CF_PAGE_1 + CF_PAGE_2)
    labels = [lab for lab, _ in t["CF"]]
    assert "Cash and cash equivalents, beginning of year" in labels
    assert ("Cash and cash equivalents, end of year", [190.93, 279.989]) in t["CF"]


def test_the_next_table_is_not_taken_when_it_is_not_the_end_of_the_cash_flow():
    # the page after a complete-looking cash flow can open with any table; only one that carries the ending cash line
    # is the statement's continuation
    other = "| Balance at January 1 | 100 |  | 90 |\n| --- | --- | --- | --- |\n| Additions | 5 |  | 10 |\n| Balance at December 31 | 105 |  | 100 |\n"
    t = find_tables(CF_PAGE_1 + other)
    assert not any(lab.startswith("Balance at") for lab, _ in t["CF"])


def test_depreciation_inside_the_cost_of_services_block_is_counted_once():
    # WEX from 2018: 'Cost of services' heading, its lines (one of them 'Depreciation and amortization'), then 'Total
    # cost of services'. The total was the model's cost of sales and the depreciation line inside it was added again as
    # an operating expense, so operating income missed the printed figure by exactly that line (152.1).
    rows = [("Revenues", []), ("Payment processing revenue", [1142.8]), ("Other revenue", [1518.0]), ("Total revenues", [2660.8]),
            ("Cost of services", []), ("Processing costs", [665.2]), ("Service fees", [95.9]), ("Provision for credit losses", [78.4]),
            ("Operating interest", [109.0]), ("Depreciation and amortization", [152.1]), ("Total cost of services", [1100.6]),
            ("General and administrative", [330.2]), ("Sales and marketing", [387.0]), ("Depreciation and amortization", [179.0]),
            ("Operating income", [663.9]), ("Financing interest expense, net of financial instruments", [-240.6]),
            ("Net foreign currency (loss) gain", [-3.1]), ("Income before income taxes", [420.2]), ("Income tax provision", [116.1]),
            ("Net income attributable to shareholders", [304.1])]
    I, Ic = map_is(rows, [])
    assert tot(I, "COGS") == -1100.6
    assert tot(I, "ISDA") == -179.0                                  # only the depreciation printed below the cost block
    assert abs(tot(I, *IS_SUM) - 663.9) <= 0.15                      # the filing's own lines add to 664.0: its rounding


BS_ROWS = [
    ("Assets", []), ("Cash and cash equivalents", [190.93]), ("Accounts receivable (less reserve for credit losses of 20,092 in 2016 and 13,832 in 2015)", [2054.701]),
    ("Securitized accounts receivable, restricted", [97.417]), ("Income taxes receivable", [10.765]), ("Available-for-sale securities", [23.525]),
    ("Property, equipment and capitalized software, net", [167.278]), ("Deferred income taxes, net", [6.934]), ("Goodwill", [1838.441]),
    ("Other intangible assets, net", [1265.468]), ("Other assets", [341.638]), ("Total assets", [5997.097]),
    ("Liabilities and Stockholders' Equity", []), ("Accounts payable", [617.118]), ("Accrued expenses", [331.579]), ("Deposits", [1118.823]),
    ("Securitized debt", [84.323]), ("Revolving line-of-credit facilities and term loans, net", [1599.291]), ("Deferred income taxes, net", [152.906]),
    ("Notes outstanding, net", [395.534]), ("Other debt", [125.755]), ("Amounts due under tax receivable agreement", [47.302]),
    ("Other liabilities", [18.719]), ("Total liabilities", [4491.35]), ("Stockholders' Equity", []),
    ("Common stock", [0.472]), ("Retained earnings", [1505.275]), ("Total stockholders' equity", [1505.747]),
    ("Total liabilities and stockholders' equity", [5997.097])]


def test_a_balance_sheet_with_no_current_split_puts_each_line_in_its_own_row():
    # WEX 2016-17: no 'Total current assets' and no 'Total current liabilities'. Every asset was read as a current asset
    # (goodwill and intangibles went to Other current assets) and every liability as a current one.
    B, Bc = map_bs(BS_ROWS, [])
    assert tot(B, "PPE") == 167.278 and tot(B, "GWI") == 1838.441 + 1265.468
    assert tot(B, "DTA") == 6.934 and tot(B, "OTHA") == 341.638
    assert tot(B, "CASH") == 190.93 and tot(B, "AR") == 2054.701 + 97.417
    assert tot(B, "DTL") == 152.906 and tot(B, "OTHLTL") == 47.302 + 18.719
    assert abs(tot(B, "LTDEBT") - (84.323 + 1599.291 + 395.534 + 125.755)) < 1e-6     # debt with no 'short-term' / 'current' in its name
    assert tot(B, "AP") == 617.118 and tot(B, "ACCR") == 331.579 and not B.get("CURDEBT")


def test_a_balance_sheet_with_no_current_split_ties_without_a_current_assets_total():
    # there is no printed current-assets total to check against; total assets and total liabilities still must tie
    B, Bc = map_bs(BS_ROWS, [])
    errs = tie_out("FY 16", {}, {}, B, Bc, {}, {})
    assert not any("current assets" in e or "total assets" in e or "total liabilities" in e or "!= assets" in e for e in errs)


def test_a_net_line_is_not_dropped_as_a_subtotal_when_it_only_nearly_equals_the_lines_above():
    # WEX Q3 21 (in thousands): 'Other income' 3.617 and 'Net foreign currency loss' (9.962) add to -6.345, and the next
    # line, 'Net unrealized gain (loss) on financial instruments', is 6.424. Within the $0.15M tolerance that looked
    # like the two lines' own net subtotal, so the gain was dropped and pre-tax income did not tie. A subtotal equals
    # its parts at the filing's own precision.
    rows = [("Total revenues", [482.763]), ("Total operating expenses", [381.941]), ("Operating income", [100.822]),
            ("Financing interest expense", [-32.493]), ("Change in fair value of contingent consideration", [2.8]),
            ("Other income", [3.617]), ("Net foreign currency loss", [-9.962]),
            ("Net unrealized gain (loss) on financial instruments", [6.424]), ("Income (loss) before income taxes", [71.208]),
            ("Income tax expense (benefit)", [19.34]), ("Net income (loss)", [51.868])]
    I, Ic = map_is(rows, [], 0.153, 0.0015)             # as main() calls it for a filing printed to the thousand
    nonop = [lab for r in ("OTHINC", "GAININV", "INTEXP", "INTINC") for lab, _, _ in I.get(r, [])]
    assert "Net unrealized gain (loss) on financial instruments" in nonop
    assert abs(100.822 + tot(I, "OTHINC", "GAININV", "INTEXP", "INTINC", "DEBTEXT", "EQAFF") - 71.208) < 0.002


def test_two_lines_for_the_minority_holders_are_both_kept():
    # WEX 2016-22: 'Less: Net income from non-controlling interests', the subtotal 'Net income attributable to WEX
    # Inc.', then 'Accretion of non-controlling interest' down to 'Net income attributable to shareholders'. The second
    # line replaced the first, so the minority share was lost and basic EPS missed the printed figure.
    rows = [("Total revenues", [441.9]), ("Total operating expenses", [347.163]), ("Operating income", [94.737]),
            ("Financing interest expense", [-48.917]), ("Income before income taxes", [45.82]), ("Income taxes", [13.969]),
            ("Net income", [31.851]), ("Less: Net income from non-controlling interests", [0.324]),
            ("Net income attributable to WEX Inc.", [31.527]), ("Accretion of non-controlling interest", [-17.72]),
            ("Net income attributable to shareholders", [13.807]),
            ("Net income attributable to shareholders per share:", []), ("Basic", [0.32]), ("Diluted", [0.32])]
    I, Ic = map_is(rows, [])
    assert sorted(v for _, v, _ in I["NCI_IS"]) == [-17.72, -0.324]
    assert abs(Ic["NI"] + tot(I, "NCI_IS") - 13.807) < 0.001          # net income to the shareholders, which EPS is on


def test_a_minority_loss_adds_back_when_two_lines_are_printed():
    # WEX FY 16: 'Less: Net loss from non-controlling interests' (3,161) raises the parent's income to 60.637;
    # the accretion line is zero that year
    rows = [("Total revenues", [1018.46]), ("Total operating expenses", [823.332]), ("Operating income", [195.128]),
            ("Financing interest expense", [-108.027]), ("Income before income taxes", [87.101]), ("Income taxes", [29.625]),
            ("Net income", [57.476]), ("Less: Net loss from non-controlling interests", [-3.161]),
            ("Net earnings attributable to WEX Inc.", [60.637]), ("Accretion of non-controlling interest", [0.0]),
            ("Net earnings attributable to shareholders", [60.637])]
    I, Ic = map_is(rows, [])
    assert abs(Ic["NI"] + tot(I, "NCI_IS") - 60.637) < 0.001


def test_the_eps_check_allows_for_share_counts_printed_to_one_decimal():
    # WEX from 2023 prints shares in millions to one decimal: 102.9 / 40.3 = 2.553, and the filing's 2.56 was worked
    # from the unrounded count. A count rounded to 0.1 can move EPS by EPS x 0.05 / shares (0.003 here), so a
    # to-the-cent check failed on a correct model. A count printed to the thousand keeps the to-the-cent check.
    from verify import share_round_tol
    cent = 0.0051 + 0.0005
    assert abs(102.9 / 40.3 - 2.56) <= cent + share_round_tol(2.56, 40.3)
    assert share_round_tol(0.32, 43.329) == 0                           # printed to the thousand: nothing added
    assert abs(13.5 / 43.329 - 0.32) > cent + share_round_tol(0.32, 43.329)   # a real one-cent miss still fails
    assert share_round_tol(2.56, 40.0) > 0                              # a count that happens to end in .0 is still one decimal
