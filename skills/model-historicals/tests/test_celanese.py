"""Statement shapes first met at Celanese (CE): every cost printed as a negative in parentheses, 'Interim' in the 10-Q
headings, a quarterly summary table under the income statement's own heading, EPS rows named only '... - basic', and
an equity section with no heading. Each test is the real filing pattern; before these rules all 43 CE filings failed."""
from extract import map_is, map_bs, map_cf, tot, IS_SUM, NONOP_ROLES, CFO_R
from mdtables import find_tables

# CE 2025 10-K, income statement (first column), as find_tables returns it
CE_IS = [("Net sales", [9544.0]), ("Cost of sales", [-7592.0]), ("Gross profit", [1952.0]),
         ("Selling, general and administrative expenses", [-899.0]), ("Amortization of intangible assets", [-164.0]),
         ("Research and development expenses", [-125.0]), ("Other (charges) gains, net", [-1581.0]),
         ("Foreign exchange gain (loss), net", [36.0]), ("Gain (loss) on disposition of businesses and assets, net", [-5.0]),
         ("Operating profit (loss)", [-786.0]), ("Equity in net earnings (loss) of affiliates", [127.0]),
         ("Non-operating pension and other postretirement employee benefit (expense) income", [55.0]),
         ("Interest expense", [-701.0]), ("Refinancing expense", [-68.0]), ("Interest income", [24.0]),
         ("Dividend income - equity investments", [122.0]), ("Other income (expense), net", [7.0]),
         ("Earnings (loss) from continuing operations before tax", [-1220.0]), ("Income tax (provision) benefit", [90.0]),
         ("Earnings (loss) from continuing operations", [-1130.0]),
         ("Earnings (loss) from operation of discontinued operations", [-24.0]),
         ("Income tax (provision) benefit from discontinued operations", [3.0]),
         ("Earnings (loss) from discontinued operations", [-21.0]), ("Net earnings (loss)", [-1151.0]),
         ("Net (earnings) loss attributable to noncontrolling interests", [-14.0]),
         ("Net earnings (loss) available to Celanese Corporation", [-1165.0]),
         ("Amounts attributable to Celanese Corporation", []), ("Earnings (loss) from continuing operations", [-1144.0]),
         ("Earnings (loss) from discontinued operations", [-21.0]), ("Net earnings (loss)", [-1165.0]),
         ("Earnings (loss) per common share - basic", []), ("Continuing operations", [-10.44]),
         ("Discontinued operations", [-0.2]), ("Net earnings (loss) - basic", [-10.64]),
         ("Earnings (loss) per common share - diluted", []), ("Continuing operations", [-10.44]),
         ("Discontinued operations", [-0.2]), ("Net earnings (loss) - diluted", [-10.64]),
         ("Weighted average shares - basic", [109530303.0]), ("Weighted average shares - diluted", [109530303.0])]


def test_costs_printed_as_negatives_keep_their_printed_signs():
    # CE prints every cost in parentheses (cost of sales (7,592)). The reader assumed a cost list of positives and
    # turned each into an addition: operating income 19,874 against the reported (786). Six operating lines needed a
    # flip, more than the sign solver tries, so the filer's own convention has to be read from cost of sales.
    out, chk = map_is(CE_IS, [], 3.15, 1.5)
    assert tot(out, "REV") == 9544 and tot(out, "COGS") == -7592 and tot(out, "REV", "COGS") == chk["GP"] == 1952
    assert tot(out, "SGA") == -899 and tot(out, "AMORT") == -164 and tot(out, "RD") == -125
    assert tot(out, "OTHOPEX") == -1581 + 36 - 5                           # gains keep their sign too (FX gain +36)
    assert tot(out, *IS_SUM) == chk["OI"] == -786
    assert tot(out, "INTEXP") == -701 and tot(out, "INTINC") == 24 and tot(out, "EQAFF") == 127
    assert tot(out, "OTHINC") == 55 - 68 + 122 + 7                           # '(expense) income' 55 is income
    assert chk["OI"] + tot(out, *NONOP_ROLES) == chk["PRETAX"] == -1220
    assert tot(out, "TAX") == 90 and tot(out, "DISCOPS") == -21 and chk["NI"] == -1151   # a tax benefit; disc. ops parts, not their subtotal


def test_costs_printed_as_negatives_with_a_label_override():
    # the same filer with a decisions.json override on an operating line: the override keeps the printed sign too
    out, chk = map_is(CE_IS, [{"statement": "IS", "pattern": "^Other \\(charges\\) gains", "role": "IMPAIR"}], 3.15, 1.5)
    assert tot(out, "IMPAIR") == -1581 and tot(out, *IS_SUM) == chk["OI"] == -786


def test_net_earnings_available_to_the_parent_is_the_parent_line():
    # CE 2022-2025: 'Net earnings (loss) available to Celanese Corporation' (earlier years say 'attributable to'). It is
    # the line the minority share is signed against: a minority loss printed positive (CE 2015: 19) must add back.
    out, chk = map_is(CE_IS, [], 3.15, 1.5)
    assert chk["NI_PARENT"] == -1165 and tot(out, "NCI_IS") == -14
    rows = [(l, [19.0] if "noncontrolling" in l else [304.0] if "available to" in l else [285.0] if l == "Net earnings (loss)" and v == [-1151.0] else v)
            for l, v in CE_IS]
    out, chk = map_is(rows, [], 3.15, 1.5)
    assert chk["NI"] == 285 and chk["NI_PARENT"] == 304 and tot(out, "NCI_IS") == 19


def test_eps_rows_named_only_by_basic_or_diluted_under_a_per_share_heading():
    # CE: 'Earnings (loss) per common share - basic' is a heading; the total under it is 'Net earnings (loss) - basic'.
    # Without EPS the share counts printed in units (109,530,303 under 'In $ millions, except share ... data') cannot
    # be scaled, and verify has no EPS to check. The 'Continuing operations' row above it must not be taken.
    out, chk = map_is(CE_IS, [], 3.15, 1.5)
    assert chk["EPSB"] == -10.64 and chk["EPSD"] == -10.64
    assert chk["SB"] == 109530303.0 and chk["SD"] == 109530303.0          # main() scales these by EPS (the PODD rule)
    assert chk["NI"] == -1151                                              # 'Net earnings (loss) - basic' is not net income


CE_10Q = """CELANESE CORPORATION AND SUBSIDIARIES

UNAUDITED INTERIM CONSOLIDATED STATEMENTS OF {name}

|  | Three Months EndedSeptember 30, |
| --- | --- |
|  | (In $ millions) |
| Net sales | 2,556 |  |
| Cost of sales | (2,017 | ) |
| Gross profit | 539 |  |
| Operating profit (loss) | 198 |  |
| Net cash provided by (used in) financing activities | (1,029 | ) |
| Net earnings (loss) | 78 |  |
"""


def test_interim_in_a_10q_heading():
    # CE 10-Qs: 'UNAUDITED INTERIM CONSOLIDATED STATEMENTS OF OPERATIONS / CASH FLOWS'. 'Interim' was not allowed, so
    # no 10-Q had an income statement or a cash flow (33 filings unread).
    assert dict(find_tables(CE_10Q.format(name="OPERATIONS"), min_rows=4)["IS"])["Net sales"] == [2556.0]
    assert "CF" in find_tables(CE_10Q.format(name="CASH FLOWS"), min_rows=4)
    assert "IS" not in find_tables("The interim consolidated statements of operations\n" + CE_10Q.split("\n", 3)[3], min_rows=4)


CE_10K_QUARTERLY = """CONSOLIDATED STATEMENTS OF OPERATIONS

|  | Three Months Ended |  |
| --- | --- | --- |
|  | March 31,2016 |  | June 30,2016 |  | September 30,2016 |  | December 31,2016 |  |
|  | (Unaudited)(In $ millions, except per share data) |  |
| Net sales | 1,404 |  |  | 1,351 |  |  | 1,323 |  |  | 1,311 |  |  |
| Gross profit | 390 |  |  | 338 |  |  | 355 |  |  | 322 |  |  |
| Other (charges) gains, net | (5 | ) |  | (4 | ) |  | (3 | ) |  | 1 |  |  |
| Operating profit (loss) | 287 |  |  | 243 |  |  | 246 |  |  | 117 |  | (1) |
| Earnings (loss) from continuing operations before tax | 318 |  |  | 275 |  |  | 281 |  |  | 156 |  |  |
| Net earnings (loss) | 257 |  |  | 221 |  |  | 262 |  |  | 160 |  |  |
| Net earnings (loss) per share — basic | 1.74 |  |  | 1.51 |  |  | 1.82 |  |  | 1.13 |  |  |

Some text between the two.

CONSOLIDATED STATEMENTS OF OPERATIONS

|  | Year Ended December 31, |
| --- | --- |
|  | 2016 |  | 2015 |  | 2014 |
|  | (In $ millions, except share and per share data) |
| Net sales | 5,389 |  |  | 5,674 |  |  | 6,802 |  |
| Cost of sales | (3,984 | ) |  | (4,356 | ) |  | (5,186 | ) |
| Gross profit | 1,405 |  |  | 1,318 |  |  | 1,616 |  |
| Selling, general and administrative expenses | (416 | ) |  | (506 | ) |  | (758 | ) |
| Operating profit (loss) | 893 |  |  | 326 |  |  | 758 |  |
| Earnings (loss) from continuing operations before tax | 1,030 |  |  | 488 |  |  | 941 |  |
| Income tax (provision) benefit | (122 | ) |  | (201 | ) |  | (314 | ) |
| Net earnings (loss) | 906 |  |  | 285 |  |  | 620 |  |
"""


def test_quarterly_summary_under_the_income_statement_heading_is_not_the_statement():
    # CE 10-Ks 2016-2020: the selected quarterly data in Item 7 sits under the heading 'CONSOLIDATED STATEMENTS OF
    # OPERATIONS', hundreds of lines before the real statement. It was taken as the year: 'operating income' was Q1's
    # 287 and no cost, tax or share line existed. A statement lists its costs; a table with none is a summary.
    t = find_tables(CE_10K_QUARTERLY, min_rows=5)
    assert dict(t["IS"])["Net sales"] == [5389.0, 5674.0, 6802.0] and dict(t["IS"])["Cost of sales"] == [-3984.0, -4356.0, -5186.0]
    # with no other candidate the summary is still returned (nothing that parsed before stops parsing)
    assert dict(find_tables(CE_10K_QUARTERLY.split("Some text")[0], min_rows=5)["IS"])["Net sales"][0] == 1404.0


def test_equity_section_with_no_heading_starts_at_common_stock():
    # CE 2025 10-K: no 'Shareholders' Equity' heading and no total-liabilities line; equity begins at 'Common stock'
    # after 'Commitments and Contingencies'. Treasury stock, APIC, retained earnings and AOCI were read as liabilities.
    rows = [("Cash and cash equivalents", [1263.0]), ("Total current assets", [1263.0]), ("Goodwill", [4171.0]), ("Total assets", [5434.0]),
            ("LIABILITIES AND EQUITY", []), ("Current Liabilities", []), ("Trade payables - third party and affiliates", [145.0]),
            ("Total current liabilities", [145.0]), ("Benefit obligations", [344.0]), ("Other liabilities", [473.0]),
            ("Commitments and Contingencies", []),
            ("Common stock, 0.0001 par value, 400,000,000 shares authorized (2025: 170,918,221 and 2024: 170,827,196 issued)", [0.0]),
            ("Treasury stock, at cost", [-5482.0]), ("Additional paid-in capital", [431.0]), ("Retained earnings", [9876.0]),
            ("Accumulated other comprehensive income (loss), net", [-776.0]),
            ("Total Celanese Corporation shareholders' equity", [4049.0]), ("Noncontrolling interests", [423.0]),
            ("Total equity", [4472.0]), ("Total liabilities and equity", [5434.0])]
    out, chk = map_bs(rows, [])
    assert tot(out, "OTHLTL") == 344 + 473                                # only the two liabilities
    assert tot(out, "EQ") == 4049 and tot(out, "NCTL") == 423 and not out.get("MEZZ")
    assert tot(out, "AP", "OTHLTL", "EQ", "NCTL") == chk["TA"]


def test_a_line_placed_by_an_override_counts_toward_the_subtotal_the_signs_are_solved_against():
    # CE Q1 21 with 'Gain (loss) on disposition ...' (5) sent to its own row by decisions.json: the sign solver summed
    # only the unplaced lines, came up 5 short of operating profit 326 and flipped the FX gain (+3 -> -3) to get inside
    # the rounding tolerance of a whole-million filer. Same below the line: 'Refinancing expense' (6) sent to debt
    # extinguishment flipped interest income (CE FY 16). An override must never change another line's sign.
    rows = [("Net sales", [1798.0]), ("Cost of sales", [-1313.0]), ("Gross profit", [485.0]),
            ("Selling, general and administrative expenses", [-137.0]), ("Amortization of intangible assets", [-6.0]),
            ("Research and development expenses", [-20.0]), ("Other (charges) gains, net", [6.0]),
            ("Foreign exchange gain (loss), net", [3.0]), ("Gain (loss) on disposition of businesses and assets, net", [-5.0]),
            ("Operating profit (loss)", [326.0]), ("Equity in net earnings (loss) of affiliates", [29.0]),
            ("Interest expense", [-25.0]), ("Refinancing expense", [-6.0]), ("Interest income", [2.0]),
            ("Dividend income - equity investments", [42.0]), ("Other income (expense), net", [-2.0]),
            ("Earnings (loss) from continuing operations before tax", [366.0]), ("Income tax (provision) benefit", [-85.0]),
            ("Net earnings (loss)", [281.0])]
    ov = [{"statement": "IS", "pattern": "^Gain \\(loss\\) on disposition", "role": "GAINOP"},
          {"statement": "IS", "pattern": "^Refinancing expense", "role": "DEBTEXT"}]
    out, chk = map_is(rows, ov, 3.15, 1.5)
    assert tot(out, "GAINOP") == -5 and tot(out, "OTHOPEX") == 6 + 3 and tot(out, *IS_SUM) == 326
    assert tot(out, "DEBTEXT") == -6 and tot(out, "INTINC") == 2 and chk["OI"] + tot(out, *NONOP_ROLES) == 366
