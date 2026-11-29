# skills/model-earnings-before/tests/test_dispersion.py
"""R-150 / R-160: consensus is an average of a distribution, and where the guide sits in that distribution says
whether the Street believes it. The agent has no shell, so code must put the spread (low, high, count, range, an
implied sigma, and the true sigma of the broker reports when there are enough) and the current guide's position into
context.md and onto the tab. Every number is read by label (a moved row still reads right), stale broker reports are
not today's Street, a single estimate has no spread, and a guide is never invented."""
import json
import os
import shutil

import openpyxl
import pytest

import build
import checks
import earnmath as em
import guide
import links
from conftest import RESEARCH

KEYS = ("eps_q", "eps_fy", "rev_q", "rev_fy")


@pytest.fixture(scope="module")
def cons(fixture_model):
    wb = openpyxl.load_workbook(fixture_model, read_only=True, data_only=True)
    return checks.grid(wb["Consensus"])


def test_links_read_low_high_count_and_fresh_broker_estimates_by_label(cons):
    d = links.dispersion(cons)
    assert set(d) == set(KEYS)                                 # the quarter and this fiscal year, EPS and revenue
    e = d["eps_q"]
    assert e["mean"] == {"ref": "Consensus!$J$10", "value": 0.62}
    assert e["high"] == {"ref": "Consensus!$J$11", "value": 0.70}
    assert e["low"] == {"ref": "Consensus!$J$12", "value": 0.55}
    assert e["n"] == {"ref": "Consensus!$J$13", "value": 12}
    assert e["head"] == "EPS Q4 26"
    assert [b["firm"] for b in e["brokers"]] == ["Alpha", "Beta", "Delta"]      # Gamma's report is stale
    assert e["brokers"][0]["ref"] == "Consensus!$J$5" and e["stale"] == ["Gamma"]
    assert [b["firm"] for b in d["rev_fy"]["brokers"]] == ["Alpha", "Beta"]     # Delta typed no revenue


def test_links_follow_the_labels_when_the_columns_move(cons):
    """model-consensus may add a column: the reader follows the header text, not column J."""
    moved = {(r, c + 1 if c >= 10 else c): v for (r, c), v in cons.items()}
    d = links.dispersion(moved)
    assert d["eps_q"]["low"]["ref"] == "Consensus!$K$12" and d["eps_q"]["low"]["value"] == 0.55
    assert links.consensus(moved)["eps_fy"] == {"ref": "Consensus!$L$10", "value": 2.45}


def test_dispersion_math():
    m = em.dispersion(0.62, 0.55, 0.70, 12, [0.60, 0.64, 0.62])
    assert m["status"] == "ok"
    assert m["range"] == pytest.approx(0.15) and m["range_pct"] == pytest.approx(0.15 / 0.62)
    assert m["sigma"] == pytest.approx(0.0375) and m["sigma_pct"] == pytest.approx(0.0375 / 0.62)
    assert m["broker_sigma"] == pytest.approx(0.02) and m["broker_n"] == 3        # sample standard deviation
    two = em.dispersion(540.0, 525.0, 560.0, 11, [535.0, 545.0])
    assert two["broker_sigma"] is None and two["broker_n"] == 2                  # fewer than 3: no true sigma
    one = em.dispersion(140.0, 140.0, 140.0, 1, [138.0, 142.0, 150.0])
    assert one["status"] == em.ONE_ESTIMATE and one["range"] is None and one["sigma"] is None
    assert em.dispersion(1.0, None, None, None, [])["status"] != "ok"


def test_guide_position():
    p = em.guide_position(540.0, 520.0, 535.0, 8.75)
    assert p["mid"] == pytest.approx(527.5) and p["z"] == pytest.approx(12.5 / 8.75) and p["where"] == "above"
    assert em.guide_position(0.62, 0.60, 0.66, 0.0375)["where"] == "inside"
    assert em.guide_position(500.0, 520.0, 535.0, 8.75)["where"] == "below"
    assert em.guide_position(540.0, 520.0, 535.0, None)["z"] is None


def test_current_guide_is_the_latest_said_for_this_year_and_quarter():
    g = guide.current(RESEARCH, "2026E", "Q4 26E", "2026-11-18")
    assert g["status"] == "found"
    by = {(x["key"], x["period"]): x for x in g["guides"]}
    rev = by[("revenue", "FY2026")]
    # the release's $B range on 2026-11-02 (hard beats the deck's soft one the same day), in $M; the 2026-12-01 row
    # is not said yet, the organic-basis row is another basis, 2025 is another year
    assert (rev["low"], rev["high"], rev["date"], rev["cons"]) == (520.0, 535.0, "2026-11-02", "rev_fy")
    assert rev["printed"] == (0.52, 0.535) and rev["scale"] == 1000
    eps = by[("eps", "Q4 26")]
    assert (eps["low"], eps["high"], eps["cons"]) == (0.60, 0.66, "eps_q")
    assert by[("gm", "FY2026")]["cons"] is None                     # no consensus counterpart: listed, not compared
    assert all("Operating cash flow" not in x["metric"] for x in g["guides"])   # not a guided block


def test_no_guide_is_never_invented(tmp_path):
    g = guide.current(str(tmp_path), "2026E", "Q4 26E", "2026-11-18")
    assert g["guides"] == [] and g["status"].startswith(guide.NONE)
    assert guide.current(RESEARCH, "2030E", "Q1 30E", "2026-11-18")["status"].startswith(guide.NONE)


def test_context_carries_the_spread_and_the_guide(work):
    ctx = json.load(open(os.path.join(work, "context.json")))
    d = {x["key"]: x for x in ctx["street"]["dispersion"]}
    assert d["eps_q"]["math"]["sigma"] == pytest.approx(0.0375)
    assert d["rev_q"]["math"]["status"] == em.ONE_ESTIMATE
    gs = {x["cons"]: x for x in ctx["street"]["guide"]["guides"] if x["cons"]}
    assert gs["rev_fy"]["position"]["where"] == "above"
    assert gs["rev_fy"]["position"]["z"] == pytest.approx(12.5 / 8.75)
    md = open(os.path.join(work, "context.md")).read()
    for s in ("implied σ (range ÷ 4), approximate", "σ from broker reports (3)", "n/a: one estimate",
              "Consensus!$J$12", "Filings Research/_work/readers", "above the guided range"):
        assert s in md, s


def test_context_says_no_current_guide_found(fixture_model, tmp_path):
    import context
    import make_fixture
    from conftest import FPLAN, TODAY
    res = tmp_path / "research"
    shutil.copytree(RESEARCH, res, ignore=shutil.ignore_patterns("Filings Research"))
    w = tmp_path / "w"
    w.mkdir()
    (w / "earnings.json").write_text(json.dumps(make_fixture.EARN))
    ctx = context.run(fixture_model, str(w), "TEST", values=fixture_model, research=str(res), forecast_plan=FPLAN,
                      today=TODAY)
    assert ctx["street"]["guide"]["guides"] == []
    assert "no current guide found" in (w / "context.md").read_text()


def _find(ws, label):
    return next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 1).value == label)


def test_tab_shows_the_spread_and_where_the_guide_sits(model, work, tmp_path):
    out = str(tmp_path / "out.xlsx")
    build.build(model, work, "TEST", out, variance="consensus")
    ws = openpyxl.load_workbook(out)["Earnings"]
    lay = json.load(open(os.path.join(work, "layout.json")))["expected"]
    r = _find(ws, "Street dispersion: EPS Q4 26")
    head = [ws.cell(r - 1, c).value for c in range(1, 11)]
    assert "Implied σ (range ÷ 4), approximate" in head and "σ from broker reports (n)" in head
    assert ws.cell(r, 3).value == "=Consensus!$J$12" and ws.cell(r, 3).font.color.rgb == "FF008000"   # green link
    assert ws.cell(r, 6).font.color.rgb == "FF000000"                                                 # black formula
    assert lay[f"F{r}"] == pytest.approx(0.15) and lay[f"H{r}"] == pytest.approx(0.0375)
    assert lay[f"J{r}"] == pytest.approx(0.02) and "STDEV(" in ws.cell(r, 10).value
    assert "Consensus!$J$7" not in ws.cell(r, 10).value                                               # stale Gamma
    one = _find(ws, "Street dispersion: Rev Q4 26 ($M)")
    assert lay[f"F{one}"] == em.ONE_ESTIMATE
    g = _find(ws, "Current guide: Revenue ($M) FY2026")
    assert ws.cell(g, 2).font.color.rgb == "FF0000FF" and "0.52" in str(ws.cell(g, 2).value)         # as printed, x1000
    assert lay[f"D{g}"] == pytest.approx(527.5) and lay[f"F{g}"] == pytest.approx(12.5 / 8.75)
    assert lay[f"G{g}"] == "above"
