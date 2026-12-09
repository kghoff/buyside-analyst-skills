"""Statement shapes first met at STERIS (STE). Each test is the real filing pattern."""
from extract import map_cf, tot
from mdtables import _rows


def test_a_date_caption_over_a_row_of_years_is_a_column_header_not_a_line():
    # STE 10-Ks: the balance sheet's header row is '| March 31, | | 2025 | | 2024 |' and the cash flow's is
    # '| Years Ended March 31, | | 2025 | | 2024 | | 2023 |'. Read as a line, the year (2,025 in thousands) was added
    # to current assets and to operating cash flow, so no 10-K tied to its own subtotals.
    lines = ["| March 31, |  | 2025 |  | 2024 |", "| --- | --- | --- | --- | --- |",
             "| Cash and cash equivalents |  | $ | 171,701 |  |  | $ | 207,020 |  |",
             "| Years Ended March 31, |  | 2025 |  | 2024 |  | 2023 |",
             "| Three Months Ended June 30, |  | 2025 |  | 2024 |",
             "| Total current assets |  | 2,000,765 |  |  | 2,869,123 |  |"]
    rows, _ = _rows(lines, 0, 0.001, 0.001, 0)
    got = dict(rows)
    assert got["March 31,"] == [] and got["Years Ended March 31,"] == [] and got["Three Months Ended June 30,"] == []
    assert got["Cash and cash equivalents"] == [171.701, 207.02]


def test_a_real_line_whose_values_look_like_years_is_kept():
    # the header rule needs a date caption: a line item that happens to print 2,025 and 2,024 stays a line
    rows, _ = _rows(["| Other assets |  | 2,025 |  | 2,024 |"], 0, 1.0, 1.0, 0)
    assert rows == [("Other assets", [2025.0, 2024.0])]


def test_term_loans_credit_facilities_and_long_term_obligations_are_debt():
    # STE: every borrowing and repayment line ('Payments on term loans', '(Payments) proceeds under credit facilities,
    # net', 'Payments on long-term obligations') went to Other financing, so the model's debt row showed only the
    # private placement notes while the company repaid $1.1 billion in fiscal 2025
    rows = [("Operating activities:", []), ("Net income", [100]), ("Net cash provided by operating activities", [100]),
            ("Investing activities:", []), ("Purchases of property, plant, equipment, and intangibles, net", [-40]),
            ("Net cash used in investing activities", [-40]),
            ("Financing activities:", []), ("Payments on term loans", [-638125]), ("Proceeds from term loan", [50]),
            ("Payments on Private Placement Senior Notes", [-80000]),
            ("(Payments) proceeds under credit facilities, net", [-446304]),
            ("Payments on long-term obligations", [-35]),
            ("Proceeds from the issuance of long-term obligations", [20]),
            ("Net cash used in financing activities", [-1164394]),
            ("Decrease in cash and cash equivalents", [-1164334])]
    C, Cc = map_cf(rows, [])
    assert tot(C, "DEBT") == -1164394 and not C.get("OTHFIN")


def test_q4_release_net_income_near_zero_in_thousands_is_scaled_by_the_implied_quarter():
    # STE Q4 24 release, in thousands: net loss (1,002) against a year of 380.1 million. The size rule (over 3x the
    # year) cannot see a quarter near zero, so the check compared -1,002 with the model's -1.0. The year less its
    # three quarters says which reading is right.
    from extract import scale_q4
    q4out = {"Q4 24": {"SB": 98851.0, "SD": 99435.0, "NI": -1002.0, "source": "r.md"}}
    periods = {"FY 24": {"IS_chk": {"SB": 98.8, "NI": 380.079}}, "Q1 24": {"IS_chk": {"NI": 123.79}},
               "Q2 24": {"IS_chk": {"NI": 116.346}}, "Q3 24": {"IS_chk": {"NI": 140.945}}}
    scale_q4(q4out, periods)
    assert q4out["Q4 24"]["NI"] == -1.002 and "net income scaled from thousands" in q4out["Q4 24"]["source"]


def _q(ni_printed, lines, ytd=None):
    cf = {"NI_CF": [["Net income", ytd if ytd is not None else ni_printed, "primary"]], "OTHNC": [["Other items", 5.0, "primary"]]}
    return {"IS": {r: [[r, v, "primary"]] for r, v in lines.items()}, "IS_chk": {"NI": ni_printed}, "CF": cf, "CF_chk": {"_RTOL": 0.45}}


def test_year_to_date_net_income_rounding_is_measured_against_the_models_quarters():
    # STE Q2 27 (reports in $0.1M): each quarter's lines add to 0.1 less than its printed net income (200.9 vs 201.0,
    # 214.0 vs 214.1), which is inside the tolerance, so no plug. But the cash flow starts from the model's quarters:
    # 414.9 against the filing's year-to-date 415.1, and operating cash flow missed by 0.2. The printed quarters add to
    # 415.1 exactly, so comparing those saw nothing to fix.
    from extract import plug_ytd_net_income
    periods = {"Q1 27": _q(201.0, {"REV": 1492.7, "COGS": -1219.3, "TAX": -72.5, "NCI_IS": -0.9}),
               "Q2 27": _q(214.1, {"REV": 1588.6, "COGS": -1300.7, "TAX": -73.9, "NCI_IS": -0.4}, ytd=415.1)}
    plug_ytd_net_income(periods)
    plugs = [r for r in periods["Q2 27"]["CF"]["OTHNC"] if r[2] == "rounding"]
    assert len(plugs) == 1 and round(plugs[0][1], 6) == 0.2
    assert not [r for r in periods["Q1 27"]["CF"]["OTHNC"] if r[2] == "rounding"]


def test_a_real_net_income_gap_is_never_plugged_as_rounding():
    # only a gap of up to three units at the filing's precision is rounding; a line the model lost stays a failure
    from extract import plug_ytd_net_income
    periods = {"Q1 27": _q(201.0, {"REV": 1492.7, "COGS": -1219.3, "TAX": -72.5}),
               "Q2 27": _q(214.1, {"REV": 1588.6, "COGS": -1305.7, "TAX": -73.9}, ytd=415.1)}
    plug_ytd_net_income(periods)
    assert not [r for r in periods["Q2 27"]["CF"]["OTHNC"] if r[2] == "rounding"]
