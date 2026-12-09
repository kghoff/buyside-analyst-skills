"""Statement shapes first met at Tenet Healthcare (THC), a hospital operator. No filing tied on the first read: the
balance sheet was read in thousands, the discontinued-operations block replaced operating income, income lines printed
above the cost list were lost or counted as revenue, and the cash flow's discontinued-operations lines were counted
twice. Each test is the real filing pattern."""
from extract import map_is, map_bs, map_cf, tot, tie_out
from mdtables import find_tables, shares_from_release


def _statement(head, unit_line, rows):
    return "\n".join([head, "", unit_line, "", "|  | 2024 |  | 2023 |", "| --- | --- | --- | --- |"] + rows + ["", "x", ""])


def test_share_amounts_in_thousands_does_not_put_the_dollars_in_thousands():
    # THC from Q3 2023: 'Dollars in Millions, Share Amounts in Thousands' over the balance sheet. The dollars were read
    # as thousands, so cash of $3,019 million came out as $3.019 million and no filing tied to its cash flow.
    rows = [f"| Line {i} | {100 + i} |  | {90 + i} |" for i in range(12)] + ["| Cash and cash equivalents | $ | 3,019 |  | $ | 1,228 |",
                                                                            "| Total liabilities | 5 |  | 4 |"]
    t = find_tables(_statement("CONSOLIDATED BALANCE SHEETS", "Dollars in Millions, Share Amounts in Thousands", rows))
    assert dict(t["BS"])["Cash and cash equivalents"] == [3019.0, 1228.0]
    assert t["_units"]["BS"] == "millions"


def test_a_share_heading_that_names_its_own_unit_sets_the_share_counts():
    # THC: the statement is in millions but the heading over the counts says '(in thousands)'. Read in millions, the
    # model carried 96,904 million shares.
    rows = [f"| Expense {i} | {100 + i} |  | {90 + i} |" for i in range(12)] + [
        "| Weighted average shares and dilutive securities outstanding (in thousands): |  |  |  |",
        "| Basic | 96,904 |  | 101,639 |", "| Diluted | 97,881 |  | 104,800 |"]
    t = find_tables(_statement("CONSOLIDATED STATEMENTS OF OPERATIONS", "Dollars in Millions, Except Per-Share Amounts", rows))
    assert dict(t["IS"])["Basic"] == [96.904, 101.639] and dict(t["IS"])["Diluted"] == [97.881, 104.8]


IS_2018 = [   # THC 2018 10-K, first column
    ("Net operating revenues:", []),
    ("Net operating revenues before provision for doubtful accounts", [20613]),    # blank in 2018: the 2017 value is first
    ("Less: Provision for doubtful accounts", [1434]),
    ("Net operating revenues", [18313]),
    ("Equity in earnings of unconsolidated affiliates", [150]),
    ("Operating expenses:", []),
    ("Salaries, wages and benefits", [8634]), ("Supplies", [3004]), ("Other operating expenses, net", [4259]),
    ("Electronic health record incentives", [-3]), ("Depreciation and amortization", [802]),
    ("Impairment and restructuring charges, and acquisition-related costs", [209]),
    ("Litigation and investigation costs", [38]),
    ("Net gains on sales, consolidation and deconsolidation of facilities", [-127]),
    ("Operating income", [1647]),
    ("Interest expense", [-1004]), ("Other non-operating expense, net", [-5]),
    ("Gain (loss) from early extinguishment of debt", [1]),
    ("Income (loss) from continuing operations, before income taxes", [639]),
    ("Income tax expense", [-176]),
    ("Income (loss) from continuing operations, before discontinued operations", [463]),
    ("Discontinued operations:", []),
    ("Income (loss) from operations", [4]), ("Income tax benefit (expense)", [-1]),
    ("Income (loss) from discontinued operations", [3]),
    ("Net income (loss)", [466]),
    ("Less: Net income available to noncontrolling interests", [355]),
    ("Net income available (loss attributable) to Tenet Healthcare Corporation common shareholders", [111]),
    ("Earnings (loss) per share available (attributable) to Tenet Healthcare Corporation common shareholders:", []),
    ("Basic", []), ("Continuing operations", [1.06]), ("Discontinued operations", [0.03]), ("", [1.09]),
    ("Diluted", []), ("Continuing operations", [1.04]), ("Discontinued operations", [0.03]), ("", [1.07]),
    ("Weighted average shares and dilutive securities outstanding(in thousands):", []),
    ("Basic", [102.110]), ("Diluted", [103.881]),
]


def test_income_from_operations_under_discontinued_operations_is_not_operating_income():
    # 'Income (loss) from operations' of 4 under 'Discontinued operations:' was taken as the company's operating income
    # (1,647), and the lines after it were read as non-operating a second time, so pre-tax income and tax did not tie
    I, Ic = map_is(IS_2018, [])
    assert Ic["OI"] == 1647 and Ic["PRETAX"] == 639 and Ic["NI"] == 466
    assert tot(I, "TAX") == -176 and "TAX_MISMATCH" not in Ic


def test_the_parts_of_discontinued_operations_are_not_counted_with_their_subtotal():
    # the block prints its pre-tax result (4), its tax (-1) and their total (3): only 3 belongs in the model
    I, Ic = map_is(IS_2018, [])
    assert tot(I, "DISCOPS") == 3


def test_revenue_is_the_reported_total_and_income_lines_above_the_costs_stay_in_operating_income():
    # 'Net operating revenues' is the company's revenue total: the provision line above it is detail (and its first
    # value here is another year's). 'Equity in earnings of unconsolidated affiliates' sits between revenue and the
    # cost list, inside operating income: it is other operating income, not revenue and not dropped.
    I, Ic = map_is(IS_2018, [])
    assert tot(I, "REV") == 18313
    assert ["Equity in earnings of unconsolidated affiliates", 150, "fold"] in I["OTHOPEX"]
    assert abs(tot(I, "REV", "COGS", "OTHOPEX", "ISDA", "RESTR", "LITIG", "GAINOP") - 1647) < 0.01


def test_grant_income_printed_after_the_revenue_total_is_not_revenue():
    # THC 2020-24: 'Grant income' (pandemic relief) is its own line under net operating revenues
    rows = [("Net operating revenues", [20665]), ("Grant income", [10]), ("Equity in earnings of unconsolidated affiliates", [260]),
            ("Operating expenses:", []), ("Salaries, wages and benefits", [8801]), ("Depreciation and amortization", [818]),
            ("Operating income", [11316]), ("Interest expense", [-826]), ("Income before income taxes", [10490]),
            ("Income tax expense", [-1184]), ("Net income", [9306])]
    I, Ic = map_is(rows, [])
    assert tot(I, "REV") == 20665 and ["Grant income", 10, "fold"] in I["OTHOPEX"]


def test_eps_total_printed_without_a_label_under_a_basic_heading_is_read():
    # the per-share block lists continuing and discontinued operations under 'Basic' and prints the total on an
    # unlabeled row; without it the model's EPS had nothing to be checked against
    I, Ic = map_is(IS_2018, [])
    assert Ic["EPSB"] == 1.09 and Ic["EPSD"] == 1.07 and Ic["SB"] == 102.110


CF_2016 = [   # THC 2016 10-K, shortened: the operating lines add to 558
    ("Net income", [176]), ("Depreciation and amortization", [850]),
    ("Pre-tax (income) loss from discontinued operations", [6]),
    ("Other items, net", [-468]),
    ("Net cash used in operating activities from discontinued operations, excluding income taxes", [-6]),
    ("Net cash provided by operating activities", [558]),
    ("Cash flows from investing activities:", []),
    ("Purchases of property and equipment — continuing operations", [-875]),
    ("Proceeds from sales of facilities and other assets", [573]),
    ("Net cash used in investing activities", [-302]),
    ("Cash flows from financing activities:", []),
    ("Proceeds from other borrowings", [104]),
    ("Net cash provided by financing activities", [104]),
    ("Net increase in cash and cash equivalents", [360]),
    ("Cash and cash equivalents at beginning of period", [356]),
    ("Cash and cash equivalents at end of period", [716]),
]


def test_discontinued_cash_printed_inside_operating_activities_is_already_in_the_total():
    # the discontinued-operations cash line is one of the lines that add to 'Net cash provided by operating activities'.
    # It was added to the reported total as well (the rule for a company that lists it after financing), so operating
    # cash flow was checked against 552 instead of 558 and the cash roll-forward broke.
    C, Cc = map_cf(CF_2016, [])
    assert Cc["CFO"] == 558
    assert Cc["BEG"] + Cc["CFO"] + Cc["CFI"] + Cc["CFF"] == Cc["END"]


def test_the_discontinued_income_adjustment_takes_the_sign_that_ties_operating_cash_flow():
    # 'Pre-tax (income) loss from discontinued operations 6' is printed as the adjustment itself (a loss added back);
    # the sign was reversed as if it were the income line, leaving operating cash flow 12 short
    C, Cc = map_cf(CF_2016, [])
    assert tot(C, "NI_CF", "DA", "OTHNC") == 558
    assert ["Pre-tax (income) loss from discontinued operations", 6, "fold"] in C["OTHNC"]


def test_income_from_discontinued_operations_printed_as_income_is_still_subtracted():
    # the other layout (ESI) must keep working: the income line in its natural sign, subtracted to reach continuing income
    rows = [("Net income", [100]), ("Income from discontinued operations, net of tax", [30]), ("Depreciation", [10]),
            ("Net cash provided by operating activities", [80]),
            ("Net cash used in investing activities", [0]), ("Net cash used in financing activities", [0])]
    C, Cc = map_cf(rows, [])
    assert tot(C, "OTHNC") == -30


def test_proceeds_from_sales_of_facilities_are_divestitures():
    # hospitals sold: 573 of proceeds sat in Other investing
    C, Cc = map_cf(CF_2016, [])
    assert tot(C, "DIVEST") == 573 and tot(C, "CAPEX") == -875


def test_defined_benefit_plan_obligations_are_the_pension_row():
    rows = [("Cash and cash equivalents", [716]), ("Total current assets", [716]), ("Total assets", [716]),
            ("Accounts payable", [100]), ("Total current liabilities", [100]),
            ("Long-term debt, net of current portion", [300]), ("Defined benefit plan obligations", [56]),
            ("Total liabilities", [456]), ("Total shareholders' equity", [260]), ("Total liabilities and equity", [716])]
    B, Bc = map_bs(rows, [])
    assert tot(B, "PENSION") == 56 and not B.get("OTHLTL")


def test_a_revenue_line_printed_after_the_revenue_total_is_kept_when_operating_income_needs_it():
    # THC Q2 2026: 'Revenue from contract termination' (413) is printed under 'Net operating revenues', outside that
    # total. It was dropped, so operating income came out 413 short. The company keeps it out of its revenue total, so
    # the model keeps it out of revenue too: other operating income.
    rows = [("Net operating revenues", [5628]), ("Revenue from contract termination", [413]),
            ("Equity in earnings of unconsolidated affiliates", [65]), ("Operating expenses:", []),
            ("Salaries, wages and benefits", [2231]), ("Supplies", [984]), ("Depreciation and amortization", [215]),
            ("Operating income", [2676]), ("Interest expense", [-204]), ("Income before income taxes", [2472]),
            ("Income tax expense", [-521]), ("Net income", [1951])]
    I, Ic = map_is(rows, [])
    assert tot(I, "REV") == 5628 and ["Revenue from contract termination", 413, "fold"] in I["OTHOPEX"]
    assert tot(I, "REV", "OTHOPEX", "ISDA") == 2676


def test_a_breakdown_printed_after_the_revenue_total_is_not_added_to_it():
    # the guard on the rule above: detail lines under a total (they are already in it) stay out when the filing ties without them
    rows = [("Revenues", [100]), ("Product revenue", [60]), ("Service revenue", [40]), ("Cost of revenues", [30]),
            ("Research and development", [20]), ("Operating income", [50]), ("Income before income taxes", [50]),
            ("Income tax expense", [10]), ("Net income", [40])]
    I, Ic = map_is(rows, [])
    assert tot(I, "REV") == 100 and not I.get("OTHOPEX")


def test_a_dropped_line_is_not_hidden_by_flipped_signs_and_a_rounding_entry():
    # THC Q1 2026: with the 413 left out, flipping the signs of four small lines landed within 3 of operating income, so
    # the filing 'tied' with a rounding entry, depreciation as income and 413 missing. The exact tie wins.
    rows = [("Net operating revenues", [5368]), ("Revenue from contract termination", [413]),
            ("Equity in earnings of unconsolidated affiliates", [51]), ("Operating expenses:", []),
            ("Salaries, wages and benefits", [2174]), ("Supplies", [961]), ("Other operating expenses, net", [1122]),
            ("Depreciation and amortization", [229]),
            ("Impairment and restructuring charges, and acquisition-related costs", [24]),
            ("Litigation and investigation costs", [27]),
            ("Net gains on sales, consolidation and deconsolidation of facilities", [-1]),
            ("Operating income", [1296]), ("Interest expense", [-205]), ("Other non-operating income, net", [41]),
            ("Income before income taxes", [1132]), ("Income tax expense", [-226]), ("Net income", [906])]
    I, Ic = map_is(rows, [], tol=3.15)                # whole-million reporter: the rounding tolerance is 3 units
    assert tot(I, "ISDA") == -229 and tot(I, "LITIG") == -27
    assert ["Revenue from contract termination", 413, "fold"] in I["OTHOPEX"]
    assert ["Equity in earnings of unconsolidated affiliates", 51, "fold"] in I["OTHOPEX"]


def test_the_q4_release_net_income_is_not_a_discontinued_operations_line():
    # THC Q4 2016 release: 'Net loss from operations' (-1) is the discontinued-operations block's pre-tax line and comes
    # before 'Net income' (23); it was taken as the quarter's net income, which the model's Q4 is checked against
    text = "\n".join(["| Net income (loss) from continuing operations, before discontinued operations | 23 |  | (1 | ) |",
                      "| Discontinued operations: |  |  |", "| Net loss from operations | (1 | ) | (1 | ) |",
                      "| Net income from discontinued operations | — |  | 3 |", "| Net income | 23 |  | 2 |",
                      "| Basic weighted average shares | 99,651 |  | 98,000 |", "| Diluted weighted average shares | 99,651 |  | 98,000 |"])
    assert shares_from_release(text)[2][0] == 23


def test_net_losses_on_sales_of_facilities_is_not_net_income():
    # THC Q4 2019 release: 'Net losses (gains) on sales, consolidation and deconsolidation of facilities' (12) starts
    # with 'Net loss' and comes before 'Net income' (129)
    text = "\n".join(["| Net losses (gains) on sales, consolidation and deconsolidation of facilities | 12 |  | (16 | ) |",
                      "| Net income | 129 |  | 102 |",
                      "| Basic weighted average shares | 104,048 |  | 102,501 |", "| Diluted weighted average shares | 105,666 |  | 102,501 |"])
    assert shares_from_release(text)[2][0] == 129


def test_one_unit_shared_by_currency_and_share_amounts_still_applies_to_the_dollars():
    # the guard on the units rule above (CNXC: '(currency and share amounts in thousands, except per share amounts)'):
    # when taking the share phrase out leaves no unit for the dollars, the phrase states the unit of both
    rows = [f"| Line {i} | {100 + i} |  | {90 + i} |" for i in range(12)] + ["| Cash and cash equivalents | $ | 182,038 |  | $ | 152,656 |",
                                                                            "| Total liabilities | 5 |  | 4 |"]
    t = find_tables(_statement("CONSOLIDATED BALANCE SHEETS", "(currency and share amounts in thousands, except par value)", rows))
    assert dict(t["BS"])["Cash and cash equivalents"] == [182.038, 152.656]


def test_discontinued_cash_listed_after_financing_does_not_reverse_the_income_line():
    # the guard on the sign rule above (ESI): operating cash flow is printed for continuing operations and the
    # discontinued cash comes after financing, so the lines only tie once that cash is added to the total. The sign test
    # ran before it was added and reversed the income line on a coincidence (ESI FY19: 35.8 against 9.2).
    rows = [("Net income", [100]), ("Income from discontinued operations, net of tax", [13.3]), ("Depreciation", [10]),
            ("Net cash flows provided by operating activities", [96.7]),
            ("Net cash flows used in investing activities", [0]), ("Net cash flows used in financing activities", [0]),
            ("Net cash flows used in operating activities of discontinued operations", [-26.6])]
    C, Cc = map_cf(rows, [])
    assert ["Income from discontinued operations, net of tax", -13.3, "fold"] in C["OTHNC"]
    assert Cc["CFO"] == 96.7 - 26.6


def test_a_non_breaking_space_in_the_unit_line_does_not_hide_the_dollar_unit():
    # THC and AAPL print 'in\xa0millions' with a non-breaking space. The shared-unit guard looked for 'in millions' with a
    # plain space, found no dollar unit and fell back to the share phrase's thousands (AAPL's revenue came out as $229M).
    from mdtables import _scales
    assert _scales("dollars in\xa0millions, share amounts in thousands") == (1.0, 0.001)
    assert _scales("(in\xa0millions, except number of shares which are reflected in thousands and per share amounts)") == (1.0, 0.001)


def test_income_between_net_sales_and_total_revenues_is_already_in_the_total():
    # the guard on the rule above ('Net sales / Membership and other income / Total revenues'): the later total holds
    # the line, so adding it as other operating income would count it twice
    rows = [("Net sales", [600000]), ("Membership and other income", [6750]), ("Total revenues", [606750]),
            ("Cost of sales", [460000]), ("Operating, selling, general and administrative expenses", [116925]),
            ("Operating income", [29825]), ("Income before income taxes", [29825]), ("Provision for income taxes", [7000]),
            ("Net income", [22825])]
    I, Ic = map_is(rows, [])
    assert tot(I, "REV") == 606750 and not I.get("OTHOPEX")


def test_the_reading_with_fewer_reversed_signs_wins_when_both_tie():
    # THC Q2 2022: leaving out grant income (94) and equity earnings (54) and reversing three small lines (litigation 18,
    # impairment 57, a gain of 1: 36 + 114 - 2 = 148) also lands exactly on operating income. A reading that reverses
    # no printed sign beats one that reverses three.
    rows = [("Net operating revenues", [4638]), ("Grant income", [94]), ("Equity in earnings of unconsolidated affiliates", [54]),
            ("Operating expenses:", []), ("Salaries, wages and benefits", [2126]), ("Supplies", [811]),
            ("Other operating expenses, net", [1006]), ("Depreciation and amortization", [216]),
            ("Impairment and restructuring charges, and acquisition-related costs", [57]),
            ("Litigation and investigation costs", [18]),
            ("Net gains on sales, consolidation and deconsolidation of facilities", [-1]),
            ("Operating income", [553]), ("Interest expense", [-222]), ("Income before income taxes", [331]),
            ("Income tax expense", [-86]), ("Net income", [245])]
    I, Ic = map_is(rows, [])
    assert tot(I, "LITIG") == -18 and tot(I, "RESTR") == -57 and tot(I, "GAINOP") == 1
    assert ["Grant income", 94, "fold"] in I["OTHOPEX"]
