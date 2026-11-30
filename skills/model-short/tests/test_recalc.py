# skills/model-short/tests/test_recalc.py
"""The one LibreOffice test: the tab's formulas, recalculated, give exactly what shortmath says (verdict, wedge,
risk case, sizing, every tick). If a formula and the Python drift apart, this is where it shows."""
import pytest

import build
import verify


@pytest.mark.slow
def test_recalculated_tab_matches_shortmath(model, work, tmp_path):
    out = str(tmp_path / "out.xlsx")
    build.build(model, work, "TEST", out, borrow=0.03)
    res = verify.run(out, work)
    assert res["problems"] == []


@pytest.mark.slow
def test_recalculated_link_to_the_momentum_tab_gives_shortmaths_verdict(momentum_case, tmp_path):
    """R-056 through the link: LibreOffice reads 'Momentum'!B10 into the verdict formula and lands on shortmath's
    Watchlist (confirmed group, no dated catalyst). A broken link or a formula that ignored it would show here."""
    model, w = momentum_case("confirmed")
    out = str(tmp_path / "out.xlsx")
    assert build.build(model, w, "TEST", out)["verdict_rule"] == "Watchlist"
    assert verify.run(out, w)["problems"] == []
