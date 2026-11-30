"""The implied WACC is only as honest as the DCF under it: these pin the course workbook's mechanics (the numbers
the prototype got from the course file on 2026-11-30), the grid, the interpolation the Excel formula mirrors, and
the reads. Q7: the book's median company reads 14.9x at 8%, and that is kept, not tuned."""
import pytest

import dcfmath as d


def test_median_company_at_8pct_is_14_9x_not_tuned():
    assert d.pe_at(d.MEDIAN, 0.08) == pytest.approx(14.8958, rel=1e-4)


def test_course_defaults_at_8pct():
    c = d.course(d.COURSE)
    assert c["pe"] == pytest.approx(17.0502, rel=1e-4)
    assert c["tv"] / c["ev"] == pytest.approx(0.2080, rel=1e-3)
    assert sum(c["split"]) == pytest.approx(1.0)


def test_grid_spans_4_to_14_pct_and_falls():
    g = d.grid(d.MEDIAN)
    assert [x[0] for x in g][:2] == [0.04, 0.0425] and g[-1][0] == 0.14 and len(g) == 41
    assert all(a[2] > b[2] for a, b in zip(g, g[1:])), "P/E must fall as WACC rises (the MATCH -1 formula needs it)"


def test_implied_wacc_inverts_the_grid():
    g = d.grid(d.MEDIAN)
    w, flag = d.implied(d.pe_at(d.MEDIAN, 0.09), g)
    assert w == pytest.approx(0.09, abs=1e-9) and flag == "in grid"
    w, _ = d.implied(16.5, g)
    assert 0.074 < w < 0.078                          # a 16.5x market reads about 7.6% on this company (Q7)
    assert d.implied(1000.0, g) == (0.04, "below grid") and d.implied(1.0, g) == (0.14, "above grid")


@pytest.mark.parametrize("pe,erp,want", [
    (23.0, 0.025, "euphoria"), (12.0, 0.07, "fear"), (16.0, 0.045, "normal"),
    (23.0, 0.045, "mixed: P/E says euphoria, ERP says normal")])
def test_regime(pe, erp, want):
    b = d.BANDS
    assert d.regime(d.read_pe(pe, b), d.read_erp(erp, b)) == want
