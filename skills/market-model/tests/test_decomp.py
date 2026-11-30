"""The Earnings vs Multiple tab must say what FE's sheet said: these pin FE's definitions on a tiny hand-worked
series, and (when the user points FE_WORKBOOK at their FE file) reproduce FE's own published figures."""
import math
import os

import pytest

import decomp

ROWS = [  # base, then three full years and a YTD row
    {"year": 2000, "price": 100.0, "ntm": 5.0},
    {"year": 2001, "price": 110.0, "ntm": 5.5},       # EPS +10%, P/E flat: all earnings
    {"year": 2002, "price": 99.0, "ntm": 5.5},        # EPS flat, P/E -10%: all multiple
    {"year": 2003, "price": 104.0, "ntm": 6.05},      # EPS +10%, P/E down: offsetting
    {"year": "2004 YTD", "price": 105.0, "ntm": 6.1},
]


def test_per_year_definitions():
    d = decomp.derive(ROWS, threshold=0.05)
    assert d[1]["dlm"] == pytest.approx(0.0, abs=1e-12) and d[1]["larger"] == "Earnings"
    assert d[2]["share"] == pytest.approx(1.0) and d[2]["larger"] == "Multiple"
    assert d[3]["direction"] == "Offsetting" and d[3]["offset"] == 1
    assert d[3]["share"] == pytest.approx(d[3]["dlm"] / d[3]["dlp"])   # +5.05% clears the 5% small-move line
    assert decomp.derive(ROWS, threshold=0.06)[3]["share"] == "n.m."  # under a 6% line it is n.m.
    assert d[2]["dlp"] == pytest.approx(d[2]["dle"] + d[2]["dlm"])
    assert d[3]["cross"] == pytest.approx(d[3]["eps_pct"] * d[3]["pe_pct"])


def test_summary_by_period():
    d = decomp.derive(ROWS, threshold=0.05)
    s = decomp.summary(ROWS, d, 2001, 2003)
    assert s["years"] == 3                             # the YTD row is never in a period
    assert s["price_cagr"] == pytest.approx((104 / 100) ** (1 / 3) - 1)
    assert s["cum_p"] == pytest.approx(math.log(104 / 100))
    assert s["share_cum"] == pytest.approx(s["cum_m"] / s["cum_p"])
    assert s["larger"] == 1 and s["offset"] == 1


@pytest.mark.skipif(not os.environ.get("FE_WORKBOOK"), reason="set FE_WORKBOOK to the user's FE file to run")
def test_reproduces_fe():
    import seed
    fe = seed.read_fe(os.environ["FE_WORKBOOK"])
    rows = fe["years"]
    d = decomp.derive(rows, threshold=0.05)
    by = {r["year"]: x for r, x in zip(rows, d)}
    assert by[2002]["gross"] == pytest.approx(0.9362, abs=5e-4)           # the book: 2002, 94%
    s = decomp.summary(rows, d, 1992, 2025)
    assert (s["larger"], s["offset"]) == (19, 13)                        # 19 of 34 years; 13 offsetting
    assert 1 - s["share_cum"] == pytest.approx(0.8806, abs=5e-4)        # 88% from earnings
