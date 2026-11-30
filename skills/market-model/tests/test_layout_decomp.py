"""Every formula on the tab carries Python's value (verify proves Excel agrees), the inputs a user typed survive, and
the period ends follow the last full year."""
import pytest

import decomp
import layout_decomp as LD
from tabkit import W
from test_book import fresh_styles


def rows(n=36):
    out, p, e = [], 400.0, 25.0
    for i in range(n):
        y = 1991 + i
        out.append({"year": y, "date": f"{y}-12-31", "price": p, "ntm": e, "trailing": e * 0.8, "tnx": 0.05,
                    "source": "FE: FactSet", "notes": {"price": "n", "ntm": "n", "trailing": "n", "tnx": "n"}})
        p, e = p * (1.08 if i % 3 else 0.9), e * 1.06
    out[-1]["year"] = f"{out[-1]['year']} YTD"
    return out


def test_formulas_have_python_values_and_periods_follow_the_last_year():
    w = W(fresh_styles())
    r = LD.lay(w, rows(), LD.resolve_inputs({}))
    assert r["last_full"] == 2025 and r["last"] == 33 + 35
    der = decomp.derive(rows(), 0.05)
    assert w.expected[f"H{33}"] == pytest.approx(der[0]["pe"])
    assert w.expected["O40"] == pytest.approx(der[7]["dlm"])
    s = decomp.summary(rows(), der, 2011, 2025)
    assert w.expected["C22"] == pytest.approx(s["share_cum"]) and w.expected["C14"] == s["years"]
    assert "MAX($A$34:$A$68)" in w.sh.cells[(10, 4)][1]     # D10's "latest" end, re-pointed at this run's rows
    assert len(r["charts"]) == 4


def test_every_formula_has_an_expected_value_and_the_checks_pass():
    w = W(fresh_styles())
    LD.lay(w, rows(), LD.resolve_inputs({}))
    formulas = [ref for ref, k in w.kinds.items() if k == "formula"]
    assert formulas and all(ref in w.expected for ref in formulas)
    checks = [v for v in w.expected.values() if v in ("OK", "CHECK")]
    assert checks and set(checks) == {"OK"}


def test_user_periods_survive():
    got = LD.resolve_inputs({"threshold": 0.03, "periods": [("Mine", 2000, 2009), ("2011-latest", 2011, "latest"),
                                                             ("1992-latest", 1992, "latest")]})
    assert got["threshold"] == 0.03 and got["periods"][0] == ("Mine", 2000, 2009)


def test_a_period_outside_the_history_stops_with_its_cell():
    w = W(fresh_styles())
    with pytest.raises(SystemExit, match="C8"):
        LD.lay(w, rows(), LD.resolve_inputs({"periods": [("Too early", 1980, 2000)]}))


def test_a_one_year_period_stops():
    w = W(fresh_styles())
    with pytest.raises(SystemExit, match="C8"):
        LD.lay(w, rows(), LD.resolve_inputs({"periods": [("One", 2000, 2000)]}))


def test_blank_label_stays_blank_and_same_tab_refs_are_formulas():
    w = W(fresh_styles())
    LD.lay(w, rows(), LD.resolve_inputs({"periods": [(None, 1992, 2010)]}))
    assert w.sh.cells[(8, 2)][1] == ""
    assert w.kinds["B13"] == "formula" and w.expected["B13"] == ""
    assert w.kinds["C13"] == "formula" and w.expected["C13"] == "2011-latest"
    a0 = 68 + 3
    assert w.kinds[f"A{a0 + 3}"] == "formula" and w.kinds[f"B{a0 + 3}"] == "formula" and w.expected[f"B{a0 + 3}"] == 1992
