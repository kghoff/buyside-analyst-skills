"""The gauge must read the same numbers Python reads: the implied WACC formula against dcfmath.implied, the reads and
the regime, the percentile, the algorithm, and the median company's grid."""
import pytest

import dcfmath
import layout_decomp as LD
import layout_market as LM
from tabkit import W
from test_book import fresh_styles
from test_layout_decomp import rows as year_rows

MONTHLY = [{"date": "2026-11-30", "basis": "own, bottom-up (Yahoo)", "level": 6900.0, "ntm": 310.0, "trailing": 250.0,
            "tnx": 0.042, "dy": 0.013, "chg30": 0.01, "chg90": 0.02, "breadth": 0.12, "coverage": 0.995, "up": 210,
            "down": 150}]
FE_POINT = {"date": "2026-11-17", "ntm": 414.0, "note": "FE file, S&P DECOMP!AD69"}


def lay(monthly=None):
    st = fresh_styles()
    wd = W(st)
    dec = LD.lay(wd, year_rows(), LD.resolve_inputs({}))
    wm = W(st)
    return wm, LM.lay(wm, monthly or MONTHLY, dec, LM.resolve_inputs({}), FE_POINT)


def test_now_reads_match_python():
    w, r = lay()
    now = r["now"]
    pe = 6900 / 310
    assert now["pe_ntm"] == pytest.approx(pe)
    wacc, flag = dcfmath.implied(pe, dcfmath.grid(dcfmath.MEDIAN))
    assert now["implied_wacc"] == pytest.approx(wacc) and now["wacc_flag"] == flag
    assert now["erp"] == pytest.approx(wacc - 0.042)
    b = dcfmath.BANDS
    assert now["regime"] == dcfmath.regime(dcfmath.read_pe(pe, b), dcfmath.read_erp(wacc - 0.042, b))
    last = r["last"]
    assert w.expected[f"J{last}"] == pytest.approx(wacc) and w.expected[f"O{last}"] == now["regime"]
    assert len(r["charts"]) == 7


def test_percentile_counts_history_below_today():
    w, r = lay()
    pes = [6900 / 310] + [x["price"] / x["ntm"] for x in year_rows() if isinstance(x["year"], int)]
    want = sum(1 for x in pes if x < 6900 / 310) / (len(pes) - 1)
    assert r["now"]["percentile"] == pytest.approx(want)


def test_grid_and_median_company_match_dcfmath():
    w, _ = lay()
    g = dcfmath.grid(dcfmath.MEDIAN)
    assert w.expected[f"C{LM.R_GRID0}"] == pytest.approx(g[0][2])
    assert w.expected[f"C{LM.R_GRID0 + 16}"] == pytest.approx(dcfmath.pe_at(dcfmath.MEDIAN, 0.08))


def test_every_formula_has_an_expected_value():
    w, _ = lay()
    formulas = [ref for ref, k in w.kinds.items() if k == "formula" and w.fmt[ref] != "yyyy-mm-dd"]   # dates: openpyxl
    assert len(formulas) > 500 and all(ref in w.expected for ref in formulas)                       # reads datetimes


def test_calibration_note_says_the_q7_numbers():
    w, _ = lay()
    text = w.sh.cells[(LM.R_NOTE, 1)][1]
    assert "14.9x at an 8% WACC" in text and "16.5x" in text
    assert f"{dcfmath.implied(16.5, dcfmath.grid(dcfmath.MEDIAN))[0]:.1%}" in text   # worked out, never typed


def test_caller_rows_are_not_changed():
    m = [dict(x) for x in MONTHLY]
    lay(m)
    assert m == MONTHLY


def test_inputs_a_user_typed_survive():
    got = LM.resolve_inputs({"pe_fear": 13.0})
    assert got["pe_fear"] == 13.0 and got["roic"] == 0.15


def test_ntm_pe_row_is_pinned():
    """Market DCF links Market!B9 once and is never rewritten: NOW's NTM P/E row must stay row 9."""
    assert LM.NOW_ROW["NTM P/E"] == 9


def test_a_grid_that_does_not_fall_stops_naming_the_inputs():
    st = fresh_styles()
    dec = LD.lay(W(st), year_rows(), LD.resolve_inputs({}))
    with pytest.raises(SystemExit, match="Median company: revenue growth"):
        LM.lay(W(st), MONTHLY, dec, LM.resolve_inputs({"g": 0.11}), FE_POINT)


def test_live_grid_check_beside_the_grid_and_in_now():
    w, _ = lay()
    ref = f"E{LM.R_GRID0}"
    f = w.sh.cells[(LM.R_GRID0, 5)][1]
    assert "SUMPRODUCT" in f and "<=0" in f and w.expected[ref] == "OK"
    r = LM.NOW_ROW["Grid check"]
    assert w.sh.cells[(r, 2)][1] == f"$E${LM.R_GRID0}" and w.kinds[f"B{r}"] == "formula"
    assert w.expected[f"B{r}"] == "OK"


def test_same_tab_references_are_black_formulas():
    w, _ = lay()
    assert w.kinds[f"B{LM.NOW_ROW['NTM P/E']}"] == "formula"
    assert w.kinds[f"C{LM.R_SPLICE + 3}"] == "formula"


def test_calibration_note_names_changed_inputs():
    st = fresh_styles()
    dec = LD.lay(W(st), year_rows(), LD.resolve_inputs({}))
    w = W(st)
    LM.lay(w, MONTHLY, dec, LM.resolve_inputs({"roic": 0.20}), FE_POINT)
    text = w.sh.cells[(LM.R_NOTE, 1)][1]
    assert "your inputs (changed from the book's)" in text and "kept as they are" not in text
    w0, _ = lay()
    assert "kept as they are" in w0.sh.cells[(LM.R_NOTE, 1)][1]


def test_a_month_without_trailing_eps_shows_na():
    m = [{**MONTHLY[0], "trailing": None}]
    w, r = lay(m)
    last = r["last"]
    assert w.sh.cells[(last, 7)][1] == "n/a"                                 # G: trailing P/E
    for label in ("Trailing EPS (index points)", "Trailing P/E", "NTM EPS growth (NTM ÷ trailing − 1, the Street's)",
                  "Market proxy return (growth + dividend)"):
        assert w.sh.cells[(LM.NOW_ROW[label], 2)][1] == "n/a", label
    assert r["now"]["ntm_growth"] is None and r["now"]["proxy_return"] is None


def test_a_year_without_its_10_year_stops():
    rows = year_rows()
    rows[5]["tnx"] = None
    st = fresh_styles()
    dec = LD.lay(W(st), rows, LD.resolve_inputs({}))
    with pytest.raises(SystemExit, match="10-year"):
        LM.lay(W(st), MONTHLY, dec, LM.resolve_inputs({}), FE_POINT)


def test_revisions_chart_axis_follows_the_row_count():
    _, r = lay()
    c7 = r["charts"][6][0]
    assert "<c:dateAx>" not in c7 and 'formatCode="mmm yyyy"' in c7     # one month: a category axis, so the dot shows
    assert '<c:auto val="0"/>' in c7                                     # else LibreOffice labels it "Jan 2026"
    two = [{**MONTHLY[0], "date": "2026-10-30"}, MONTHLY[0]]
    _, r2 = lay(two)
    assert "<c:dateAx>" in r2["charts"][6][0]


def test_two_axis_date_chart_hides_a_date_axis():
    _, r = lay()
    c3 = r["charts"][2][0]
    assert c3.count("<c:dateAx>") == 2 and "<c:catAx>" not in c3
