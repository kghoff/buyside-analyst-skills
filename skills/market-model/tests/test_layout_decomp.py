"""Every formula on the tab carries Python's value (verify proves Excel agrees), the inputs a user typed survive, and
the period ends follow the last full year."""
import re

import pytest

import decomp
import layout_decomp as LD
from tabkit import W
from xlsx import colnum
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
    assert r["last_full"] == 2025 and r["last"] == 35 + 35
    der = decomp.derive(rows(), 0.05)
    assert w.expected[f"H{35}"] == pytest.approx(der[0]["pe"])
    assert w.expected["O42"] == pytest.approx(der[7]["dlm"])
    s = decomp.summary(rows(), der, 2011, 2025)
    assert w.expected["C23"] == pytest.approx(s["share_cum"]) and w.expected["C14"] == s["years"]
    assert "MAX($A$36:$A$70)" in w.sh.cells[(10, 4)][1]     # D10's "latest" end, re-pointed at this run's rows
    assert len(r["charts"]) == 3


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
    a0 = 70 + 3
    assert w.kinds[f"A{a0 + 3}"] == "formula" and w.kinds[f"B{a0 + 3}"] == "formula" and w.expected[f"B{a0 + 3}"] == 1992


def _style(w, ref):
    """The style fields (FIELDS) of a written cell, by name."""
    from tabkit import FIELDS
    m = re.match(r"([A-Z]+)(\d+)$", ref)
    return dict(zip(FIELDS, w.key[w.sh.cells[(int(m.group(2)), colnum(m.group(1)))][2]]))


def test_summary_rows_follow_the_users_layout_of_2026_11_30():
    """The user re-laid the SUMMARY block by hand: cumulative and year-by-year measures under their own bold
    sub-headings, the cumulative log changes shown as whole percents. A rebuild must give the same rows, or every
    rerun would undo the user's work (and their eye would look for a measure in the wrong row)."""
    w = W(fresh_styles())
    LD.lay(w, rows(), LD.resolve_inputs({}))
    labels = {r: w.col_a.get(f"A{r}") for r in range(14, 31)}
    assert labels[19] == "Cumulative, point-to-point" and labels[24] == "Year-by-Year"
    assert [labels[r] for r in (20, 21, 22, 23)] == ["Price change", "from earnings", "from multiple",
                                                     "Multiple share of the cumulative price change"]
    assert labels[25] == "Median yearly multiple share of the move" and labels[30].startswith("Years earnings")
    assert _style(w, "A19")["b"] and _style(w, "A24")["b"] and "B19" not in w.kinds and "B24" not in w.kinds
    assert all(_style(w, f"A{r}")["align"] == ("left", 1) for r in (20, 21, 22, 23))
    assert [w.fmt[f"B{r}"] for r in (20, 21, 22)] == ["0%"] * 3
    der = decomp.derive(rows(), 0.05)
    s = decomp.summary(rows(), der, 1992, 2010)
    assert w.sh.cells[(23, 2)][1] == "B22/B20" and w.expected["B23"] == pytest.approx(s["share_cum"])
    assert "B22*B20/B14" in w.sh.cells[(27, 2)][1] and "B20^2/B14" in w.sh.cells[(27, 2)][1]
    assert w.expected["B27"] == pytest.approx(s["var_share"]) and w.sh.cells[(29, 2)][1] == "B28/B14"


def test_header_rows_borders_heights_widths_and_view():
    w = W(fresh_styles())
    r = LD.lay(w, rows(), LD.resolve_inputs({}))
    bottom = (None, None, None, "thin")
    for ref in ("A7", "D7", "A13", "B13", "D13"):
        assert _style(w, ref)["b"] and _style(w, ref)["border"] == bottom, ref
    assert _style(w, "A7")["wrap"] and _style(w, "A7")["align"] is None     # wrap alone writes left / center
    assert w.col_a["A33"] == "ANNUAL DECOMPOSITION" and w.col_a["A34"] == "Year"
    assert all(_style(w, f"{c}34")["align"] == "center" and _style(w, f"{c}34")["border"] == bottom
               for c in ("A", "G", "AG"))
    assert _style(w, "A35")["align"] == ("left", 0) and _style(w, "A69")["align"] == ("left", 0)
    assert _style(w, f"A{r['last']}")["align"] is None                   # the YTD label: text, left already
    ytd = r["last"]
    assert all(_style(w, f"{c}{ytd}")["border"] == (None, None, "dotted", None) for c in ("A", "M", "AG"))
    assert _style(w, "A69")["border"] is None
    a0 = r["last"] + 3
    for row in (a0 + 2, a0 + 3, a0 + 5, a0 + 8, a0 + 11):
        assert all(_style(w, f"{c}{row}")["fill"] == "FFD9D9D9" for c in "GHI"), row
        assert _style(w, f"F{row}")["fill"] is None and _style(w, f"J{row}")["fill"] is None
    for row in (a0 + 2, a0 + 8):
        assert all(_style(w, f"{c}{row}")["border"] == bottom for c in "AGJ") and f"K{row}" not in w.kinds
    assert w.sh.heights == {1: 19, 34: 64, a0 + 2: 32, a0 + 8: 32}
    assert w.sh.widths == {1: 36, 2: 11, 3: 10, 4: 10, 5: 11, 6: 9, 7: 11.33, 28: 13.33, 32: 7.66}
    assert w.sh.freeze is None and w.sh.zoom == 125


def test_three_charts_where_the_user_put_them():
    """The user deleted the rolling 10-year share chart and placed the other three; (xml, col, row, ncols, nrows)."""
    r = LD.lay(W(fresh_styles()), rows(), LD.resolve_inputs({}))
    got = {re.search(r"<a:t>([^<]*)</a:t>", x).group(1)[:20]: pos for x, *pos in r["charts"]}
    assert got == {"Share of each year's": [5, 9, 10, 18], "S&amp;P 500 yearly p": [14, 9, 10, 18],
                   "Cumulative since 199": [24, 6, 10, 22]}
    assert not any("Rolling" in x for x, *_ in r["charts"])
