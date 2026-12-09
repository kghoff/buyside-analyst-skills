"""Statement shapes first met at Valvoline (VVV). No filing tied on the first read: revenue is a bare 'Sales' line, the
cash flow's subtotals start with 'Total cash', discontinued operations are split out by activity, the 10-K's statement
headings share a table row with the period caption, and the equity total is printed without the word 'Total'.
Each test is the real filing pattern."""
from extract import map_is, map_bs, map_cf, tot, CFO_R, CFI_R, CFF_R, CA, NCA, CL, NCL
from mdtables import find_tables

# VVV Q1 2022 10-Q, income statement (first column)
IS_ROWS = [("Sales", [858]), ("Cost of sales", [614]), ("Gross profit", [244]),
           ("Selling, general and administrative expenses", [135]), ("Legacy and separation-related expenses", [3]),
           ("Equity and other income, net", [-15]), ("Operating income", [121]),
           ("Net pension and other postretirement plan income", [-9]), ("Net interest and other financing expenses", [17]),
           ("Income before income taxes", [113]), ("Income tax expense", [26]), ("Net income", [87])]


def test_a_bare_sales_line_before_any_cost_is_revenue():
    # 'Sales' alone matched the selling-expense rule, so the model had no revenue and gross profit never tied.
    # The first line of an income statement, before any cost, is revenue; 'Sales' under operating expenses still is not.
    I, Ic = map_is(IS_ROWS, [])
    assert tot(I, "REV") == 858 and not I.get("SM")
    assert tot(I, "REV", "COGS") == Ic["GP"] == 244
    opex = [("Revenue", [500]), ("Cost of revenue", [200]), ("Gross profit", [300]), ("Sales", [120]),
            ("General and administrative", [80]), ("Operating income", [100]), ("Income before income taxes", [100]),
            ("Income tax expense", [20]), ("Net income", [80])]
    I2, _ = map_is(opex, [])
    assert tot(I2, "REV") == 500 and tot(I2, "SM") == -120


def test_net_interest_and_other_financing_expense_is_interest_expense():
    # it went to Other income, leaving the interest-expense row (which the coverage ratios read) at zero
    I, Ic = map_is(IS_ROWS, [])
    assert tot(I, "INTEXP") == -17 and tot(I, "OTHINC") == 9


# VVV 2024 10-K, cash flow (first column)
CF_ROWS = [("Cash flows from operating activities", []), ("Net income", [211.5]),
           ("Adjustments to reconcile net income to cash flows from operating activities:", []),
           ("Loss (income) from discontinued operations", [3.0]), ("Loss on extinguishment of debt", [5.1]),
           ("Gain on sale of operations", [-41.8]), ("Depreciation and amortization", [105.9]),
           ("Deferred income taxes", [23.5]),
           ("(Gain) loss on pension and other postretirement plan remeasurements", [-2.4]),
           ("Stock-based compensation expense", [12.0]), ("Other, net", [-0.1]),
           ("Change in assets and liabilities", []), ("Receivables", [-0.9]), ("Inventories", [-7.7]),
           ("Payables and accrued liabilities", [-6.4]), ("Other assets and liabilities", [-18.8]),
           ("Operating cash flows from continuing operations", [282.9]),
           ("Operating cash flows from discontinued operations", [-17.8]),
           ("Total cash provided by (used in) operating activities", [265.1]),
           ("Cash flows from investing activities", []), ("Additions to property, plant and equipment", [-224.4]),
           ("Acquisitions of businesses", [-52.7]), ("Proceeds from sale of operations, net of cash disposed", [71.5]),
           ("Purchases of investments", [-3.5]), ("Proceeds from investments", [350.0]),
           ("Other investing activities, net", [-4.1]), ("Investing cash flows from continuing operations", [136.8]),
           ("Investing cash flows from discontinued operations", [0.0]),
           ("Total cash provided by (used in) investing activities", [136.8]),
           ("Cash flows from financing activities", []), ("Proceeds from borrowings", [200.0]),
           ("Repayments on borrowings", [-698.8]), ("Repurchases of common stock", [-226.8]),
           ("Cash dividends paid", [0.0]), ("Other financing activities", [-20.7]),
           ("Financing cash flows from continuing operations", [-746.3]),
           ("Financing cash flows from discontinued operations", [0.0]),
           ("Total cash used in financing activities", [-746.3]),
           ("Effect of currency exchange rate changes on cash, cash equivalents and restricted cash", [0.0]),
           ("(Decrease) increase in cash, cash equivalents and restricted cash", [-344.4]),
           ("Cash, cash equivalents and restricted cash - beginning of year", [413.1]),
           ("Cash, cash equivalents and restricted cash - end of year", [68.7])]


def test_total_cash_subtotals_close_each_cash_flow_section():
    # 'Total cash provided by operating activities' was not read as the operating subtotal, so every investing and
    # financing line (capex, buybacks, debt) fell into operating working capital and nothing tied
    C, Cc = map_cf(CF_ROWS, [])
    assert (Cc["CFO"], Cc["CFI"], Cc["CFF"]) == (265.1, 136.8, -746.3)
    assert tot(C, "CAPEX") == -224.4 and tot(C, "BUYBACK") == -226.8 and tot(C, "DEBT") == 200.0 - 698.8
    assert Cc["BEG"] == 413.1 and Cc["END"] == 68.7


def test_discontinued_cash_flows_by_activity_are_in_the_totals_once():
    # each activity prints a continuing-operations subtotal, then the discontinued cash flow, then the total. The
    # subtotal is not a line; the discontinued cash flow is (in the block's Other row), so the lines add to the total.
    C, Cc = map_cf(CF_ROWS, [])
    assert abs(tot(C, *CFO_R) - 265.1) < 0.05 and abs(tot(C, *CFI_R) - 136.8) < 0.05 and abs(tot(C, *CFF_R) + 746.3) < 0.05
    assert ["Operating cash flows from discontinued operations", -17.8, "fold"] in C["OTHNC"]


def test_a_discontinued_income_line_printed_as_an_adjustment_keeps_its_sign():
    # above the adjustments the line is income in its natural sign and is subtracted (ESI); VVV prints it among the
    # adjustments, already signed: a loss of 3.0 is added back as +3.0. The operating total decides which (the rule the
    # THC run added); this is the VVV shape of it.
    C, _ = map_cf(CF_ROWS, [])
    assert ["Loss (income) from discontinued operations", 3.0, "fold"] in C["OTHNC"]
    natural = [("Net income", [100.0]), ("Net income from discontinued operations, net of tax", [30.0]),
               ("Net income from continuing operations", [70.0]),
               ("Adjustments to reconcile net income from continuing operations to cash flows:", []),
               ("Depreciation and amortization", [10.0]), ("Net cash provided by operating activities", [80.0])]
    C2, _ = map_cf(natural, [])
    assert ["Net income from discontinued operations, net of tax", -30.0, "fold"] in C2["OTHNC"]


def test_proceeds_from_sale_of_operations_is_a_divestiture():
    C, _ = map_cf(CF_ROWS, [])
    assert tot(C, "DIVEST") == 71.5 and not any("sale of operations" in r[0] for r in C.get("OTHINV", []))


def test_a_statement_heading_that_shares_its_row_with_the_period_caption_is_found():
    # VVV 10-Ks 2017-2020: '| Consolidated Statements of Cash Flows | Years ended September 30 |' and
    # '| Consolidated Balance Sheets | At September 30 |'; neither statement was found, so those years could not be read
    cf = "\n".join(["| Valvoline Inc. and Consolidated Subsidiaries |  |  |", "| --- | --- | --- |",
                    "| Consolidated Statements of Cash Flows | Years ended September 30 |", "| (In millions) | 2017 |  | 2016 |",
                    "| Cash flows from operating activities |  |  |", "| Net income | $ | 304 |  |  | $ | 273 |  |",
                    "| Depreciation and amortization | 42 |  |  | 38 |  |",
                    "| Total cash (used in) provided by operating activities | (130 | ) |  | 311 |  |",
                    "| Cash flows from financing activities |  |  |", "| Cash dividends paid | (40 | ) |  | — |  |"])
    t = find_tables(cf, min_rows=4)
    assert dict(t["CF"])["Net income"] == [304.0, 273.0]
    bs = "\n".join(["| Consolidated Balance Sheets | At September 30 |", "| (In millions except per share amounts) | 2017 |  | 2016 |",
                    "| Cash and cash equivalents | $ | 201 |  |  | $ | 172 |  |", "| Total current assets | 790 |  |  | 730 |  |",
                    "| Total assets | $ | 1,915 |  |  | $ | 1,825 |  |", "| Total current liabilities | 478 |  |  | 400 |  |",
                    "| Total liabilities and stockholders’ deficit | $ | 1,915 |  |  | $ | 1,825 |  |"])
    assert dict(find_tables(bs, min_rows=4)["BS"])["Total assets"] == [1915.0, 1825.0]
    # a table-of-contents row (statement name and page number) is still not a heading
    toc = bs.replace("| Consolidated Balance Sheets | At September 30 |", "| Consolidated Balance Sheets | 54 |")
    assert "BS" not in find_tables(toc, min_rows=4) or dict(find_tables(toc, min_rows=4)["BS"]).get("Total assets") == [1915.0, 1825.0]


def test_an_equity_total_printed_without_the_word_total_is_read():
    # VVV 2023-26: the equity block ends 'Stockholders' equity 185.6' (no 'Total') and there is no total-liabilities
    # line, so equity was missing and liabilities + equity never reached total assets
    rows = [("Assets", []), ("Current assets", []), ("Cash and cash equivalents", [68.3]), ("Receivables, net", [86.4]),
            ("Inventories, net", [39.7]), ("Prepaid expenses and other current assets", [61.0]),
            ("Total current assets", [255.4]), ("Noncurrent assets", []), ("Property, plant and equipment, net", [958.7]),
            ("Operating lease assets", [298.6]), ("Goodwill and intangibles, net", [705.6]),
            ("Other noncurrent assets", [220.4]), ("Total noncurrent assets", [2183.3]), ("Total assets", [2438.7]),
            ("Liabilities and Stockholders' Equity", []), ("Current liabilities", []),
            ("Current portion of long-term debt", [23.8]), ("Trade and other payables", [117.4]),
            ("Accrued expenses and other liabilities", [212.7]), ("Total current liabilities", [353.9]),
            ("Noncurrent liabilities", []), ("Long-term debt", [1070.0]), ("Employee benefit obligations", [176.2]),
            ("Operating lease liabilities", [279.7]), ("Other noncurrent liabilities", [373.3]),
            ("Total noncurrent liabilities", [1899.2]), ("Commitments and contingencies", []),
            ("Stockholders' Equity", []),
            ("Preferred stock, no par value, 40 shares authorized; no shares issued and outstanding", [0.0]),
            ("Common stock, par value 0.01 per share", [1.3]), ("Paid-in capital", [51.2]), ("Retained earnings", [123.2]),
            ("Accumulated other comprehensive income", [9.9]), ("Stockholders' equity", [185.6]),
            ("Total liabilities and stockholders' equity", [2438.7])]
    B, Bc = map_bs(rows, [])
    assert Bc["EQ"] == 185.6
    assert abs(tot(B, *CL, *NCL) + tot(B, "MEZZ", "EQ", "NCTL") - 2438.7) < 0.05
    assert abs(tot(B, *CA, *NCA) - 2438.7) < 0.05


def test_stockholders_deficit_equity_in_parentheses_is_the_equity_total():
    # VVV Q1 2017 10-Q: 'Total stockholders' (deficit) equity' was not read as the equity total, so the balance sheet
    # had no equity; the heading 'Stockholders' (deficit) equity' opens the equity block the same way
    rows = [("Cash and cash equivalents", [759]), ("Total current assets", [759]), ("Other noncurrent assets", [1106]),
            ("Total assets", [1865]), ("Liabilities and Stockholders' Equity", []), ("Short-term debt", [493]),
            ("Total current liabilities", [493]), ("Long-term debt", [1658]), ("Total noncurrent liabilities", [1658]),
            ("Commitments and contingencies", []), ("Stockholders' (deficit) equity", []),
            ("Preferred stock, no par value, 40 shares authorized; no shares issued and outstanding", [0.0]),
            ("Common stock, par value 0.01 per share", [2]), ("Paid-in capital", [710]), ("Parent company investment", [-1052]),
            ("Total stockholders' (deficit) equity", [-286]), ("Total liabilities and stockholders' (deficit) equity", [1865])]
    B, Bc = map_bs(rows, [])
    assert Bc["EQ"] == -286 and tot(B, *CL, *NCL) + tot(B, "MEZZ", "EQ", "NCTL") == 1865
    assert not any(r[0].startswith("Preferred stock") for r in B.get("OTHLTL", []))   # an equity line, not a liability


def test_net_loss_on_acquisition_is_not_the_release_net_income():
    # VVV Q4 2017 release: 'Net loss on acquisition' (a dash, read as 0) sits above 'NET INCOME 105', so the Q4 check
    # compared the model's 105 with 0. A net loss (or gain) ON something is that item's result, not net income.
    from mdtables import shares_from_release
    text = "\n".join(["| Net loss on acquisition | — |  |  | — |  |", "| Income tax expense | 48 |  |  | 35 |  |",
                      "| NET INCOME | $ | 105 |  |  | $ | 65 |  |", "| WEIGHTED AVERAGE COMMON SHARES OUTSTANDING |  |  |",
                      "| Basic | 203 |  |  | 205 |  |", "| Diluted | 203 |  |  | 205 |  |"])
    sb, sd, ni = shares_from_release(text)
    assert ni[0] == 105 and sb[0] == 203


def test_eps_check_allows_for_the_whole_million_rounding_of_fiscal_2021():
    # VVV fiscal 2021: net income 420 and 182 basic shares, printed in whole millions, give 2.31; the filing prints 2.30
    # from unrounded figures. The WAT run's tolerance (half a unit of net income over the shares) covers it; a filing
    # in one-decimal millions is still held to the cent.
    from verify import eps_tol
    assert abs(420 / 182 - 2.30) <= eps_tol({"SB": 182.0}, {"_RTOL": 3 * 1 + 0.15}, 1)
    assert abs(424.3 / 179.1 - 2.36) > eps_tol({"SB": 179.1}, {"_RTOL": 3 * 0.1 + 0.15}, 1)
