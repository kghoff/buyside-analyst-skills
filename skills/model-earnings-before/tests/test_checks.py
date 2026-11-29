# skills/model-earnings-before/tests/test_checks.py
"""Section 13.5's checks find the engineered hockey stick in Q4 26E, read the right MOD cells (the formula and the
value must describe the same cells, or the tab and the note disagree), and stop in plain English when a row is
missing."""
import openpyxl
import pytest

import checks
import earnmath as em
import make_fixture as mf
from modmap import ModMap


@pytest.fixture(scope="module")
def ck(fixture_model):
    mm = ModMap(fixture_model)
    g = checks.grid(openpyxl.load_workbook(fixture_model, read_only=True, data_only=True)["MOD"])
    rows = checks.find_rows(mm)
    drivers = [{"name": "Units", "key": mf.DRIVER_KEY, "row": mm.row(mf.DRIVER_KEY)}]
    return mm, rows, checks.run(mm, g, rows, drivers)


def test_target_quarter_and_rows(ck):
    mm, rows, c = ck
    assert c["quarter"] == "Q4 26E" and c["fy"] == "2026E" and c["prev"] == "Q3 26"
    assert rows["rev"] == 3 and rows["gp"] == 4 and rows["cash"] == 9
    assert rows["fcf"] == 11            # FREE CASH FLOW's row, not NON-GAAP METRICS' "Adjusted free cash flow" (15)
    assert [m["name"] for m in c["metrics"]] == ["Revenue", "Gross profit", "Operating income", "EPS, diluted", "Units"]


def test_revenue_checks_flag_the_hockey_stick(ck):
    mm, rows, c = ck
    s = mf.series()
    rev = c["metrics"][0]["cells"]
    assert rev["yoy"]["value"] == pytest.approx(0.12)
    assert rev["yoy_prev"]["value"] == pytest.approx(0.02)
    assert rev["st2"]["value"] == pytest.approx(s["Q4 26E"]["rev"] / s["Q4 24"]["rev"] - 1)
    assert rev["st3"]["value"] == pytest.approx(s["Q4 26E"]["rev"] / s["Q4 23"]["rev"] - 1)
    assert rev["qoq_avg"]["periods"] == ["Q4 21", "Q4 22", "Q4 23", "Q4 24", "Q4 25"]
    assert rev["hockey"] == "yes"
    assert f"MOD!${mm.col('Q4 26E')}$3/MOD!${mm.col('Q4 25')}$3-1" in rev["yoy"]["formula"]
    assert c["metrics"][4]["cells"]["hockey"] == "yes"            # the driver moves with revenue


def test_margin_checks(ck):
    _, _, c = ck
    oi = c["metrics"][2]["cells"]
    assert oi["margin"]["value"] == pytest.approx(0.17)
    assert oi["margin_avg"]["value"] == pytest.approx(0.17)
    assert oi["incr"]["value"] == pytest.approx(0.17)
    assert "margin" not in c["metrics"][0]["cells"]


def test_second_half_share_and_blowup_inputs(ck):
    mm, _, c = ck
    s = mf.series()
    fy26 = sum(s[f"Q{q} 26" + ("E" if q == 4 else "")]["rev"] for q in range(1, 5))
    assert c["h2"]["share"]["value"] == pytest.approx((s["Q3 26"]["rev"] + s["Q4 26E"]["rev"]) / fy26)
    b = c["blowup"]
    assert b["margin_range"]["value"] == pytest.approx(0.02)
    assert b["ttm_ni"]["value"] == pytest.approx(sum(s[p]["ni"] for p in ("Q4 25", "Q1 26", "Q2 26", "Q3 26")))
    assert b["cash"]["value"] == 50.0
    assert c["ntm_eps"]["value"] == pytest.approx(sum(s[p]["eps"] for p in ("Q4 26E", "Q1 27E", "Q2 27E", "Q3 27E")))


def test_ntm_eps_needs_four_forecast_quarters(fixture_model, monkeypatch):
    """With three forecast quarters the SUM formula would show a partial sum as NTM EPS: both sides must be #N/A."""
    mm = ModMap(fixture_model)
    g = checks.grid(openpyxl.load_workbook(fixture_model, read_only=True, data_only=True)["MOD"])
    fq = mm.forecast_quarters()[:3]
    monkeypatch.setattr(mm, "forecast_quarters", lambda: fq)
    n = checks.run(mm, g, checks.find_rows(mm), [])["ntm_eps"]
    assert n["formula"] == "NA()" and n["value"] is None


def test_missing_required_row_stops_by_name(tmp_path):
    p = mf.build(str(tmp_path / "x.xlsx"))
    wb = openpyxl.load_workbook(p)
    wb["MOD"]["B5"] = "Something else"
    wb.save(p)
    with pytest.raises(SystemExit, match="oi"):
        checks.find_rows(ModMap(p))


def _with_tax(tmp_path, q4_rate=0.30):
    """The fixture plus the house template's Pre-Tax Income and Income Taxes rows (taxes stored negative, as
    model-historicals does: net income = pre-tax + taxes): 20% every quarter, q4_rate in the quarter reported."""
    p = mf.build(str(tmp_path / "t.xlsx"))
    wb = openpyxl.load_workbook(p)
    ws = wb["MOD"]
    ws["A17"], ws["B17"], ws["B18"] = "INCOME STATEMENT", "Pre-Tax Income", "Income Taxes"
    for c in range(4, ws.max_column + 1):
        h = ws.cell(2, c).value
        if h:
            ws.cell(17, c, 100.0)
            ws.cell(18, c, -100.0 * (q4_rate if h == "Q4 26E" else 0.20))
    wb.save(p)
    return p


def test_tax_rate_check_against_its_20_quarter_average(tmp_path):
    """Tax-driven beats don't move stocks (R-149): the preview shows the quarter's effective tax rate (-taxes ÷ pre-tax
    income) beside its average over the last 20 actual quarters, so a forecast that leans on a low rate is visible.
    Formula and value describe the same cells."""
    p = _with_tax(tmp_path)
    mm = ModMap(p)
    g = checks.grid(openpyxl.load_workbook(p, read_only=True, data_only=True)["MOD"])
    rows = checks.find_rows(mm)
    assert rows["pretax"] == 17 and rows["tax"] == 18
    t = checks.run(mm, g, rows, [])["tax"]
    assert t["rate"]["value"] == pytest.approx(0.30) and t["avg"]["value"] == pytest.approx(0.20)
    assert len(t["avg"]["periods"]) == 20 and t["avg"]["periods"][-1] == "Q3 26" and t["avg"]["periods"][0] == "Q4 21"
    q = mm.col("Q4 26E")
    assert t["rate"]["formula"] == f"IFERROR(-MOD!${q}$18/MOD!${q}$17,NA())"
    assert t["avg"]["formula"].startswith("IFERROR(AVERAGE(-MOD!$") and t["avg"]["formula"].count("/") == 20


def test_no_tax_rows_shows_not_available(ck):
    """A MOD without the tax rows still builds: the row says n/a rather than stopping the preview."""
    _, rows, c = ck
    assert "tax" not in rows and c["tax"]["rate"]["value"] is None and c["tax"]["rate"]["formula"] == "NA()"


def test_hockey_stick_test_also_runs_on_the_consensus_quarter(ck, fixture_model):
    """R-272 is about the hockey-stick guide the Street carries, not only our own forecast: the same three flags run
    on the Consensus tab's next-quarter revenue mean against MOD's history. Formula and value describe the same
    cells, and the prior-quarter columns are the ones our row uses."""
    mm, rows, c = ck
    g = checks.grid(openpyxl.load_workbook(fixture_model, read_only=True, data_only=True)["MOD"])
    cons = {"ref": "Consensus!$M$10", "value": 140.0}
    h = checks.consensus_quarter(mm, g, rows, c["quarter"], cons)
    s = mf.series()
    q, ly, ly2, pq = "Q4 26E", "Q4 25", "Q4 24", "Q3 26"
    assert h["yoy"]["value"] == pytest.approx(140.0 / s[ly]["rev"] - 1)
    assert h["st2"]["value"] == pytest.approx(140.0 / s[ly2]["rev"] - 1)
    assert h["qoq"]["value"] == pytest.approx(140.0 / s[pq]["rev"] - 1)
    ours = c["metrics"][0]["cells"]
    for k in ("yoy_prev", "st2_prev", "qoq_avg"):
        assert h[k] == ours[k]
    assert h["yoy"]["formula"] == f"IFERROR(IF(MOD!${mm.col(ly)}$3>0,Consensus!$M$10/MOD!${mm.col(ly)}$3-1,NA()),NA())"
    want = em.hockey(*(h[k]["value"] for k in ("yoy", "yoy_prev", "st2", "st2_prev", "qoq", "qoq_avg")))
    assert h["hockey"] == em.flag_text(want)
    assert checks.consensus_quarter(mm, g, rows, c["quarter"], None) is None       # no Consensus tab: no row
