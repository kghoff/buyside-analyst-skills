"""Statement shapes first met at US Foods (USFD). Each test is the real filing pattern."""
from extract import map_cf

CF = [("CASH FLOWS FROM OPERATING ACTIVITIES:", []), ("Net income", [209.793]),
      ("Net cash provided by operating activities", [209.793]),
      ("CASH FLOWS FROM INVESTING ACTIVITIES:", []), ("Purchases of property and equipment", [-164.426]),
      ("Net cash used in investing activities", [-164.426]),
      ("CASH FLOWS FROM FINANCING ACTIVITIES:", []), ("Proceeds from common stock sales", [2.85]),
      ("Net cash provided by financing activities", [2.85]),
      ("NET INCREASE (DECREASE) IN CASH AND CASH EQUIVALENTS", [48.217]),
      ("CASH AND CASH EQUIVALENTS—Beginning of year", [82.873]), ("CASH AND CASH EQUIVALENTS—End of year", [131.09])]


def test_restricted_cash_moved_in_a_non_cash_note_is_not_part_of_ending_cash():
    # USFD fiscal 2016: under 'NON-CASH INVESTING AND FINANCING ACTIVITIES' the statement lists 'Restricted cash
    # transferred to Cash and cash equivalents 6,147'. It was read as restricted cash held at year end, so ending cash
    # (131.090, the balance sheet's cash) looked 6.147 short and the filing did not tie.
    rows = CF + [("SUPPLEMENTAL DISCLOSURES OF CASH FLOW INFORMATION:", []), ("NON-CASH INVESTING AND FINANCING ACTIVITIES", []),
                 ("Restricted cash transferred to Cash and cash equivalents", [6.147])]
    C, Cc = map_cf(rows, [])
    assert "RC" not in Cc and Cc["END"] == 131.09


def test_a_restricted_cash_balance_under_ending_cash_is_still_read():
    rows = CF + [("Restricted cash", [6.147])]
    C, Cc = map_cf(rows, [])
    assert Cc["RC"] == 6.147


def test_a_share_count_printed_in_other_units_is_not_a_stock_split():
    # USFD prints share counts in thousands in some filings and in units or millions in others. The split check compares
    # a period's count as first filed with the next filing's comparative, so each change of units was flagged as a
    # split, with a suggested factor of 0 or 1,000,000.
    import diagnose
    assert diagnose.split_ratio(221364.013, 221.364) is None          # thousands, then millions
    assert diagnose.split_ratio(222.383, 222383038.0) is None         # millions, then units
    assert round(diagnose.split_ratio(55.7, 167.1), 2) == 3.0         # a real 3-for-1 split
    assert round(diagnose.split_ratio(55700.0, 167.1), 2) == 3.0      # a real split across a change of units
    assert diagnose.split_ratio(220.0, 224.0) is None                 # ordinary drift


def test_the_number_of_an_accounting_standard_is_not_a_segment_count():
    # Every fiscal 2024 10-K names 'ASU 2023-07 Segment Reporting'. '07 Segment' was read as a count of seven-ish
    # segments, so a company with one segment in every year was reported as a possible segment change.
    from diagnose import segments_in, segment_change
    one = "allowing us to manage our business as a single operating segment."
    asu = one + " In November 2023, the FASB issued ASU 2023-07 Segment Reporting (Topic 280), Improvements to Reportable Segment Disclosures."
    n23, l23, _ = segments_in(one); n24, l24, _ = segments_in(asu)
    assert n24 == ["one"] and not segment_change([(2023, n23, l23), (2024, n24, l24)])
