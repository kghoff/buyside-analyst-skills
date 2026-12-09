"""Statement shapes first met at Salesforce (CRM, fiscal year ends 31 January): a stray number in the cell left of the
period header, '(as adjusted)' year headers, and a 10-Q cash flow printed with the quarter beside the year to date.
Each test is the real filing pattern; before these rules 39 of 43 CRM filings failed to tie."""
from extract import map_is, map_cf, tot, CFO_R
from mdtables import find_tables, parse_row


def test_a_number_left_of_the_label_is_not_the_lines_value():
    # CRM 2020-2026 10-Ks: the period header row is '| 4 | Fiscal Year Ended January 31, |' (10-Qs: '| 2 | Three Months
    # Ended July 31, | | Six Months Ended July 31, |'). The 4 was read as the value of a line called 'Fiscal Year Ended
    # January 31,' and went into Other non-cash: operating cash flow missed the reported total by exactly 4 every year.
    assert parse_row("| 4 |  |  |  |  | Fiscal Year Ended January 31, |  |  |  |  |") == ("Fiscal Year Ended January 31,", [])
    assert parse_row("| 2 | Three Months Ended July 31, |  | Six Months Ended July 31, |") == ("Three Months Ended July 31,", [])
    # an ordinary line and an unlabeled total keep their numbers
    assert parse_row("| Net income | $ | 1,429 |  |  | $ | 1,267 |  |") == ("Net income", [1429.0, 1267.0])
    assert parse_row("|  | 81,414 |  | 73,214 |") == (None, [81414.0, 73214.0])
    # SCL: an unlabeled subtotal whose closing bracket has its own cell ('| | (12,377 | ) | (19,934 | ) |') keeps every number
    assert parse_row("|  | (12,377 | ) | (19,934 | ) |") == (")", [-12377.0, -19934.0])


def test_as_adjusted_year_headers_are_not_a_line():
    # CRM 2019 10-K (ASC 606 adopted with recast comparatives): the year header row is '| | 2019 | | 2018 (as adjusted)
    # | | 2017 (as adjusted) |'. '2018 (as adjusted)' was read as a line worth 2,019 and put in Other non-cash:
    # operating cash flow 5,421 against the reported 3,398.
    assert parse_row("|  | 2019 |  | 2018 (as adjusted) |  | 2017 (as adjusted) |") == ("2018 (as adjusted)", [])
    md = f"""Consolidated Statements of Cash Flows

(in millions)

| 4 | Fiscal Year Ended January 31, |
| --- | --- |
|  | 2019 |  | 2018 (as adjusted) |  | 2017 (as adjusted) |
| Operating activities: |  |  |  |  |  |
| Net income | $ | 1,110 |  |  | $ | 360 |  |  | $ | 323 |  |
| Depreciation and amortization | 962 |  |  | 753 |  |  | 632 |  |
| Expenses related to employee stock plans | 1,326 |  |  | 997 |  |  | 820 |  |
| Net cash provided by operating activities | 3,398 |  |  | 2,110 |  |  | 1,775 |  |
| Investing activities: |  |  |  |  |  |
| Capital expenditures | (595) |  |  | (534) |  |  | (464) |  |
| Net cash used in investing activities | (595) |  |  | (534) |  |  | (464) |  |
| Financing activities: |  |  |  |  |  |
| Proceeds from employee stock plans | 704 |  |  | 650 |  |  | 401 |  |
| Net cash provided by financing activities | 704 |  |  | 650 |  |  | 401 |  |
| Effect of exchange rate changes | 26 |  |  | (19) |  |  | (26) |  |
| Net increase in cash and cash equivalents | 3,533 |  |  | 2,207 |  |  | 1,686 |  |
| Cash and cash equivalents, beginning of period | 2,543 |  |  | 1,607 |  |  | 1,158 |  |
| Cash and cash equivalents, end of period | $ | 6,076 |  |  | $ | 3,814 |  |  | $ | 2,844 |  |
"""
    rows = find_tables(md)["CF"]
    out, chk = map_cf(rows, [])
    assert tot(out, *CFO_R) == chk["CFO"] == 3398          # shortened statement: the three lines add to the total
    assert not [lab for items in out.values() for lab, _, _ in items if "as adjusted" in lab or "Ended" in lab]
    # CRM Q2 / Q3 2019 10-Qs: '| | 2018 | | 2017 (as adjusted) | | 2018 | | 2017 (as adjusted) |'. Here a year follows the
    # label too ('2017 (as adjusted)' worth 2,018: operating cash flow 3,942 against 1,924).
    md = md.replace("|  | 2019 |  | 2018 (as adjusted) |  | 2017 (as adjusted) |", "|  | 2018 |  | 2017 (as adjusted) |  | 2018 |  | 2017 (as adjusted) |")
    out, chk = map_cf(find_tables(md)["CF"], [])
    assert tot(out, *CFO_R) == chk["CFO"] == 3398
    assert ("2017 (as adjusted)", []) in find_tables(md)["CF"]             # kept as a heading with no value, like any column header


Q2_CF = """Condensed Consolidated Statements of Cash Flows

(in millions)

(unaudited)

| 2 | Three Months Ended July 31, |  | Six Months Ended July 31, |
| --- | --- | --- | --- |
|  | 2024 |  | 2023 |  | 2024 |  | 2023 |  |  |
| Operating activities: |  |  |  |  |  |  |  |  |  |
| Net income | $ | 1,429 |  |  | $ | 1,267 |  |  | $ | 2,962 |  |  | $ | 1,466 |  |  |  |
| Adjustments to reconcile net income to net cash provided by operating activities: |  |  |  |  |  |  |  |  |  |
| Depreciation and amortization (1) | 907 |  |  | 890 |  |  | 1,786 |  |  | 2,144 |  |  |  |
| Stock-based compensation expense | 810 |  |  | 724 |  |  | 1,560 |  |  | 1,420 |  |  |  |
| Changes in assets and liabilities, net of business combinations: |  |  |  |  |  |  |  |  |  |
| Accounts receivable, net | (1,136) |  |  | (768) |  |  | 6,026 |  |  | 5,355 |  |  |  |
| Unearned revenue | (1,118) |  |  | (1,305) |  |  | (5,195) |  |  | (5,086) |  |  |  |
| Net cash provided by operating activities | 892 |  |  | 808 |  |  | 7,139 |  |  | 5,299 |  |  |  |
| Investing activities: |  |  |  |  |  |  |  |  |  |
| Capital expenditures | (137) |  |  | (180) |  |  | (300) |  |  | (423) |  |  |  |
| Net cash provided by (used in) investing activities | 2,641 |  |  | (1,152) |  |  | (10) |  |  | (805) |  |  |  |
| Financing activities: |  |  |  |  |  |  |  |  |  |
| Repurchases of common stock | (4,335) |  |  | (1,949) |  |  | (6,468) |  |  | (4,003) |  |  |  |
| Net cash used in financing activities | (5,802) |  |  | (2,050) |  |  | (7,910) |  |  | (4,766) |  |  |  |
| Effect of exchange rate changes | (7) |  |  | 11 |  |  | (9) |  |  | 28 |  |  |  |
| Net decrease in cash and cash equivalents | (2,276) |  |  | (2,383) |  |  | (790) |  |  | (244) |  |  |  |
| Cash and cash equivalents, beginning of period | 9,958 |  |  | 9,155 |  |  | 8,472 |  |  | 7,016 |  |  |  |
| Cash and cash equivalents, end of period | $ | 7,682 |  |  | $ | 6,772 |  |  | $ | 7,682 |  |  | $ | 6,772 |  |  |  |
"""


def test_cash_flow_with_the_quarter_beside_the_year_to_date_is_read_year_to_date():
    # CRM Q2 / Q3 10-Qs print the cash flow like the income statement: three months, then six (or nine) months. The
    # model's cash flow is built from year-to-date numbers (Q2 = 6M - Q1), so the first column (the quarter alone) gave
    # 'CF net income != IS net income' in every Q2 and Q3 and would have made Q2 = quarter - Q1.
    rows = dict(find_tables(Q2_CF)["CF"])
    assert rows["Net income"] == [2962.0, 1466.0]                          # six months 2024, six months 2023
    assert rows["Net cash provided by operating activities"] == [7139.0, 5299.0]
    assert rows["Cash and cash equivalents, beginning of period"] == [8472.0, 7016.0]   # the year's opening cash
    out, chk = map_cf(find_tables(Q2_CF)["CF"], [])
    assert tot(out, "NI_CF") == 2962 and chk["CFO"] == 7139 and chk["BEG"] == 8472 and chk["END"] == 7682


def test_cash_flow_with_only_year_to_date_columns_is_unchanged():
    # the usual 10-Q cash flow (six months this year, six months last year) keeps both columns as printed
    md = Q2_CF.replace("| 2 | Three Months Ended July 31, |  | Six Months Ended July 31, |", "|  | Six Months Ended July 31, |")
    md = "\n".join(l if l.count("|") < 12 or "---" in l else "| " + " | ".join(l.strip("|").split("|")[:1] + l.strip("|").split("|")[-9:]) + " |"
                   for l in md.split("\n"))
    rows = dict(find_tables(md)["CF"])
    assert rows["Net cash provided by operating activities"] == [7139.0, 5299.0]


# CRM 2021 10-K, income statement (first column), as find_tables returns it
CRM_IS = [("Revenues:", []), ("Subscription and support", [19976.0]), ("Professional services and other", [1276.0]),
          ("Total revenues", [21252.0]), ("Cost of revenues (1)(2):", []), ("Subscription and support", [4154.0]),
          ("Professional services and other", [1284.0]), ("Total cost of revenues", [5438.0]), ("Gross profit", [15814.0]),
          ("Operating expenses (1)(2):", []), ("Research and development", [3598.0]), ("Marketing and sales", [9674.0]),
          ("General and administrative", [2087.0]), ("Loss on settlement of Salesforce.org reseller agreement", [0.0]),
          ("Total operating expenses", [15359.0]), ("Income from operations", [455.0]),
          ("Gains on strategic investments, net (3)", [2170.0]), ("Other expense", [-64.0]),
          ("Income before benefit from (provision for) income taxes", [2561.0]),
          ("Benefit from (provision for) income taxes (4)", [1511.0]), ("Net income", [4072.0]),
          ("Basic net income per share", [4.48]), ("Diluted net income per share", [4.38]),
          ("Shares used in computing basic net income per share", [908.0]),
          ("Shares used in computing diluted net income per share", [930.0])]


def test_pre_tax_line_named_before_benefit_from_provision_for_income_taxes():
    # CRM FY 17-23: the pre-tax line is 'Income before benefit from (provision for) income taxes' (also '(loss) before
    # benefit from income taxes', 'before (provision for) benefit from income taxes'). It was not recognised as the
    # pre-tax line, so it and the tax line were read as two more non-operating items and pre-tax income never tied; in
    # the one quarter that did tie (Q1 19) the tax charge had been put in other income.
    out, chk = map_is(CRM_IS, [], 3.15, 1.5)
    assert chk["PRETAX"] == 2561 and chk["NI"] == 4072
    assert tot(out, "GAININV") == 2170 and tot(out, "OTHINC") == -64          # only the two real non-operating lines
    assert chk["OI"] + tot(out, "GAININV", "OTHINC") == chk["PRETAX"]
    assert tot(out, "TAX") == 1511                                           # a tax benefit (valuation allowance release)
    for name in ("Income (loss) before benefit from income taxes", "Income (loss) before (provision for) benefit from income taxes"):
        rows = [(name if "before" in l else l, v) for l, v in CRM_IS]
        assert map_is(rows, [], 3.15, 1.5)[1].get("PRETAX") == 2561
