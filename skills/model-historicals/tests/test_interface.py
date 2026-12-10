"""Statement shapes first met at Interface (TILE). Each test is the real filing pattern."""
from extract import map_cf, tot
from mdtables import find_tables


def _statement(heading, rows):
    return "\n".join([heading, "", "(in thousands)", "", "|  | 2025 |  | 2024 |", "| --- | --- | --- | --- |"] + rows)


def test_consolidated_condensed_is_a_statement_heading_too():
    # TILE 10-Qs head their statements 'CONSOLIDATED CONDENSED BALANCE SHEETS' / '... STATEMENTS OF OPERATIONS' /
    # '... STATEMENTS OF CASH FLOWS': 'condensed' after 'consolidated'. Only 'condensed consolidated' was known, so no
    # balance sheet or cash flow was found in any of the 33 10-Qs.
    rows = [f"| Line {n} | 1 |  | 1 |" for n in range(14)]
    bs = _statement("CONSOLIDATED CONDENSED BALANCE SHEETS", ["| ASSETS |  |  |  |"] + rows + ["| Total liabilities | 5 |  | 5 |"])
    cf = _statement("CONSOLIDATED CONDENSED STATEMENTS OF CASH FLOWS", rows + ["| Cash used in financing activities | (5) |  | (5) |"])
    inc = _statement("CONSOLIDATED CONDENSED STATEMENTS OF OPERATIONS", ["| Net sales | 9 |  | 9 |", "| Cost of sales | 5 |  | 5 |"] + rows)
    t = find_tables(bs + "\n\n" + inc + "\n\n" + cf)
    assert {"BS", "IS", "CF"} <= set(t)


def test_the_line_netting_all_three_activities_is_the_change_in_cash_not_operating_cash_flow():
    # TILE: 'Net cash (used in) provided by operating, investing and financing activities (37,578)' follows the three
    # section totals. It starts with 'net cash' and names 'operating', so it replaced operating cash flow (167,906) and
    # sent the lines after it (exchange effect, beginning and ending balance) to the investing section.
    rows = [("OPERATING ACTIVITIES:", []), ("Net income", [116.094]), ("Depreciation and amortization", [51.812]),
            ("Cash provided by operating activities", [167.906]),
            ("INVESTING ACTIVITIES:", []), ("Capital expenditures", [-46.192]), ("Cash used in investing activities", [-46.192]),
            ("FINANCING ACTIVITIES:", []), ("Repayments of long-term debt", [-159.292]), ("Cash used in financing activities", [-159.292]),
            ("Net cash (used in) provided by operating, investing and financing activities", [-37.578]),
            ("Effect of exchange rate changes on cash", [9.675]),
            ("CASH AND CASH EQUIVALENTS:", []), ("Net (decrease) increase", [-27.903]),
            ("Balance, beginning of year", [99.226]), ("Balance, end of year", [71.323])]
    C, Cc = map_cf(rows, [])
    assert (Cc["CFO"], Cc["CFI"], Cc["CFF"]) == (167.906, -46.192, -159.292)
    assert (Cc["FX"], Cc["BEG"], Cc["END"]) == (9.675, 99.226, 71.323)
    assert not C.get("OTHINV") and tot(C, "CAPEX") == -46.192


def test_the_change_in_cash_line_wrapped_onto_two_rows_is_read_the_same_way():
    # TILE 2016-17 10-Qs: 'Net Cash Provided by (Used in) Operating, Investing and' (no value) / 'Financing Activities
    # 11,925'. The first row blanked operating cash flow and the second was read as a financing line of 11.925.
    rows = [("OPERATING ACTIVITIES:", []), ("Net Income", [33.551]), ("CASH PROVIDED BY OPERATING ACTIVITIES:", [29.915]),
            ("INVESTING ACTIVITIES:", []), ("Capital Expenditures", [-12.752]), ("Other", [1.585]),
            ("CASH USED IN INVESTING ACTIVITIES:", [-11.167]),
            ("FINANCING ACTIVITIES:", []), ("Dividends Paid", [-6.823]), ("CASH USED IN FINANCING ACTIVITIES:", [-6.823]),
            ("Net Cash Provided by (Used in) Operating, Investing and", []), ("Financing Activities", [11.925]),
            ("Effect of Exchange Rate Changes on Cash", [0.743]), ("CASH AND CASH EQUIVALENTS:", []),
            ("Net Change During the Period", [12.668]), ("Balance at Beginning of Period", [75.696]),
            ("Balance at End of Period", [88.364])]
    C, Cc = map_cf(rows, [])
    assert (Cc["CFO"], Cc["CFI"], Cc["CFF"], Cc["FX"]) == (29.915, -11.167, -6.823, 0.743)
    assert (Cc["BEG"], Cc["END"]) == (75.696, 88.364) and not C.get("OTHFIN") and tot(C, "DIV") == -6.823


def test_q4_share_counts_labelled_common_shares_outstanding_are_read_from_the_release():
    # TILE's releases print 'Common Shares Outstanding – Basic 58,304' and '– Diluted 59,209' under EPS. With no
    # 'weighted average' in the label they were missed, and every Q4 count was derived as 4 x FY - (Q1 + Q2 + Q3).
    from mdtables import shares_from_release
    text = "\n".join(["| Net Income | $ | 21,766 |  |  | $ | 19,555 |  |", "| Earnings Per Share – Basic | $ | 0.37 |  |  | $ | 0.34 |  |",
                      "| Earnings Per Share – Diluted | $ | 0.37 |  |  | $ | 0.33 |  |",
                      "| Common Shares Outstanding – Basic | 58,304 |  |  | 58,108 |  |",
                      "| Common Shares Outstanding – Diluted | 59,209 |  |  | 58,636 |  |"])
    sb, sd, ni = shares_from_release(text)
    assert sb[0] == 58304 and sd[0] == 59209 and ni[0] == 21766


def test_a_plus_dilutive_line_in_another_block_is_not_taken_as_the_quarters_count():
    # ABT's release prints 'Average Number of Common Shares Outstanding Plus Dilutive Common Stock Options 1,483' in its
    # full-year block. A looser 'common shares outstanding' rule took that year's count as Q4's diluted count.
    from mdtables import shares_from_release
    text = "\n".join(["| Net Earnings |  | $ | 798 |  | $ | 767 |", "",
                      "| Net Earnings |  | $ | 1,400 |  | $ | 4,423 |",
                      "| Average Number of Common Shares Outstanding Plus Dilutive Common Stock Options |  | 1,483 |  | 1,506 |"])
    sb, sd, ni = shares_from_release(text)
    assert sb is None and sd is None
