"""Statement shapes first met at Concentrix (CNXC, fiscal year ends 30 November; spun off from SYNNEX in December 2020).
Its first 10-K is a carve-out ('COMBINED ...' statements, parent equity in place of shareholders' equity) and from 2022
its income statement ends 'Net income before non-controlling interest / Less: ... / Net income attributable to ...'.
Each test is the real filing pattern; before these rules 8 of CNXC's 24 filings failed."""
from extract import map_is, map_bs, map_cf, tot, IS_SUM, NONOP_ROLES, CFO_R, shares_from_note, allocated_in_note, two_class
from mdtables import find_tables


def md(title, rows, unit="(currency in thousands)"):
    """a statement as the converted filing prints it: the company, the carve-out line, the heading, the unit, the table"""
    body = "\n".join(f"| {lab} | " + " | ".join(f"{v:,}" if v >= 0 else f"({-v:,})" for v in vals) + " |" if vals else f"| {lab} |  |"
                     for lab, vals in rows)
    return f"CONCENTRIX\n\n(CUSTOMER EXPERIENCE SERVICES BUSINESS OF SYNNEX CORPORATION)\n\n{title}\n\n{unit}\n\n|  | 2020 |  | 2019 |\n| --- | --- |\n{body}\n\n(Amounts may not add due to rounding)\n\n\n\n\n"


# CNXC 2020 10-K (the carve-out year), $ thousands, the 2020 column
BS20 = [("ASSETS", []), ("Current assets:", []), ("Cash and cash equivalents", [152656]), ("Accounts receivable, net", [1079065]),
        ("Receivable from SYNNEX Corporation (“Parent”)", [2416]), ("Loan receivable from Parent", [0]),
        ("Other current assets", [189239]), ("Total current assets", [1423376]), ("Property and equipment, net", [451649]),
        ("Goodwill", [1836050]), ("Intangible assets, net", [798959]), ("Deferred tax assets", [47423]), ("Other assets", [620099]),
        ("Total assets", [5177556]), ("LIABILITIES AND EQUITY", []), ("Current liabilities:", []), ("Accounts payable", [140575]),
        ("Current portion of long-term debt", [33750]), ("Payable to Parent", [22825]), ("Loans payable to Parent", [0]),
        ("Accrued compensation and benefits", [419715]), ("Other accrued liabilities", [371072]), ("Income taxes payable", [20725]),
        ("Total current liabilities", [1008662]), ("Long-term debt, net", [1111362]), ("Other long-term liabilities", [601887]),
        ("Deferred tax liabilities", [153560]), ("Total liabilities", [2875471]), ("Commitments and contingencies (Note 15)", []),
        ("Equity:", []), ("Parent company investment", [2305899]), ("Accumulated other comprehensive loss", [-3814]),
        ("Total Parent equity", [2302085]), ("Total liabilities and equity", [5177556])]
IS20 = [("Revenue", []), ("Customer experience services", [4698679]), ("Customer experience services to Parent", [20855]),
        ("Total revenue", [4719534]), ("Cost of revenue", []), ("Cost of revenue for customer experience services", [3044916]),
        ("Cost of revenue related to services to Parent", [13093]), ("Gross profit", [1661525]),
        ("Selling, general and administrative expenses", [-1352764]), ("Operating income", [308761]),
        ("Interest expense (primarily related to borrowings from Parent) and finance charges, net", [-48313]),
        ("Other income, net", [7447]), ("Income before income taxes", [267895]), ("Provision for income taxes", [-103084]),
        ("Net income", [164811])]
CF20 = [("Cash flows from operating activities:", []), ("Net income", [164811]), ("Depreciation", [129283]), ("Amortization", [147283]),
        ("Share-based compensation", [15572]), ("Provision for doubtful accounts", [8140]), ("Deferred income taxes", [-19850]),
        ("Hypothetical current tax expense recorded for separate return basis presentation", [17223]),
        ("Unrealized foreign exchange losses", [5647]), ("Other", [1932]),
        ("Changes in operating assets and liabilities, net of acquisition of businesses:", []), ("Accounts receivable, net", [-139172]),
        ("Receivable from Parent", [15079]), ("Payable to Parent", [4230]), ("Accounts payable", [36557]),
        ("Other operating assets and liabilities", [120879]), ("Net cash provided by operating activities", [507614]),
        ("Cash flows from investing activities:", []),
        ("Repayment of (proceeds from) loan to non-Concentrix subsidiary of Parent as part of its centralized treasury operations", [67676]),
        ("Purchases of property and equipment", [-171332]), ("Acquisition of businesses, net of cash acquired and refunds", [-5560]),
        ("Net cash used in investing activities", [-109216]), ("Cash flows from financing activities:", []),
        ("Proceeds from Credit Facility - Term Loan", [900000]), ("Proceeds from Securitization Facility", [250000]),
        ("Debt issuance costs", [-8521]), ("Repayments of borrowings from Parent", [-1476703]),
        ("Net cash (used in) provided by financing activities", [-335224]),
        ("Effect of exchange rate changes on cash, cash equivalents and restricted cash", [9663]),
        ("Net increase (decrease) in cash, cash equivalents and restricted cash", [72837]),
        ("Cash, cash equivalents and restricted cash at beginning of year", [83514]),
        ("Cash, cash equivalents and restricted cash at end of year", [156351])]
CARVE_OUT = md("COMBINED BALANCE SHEETS", BS20) + md("COMBINED STATEMENTS OF OPERATIONS", IS20) + \
    md("COMBINED STATEMENTS OF PARENT EQUITY", [("Balance, November 30, 2019", [1469841])] * 14) + md("COMBINED STATEMENTS OF CASH FLOWS", CF20)


def test_a_carve_out_years_combined_statements_are_found():
    # CNXC 2020 10-K: before the spin-off the business was part of SYNNEX, so its statements are 'COMBINED BALANCE
    # SHEETS', 'COMBINED STATEMENTS OF OPERATIONS', 'COMBINED STATEMENTS OF CASH FLOWS'. Only 'Consolidated' headings
    # were known, so the whole year was reported as 'could not find statements' and the model lost its first year.
    t = find_tables(CARVE_OUT)
    assert set(t) == {"BS", "IS", "CF", "_units"} and set(t["_units"].values()) == {"thousands"}
    assert dict(t["BS"])["Total assets"] == [5177.556] and dict(t["IS"])["Total revenue"] == [4719.534]
    assert dict(t["CF"])["Net cash provided by operating activities"] == [507.614]
    assert dict(t["IS"])["Net income"] == [164.811]            # the statement of operations, not the statement of parent equity


def test_parent_equity_is_the_equity_total_of_a_carve_out():
    # CNXC 2020: the business had no shares of its own, so the balance sheet's equity is 'Parent company investment' and
    # the total is 'Total Parent equity'. Without it the model's equity row was empty and liabilities + equity fell
    # 2,302 short of total assets.
    out, chk = map_bs(find_tables(CARVE_OUT)["BS"], [])
    assert chk["EQ"] == tot(out, "EQ") == 2302.085 and not out.get("MEZZ")
    assert abs(chk["TL"] + tot(out, "EQ") - chk["TA"]) < 1e-6
    for total in ("Total parent company equity", "Total net parent investment", "Total Parent's net investment"):   # other carve-outs' wording
        rows = [(total if lab == "Total Parent equity" else lab, v) for lab, v in find_tables(CARVE_OUT)["BS"]]
        assert map_bs(rows, [])[1]["EQ"] == 2302.085, total


# CNXC 2022 10-K and Q3 2022 10-Q, income statement as find_tables returns it ($ millions)
def is_rows(v):
    labs = ["Revenue", "Cost of revenue", "Gross profit", "Selling, general and administrative expenses", "Operating income",
            "Interest expense and finance charges, net", "Other expense (income), net", "Income before income taxes",
            "Provision for income taxes", "Net income before non-controlling interest",
            "Less: Net income attributable to non-controlling interest", "Net income attributable to Concentrix Corporation",
            "Earnings per common share:", "Basic", "Diluted", "Weighted-average common shares outstanding:", "Basic", "Diluted"]
    return [(lab, x) for lab, x in zip(labs, v)]


FY22_IS = is_rows([[6324.473], [4067.21], [2257.263], [1617.071], [640.192], [70.076], [-34.887], [605.003], [169.363], [435.64],
                   [0.591], [435.049], [], [8.34], [8.28], [], [51.353], [51.74]])
Q322_IS = is_rows([[1579.602, 1397.251, 4683.755, 4120.407], [1012.754, 915.91, 3019.857, 2670.287], [566.848, 481.341, 1663.898, 1450.12],
                   [409.303, 329.962, 1201.696, 1035.628], [157.545, 151.379, 462.202, 414.492], [20.272, 4.868, 42.015, 19.316],
                   [-12.086, -5.858, -22.247, -5.601], [149.359, 152.369, 442.434, 400.777], [42.235, 42.615, 111.738, 119.308],
                   [107.124, 109.754, 330.696, 281.469], [0.434, 0.0, 0.591, 0.0], [106.69, 109.754, 330.105, 281.469], [],
                   [2.05, 2.1, 6.32, 5.41], [2.04, 2.08, 6.28, 5.35], [], [51.193, 51.432, 51.461, 51.288], [51.549, 52.061, 51.834, 51.914]])


def test_net_income_before_noncontrolling_interest_is_consolidated_net_income():
    # CNXC 2022-23: the statement ends 'Net income before non-controlling interest 435,640 / Less: Net income attributable
    # to non-controlling interest 591 / Net income attributable to Concentrix Corporation 435,049'. The first line was
    # skipped and the parent's line taken as net income, so the tax implied by pre-tax less net income (169.954) missed
    # the printed provision (169.363) by the minority share, and the minority line never reached the model. The house
    # model keeps consolidated net income (it starts the cash flow) and subtracts the minority share to reach common.
    out, chk = map_is(FY22_IS, [], 0.153, 0.0015)
    assert chk["NI"] == 435.64 and chk["NI_PARENT"] == 435.049 and "TAX_MISMATCH" not in chk
    assert tot(out, "TAX") == -169.363 and tot(out, "NCI_IS") == -0.591
    assert abs(chk["NI"] + tot(out, "NCI_IS") - chk["NI_PARENT"]) < 1e-9
    assert tot(out, *IS_SUM) == chk["OI"] == 640.192 and abs(chk["OI"] + tot(out, *NONOP_ROLES) - 605.003) < 1e-9
    assert (chk["EPSB"], chk["EPSD"], chk["SB"], chk["SD"]) == (8.34, 8.28, 51.353, 51.74)


def test_a_minority_loss_printed_under_less_adds_back():
    # CNXC Q2 2022: 'Less: Net income (loss) attributable to non-controlling interest (109)': a minority loss, so the
    # parent's 113,142 is consolidated 113,033 plus 109. Signed from the two net income lines, not from 'Less'.
    rows = is_rows([[1568.101], [1009.185], [558.916], [402.004], [156.912], [12.973], [-2.545], [146.484], [33.451], [113.033],
                    [-0.109], [113.142], [], [2.16], [2.14], [], [51.564], [51.99]])
    rows[10] = ("Less: Net income (loss) attributable to non-controlling interest", [-0.109])
    out, chk = map_is(rows, [], 0.153, 0.0015)
    assert chk["NI"] == 113.033 and tot(out, "NCI_IS") == 0.109 and "TAX_MISMATCH" not in chk


def test_the_year_to_date_net_income_of_a_10q_is_the_consolidated_line_too():
    # CNXC Q3 2022: the nine-month cash flow starts from 330,696, the year-to-date 'Net income before non-controlling
    # interest'. With no year-to-date net income read, the cash-flow-to-income-statement check was silently skipped.
    out, chk = map_is(Q322_IS, [], 0.153, 0.0015)
    assert chk["NI"] == 107.124 and chk["NI_YTD"] == 330.696 and tot(out, "NCI_IS") == -0.434 and "TAX_MISMATCH" not in chk


def test_the_cash_flow_starts_from_net_income_before_noncontrolling_interest():
    # CNXC 2022-24 (and the 2024 10-Qs' prior-year wording): the cash flow opens with 'Net income before non-controlling
    # interest'. It fell into Other non-cash as an unknown line, so the model's cash-flow net income row was empty
    # and 'CF net income != IS net income' failed in seven filings.
    rows = [("Cash flows from operating activities:", []), ("Net income before non-controlling interest", [435.64]),
            ("Adjustments to reconcile net income to net cash provided by operating activities:", []),
            ("Depreciation", [146.864]), ("Amortization", [162.673]), ("Non-cash share-based compensation", [47.142]),
            ("Provision for doubtful accounts", [3.329]), ("Deferred income taxes", [-30.824]),
            ("Unrealized foreign exchange loss (gain)", [0.374]), ("Other", [0.537]),
            ("Changes in operating assets and liabilities:", []), ("Accounts receivable, net", [-53.129]),
            ("Accounts payable", [14.626]), ("Other operating assets and liabilities", [-126.512]),
            ("Net cash provided by operating activities", [600.72])]
    out, chk = map_cf(rows, [])
    assert out["NI_CF"] == [["Net income before non-controlling interest", 435.64, "primary"]]
    assert not [i for i in out.get("OTHNC", []) if "Net income" in i[0]]
    assert abs(tot(out, *CFO_R) - chk["CFO"]) < 1e-6


def test_one_basic_and_diluted_share_row_in_the_eps_note_is_both_counts():
    # CNXC 2020 (carve-out): the statement of operations prints no shares or EPS; the EPS note has one row for both,
    # 'Weighted average common shares (basic and diluted) 51,602' (the shares issued in the spin-off). Only separate
    # '... shares outstanding' rows were read, so the year failed with 'no share count'. The note is in thousands; main()
    # brings a count 1,000x the other periods' level back to millions (as for PODD).
    note = ("| Numerator: |  |  |  |  |  |\n| Net income | $ | 164,811 |  |  | 117,164 |  |  | 48,271 |  |\n| Denominator: |  |  |  |  |  |\n"
            "| Weighted average common shares (basic and diluted) | 51,602 |  |  | 51,602 |  |  | 51,602 |  |\n"
            "| Net income per common share: |  |  |  |  |  |\n| Basic and diluted earnings per share | $ | 3.19 |  |  | $ | 2.27 |  |  | $ | 0.94 |  |\n")
    assert shares_from_note(note) == (51602.0, 51602.0)
    assert shares_from_note("| Basic and diluted earnings per share | $ | 3.19 |\n") == (None, None)   # an EPS row is not a share count


# CNXC 2022 10-K, the EPS note's table ($ thousands; the table itself carries no unit line)
EPS_NOTE = """|  | Fiscal Years Ended November 30, |
| --- | --- |
|  | 2022 |  | 2021 |  | 2020 |
| Basic earnings per common share: |  |  |  |  |  |
| Net income | $ | 435,049 |  |  | $ | 405,577 |  |  | $ | 164,811 |  |
| Less: net income allocated to participating securities(1) | (6,631) |  |  | (5,785) |  |  | — |  |
| Net income attributable to common stockholders | $ | 428,418 |  |  | $ | 399,792 |  |  | $ | 164,811 |  |
| Weighted average common shares - basic | 51,353 |  |  | 51,355 |  |  | 51,602 |  |
| Basic earnings per common share | $ | 8.34 |  |  | $ | 7.78 |  |  | $ | 3.19 |  |
| Diluted earnings per common share: |  |  |  |  |  |
| Net income | $ | 435,049 |  |  | $ | 405,577 |  |  | $ | 164,811 |  |
| Less: net income allocated to participating securities(1) | (6,580) |  |  | (5,724) |  |  | — |  |
| Net income attributable to common stockholders | $ | 428,469 |  |  | $ | 399,853 |  |  | $ | 164,811 |  |
"""


def test_two_class_allocation_printed_as_a_table_in_the_eps_note():
    # CNXC (every filing from 2021): restricted stock participates in dividends, so basic EPS 8.34 is 428,418 / 51,353,
    # not net income 435,049 / 51,353 = 8.47. The allocation is a table row, 'Net income attributable to common
    # stockholders', under 'Less: net income allocated to participating securities'; only ABT's sentence form was read,
    # so the model's EPS would have missed the reported one by 5 to 13 cents in every period.
    assert allocated_in_note(EPS_NOTE, 0.001) == 428.418                 # the basic block's first column, at the statements' unit
    loss = EPS_NOTE.replace("$ | 428,418", "$ | (1,283,027)").replace("Net income attributable", "Net income (loss) attributable")
    assert allocated_in_note(loss, 0.001) == -1283.027                   # CNXC 2025: a loss year
    diluted_only = EPS_NOTE[EPS_NOTE.index("| Diluted earnings"):]
    assert allocated_in_note(diluted_only, 0.001) is None               # the diluted allocation is not the basic one
    # a plain income statement line with no participating-securities line above it is not an allocation
    assert allocated_in_note("| Net income | 10 |\n| Net income attributable to common stockholders | 10 |\n", 1.0) is None


def test_two_class_allocation_is_measured_from_the_parents_net_income():
    # CNXC 2022: consolidated net income 435.640, minority share (0.591), allocated to common 428.418. The row holds
    # allocated-to-common less net income; taken from consolidated net income it would subtract the minority share twice
    # (427.827 to common instead of the printed 428.418).
    mk = lambda ni, nci, al: {"IS": {"NCI_IS": [["Less: Net income attributable to non-controlling interest", nci, "primary"]]} if nci else {},
                              "IS_chk": {"NI": ni, "ALLOC_COMMON": al}}
    p = {"Q1 22": mk(110.539, -0.266, 108.719), "Q2 22": mk(113.033, 0.109, 111.428), "Q3 22": mk(107.124, -0.434, 105.108),
         "FY 22": mk(435.64, -0.591, 428.418)}
    assert two_class(p) == {}
    for k, v in p.items():
        common = v["IS_chk"]["NI"] + tot(v["IS"], "NCI_IS", "PARTSEC")
        assert abs(common - v["IS_chk"]["ALLOC_COMMON"]) < 1e-9, k


def test_two_class_fills_the_current_year_before_its_10k():
    # CNXC Q1-Q3 2026 (the 10-K is not filed yet): each 10-Q prints its allocation, but a year without a 10-K was
    # always skipped, so the model's basic EPS for the three newest quarters was 0.35 / 0.91 / -16.22 against the
    # reported 0.33 / 0.86 / -16.24. The all-or-nothing rule protects Q4 = FY - Q1 - Q2 - Q3; with no 10-K there is no Q4
    # to protect. A quarter that does not print it still leaves the whole year at zero, and says so.
    mk = lambda ni, al: {"IS": {}, "IS_chk": {"NI": ni, "ALLOC_COMMON": al}}
    p = {"Q1 26": mk(21.589, 20.404), "Q2 26": mk(55.276, 52.531), "Q3 26": mk(-988.113, -989.229)}
    assert two_class(p) == {}
    assert [round(sum(v for _, v, _ in p[k]["IS"]["PARTSEC"]), 3) for k in ("Q1 26", "Q2 26", "Q3 26")] == [-1.185, -2.745, -1.116]
    p = {"Q1 26": mk(21.589, 20.404), "Q2 26": mk(55.276, None), "Q3 26": mk(-988.113, -989.229), "Q1 25": mk(70.257, 66.84),
         "Q2 25": mk(42.093, 40.057), "Q3 25": mk(88.11, 83.891), "FY 25": mk(-1278.924, -1283.027)}
    assert "Q2 26" in two_class(p)["26"] and "PARTSEC" not in p["Q1 26"]["IS"] and p["FY 25"]["IS"]["PARTSEC"]
