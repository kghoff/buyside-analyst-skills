"""Valuation tab rows other skills and the PM read, built section by section without LibreOffice (W records each cell's
formula text and the value verify will demand after recalculation).

- R-214 / R-215: "Buy price" = the 3-year target / (1 + hurdle)^N and "No-brainer price" = target / 1.3^N. Paying the
  buy price earns exactly the hurdle; model-summary and write-pitch link these rows by label.
- R-291: the ladder's levels are set in advance at the book's R/R (trim 0.5, buy 2:1, no-brainer 3:1), not only as
  fixed +/-15% steps; "Tactical no-brainer (3:1 rung)" is the entry where blended reward / risk is exactly 3.
- R-905: every EPS label names its basis (Px Data's: GAAP or non-GAAP), so nobody prices non-GAAP EPS on a GAAP
  multiple by accident."""
import os
from types import SimpleNamespace

import pytest

import build
import valmath
from conftest import REFERENCE
from xlsx import Package, Styles

PRICE, RW, RK, HURDLE, X3, M3, N = 88.48, 100.0, 64.0, 0.20, 28.0, 4.5, 3


def _b(basis="ng"):
    st = Styles(Package(REFERENCE).text("xl/styles.xml"))
    pin = {k: {"value": v, "anchor": "house", "reason": "r"} for k, v in (("hurdle", HURDLE), ("multiple_3y.pe", X3))}
    eps = {"ntm": {"value": 2.9, "formula": "MOD!$A$1", "quarters": ["Q1 27E", "Q4 27E"]},
           "ntm1": {"value": 3.6, "formula": "MOD!$A$2", "quarters": ["Q1 28E", "Q4 28E"]},
           "y3": {"value": M3, "formula": "MOD!$A$3", "quarters": ["Q1 29E", "Q4 29E"]}}
    g = {k: {"start": 1.0, "end": 1.2, "years": 3, "start_ref": "MOD!$B$9", "end_ref": "MOD!$C$9"}
         for k in ("rev", "oi", "eps")}
    b = SimpleNamespace(w=build.W(st), ref={"price": "$B$5", "position": "$B$10", "blended_reward": "$B$40",
                                            "blended_risk": "$B$41", "hurdle": "$B$11", "nd": "$B$7", "sh": "$B$8",
                                            "ntm.pe": "$B$30", "mult_now.pe": "$B$32", "mkt_rev": "$B$12",
                                            "mkt_oi": "$B$13", "mkt_eps": "$B$14"},
                        dcf={"price": {"last": {"value": PRICE}}, "ctx": {"net_debt": -500.0, "shares": 390.0}},
                        want={"blended_reward": RW, "blended_risk": RK},
                        used={"position": "long", "hurdle": HURDLE, "multiple_3y.pe": X3, "mkt_rev": .05,
                              "mkt_oi": .06, "mkt_eps": .07},
                        pin=pin, changed={},
                        ctx={"metrics": {"eps": eps, "years3": N, "basis": basis, "growth": g}},
                        plan={"multiples": [{"kind": "pe", "role": "primary"}]}, year_of=lambda ref: "2026")
    b.w.expected["B32"] = PRICE / 2.9
    return b


def _row(b, label):
    return next(int(ref[1:]) for ref, t in b.w.col_a.items() if t == label)


def test_buy_and_no_brainer_prices_discount_the_3_year_target():
    b = _b()
    build.sec5_irr(b, 50)
    e = b.w.expected
    p3 = M3 * X3
    assert e[f"B{_row(b, 'Buy price')}"] == pytest.approx(p3 / (1 + HURDLE) ** N)
    assert e[f"B{_row(b, 'No-brainer price')}"] == pytest.approx(p3 / 1.3 ** N)
    # paying the buy price earns the hurdle exactly: the definition, not just the arithmetic
    assert valmath.irr(e[f"B{_row(b, 'Buy price')}"], p3, N) == pytest.approx(HURDLE)
    f = b.w.ftext[f"B{_row(b, 'Buy price')}"]
    assert b.ref["hurdle"] in f                           # follows the user's hurdle cell, not a typed 20%


def test_ladder_levels_are_set_at_the_books_reward_risk():
    b = _b()
    build.sec4c_ladder(b, 60)
    e = b.w.expected
    for label, k in (("Trim (0.5:1 rung)", 0.5), ("Buy (2:1 rung)", 2.0), ("Tactical no-brainer (3:1 rung)", 3.0)):
        r = _row(b, label)
        assert e[f"B{r}"] == pytest.approx((RW + k * RK) / (1 + k))
        assert e[f"E{r}"] == pytest.approx(k)             # verify demands R/R = k at that entry after recalculation
    assert sum(1 for t in b.w.col_a.values() if t in [lab for lab, _ in valmath.LEVELS]) == 3


def test_eps_labels_name_the_basis():
    for basis, word in (("ng", "non-GAAP"), ("gaap", "GAAP")):
        b = _b(basis)
        r = build.sec2_growth(b, 20)
        build.sec5_irr(b, r + 30)
        eps = [t for t in b.w.col_a.values() if "EPS" in t and t != build.LABEL.get("risk_metric.pe")]
        assert eps and all(word in t for t in eps), eps
        if basis == "gaap":
            assert not any("non-GAAP" in t for t in eps)
