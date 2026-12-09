"""Statement shapes first met at Schneider National (SNDR). Its 2017 to mid-2018 filings did not tie: both grand totals
of the balance sheet are labelled just 'TOTAL', the pre-IPO balance sheet has temporary equity and no shareholders'
equity, and the non-operating subtotal is 'Total nonoperating expenses'. Each test is the real filing pattern."""
from extract import map_is, map_bs, tot

ASSETS = [("ASSETS", []), ("CURRENT ASSETS:", []), ("Cash and cash equivalents", [238.5]),
          ("Trade accounts receivable—net of allowance", [527.9]), ("Total current assets", [766.4]),
          ("NONCURRENT ASSETS:", []), ("Goodwill", [164.8]), ("Total noncurrent assets", [164.8]),
          ("TOTAL", [931.2])]


def test_a_bare_total_is_total_assets_and_then_total_liabilities_and_equity():
    # SNDR 2017 10-K to the Q2 2018 10-Q: 'TOTAL' closes the assets and 'TOTAL' closes the liabilities and equity. Read
    # as a subtotal, the first one left every liability in the noncurrent-assets block (accounts payable in Other Assets).
    rows = ASSETS + [("LIABILITIES AND SHAREHOLDERS' EQUITY", []), ("CURRENT LIABILITIES:", []),
                     ("Trade accounts payable", [230.4]), ("Total current liabilities", [230.4]),
                     ("NONCURRENT LIABILITIES:", []), ("Deferred income taxes", [386.6]),
                     ("Total noncurrent liabilities", [386.6]), ("SHAREHOLDERS' EQUITY:", []),
                     ("Retained earnings", [314.2]), ("Total shareholders' equity", [314.2]), ("TOTAL", [931.2])]
    B, Bc = map_bs(rows, [])
    assert Bc["TA"] == 931.2 and Bc["TLE"] == 931.2
    assert tot(B, "AP") == 230.4 and tot(B, "DTL") == 386.6 and tot(B, "GWI") == 164.8 and not B.get("OTHA")


def test_a_bare_total_inside_a_block_is_still_a_subtotal():
    # the rule is narrow on purpose: only a 'Total' followed by the liabilities heading is total assets
    rows = [("Cash and cash equivalents", [50.0]), ("Inventories:", []), ("Finished goods", [30.0]), ("Materials", [20.0]),
            ("Total", [50.0]), ("Total current assets", [100.0]), ("Goodwill", [10.0]), ("Total assets", [110.0]),
            ("Accounts payable", [40.0]), ("Total current liabilities", [40.0]), ("Total liabilities", [40.0]),
            ("Total stockholders' equity", [70.0]), ("Total liabilities and stockholders' equity", [110.0])]
    B, Bc = map_bs(rows, [])
    assert Bc["TA"] == 110.0 and tot(B, "INV") == 50.0 and tot(B, "AP") == 40.0


def test_temporary_equity_before_an_ipo_is_mezzanine_not_a_liability():
    # SNDR Q1 2017, before its IPO: every share was redeemable, so the balance sheet has a 'TEMPORARY EQUITY' block and no
    # shareholders' equity. Its lines went to Other Long-Term Liabilities, overstating liabilities by $1.2 billion.
    rows = ASSETS + [("LIABILITIES, REDEEMABLE COMMON SHARES, ACCUMULATED EARNINGS, AND ACCUMULATED OTHER COMPREHENSIVE INCOME", []),
                     ("CURRENT LIABILITIES:", []), ("Current maturities of debt and capital lease obligations", [170.8]),
                     ("Total current liabilities", [170.8]), ("NONCURRENT LIABILITIES:", []), ("Debt", [100.0]),
                     ("Total noncurrent liabilities", [100.0]), ("COMMITMENTS AND CONTINGENCIES (Note 11)", []),
                     ("TEMPORARY EQUITY - REDEEMABLE COMMON SHARES:", []),
                     ("Redeemable common shares, Class A, no par value", [350.0]),
                     ("Redeemable common shares, Class B, no par value", [296.2]),
                     ("ACCUMULATED EARNINGS", [13.3]), ("ACCUMULATED OTHER COMPREHENSIVE INCOME", [0.9]), ("TOTAL", [931.2])]
    B, Bc = map_bs(rows, [])
    assert tot(B, "MEZZ") == 350.0 + 296.2 + 13.3 + 0.9
    assert tot(B, "LTDEBT") == 100.0 and not B.get("OTHLTL")
    assert abs(tot(B, "CURDEBT", "LTDEBT", "MEZZ") - Bc["TA"]) < 1e-6      # liabilities + temporary equity = assets
    assert B["EQ"][0][1] == 0.0      # the statement ends inside the block: no shareholders' equity is printed, so it is zero (None stopped the build)


def test_the_temporary_equity_subtotal_is_not_counted_with_its_lines():
    # SNDR 2017 10-K: the block ends with 'Total temporary equity', then shareholders' equity follows
    rows = ASSETS + [("LIABILITIES, TEMPORARY EQUITY, AND SHAREHOLDERS' EQUITY", []), ("CURRENT LIABILITIES:", []),
                     ("Trade accounts payable", [230.4]), ("Total current liabilities", [230.4]),
                     ("TEMPORARY EQUITY - REDEEMABLE COMMON SHARES", []), ("Redeemable common shares, Class A", [300.0]),
                     ("Accumulated earnings", [100.0]), ("Total temporary equity", [400.0]),
                     ("SHAREHOLDERS' EQUITY", []), ("Additional paid-in capital", [300.8]),
                     ("Total shareholders' equity", [300.8]), ("TOTAL", [931.2])]
    B, Bc = map_bs(rows, [])
    assert tot(B, "MEZZ") == 400.0 and Bc["EQ"] == 300.8


def test_lines_under_a_receivables_or_payables_heading_take_the_heading():
    # SNDR Q1 2017: 'Receivables:' heads 'Trade—net of allowance', 'Managed freight' and 'Other'; 'Payables:' heads 'Trade'
    # and 'Managed freight'. Read alone the labels say nothing, so trade receivables sat in Other Current Assets and
    # trade payables in Other Current Liabilities (days sales outstanding and days payable were wrong for the quarter).
    rows = [("ASSETS", []), ("CURRENT ASSETS:", []), ("Cash and cash equivalents", [79.3]), ("Receivables:", []),
            ("Trade—net of allowance of $3,647 and $3,455, respectively", [435.9]), ("Managed freight", [3.2]), ("Other", [25.5]),
            ("Inventories", [87.2]), ("Prepaid expenses and other assets", [104.6]), ("Total current assets", [735.7]),
            ("TOTAL", [735.7]), ("LIABILITIES AND SHAREHOLDERS' EQUITY", []), ("CURRENT LIABILITIES:", []),
            ("Payables:", []), ("Trade", [247.0]), ("Managed freight", [3.3]),
            ("Accrued liabilities:", []), ("Salaries and wages", [63.6]), ("Claims accruals", [54.5]), ("Other", [59.1]),
            ("Current maturities of debt and capital lease obligations", [170.8]), ("Total current liabilities", [598.3]),
            ("Total shareholders' equity", [137.4]), ("TOTAL", [735.7])]
    B, Bc = map_bs(rows, [])
    assert abs(tot(B, "AR") - (435.9 + 3.2 + 25.5)) < 1e-6 and tot(B, "INV") == 87.2 and tot(B, "PRE") == 104.6
    assert abs(tot(B, "AP") - (247.0 + 3.3)) < 1e-6 and tot(B, "PAY") == 63.6
    assert abs(tot(B, "ACCR") - (54.5 + 59.1)) < 1e-6 and tot(B, "CURDEBT") == 170.8
    assert not B.get("OCA") and not B.get("OCL")


def test_total_nonoperating_expenses_is_a_subtotal():
    # SNDR Q1 and Q2 2017: 'Total nonoperating expenses' (one word) was counted as a third non-operating line, so
    # operating income less the lines missed pre-tax income
    rows = [("OPERATING REVENUES", [1006.4]), ("OPERATING EXPENSES:", []), ("Purchased transportation", [367.3]),
            ("Salaries, wages, and benefits", [595.6]), ("Total operating expenses", [962.9]),
            ("INCOME FROM OPERATIONS", [43.5]), ("NONOPERATING EXPENSES:", []), ("Interest expense—net", [5.5]),
            ("Other—net", [0.1]), ("Total nonoperating expenses", [5.6]), ("INCOME BEFORE INCOME TAXES", [37.9]),
            ("PROVISION FOR INCOME TAXES", [15.3]), ("NET INCOME", [22.6])]
    I, Ic = map_is(rows, [])
    nonop = [r for role in ("INTEXP", "INTINC", "OTHINC") for r in I.get(role, [])]
    assert len(nonop) == 2 and abs(Ic["OI"] + sum(v for _, v, _ in nonop) - 37.9) < 1e-6


def test_a_balance_sheet_line_naming_shares_is_dollars_not_a_share_count():
    # SNDR Q1 2017, '(in thousands, except share data)': 'Redeemable common shares, Class A ... shares issued and
    # outstanding: 83,029,500 | 630,471' is $630.5 million. The word 'shares' had it scaled as a share count (to 0.63),
    # so $1.2 billion of temporary equity vanished and the balance sheet did not balance. On a balance sheet the
    # share counts sit inside the labels; every value is dollars.
    from mdtables import find_tables
    text = "\n".join([
        "**CONDENSED CONSOLIDATED BALANCE SHEETS (Unaudited)**", "", "***(in thousands, except share data)***", "",
        "|  |  | March 31,2017 |  |  | December 31,2016 |  |", "| --- | --- | --- | --- | --- | --- | --- |",
        "| ASSETS |  |  |  |  |  |  |  |  |", "| CURRENT ASSETS: |  |  |  |  |  |  |  |  |",
        "| Cash and cash equivalents |  | $ | 79,259 |  |  | $ | 130,787 |  |",
        "| Marketable securities |  |  | 49,405 |  |  |  | 52,489 |  |",
        "| Inventories |  |  | 87,179 |  |  |  | 74,126 |  |",
        "| Total current assets |  |  | 215,843 |  |  |  | 257,402 |  |",
        "| Goodwill |  |  | 164,150 |  |  |  | 164,035 |  |",
        "| TOTAL |  | $ | 379,993 |  |  | $ | 421,437 |  |",
        "| LIABILITIES AND REDEEMABLE COMMON SHARES |  |  |  |  |  |  |  |  |",
        "| CURRENT LIABILITIES: |  |  |  |  |  |  |  |  |",
        "| Current maturities of debt and capital lease obligations |  |  | 170,846 |  |  |  | 258,658 |  |",
        "| Total current liabilities |  |  | 170,846 |  |  |  | 258,658 |  |",
        "| NONCURRENT LIABILITIES: |  |  |  |  |  |  |  |  |",
        "| Capital lease obligations |  |  | 9,848 |  |  |  | 10,820 |  |",
        "| Total noncurrent liabilities |  |  | 9,848 |  |  |  | 10,820 |  |",
        "| TEMPORARY EQUITY - REDEEMABLE COMMON SHARES: |  |  |  |  |  |  |  |  |",
        "| Redeemable common shares, Class A, no par value, shares authorized: 250,000,000, shares issued and outstanding: 83,029,500 |  |  | 185,095 |  |  |  | 137,900 |  |",
        "| ACCUMULATED EARNINGS |  |  | 13,305 |  |  |  | 13,176 |  |",
        "| ACCUMULATED OTHER COMPREHENSIVE INCOME |  |  | 899 |  |  |  | 883 |  |",
        "| TOTAL |  | $ | 379,993 |  |  | $ | 421,437 |  |"])
    B, Bc = map_bs(find_tables(text)["BS"], [])
    assert abs(tot(B, "MEZZ") - (185.095 + 13.305 + 0.899)) < 1e-6
    assert abs(tot(B, "CURDEBT", "LTDEBT", "MEZZ") - Bc["TA"]) < 1e-6


def test_a_capital_lease_obligation_is_debt():
    # SNDR Q1 and Q2 2017 print 'Capital lease obligations' on its own line (the name for a finance lease before 2019);
    # it went to Other Long-Term Liabilities while the same obligation's current part sat in debt
    rows = ASSETS + [("LIABILITIES AND SHAREHOLDERS' EQUITY", []), ("Trade accounts payable", [230.4]),
                     ("Capital lease obligations", [1.5]), ("Total current liabilities", [231.9]), ("Debt", [422.8]),
                     ("Capital lease obligations", [9.8]), ("Total liabilities", [664.5]),
                     ("Total shareholders' equity", [266.7]), ("TOTAL", [931.2])]
    B, Bc = map_bs(rows, [])
    assert tot(B, "CURDEBT") == 1.5 and abs(tot(B, "LTDEBT") - (422.8 + 9.8)) < 1e-6 and not B.get("OTHLTL") and not B.get("OCL")


def test_cash_flow_lines_a_carrier_names_its_own_way():
    # SNDR, every filing. Nothing failed to tie, but four lines sat in an 'Other' row:
    # - 'Purchases of transportation equipment' (its trucks, 90% of capital spending): capex was 33 instead of 385
    # - 'Payables' under the working-capital heading: the accounts payable change
    # - 'Proceeds / Payments under revolving credit agreements': debt
    # - 'Proceeds from IPO, net of issuance costs': a stock issuance
    from extract import map_cf
    rows = [("Operating Activities:", []), ("Net income", [103.6]), ("Depreciation and amortization", [450.0]),
            ("Changes in operating assets and liabilities:", []), ("Receivables", [17.9]), ("Payables", [-20.7]),
            ("Net cash provided by operating activities", [550.8]),
            ("Investing Activities:", []), ("Purchases of transportation equipment", [-352.0]),
            ("Purchases of other property and equipment", [-32.8]), ("Net cash used in investing activities", [-384.8]),
            ("Financing Activities:", []), ("Proceeds under revolving credit agreements", [50.0]),
            ("Payments under revolving credit agreements", [-120.0]), ("Proceeds from long-term debt", [100.0]),
            ("Proceeds from IPO, net of issuance costs", [340.6]), ("Dividends paid", [-67.0]),
            ("Net cash provided by financing activities", [303.6])]
    C, Cc = map_cf(rows, [])
    assert abs(tot(C, "CAPEX") - (-352.0 - 32.8)) < 1e-6 and not C.get("OTHINV")
    assert tot(C, "W_AP") == -20.7 and not C.get("W_OTH")
    assert tot(C, "DEBT") == 50.0 - 120.0 + 100.0 and tot(C, "STOCK") == 340.6 and not C.get("OTHFIN")



def test_a_subsidiarys_ipo_is_not_the_companys_own_stock_issuance():
    # the IPO rule is for the company's own offering. MDT ('Proceeds from MiniMed initial public offering') and FMC ('Net
    # proceeds received from initial public offering of FMC Lithium') sold shares of a subsidiary: a transaction with
    # minority holders, which stays in Other financing.
    from extract import map_cf
    for lab in ("Proceeds from MiniMed initial public offering", "Net proceeds received from initial public offering of FMC Lithium"):
        rows = [("Operating Activities:", []), ("Net income", [100.0]), ("Net cash provided by operating activities", [100.0]),
                ("Net cash used in investing activities", [0.0]), ("Financing Activities:", []), (lab, [538.0]),
                ("Net cash provided by financing activities", [538.0])]
        C, Cc = map_cf(rows, [])
        assert tot(C, "OTHFIN") == 538.0 and not C.get("STOCK"), lab


def test_weighted_average_common_shares_outstanding_is_the_basic_count():
    # SNDR 2017: the income statement prints 'Weighted average common shares outstanding' (no 'basic') above 'Basic
    # earnings per share', then 'Weighted average diluted shares outstanding'. The basic count was not read there.
    rows = [("OPERATING REVENUES", [1006.4]), ("Total operating expenses", [962.9]), ("INCOME FROM OPERATIONS", [43.5]),
            ("INCOME BEFORE INCOME TAXES", [43.5]), ("PROVISION FOR INCOME TAXES", [20.9]), ("NET INCOME", [22.6]),
            ("Weighted average common shares outstanding", [156.419]), ("Basic earnings per share", [0.14]),
            ("Weighted average diluted shares outstanding", [156.8]), ("Diluted earnings per share", [0.14])]
    I, Ic = map_is(rows, [])
    assert Ic["SB"] == 156.419 and Ic["SD"] == 156.8


def test_a_unit_fix_to_the_basic_count_leaves_a_diluted_count_already_in_millions():
    # SNDR Q1 2017 as first read: basic came from the EPS note in thousands (156,419) and diluted from the income
    # statement, already 156.8 million. Scaling both by the basic count's factor made diluted 0.1568 million shares:
    # diluted EPS of 144 against a printed 0.14, and a derived Q4 diluted count of 508 million.
    from extract import rescale_shares
    Ic = {"SB": 156419.0, "SD": 156.8, "EPSB": 0.14, "NI": 22.569}
    rescale_shares(Ic)
    assert abs(Ic["SB"] - 156.419) < 1e-9 and Ic["SD"] == 156.8
    Ic = {"SB": 156419.0, "SD": 156800.0, "EPSB": 0.14, "NI": 22.569}      # both in thousands (PODD): both are scaled
    rescale_shares(Ic)
    assert abs(Ic["SB"] - 156.419) < 1e-9 and abs(Ic["SD"] - 156.8) < 1e-9


def test_q4_release_basic_count_named_without_the_word_basic():
    # SNDR's Q4 releases print 'Weighted average shares outstanding' (basic) and 'Weighted average diluted shares
    # outstanding'. With no 'basic' in the label the release was taken to print no share counts, so all nine Q4 counts
    # were derived (4 x FY - Q1 - Q2 - Q3: 175.0 / 176.0 for Q4 2025) although the release prints them (175.2 / 175.9).
    from mdtables import shares_from_release
    text = "\n".join([
        "| Diluted earnings per share |  | 0.13 |  |  | 0.18 |  |  | (28)% |",
        "| Weighted average diluted shares outstanding |  | 175.9 |  |  | 176.2 |  |  | (0.3) |", "",
        "| Net income | $ | 22.1 |  |  | $ | 32.6 |  |  | $ | 103.6 |  |  | $ | 117.0 |  |",
        "| Weighted average shares outstanding | 175.2 |  |  | 175.2 |  |  | 175.2 |  |  | 175.5 |  |",
        "| Basic earnings per share | $ | 0.13 |  |  | $ | 0.19 |  |  | $ | 0.59 |  |  | $ | 0.67 |  |",
        "| Weighted average diluted shares outstanding | 175.9 |  |  | 176.2 |  |  | 175.9 |  |  | 176.1 |  |",
        "| Diluted earnings per share | $ | 0.13 |  |  | $ | 0.18 |  |  | $ | 0.59 |  |  | $ | 0.66 |  |"])
    sb, sd, ni = shares_from_release(text)
    assert sb[0] == 175.2 and sd[0] == 175.9 and ni[0] == 22.1
