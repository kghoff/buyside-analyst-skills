"""Statement shapes first met at Rollins (ROL). Before these rules 22 of its 43 filings failed and
none could be read before the balance-sheet heading rule. The last six tests came from the first stranger-style
run of the /financial-model giveaway, whose Claude fixed them on its own copy under SKILL.md's fix rule.
The statements are in thousands, which the parser turns into millions (1,000 thousand is 1.0)."""
from mdtables import find_tables
from extract import map_is, rescale_shares, tot


def statement(title, rows):
    body = "\n".join(f"| {lab} | " + " | ".join(f"{v:,}" for v in vals) + " |" if vals else f"| {lab} |  |" for lab, vals in rows)
    return f"{title}\n\nRollins, Inc. and Subsidiaries\n\n(in thousands except share information)\n\n|  | December 31,2025 |  | December 31,2024 |\n| --- | --- | --- | --- |\n{body}\n\n\n"


BS = [("ASSETS", []), ("Cash and cash equivalents", [100, 90]), ("Trade receivables", [200, 180]),
      ("Total current assets", [300, 270]), ("Goodwill", [700, 600]), ("Total assets", [1000, 870]),
      ("LIABILITIES", []), ("Accounts payable", [50, 40]), ("Total current liabilities", [50, 40]),
      ("Long-term debt", [450, 430]), ("Total liabilities", [500, 470]), ("Total stockholders’ equity", [500, 400]),
      ("Total liabilities and stockholders’ equity", [1000, 870])]


def test_a_statement_of_financial_position_is_the_balance_sheet():
    # ROL titles its balance sheet 'CONSOLIDATED STATEMENTS OF FINANCIAL POSITION' (10-K) and 'CONDENSED CONSOLIDATED
    # STATEMENTS OF FINANCIAL POSITION' (10-Q); the parser knew only 'balance sheet(s)', so every filing lacked one
    for title in ("CONSOLIDATED STATEMENTS OF FINANCIAL POSITION", "CONDENSED CONSOLIDATED STATEMENTS OF FINANCIAL POSITION",
                  "Consolidated Statement of Financial Condition"):
        t = find_tables(statement(title, BS))
        assert "BS" in t and dict(t["BS"])["Total assets"][0] == 1.0, title


def test_the_table_of_contents_line_is_not_taken_for_the_statement():
    # the 10-Q's table of contents lists the same title with a page number; the real statement follows later
    toc = "|  | CONDENSED CONSOLIDATED STATEMENTS OF FINANCIAL POSITION | 3 |\n\n"
    t = find_tables(toc + statement("CONDENSED CONSOLIDATED STATEMENTS OF FINANCIAL POSITION", BS))
    assert dict(t["BS"])["Total assets"][0] == 1.0

# Rollins (ROL) 10-Ks to 2018: no operating income line, the cost total is an unlabeled row straight above the pre-tax
# line, interest income sits inside that total, and the tax lines sit under a heading and end in another unlabeled row
ROL_10K = [("REVENUES", []), ("Customer services", [1573.477]), ("COSTS AND EXPENSES", []),
           ("Cost of services provided", [772.348]), ("Depreciation and amortization", [50.902]),
           ("Sales, general and administrative", [490.528]), ("Gain on sales of assets, net", [-0.777]),
           ("Interest income", [-0.16]), ("", [1312.841]), ("INCOME BEFORE INCOME TAXES", [260.636]),
           ("PROVISION FOR INCOME TAXES", []), ("Current", [96.515]), ("Deferred", [-3.248]), ("", [93.267]),
           ("NET INCOME", [167.369]), ("INCOME PER SHARE - BASIC", [0.77])]


def test_an_unlabeled_cost_total_above_the_pre_tax_line_is_the_cost_total():
    # without it interest income was an operating cost and no operating income could be derived
    I, Ic = map_is(ROL_10K, [])
    assert Ic["TOPEX"] == 1312.841 and Ic.get("OI_DERIVED")
    assert abs(Ic["OI"] - 260.476) < 1e-6 and tot(I, "INTINC") == 0.16 and not I.get("OTHOPEX")


def test_net_income_after_tax_lines_with_no_labeled_tax_total_is_found():
    # 'Current' / 'Deferred' then an unlabeled row (or 'TOTAL PROVISION'): no line said 'tax', so net income was never read
    I, Ic = map_is(ROL_10K, [])
    assert Ic["NI"] == 167.369 and abs(tot(I, "TAX") + 93.267) < 1e-6
    rows = ROL_10K[:13] + [("TOTAL PROVISION", [93.267])] + ROL_10K[14:]
    assert map_is(rows, [])[1]["NI"] == 167.369


def test_no_gross_profit_no_cost_total_and_no_operating_income_line():
    # ROL 10-Qs: the cost list runs from revenue straight to the pre-tax line; the interest line inside it is non-operating
    rows = [("REVENUES", []), ("Customer services", [429.069]), ("COSTS AND EXPENSES", []),
            ("Cost of services provided", [217.258]), ("Depreciation and amortization", [16.683]),
            ("Sales, general and administrative", [139.53]), ("Gain on sale of assets, net", [-0.181]),
            ("Interest (income)/expense, net", [-0.274]), ("INCOME BEFORE INCOME TAXES", [56.053]),
            ("PROVISION FOR INCOME TAXES", [11.827]), ("NET INCOME", [44.226])]
    I, Ic = map_is(rows, [])
    assert abs(Ic["OI"] - 55.779) < 1e-6 and tot(I, "INTEXP") == 0.274 and not I.get("OTHOPEX")


def test_share_counts_read_as_units_but_printed_in_thousands_are_scaled_up():
    # '(in thousands except share data)' read as share counts in units; ROL prints them in thousands (491,604 = 491.6M).
    # Net income / basic EPS says which: 260.824 / 0.53 = 492
    Ic = {"NI": 260.824, "EPSB": 0.53, "SB": 0.491604, "SD": 0.491604}
    rescale_shares(Ic)
    assert abs(Ic["SB"] - 491.604) < 1e-6 and abs(Ic["SD"] - 491.604) < 1e-6
    ok = {"NI": 260.824, "EPSB": 0.53, "SB": 491.604, "SD": 491.604}
    rescale_shares(ok)
    assert ok["SB"] == 491.604 and "SHARES_RESCALED" not in ok


def test_statements_of_statement_of_cash_flows_is_the_cash_flow():
    # ROL 10-Qs 2020-21 title it 'CONSOLIDATED STATEMENTS OF STATEMENT OF CASH FLOWS'
    rows = [("Net income", [43.268]), ("Depreciation and amortization", [21.597]), ("Other, net", [-0.615]),
            ("Net cash provided by operating activities", [64.25]), ("Purchases of equipment and property", [-6.674]),
            ("Net cash used in investing activities", [-6.674]), ("Dividends paid", [-39.317]),
            ("Net cash used in financing activities", [-39.317]), ("Net increase in cash", [18.259]),
            ("Cash at beginning of period", [94.276]), ("Cash at end of period", [112.535]), ("Supplemental", []),
            ("Interest paid", [1.0])]
    body = "\n".join(f"| {a} | " + " | ".join(f"{v * 1000:,.0f}" for v in vals) + " |" if vals else f"| {a} |  |" for a, vals in rows)
    text = ("**CONSOLIDATED STATEMENTS OF STATEMENT OF CASH FLOWS**\n\n**(in thousands)**\n\n"
            "|  | 2020 |\n| --- | --- |\n" + body + "\n")
    t = find_tables(text)
    assert "CF" in t and dict(t["CF"])["Net income"][0] == 43.268


def test_a_three_for_two_split_just_under_one_and_a_half_is_a_split():
    # ROL 3-for-2 splits (2018, 2020): the comparative count as restated came out a hair under 1.5x the count as first
    # filed (FY 19 as filed 327.5M; the FY 20 10-K's comparative 491.2M = 1.4998x), so it was missed and the suggested
    # share_splits entries were wrong (a 0.6667 'split' appeared)
    from diagnose import split_ratio, split_steps
    assert split_ratio(0.3275, 0.4912) == 1.5 and split_ratio(0.2182, 0.3272) == 1.5   # 1.4998x, 1.4995x
    assert abs(split_ratio(0.2182, 327.321) - 1.5) < 0.001
    assert split_ratio(100.0, 101.0) is None
    own = {"Q3 18": 1.5, "FY 17": 1.5, "Q3 20": 1.5, "FY 19": 1.5}
    keys = ["FY 17", "Q3 18", "FY 18", "Q3 19", "FY 19", "Q3 20", "FY 20", "Q3 21", "FY 21"]
    assert split_steps(keys, own) == [{"through_period": "Q3 18", "factor": 1.5}, {"through_period": "Q3 20", "factor": 1.5}]


def test_an_unlabeled_opex_total_under_gross_profit_still_gives_operating_income():
    # GPC 10-Qs 2016-17: gross profit, then the operating expenses and their unlabeled total straight above the pre-tax
    # line. The ROL rule for an unlabeled cost total took this one too and lost operating income; with a gross profit
    # line the older rule (gross profit less the operating lines) applies
    rows = [("Net sales", [3718.267]), ("Cost of goods sold", [2613.796]), ("Gross profit", [1104.471]),
            ("Operating expenses:", []), ("Selling, administrative, and other expenses", [823.172]),
            ("Depreciation and amortization", [34.654]), ("", [857.826]), ("Income before income taxes", [246.645]),
            ("Income taxes", [88.62]), ("Net income", [158.025]), ("Basic net income per common share", [1.06])]
    I, Ic = map_is(rows, [])
    assert abs(Ic["OI"] - 246.645) < 1e-6 and Ic["NI"] == 158.025
