"""The sandbox opens on the course defaults and its formulas equal the course file's numbers (17.05x at 8%)."""
import pytest

import dcfmath
import layout_dcf as LF
from tabkit import W
from test_book import fresh_styles


def test_course_numbers():
    w = W(fresh_styles())
    r = LF.lay(w)
    c = dcfmath.course(dcfmath.COURSE)
    assert w.expected["C14"] == pytest.approx(c["pe"]) and w.expected["C4"] == pytest.approx(c["ev"])
    assert c["pe"] == pytest.approx(17.05, abs=0.005)                # the course file's P/E at an 8% WACC
    assert w.expected["AF59"] == pytest.approx(c["pct_ev"][-1])
    assert w.expected["C65"] == pytest.approx(c["split"][3])
    assert w.expected["C66"] == pytest.approx(1.0)
    assert len(r["charts"]) == 2
    assert w.kinds["D20"] == "input" and w.kinds["I8"] == "input"


def test_every_input_is_yellow_and_every_formula_has_a_value():
    w = W(fresh_styles())
    LF.lay(w)
    assert {"C5", "C6", "F7", "I8", "I9", "I10", "C19", "C23", "C27", "C34", "C40", "D20", "D24", "AF24"} <= \
        {ref for ref, k in w.kinds.items() if k == "input"}
    formulas = [ref for ref, k in w.kinds.items() if k == "formula"]
    assert formulas and all(ref in w.expected for ref in formulas)


def test_the_additions_are_the_users():
    """The course file's personal label becomes "Your additions" (no personal names in the repo)."""
    w = W(fresh_styles())
    LF.lay(w)
    assert w.sh.cells[(2, 5)][1] == "Your additions"
