"""The market's NTM EPS is the members' consensus, blended by each one's fiscal year and summed on index weights:
these tests pin the blend, the index-point conversion, who is left out and why, and the revision measures."""
import pytest

import marketmath as mm

AS_OF = "2026-06-30"


def est(now1, now2, end="2026-12-30", d30=None, d90=None, up=0, down=0, cur="USD"):
    f = lambda now, k: {"end": end, "now": now, "d30": d30 if d30 is not None else now,   # noqa: E731
                        "d90": d90 if d90 is not None else now, "up30": up, "down30": down, "currency": cur}
    return {"fy1": f(now1, 1), "fy2": {**f(now2, 2), "end": "2027-12-30"}}


def row(index, e, mcap=1000.0, shares=10.0, trailing=8.0, dy=0.02, extra=False, cur="USD"):
    return {"extra": extra, "index": index, "estimates": e,
            "valuation": {"price": mcap / shares, "currency": cur, "shares": shares, "market_cap": mcap,
                          "trailing_eps": trailing, "dividend_yield": dy}}


def test_ntm_blends_by_months_left():
    w = (183 / (365.25 / 12)) / 12                     # 2026-06-30 to 2026-12-30: 183 days
    assert mm.ntm(est(10, 12), AS_OF) == pytest.approx(w * 10 + (1 - w) * 12)


def test_ntm_needs_both_years():
    assert mm.ntm({"fy1": est(10, 12)["fy1"], "fy2": None}, AS_OF) is None


def test_aggregate_index_points_and_left_out():
    snap = {"as_of": AS_OF, "rows": {
        "A": row("S&P 500", est(10, 10), mcap=2000, shares=10, trailing=8, dy=0.01, ),
        "B": row("S&P 500", est(5, 5), mcap=1000, shares=20, trailing=4, dy=0.0),
        "C": row("S&P 400", est(1, 1)),                               # not in the S&P 500
        "D": row("S&P 500", None),                                    # no estimates: out of the NTM, in the trailing
        "E": row("S&P 500", est(3, 3, cur="EUR"), cur="USD"),         # EPS in another currency
        "X": row("S&P 500", est(1, 1), extra=True)}}                  # an extra, never a member
    a = mm.aggregate(snap, level=5000.0)
    pe = (2000 + 1000) / (10 * 10 + 5 * 20)                           # Σ mcap ÷ Σ NTM earnings = 15x
    assert a["pe_ntm"] == pytest.approx(pe) and a["ntm_eps"] == pytest.approx(5000 / pe)
    pe_tr = (2000 + 1000 + 1000) / (8 * 10 + 4 * 20 + 8 * 10)          # D has trailing EPS
    assert a["pe_trailing"] == pytest.approx(pe_tr)
    assert a["coverage"] == pytest.approx(3000 / 4000)                 # A, B of A, B, D
    assert a["div_yield"] == pytest.approx((2000 * 0.01 + 0 + 1000 * 0.02) / 4000)
    assert a["left_out"] == {"no_valuation": [], "not_usd": ["E"], "no_ntm": ["D"], "no_trailing": []}
    assert a["members"] == 4                                          # A, B, D, E: not C (S&P 400), not X (an extra)


def test_revisions_on_the_same_names():
    snap = {"as_of": AS_OF, "rows": {
        "A": row("S&P 500", est(11, 11, d30=10, d90=10, up=5, down=1)),
        "B": row("S&P 500", est(10, 10, d30=10, d90=10, up=0, down=3))}}
    a = mm.aggregate(snap, level=1000.0)
    assert a["chg30"] == pytest.approx((11 * 10 + 10 * 10) / (10 * 10 + 10 * 10) - 1)
    assert (a["up"], a["down"], a["breadth"]) == (1, 1, 0.0)


def test_old_snapshot_without_dividend_field_is_unknown_not_zero():
    r = row("S&P 500", est(10, 10))
    del r["valuation"]["dividend_yield"]
    assert mm.aggregate({"as_of": AS_OF, "rows": {"A": r}}, 100.0)["div_yield"] is None


def test_close_on_or_before():
    s = {"dates": ["2026-11-26", "2026-11-28"], "close": [1.0, 2.0]}
    assert mm.close_on_or_before(s, "2026-11-27") == ("2026-11-26", 1.0)
    assert mm.close_on_or_before(s, "2026-11-01") is None
