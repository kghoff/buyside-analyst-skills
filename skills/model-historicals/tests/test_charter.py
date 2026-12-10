"""Statement shapes first met at Charter Communications (CHTR). 42 of its 43 filings failed for one reason: net income
before noncontrolling interests is printed as 'Consolidated net income', on the income statement and the cash flow."""
from extract import map_is, map_cf, tot


def test_consolidated_net_income_is_net_income():
    # CHTR: 'Consolidated net income' (5,853), 'Less: Net income attributable to noncontrolling interests' (770), then
    # 'Net income attributable to Charter shareholders' (5,083). The first line was read as an after-tax equity item
    # and the parent's line as net income, so the tax row became pre-tax less 5,083 less 5,853 = 8,272 against a
    # printed 1,649, and no filing tied.
    rows = [("REVENUES", [55085.0]), ("Operating costs and expenses (exclusive of items shown separately below)", [33167.0]),
            ("Depreciation and amortization", [8673.0]), ("Other operating (income) expenses, net", [127.0]),
            ("Total costs and expenses", [41967.0]), ("Income from operations", [13118.0]),
            ("Interest expense, net", [-5229.0]), ("Other income (expense), net", [-387.0]),
            ("Income before income taxes", [7502.0]), ("Income tax expense", [-1649.0]),
            ("Consolidated net income", [5853.0]),
            ("Less: Net income attributable to noncontrolling interests", [-770.0]),
            ("Net income attributable to Charter shareholders", [5083.0])]
    I, Ic = map_is(rows, [])
    assert Ic["NI"] == 5853.0 and Ic["NI_PARENT"] == 5083.0 and "TAX_MISMATCH" not in Ic
    assert tot(I, "TAX") == -1649.0 and tot(I, "NCI_IS") == -770.0 and not I.get("EQAFF_AT")


def test_the_cash_flow_starts_from_consolidated_net_income():
    # the same wording opens Charter's cash flow statement; unread, the statement had no net income line
    rows = [("CASH FLOWS FROM OPERATING ACTIVITIES:", []), ("Consolidated net income", [5853.0]),
            ("Adjustments to reconcile consolidated net income to net cash flows from operating activities:", []),
            ("Depreciation and amortization", [8673.0]), ("Net cash flows from operating activities", [14526.0])]
    C, Cc = map_cf(rows, [])
    assert tot(C, "NI_CF") == 5853.0 and tot(C, "DA") == 8673.0 and not C.get("OTHNC")


def test_franchises_and_customer_relationships_are_intangibles():
    # CHTR: 'Franchises' (67,462, its largest asset) and 'Customer relationships, net' sat in Other Assets, so the
    # goodwill and intangibles row held goodwill alone and tangible invested capital was overstated by $68 billion.
    from extract import map_bs
    rows = [("Cash and cash equivalents", [459.0]), ("Total current assets", [459.0]),
            ("Property, plant and equipment, net of accumulated depreciation", [42913.0]),
            ("Customer relationships, net", [975.0]), ("Franchises", [67462.0]), ("Goodwill", [29674.0]),
            ("Other noncurrent assets", [4763.0]), ("Total assets", [146246.0]),
            ("Accounts payable", [100.0]), ("Total current liabilities", [100.0]), ("Total liabilities", [100.0]),
            ("Total shareholders' equity", [146146.0]), ("Total liabilities and shareholders' equity", [146246.0])]
    B, Bc = map_bs(rows, [])
    assert tot(B, "GWI") == 975.0 + 67462.0 + 29674.0 and tot(B, "OTHA") == 4763.0


def test_cash_flow_lines_a_cable_company_names_its_own_way():
    # CHTR, nothing failed to tie, but three lines sat in an 'Other' row:
    # - 'Noncash interest, net' (one word): non-cash interest
    # - 'Issuance of equity' (5,000 in 2016): a stock issuance
    # - 'Purchase of businesses ..., net of cash assumed': an acquisition
    rows = [("CASH FLOWS FROM OPERATING ACTIVITIES:", []), ("Consolidated net income", [5853.0]),
            ("Noncash interest, net", [34.0]), ("Net cash flows from operating activities", [5887.0]),
            ("CASH FLOWS FROM INVESTING ACTIVITIES:", []), ("Purchases of property, plant and equipment", [-11269.0]),
            ("Purchase of businesses in Cox Transactions, net of cash assumed", [-500.0]),
            ("Net cash flows from investing activities", [-11769.0]),
            ("CASH FLOWS FROM FINANCING ACTIVITIES:", []), ("Issuance of equity", [5000.0]),
            ("Net cash flows from financing activities", [5000.0])]
    C, Cc = map_cf(rows, [])
    assert tot(C, "NCI") == 34.0 and not C.get("OTHNC")
    assert tot(C, "ACQ") == -500.0 and not C.get("OTHINV")
    assert tot(C, "STOCK") == 5000.0 and not C.get("OTHFIN")


def test_share_counts_in_units_are_scaled_against_the_parents_net_income():
    # CHTR prints share counts in units (143,061,337) under an 'in millions' header. The unit is told from basic EPS:
    # net income over shares. With a noncontrolling interest, EPS is on the parent's 5,083, not the consolidated 5,853:
    # 5,853 / 143.06 = 40.9 is not the printed 35.53, so the counts stayed in units and the model's EPS was 0.00.
    from extract import rescale_shares
    Ic = {"SB": 143061337.0, "SD": 145363771.0, "EPSB": 35.53, "NI": 5853.0, "NI_PARENT": 5083.0}
    rescale_shares(Ic)
    assert abs(Ic["SB"] - 143.061337) < 1e-6 and abs(Ic["SD"] - 145.363771) < 1e-6


def test_equity_issued_to_minority_holders_is_not_the_companys_stock_issuance():
    # the 'Issuance of equity' rule is for the company's own equity; STE's 'Proceeds from issuance of equity to minority
    # shareholders' is a transaction with minority holders and stays in Other financing
    rows = [("CASH FLOWS FROM OPERATING ACTIVITIES:", []), ("Net income", [100.0]), ("Net cash flows from operating activities", [100.0]),
            ("Net cash flows from investing activities", [0.0]), ("CASH FLOWS FROM FINANCING ACTIVITIES:", []),
            ("Proceeds from issuance of equity to minority shareholders", [7.0]), ("Net cash flows from financing activities", [7.0])]
    C, Cc = map_cf(rows, [])
    assert tot(C, "OTHFIN") == 7.0 and not C.get("STOCK")
