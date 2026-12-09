"""Statement shapes first met at Natera (NTRA). Sixteen filings did not tie: the cash roll-forward is labelled
'Beginning - ...' / 'Ending - ...', restricted cash of $55 thousand sits on its own balance-sheet line, and one year's
operating line is misprinted 'Loss income from operations'. Each test is the real filing pattern."""
from extract import map_is, map_cf, derive_rc, tot

CF_HEAD = [("Operating activities:", []), ("Net loss", [-229.743]), ("Net cash used in operating activities", [-229.743]),
           ("Net cash used in investing activities", [-284.230]), ("Net cash provided by financing activities", [500.847])]


def test_cash_roll_forward_labelled_beginning_and_ending():
    # NTRA 10-Ks from 2020: 'Beginning - cash equivalents & restricted cash' and 'Ending - cash equivalents and
    # restricted cash'. Neither starts with 'Cash' nor says 'beginning of' / 'end of', so the statement had no cash
    # roll-forward and six years did not tie.
    rows = CF_HEAD + [("Net increase (decrease) in cash equivalents and restricted cash", [-13.126]),
                      ("Beginning - cash equivalents & restricted cash", [61.981]),
                      ("Ending - cash equivalents and restricted cash", [48.855]),
                      ("Supplemental disclosure of cash flow information:", []), ("Cash paid for interest", [3.296])]
    C, Cc = map_cf(rows, [])
    assert Cc["BEG"] == 61.981 and Cc["END"] == 48.855
    assert "restricted cash" in Cc["END_LABEL"].lower()          # the label still says restricted cash is inside the total


def test_restricted_cash_smaller_than_a_rounding_step_is_still_derived():
    # NTRA 2019-22 reports in thousands and holds $55 thousand of restricted cash on its own balance-sheet line. The
    # cash flow's ending cash includes it; the derived figure was dropped as 'rounding' (under $0.15 million) while the
    # tie-out checks a thousands reporter to $0.0015 million, so seven filings failed on a $55 thousand gap.
    Cc = {"END": 61.981, "END_LABEL": "Cash, cash equivalents and restricted cash, end of period"}
    B = {"CASH": [["Cash and cash equivalents", 61.926, "primary"]]}
    rc = derive_rc(Cc, B, 0.0015)
    assert rc and abs(sum(rc) - 0.055) < 1e-9
    assert derive_rc(Cc, B) is None                             # a tenths reporter: 0.055 is inside its rounding


def test_a_misprinted_loss_income_from_operations_is_the_operating_line():
    # NTRA 2018 10-K prints 'Loss income from operations'. Not read as operating income, it was counted as a
    # non-operating item, so operating income plus the lines below it missed pre-tax income.
    rows = [("Revenues", []), ("Total revenues", [257.654]), ("Cost and expenses", []), ("Cost of product revenues", [166.055]),
            ("Research and development", [51.355]), ("Selling, general and administrative", [154.872]),
            ("Total cost and expenses", [372.282]), ("Loss income from operations", [-114.628]),
            ("Interest expense", [-10.476]), ("Interest and other (expense) income, net", [-2.729]),
            ("Loss before income taxes", [-127.833]), ("Income tax expense", [-0.321]), ("Net loss", [-128.154])]
    I, Ic = map_is(rows, [])
    assert Ic["OI"] == -114.628 and not Ic.get("OI_DERIVED")
    assert not any("from operations" in r[0] for role in I for r in I[role])
    assert abs(Ic["OI"] + tot(I, "INTEXP", "INTINC", "OTHINC") - (-127.833)) < 1e-6


def test_loss_income_from_operations_with_the_loss_in_parentheses():
    # NTRA 2016 10-K: '(Loss) income from operations' (the loss first). Only 'Income (loss) from operations' was known.
    rows = [("Revenues", []), ("Total revenues", [217.074]), ("Cost and expenses", []),
            ("Cost of product, licensing and other revenues", [135.574]), ("Research and development", [41.862]),
            ("Selling, general and administrative", [136.126]), ("Total cost and expenses", [313.562]),
            ("(Loss) income from operations", [-96.488]), ("Interest expense", [-0.533]),
            ("Interest and other income (expense), net", [1.398]), ("Loss before income taxes", [-95.623]),
            ("Income tax expense", [-0.142]), ("Net loss", [-95.765])]
    I, Ic = map_is(rows, [])
    assert Ic["OI"] == -96.488 and not Ic.get("OI_DERIVED")
    assert abs(Ic["OI"] + tot(I, "INTEXP", "INTINC", "OTHINC") - (-95.623)) < 1e-6


def test_proceeds_from_a_public_or_equity_offering_are_a_stock_issuance():
    # NTRA funds itself with follow-on offerings: 'Proceeds from public offering, net of issuance cost' (270.7 in 2020)
    # and 'Proceeds from equity offering, net of issuance costs' sat in Other financing, so the stock issuance row
    # showed only option exercises. A subsidiary's offering (named in the label) stays in Other financing.
    def fin(lab):
        rows = CF_HEAD[:4] + [("Financing activities:", []), (lab, [270.65]), ("Net cash provided by financing activities", [270.65])]
        return map_cf(rows, [])[0]
    for lab in ("Proceeds from public offering, net of issuance cost", "Proceeds from equity offering, net of issuance costs",
                "Proceeds from public offering", "Proceeds from follow-on public offering, net"):
        C = fin(lab)
        assert tot(C, "STOCK") == 270.65 and not C.get("OTHFIN"), lab
    C = fin("Net proceeds received from initial public offering of FMC Lithium")
    assert tot(C, "OTHFIN") == 270.65 and not C.get("STOCK")


def _periods(q_ni, q_sh, fy_ni, fy_sh):
    per = {f"Q{i + 1} 16": {"IS_chk": {"NI": n, "SB": s, "SD": s}} for i, (n, s) in enumerate(zip(q_ni, q_sh))}
    per["FY 16"] = {"IS_chk": {"NI": fy_ni, "SB": fy_sh, "SD": fy_sh}}
    return per


def test_a_q4_release_that_prints_only_the_year_gives_no_q4_share_count():
    # NTRA's Q4 releases carry a 'Year ended December 31' income statement and no three-month column. Its first column
    # was taken as the quarter: the model's Q4 share count was the full-year average (51.576, against about 52.4 for the
    # quarter), which the house rule forbids, and the Q4 net-loss check compared the quarter (-37.9) with the year
    # (-95.8). A release whose net income is the year's, not the quarter's, has no Q4 counts: they are derived.
    from extract import year_only_q4
    per = _periods([-8.685, -23.156, -26.015], [50.439, 51.445, 51.976], -95.765, 51.576)
    q4 = {"Q4 16": {"SB": 51.576, "SD": 51.576, "NI": -95.765, "source": "2016 Q4 release.md", "source_period": "Q4 16"}}
    year_only_q4(q4, per)
    v = q4["Q4 16"]
    assert v["derived"] and v["NI"] is None and "year only" in v["source"]
    assert v["SB"] == round(4 * 51.576 - (50.439 + 51.445 + 51.976), 1)


def test_a_q4_release_with_a_three_month_column_is_kept():
    # the usual release: its net income is the quarter's, so its counts are the quarter's
    from extract import year_only_q4
    per = _periods([-8.685, -23.156, -26.015], [50.439, 51.445, 51.976], -95.765, 51.576)
    q4 = {"Q4 16": {"SB": 52.4, "SD": 52.4, "NI": -37.909, "source": "2016 Q4 release.md", "source_period": "Q4 16"}}
    year_only_q4(q4, per)
    assert q4["Q4 16"]["SB"] == 52.4 and not q4["Q4 16"].get("derived")


def test_an_opening_cash_plug_keeps_the_exchange_rate_row_it_is_written_to():
    # NTRA adopted the restricted-cash standard in 2018: the 2018 filings open with 13.021 of cash, the 2017 10-K closed
    # with 12.620. The build puts the 0.401 difference in Exchange Rate Effects, but Natera reports no exchange-rate
    # line, so the row was deleted as unused and the plug with it: ending cash was 0.4 short in every later period.
    from build import used_roles
    per = {"FY 18": {"IS": {}, "BS": {}, "CF_chk": {},
                     "CF": {"FX_ROUND": [["Opening-cash basis change, put in Exchange Rate Effects", 0.401, "basis"]]}}}
    assert "FX" in used_roles(per, {2018})
    per["FY 18"]["CF"] = {}
    assert "FX" not in used_roles(per, {2018})                   # no plug and no exchange-rate line: the row still goes
