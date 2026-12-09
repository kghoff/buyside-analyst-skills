"""Statement shapes first met at FMC. No filing tied on the first read: the income statement has no line called
operating income, prints its per-share lines under 'Basic ...' / 'Diluted ...' headings with the same label as the
parent's net income, and has no share counts; the cash flow lists the discontinued operations' cash line by line under
each activity. Each test is the real filing pattern."""
from extract import map_is, map_cf, shares_from_note, tot, IS_SUM, NONOP_ROLES, CFO_R, CFI_R, CFF_R
from mdtables import shares_from_release

IS_ROWS = [
    ("Revenue", [3467.4]), ("Costs and expenses", []), ("Costs of sales and services", [2184.4]), ("Gross margin", [1283.0]),
    ("Selling, general and administrative expenses", [684.9]), ("Research and development expenses", [266.1]),
    ("Restructuring and other charges (income)", [1960.3]), ("Total costs and expenses", [5095.7]),
    ("Income (loss) from continuing operations before non-operating pension, postretirement and other charges (income), "
     "interest expense, net and income taxes", [-1628.3]),
    ("Non-operating pension, postretirement and other charges (income)", [18.7]), ("Interest expense, net", [239.6]),
    ("Income (loss) from continuing operations before income taxes", [-1886.6]),
    ("Provision (benefit) for income taxes", [314.2]), ("Income (loss) from continuing operations", [-2200.8]),
    ("Discontinued operations, net of income taxes", [-36.6]), ("Net income (loss)", [-2237.4]),
    ("Less: Net income (loss) attributable to noncontrolling interests", [1.5]),
    ("Net income (loss) attributable to FMC stockholders", [-2238.9]),
    ("Amounts attributable to FMC stockholders:", []), ("Continuing operations, net of income taxes", [-2202.3]),
    ("Discontinued operations, net of income taxes", [-36.6]), ("Net income (loss) attributable to FMC stockholders", [-2238.9]),
    ("Basic earnings (loss) per common share attributable to FMC stockholders:", []), ("Continuing operations", [-17.59]),
    ("Discontinued operations", [-0.29]), ("Net income (loss) attributable to FMC stockholders", [-17.88]),
    ("Diluted earnings (loss) per common share attributable to FMC stockholders:", []), ("Continuing operations", [-17.59]),
    ("Discontinued operations", [-0.29]), ("Net income (loss) attributable to FMC stockholders", [-17.87])]


def test_income_before_interest_and_income_taxes_is_the_operating_income_line():
    # FMC never prints 'operating income': its line is 'Income (loss) from continuing operations before non-operating
    # pension ..., interest expense, net and income taxes'. It was read as an interest expense of 1,628, and operating
    # income was derived as gross margin less 'Total costs and expenses', which already holds the cost of sales.
    I, Ic = map_is(IS_ROWS, [])
    assert Ic["OI"] == -1628.3 and not Ic.get("OI_DERIVED")
    assert abs(tot(I, *IS_SUM) - -1628.3) < 0.01               # revenue less each cost line is the printed figure
    assert tot(I, "INTEXP") == -239.6 and tot(I, "OTHINC") == -18.7
    assert abs(Ic["OI"] + tot(I, *NONOP_ROLES) - -1886.6) < 0.01


def test_the_line_is_read_when_the_filing_leaves_out_the_word_before():
    # FMC 2021: 'Income from continuing operations, non-operating pension and postretirement charges (income), interest
    # expense, net and income taxes' (the word 'before' is missing in the filing)
    rows = [(("Income from continuing operations, non-operating pension and postretirement charges (income), interest "
              "expense, net and income taxes") if lab.startswith("Income (loss) from continuing operations before non") else lab, v)
            for lab, v in IS_ROWS]
    I, Ic = map_is(rows, [])
    assert Ic["OI"] == -1628.3 and tot(I, "INTEXP") == -239.6


def test_a_net_income_line_under_a_per_share_heading_is_eps_not_net_income():
    # the total under 'Basic earnings (loss) per common share attributable to FMC stockholders:' carries the same label
    # as the parent's net income; it replaced the parent's net income with -17.87, which turned the minority share's sign
    I, Ic = map_is(IS_ROWS, [])
    assert Ic["NI_PARENT"] == -2238.9
    assert Ic["EPSB"] == -17.88 and Ic["EPSD"] == -17.87
    assert tot(I, "NCI_IS") == -1.5                             # net income -2,237.4 less 1.5 = the parent's -2,238.9


def test_share_counts_in_the_eps_note_under_other_wording():
    # FMC's EPS note: 'Weighted average number of shares of common stock outstanding - Basic' and 'Shares - diluted
    # basis'; neither was found, so every filing had no share count
    text = "\n".join([
        "| Shares (in thousands): |  |  |  |  |  |",
        "| Weighted average number of shares of common stock outstanding - Basic | 125,004 |  |  | 125,060 |  |",
        "| Weighted average additional shares assuming conversion of potential common shares | 354 |  |  | 473 |  |",
        "| Shares – diluted basis | 125,358 |  |  | 125,533 |  |"])
    assert shares_from_note(text) == (125004, 125358)


def test_q4_release_share_counts_worded_average_number_of_shares():
    # FMC's releases: 'Average number of shares outstanding used in basic earnings per share computations'. The count
    # for the adjusted (non-GAAP) per-share figure comes later and is not the GAAP diluted count.
    text = "\n".join([
        "| Net income (loss) | $ | (1,721.0) |  |  | $ | (16.1) |  |",
        "| Average number of shares outstanding used in basic earnings per share computations | 125.2 |  |  | 125.0 |  |",
        "| Average number of shares outstanding used in diluted earnings per share computations | 125.2 |  |  | 125.5 |  |",
        "",
        "| Average number of shares outstanding used in diluted adjusted after-tax earnings from continuing operations per share computations (2) | 125.6 |  |  | 125.5 |  |"])
    sb, sd, ni = shares_from_release(text)
    assert sb == [125.2, 125.0] and sd == [125.2, 125.5] and ni[0] == -1721.0


CF_ROWS = [
    ("Cash provided (required) by operating activities of continuing operations:", []),
    ("Net income (loss)", [480.2]), ("Discontinued operations, net of income taxes", [63.3]),
    ("Income (loss) from continuing operations", [543.5]),
    ("Adjustments from income (loss) from continuing operations to cash provided (required) by operating activities of continuing operations:", []),
    ("Depreciation and amortization", [150.1]),
    ("Changes in operating assets and liabilities, net of effect of acquisitions and divestitures:", []),
    ("Trade receivables, net", [-138.0]),
    ("Cash provided (required) by operating activities of continuing operations", [555.6]),
    ("Cash provided (required) by operating activities of discontinued operations:", []),
    ("Environmental spending, discontinued, net of recoveries", [-51.7]),
    ("Operating activities of discontinued operations, net of divestiture costs", [9.0]),
    ("Other discontinued spending", [-24.4]),
    ("Cash provided (required) by operating activities of discontinued operations", [-67.1]),
    ("Cash provided (required) by investing activities of continuing operations:", []),
    ("Capital expenditures", [-93.9]), ("Other investing activities", [-102.0]),
    ("Cash provided (required) by investing activities of continuing operations", [-195.9]),
    ("Cash provided (required) by investing activities of discontinued operations:", []),
    ("Proceeds from divestiture", [26.2]), ("Other discontinued investing activities", [-17.0]),
    ("Cash provided (required) by investing activities of discontinued operations", [9.2]),
    ("Cash provided (required) by financing activities of continuing operations:", []),
    ("Repayments of long-term debt", [-87.0]),
    ("Cash provided (required) by financing activities of continuing operations", [-87.0]),
    ("Cash provided (required) by financing activities of discontinued operations:", []),
    ("Payment of Livent external debt", [-27.0]), ("Cash transfer to Livent due to spin", [-10.2]),
    ("Cash provided (required) by financing activities of discontinued operations", [-37.2]),
    ("Effect of exchange rate changes on cash and cash equivalents", [-0.2]),
    ("Increase (decrease) in cash and cash equivalents", [177.4]),
    ("Cash and cash equivalents of continuing operations, beginning of period", [134.4]),
    ("Cash and cash equivalents of discontinued operations, beginning of period", [27.3]),
    ("Cash and cash equivalents, beginning of period", [161.7]),
    ("Less: cash and cash equivalent of discontinued operations, end of period", [0.0]),
    ("Cash and cash equivalents, end of period", [339.1])]


def test_the_lines_of_a_discontinued_operations_block_are_counted_once_through_its_total():
    # FMC lists the discontinued operations' cash line by line under a heading for each activity, then the block's
    # total. The total was added to the activity (right) and the lines above it were added again, to the next activity.
    C, Cc = map_cf(CF_ROWS, [])
    assert abs(tot(C, *CFO_R) - (555.6 - 67.1)) < 0.01 and abs(Cc["CFO"] - (555.6 - 67.1)) < 0.01
    assert abs(tot(C, *CFI_R) - (-195.9 + 9.2)) < 0.01 and abs(Cc["CFI"] - (-195.9 + 9.2)) < 0.01
    assert abs(tot(C, *CFF_R) - (-87.0 - 37.2)) < 0.01 and abs(Cc["CFF"] - (-87.0 - 37.2)) < 0.01
    labels = [lab for items in C.values() for lab, _, _ in items]
    assert "Environmental spending, discontinued, net of recoveries" not in labels and "Payment of Livent external debt" not in labels


def test_income_from_continuing_operations_under_net_income_is_a_subtotal():
    # 'Net income', then 'Discontinued operations, net of income taxes' added back, then their subtotal 'Income (loss)
    # from continuing operations': the subtotal was added to Other non-cash, counting net income twice
    C, Cc = map_cf(CF_ROWS, [])
    assert tot(C, "NI_CF") == 480.2
    assert [lab for lab, _, _ in C["OTHNC"] if "from continuing operations" in lab] == []
    assert any(lab == "Discontinued operations, net of income taxes" and v == 63.3 for lab, v, _ in C["OTHNC"])


def test_beginning_and_ending_cash_are_the_totals_when_discontinued_cash_is_shown_apart():
    # beginning cash is printed as continuing 134.4 + discontinued 27.3 = 161.7; the roll-forward runs on the total.
    # The 'Less: cash ... of discontinued operations, end of period' line (0.0) was read as ending cash.
    C, Cc = map_cf(CF_ROWS, [])
    assert Cc["BEG"] == 161.7 and Cc["END"] == 339.1
    assert abs(Cc["BEG"] + Cc["CFO"] + Cc["CFI"] + Cc["CFF"] + Cc["FX"] - Cc["END"]) < 0.01


def test_income_before_minority_interest_and_income_taxes_is_not_operating_income():
    # the rule keys on interest expense / income in the label; a pre-tax line that names the minority holders' interest
    # ('Income before noncontrolling interest and income taxes') comes after the interest lines and is not operating income
    rows = [("Revenue", [100.0]), ("Cost of sales", [60.0]), ("Gross margin", [40.0]), ("Selling, general and administrative expenses", [10.0]),
            ("Operating income", [30.0]), ("Interest expense", [5.0]), ("Income before noncontrolling interest and income taxes", [25.0])]
    I, Ic = map_is(rows, [])
    assert Ic["OI"] == 30.0 and tot(I, "INTEXP") == -5.0


def test_two_class_allocation_worded_allocable_to_restricted_award_holders():
    # FMC's EPS note: 'Less: Distributed and undistributed earnings allocable to restricted award holders', then 'Net
    # income (loss) allocable to common stockholders'. Neither wording was known, so basic EPS was net income over shares
    # and missed the printed figure by a cent or two in eleven periods (FY 18: 3.74 against 3.72).
    from extract import allocated_in_note
    text = "\n".join([
        "| Earnings (loss) attributable to FMC stockholders: |  |  |  |",
        "| Net income (loss) attributable to FMC stockholders | $ | 502.1 |  |  | $ | 535.8 |  |",
        "| Less: Distributed and undistributed earnings allocable to restricted award holders | (2.9 | ) |  | — |  |",
        "| Net income (loss) allocable to common stockholders | $ | 499.2 |  |  | $ | 535.8 |  |"])
    assert allocated_in_note(text, 1.0) == 499.2
