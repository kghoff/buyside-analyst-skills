"""Reconciliation layout first met at US Foods (USFD): the walk runs Net income (GAAP) -> EBITDA (Non-GAAP) ->
Adjusted EBITDA (Non-GAAP), every total carrying a basis tag. The tagged EBITDA subtotal was taken as the end of the
walk, so the model's 'Adjusted EBITDA' row would have held plain EBITDA (400 for 505 in Q3 2025)."""
from mdtable import table_rows
from ng_extract import blocks

NEW = """| (in millions, except per share data) |  | September 27, 2025 |  | September 28, 2024 |
| --- | --- | --- | --- | --- |
| Net income and Net income margin (GAAP) |  | $ | 153 |  |  | $ | 148 |  |
| Interest expense—net |  | 76 |  |  |  | 75 |  |
| Income tax provision |  | 53 |  |  |  | 53 |  |
| Depreciation expense |  | 103 |  |  |  | 99 |  |
| Amortization expense |  | 15 |  |  |  | 15 |  |
| EBITDA and EBITDA margin (Non-GAAP) |  | 400 |  |  |  | 390 |  |
| Adjustments: |  |  |  |  |  |  |
| Restructuring activity and asset impairment charges(1) |  | 13 |  |  |  | 10 |  |
| Share-based compensation expense(2) |  | 19 |  |  |  | 16 |  |
| LIFO reserve adjustment (3) |  | 46 |  |  |  | 23 |  |
| Business transformation costs(4) |  | 18 |  |  |  | 10 |  |
| Business acquisition, integration related costs, divestitures and other(5) |  | 9 |  |  |  | 6 |  |
| Adjusted EBITDA and Adjusted EBITDA margin (Non-GAAP) |  | 505 |  |  |  | 455 |  |
| Depreciation expense |  | (103) |  |  |  | (99) |  |
| Adjusted Net income (Non-GAAP) |  | $ | 245 |  |  | $ | 208 |  |
"""

OLD = """| Net income (GAAP) |  | $ | 116 |  |  | $ | 126 |  |
| Interest expense—net |  | 42 |  |  |  | 43 |  |
| Income tax provision |  | 40 |  |  |  | 33 |  |
| Depreciation and amortization expense |  | 89 |  |  |  | 85 |  |
| EBITDA (Non-GAAP) |  | 287 |  |  |  | 287 |  |
| Adjustments: |  |  |  |  |  |  |
| Share-based compensation expense(2) |  | 8 |  |  |  | 7 |  |
| LIFO reserve change(3) |  | 25 |  |  |  | 6 |  |
| Adjusted EBITDA (Non-GAAP) |  | 320 |  |  |  | 300 |  |
"""

PLAIN = """| Net income (GAAP) |  | $ | 116 |  |  | $ | 126 |  |
| Interest expense—net |  | 42 |  |  |  | 43 |  |
| Income tax provision |  | 40 |  |  |  | 33 |  |
| Depreciation and amortization expense |  | 89 |  |  |  | 85 |  |
| EBITDA (Non-GAAP) |  | 287 |  |  |  | 287 |  |
"""


def ebitda(text):
    return [rows for key, rows in blocks(table_rows(text)) if key == "adjusted ebitda"]


def test_a_tagged_ebitda_subtotal_does_not_end_the_walk_to_adjusted_ebitda():
    for text, end in ((NEW, 505), (OLD, 320)):
        b = ebitda(text)
        assert len(b) == 1 and b[0][-1][2][0] == end and "Adjusted EBITDA" in b[0][-1][1]
        assert any(lab.startswith("EBITDA") for _, lab, _ in b[0][1:-1])     # the subtotal stays in the rows; the reader drops it when the walk is added up


def test_a_tagged_ebitda_total_still_ends_a_walk_that_goes_no_further():
    b = ebitda(PLAIN)
    assert len(b) == 1 and b[0][-1][2][0] == 287


def test_a_tagged_start_row_is_matched_to_the_models_gaap_row():
    # 'Net income (GAAP)' and 'Net income and Net income margin (GAAP)' start from the model's Net Income row. The tag
    # was left on the name, so no release walk was checked against the model: a year-to-date or 'Change' column read
    # as the quarter went through unchallenged.
    from ng_extract import start_metric_of
    assert start_metric_of("Net income (GAAP)") == "net income"
    assert start_metric_of("Net income and Net income margin (GAAP)") == "net income"
    assert start_metric_of("GAAP gross profit") == "gross profit"
    assert start_metric_of("Net income (loss) attributable to FMC stockholders (GAAP)").startswith("net income attributable to")


def test_verify_accepts_the_gap_the_extractor_calls_a_tie():
    # USFD Q4 2018: the release's walk starts from net income of 100 (whole millions); the model's Q4 is 99.864. The
    # extractor adds a rounding line only when the two are more than 0.15 apart, and verify failed anything over 0.11,
    # so a gap of 0.136 was neither given a rounding line nor accepted.
    from ng_verify import tie_tol
    assert abs(296.864 - 297.0) <= tie_tol("Q4 18", 297.0)
    assert abs(296.84 - 297.0) > tie_tol("Q4 18", 297.0)              # past 0.15 it is a real difference
    assert tie_tol("FY 19", 1194.0) == 3                              # a whole-million year is the sum of four rounded quarters
