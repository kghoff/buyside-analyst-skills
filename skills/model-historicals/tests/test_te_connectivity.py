"""Statement shapes first met at TE Connectivity (TEL). Its fiscal 2018-19 cash flow statements (a business held for
sale, then sold) split each activity into 'continuing' and 'discontinued' lines before the activity's total. Each test is
the real filing pattern."""
from extract import map_cf, tot, CFO_R, CFI_R, CFF_R

CF_2019 = [   # TEL 2019 10-K, first column
    ("Cash flows from operating activities:", []),
    ("Net income", [1844]), ("(Income) loss from discontinued operations, net of income taxes", [102]),
    ("Income from continuing operations", [1946]),
    ("Depreciation and amortization", [690]), ("Other", [-182]),
    ("Net cash provided by continuing operating activities", [2454]),
    ("Net cash provided by (used in) discontinued operating activities", [-32]),
    ("Net cash provided by operating activities", [2422]),
    ("Cash flows from investing activities:", []),
    ("Capital expenditures", [-749]), ("Other", [59]),
    ("Net cash used in continuing investing activities", [-690]),
    ("Net cash used in discontinued investing activities", [-2]),
    ("Net cash used in investing activities", [-692]),
    ("Cash flows from financing activities:", []),
    ("Repayment of debt", [-691]), ("Transfers (to) from discontinued operations", [-34]), ("Other", [-952]),
    ("Net cash used in continuing financing activities", [-1677]),
    ("Net cash provided by (used in) discontinued financing activities", [34]),
    ("Net cash used in financing activities", [-1643]),
    ("Effect of currency translation on cash", [-8]),
    ("Net increase (decrease) in cash, cash equivalents, and restricted cash", [79]),
    ("Cash, cash equivalents, and restricted cash at beginning of fiscal year", [848]),
    ("Cash, cash equivalents, and restricted cash at end of fiscal year", [927]),
]


def test_discontinued_operating_investing_and_financing_cash_are_lines_of_their_totals():
    # 'Net cash provided by (used in) discontinued operating activities' (-32) is one of the lines that add to 'Net cash
    # provided by operating activities' (2,422). It was dropped, so the model's operating cash flow was 2,454 against a
    # reported 2,422 and the filing did not tie; the same for financing (34).
    C, Cc = map_cf(CF_2019, [])
    assert (Cc["CFO"], Cc["CFI"], Cc["CFF"]) == (2422, -692, -1643)
    assert tot(C, *CFO_R) == 2422 and tot(C, *CFF_R) == -1643
    assert ["Net cash provided by (used in) discontinued operating activities", -32, "fold"] in C["OTHNC"]


def test_a_dropped_discontinued_line_is_not_hidden_as_rounding():
    # investing missed its total by exactly the dropped -2, small enough to be booked as a rounding entry: the filing
    # 'tied' with a made-up line. The discontinued investing cash is the line.
    C, Cc = map_cf(CF_2019, [])
    assert tot(C, *CFI_R) == -692
    assert ["Net cash used in discontinued investing activities", -2, "fold"] in C["OTHINV"]


def test_the_continuing_subtotal_is_not_the_activitys_total():
    # 'Net cash provided by (used in) continued investing activities' (the 10-Q's wording) is a subtotal on the way
    rows = [("Net income", [276]), ("Net cash provided by continuing operating activities", [276]),
            ("Net cash provided by operating activities", [276]),
            ("Capital expenditures", [-210]), ("Other", [292]),
            ("Net cash provided by (used in) continued investing activities", [82]),
            ("Net cash used in discontinued investing activities", [-2]),
            ("Net cash provided by (used in) investing activities", [80]),
            ("Net cash used in financing activities", [0])]
    C, Cc = map_cf(rows, [])
    assert Cc["CFI"] == 80 and tot(C, *CFI_R) == 80
