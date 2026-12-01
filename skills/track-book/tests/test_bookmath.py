"""The book's formulas, worked by hand. layout.py writes the same math as Excel formulas and verify compares them,
so a mistake here would pass verify and mislead every row: each test pins a number from the book or a hand calc."""
import pytest

import bookmath as bm


def test_irr_is_the_books_three_year_formula():
    # R-213: a $10 stock to $20 in three years is a 26.0% IRR (Valuation › The Three-Year Double)
    assert bm.irr(10, 20) == pytest.approx(0.259921, rel=1e-5)
    assert bm.irr(None, 20) is None and bm.irr(10, None) is None and bm.irr(0, 20) is None


def test_long_reward_risk_matches_the_books_ladder_example():
    # Owning › Tactical and Adaptive Risk/Reward: target $134.08, risk $67.20; at $100: +34.1% / -32.8% / 1.0x
    up, down, rr = bm.reward_risk(100, 134.08, 67.20)
    assert (round(up, 3), round(down, 3), round(rr, 2)) == (0.341, 0.328, 1.04)


def test_short_reward_is_the_fall_and_risk_the_rally():
    up, down, rr = bm.reward_risk(30, 21, 37.5, short=True)
    assert (up, down) == pytest.approx((0.30, 0.25)) and rr == pytest.approx(1.2)


def test_max_size_is_the_risk_budget_over_the_risk_case():
    # R-293 / Owning › VaR Position Sizing: a 20% risk case -> 10%, 30% -> 6.7%, 50% -> 4.0%
    assert [round(bm.max_size(r), 3) for r in (0.20, 0.30, 0.50)] == [0.10, 0.067, 0.04]
    assert bm.max_size(0.25, short=True) == pytest.approx(0.02)        # R-321: about 50 bps on a short
    assert bm.max_size(0) is None and bm.max_size(None) is None


def test_conviction_cuts_the_size_a_b_c():
    assert [bm.conviction_size(0.10, c) for c in ("A", "B", "C", "", None)] == [0.10, 0.05, 0.025, None, None]


@pytest.mark.parametrize("price,want", [(50, "no-brainer"), (60, "buy"), (75, "hold"), (90, "trim"), (None, "")])
def test_rung_reads_the_thesis_levels(price, want):
    assert bm.rung(price, buy=64.41, no_brainer=50.66, trim=85.28) == want


def test_rung_with_missing_levels_is_hold_not_a_guess():
    assert bm.rung(70, None, None, None) == "hold"


def test_stale_on_a_ten_percent_move_or_ninety_days():
    # P-11: measured from the price at the call (the newest thesis version), not SUM's price
    assert bm.stale(price=100, call_price=89, old=False) is True      # moved 12.4%
    assert bm.stale(price=100, call_price=95, old=False) is False
    assert bm.stale(price=100, call_price=95, old=True) is True
    assert bm.stale(price=None, call_price=95, old=False) is False


@pytest.mark.parametrize("price", [110, 90, 55.0 / 50 * 100])
def test_exactly_a_ten_percent_move_is_not_stale(price):
    # "more than 10%": 110 / 100 - 1 is 0.10000000000000009 in floating point and must not tip the flag
    assert bm.stale(price=price, call_price=100, old=False) is False


def test_a_long_whose_risk_price_is_above_the_price_has_no_rr_and_no_size():
    # the risk case is already behind the stock: a negative risk would give a negative R/R and a negative size
    up, down, rr = bm.reward_risk(60, 75, 70)
    assert down < 0 and rr is None and bm.max_size(down) is None
