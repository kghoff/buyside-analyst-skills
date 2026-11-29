# skills/model-earnings-before/tests/test_context.py
"""context.json is the single source build.py, plan.py and note.py read. It must say whether the report date came
from Yahoo or was estimated (an implied move only means something with the print still ahead), carry code's own
answers (set-up row, blow-up flags) so the agent can't restate them, freeze the forecast per MOD row, and stop with
the skill to run when a required tab is missing."""
import json
import os

import openpyxl
import pytest

import context
import earnmath as em
import make_fixture as mf
from conftest import FPLAN, RESEARCH, TODAY


def _ctx(work):
    return json.load(open(os.path.join(work, "context.json")))


def test_quarter_date_and_code_answers(work):
    c = _ctx(work)
    assert c["quarter"] == "Q4 26E" and c["fy"] == "2026E"
    assert c["report_date"] == {"value": "2027-02-01", "estimated": True,
                                "source": "estimated: last year's release (2026-02-02, 'Px Events'!$B$11) + 52 weeks"}
    assert c["days_to_print"] == 75
    assert c["yahoo"]["implied_move"] is None
    assert c["price"]["value"] == 51.0
    assert c["code"]["blowups"] == {"margins": False, "peak_pe": True, "cash": False}
    assert c["code"]["setup"]["value_perf"] == em.setup_code(0.85, c["rates"]["rel"]["value"])
    assert c["last_print"] == "2026-11-02"                    # the reaction day: where the price moved
    assert c["last_release"] == "2026-10-30"                  # released after the close the trading day before
    # the reading list starts on the release day, so the print's own release (dated the day before the reaction)
    # is on it
    assert [d["date"] for d in c["new_docs"]] == ["2026-10-30", "2026-11-02", "2026-11-10", "2026-11-12"]
    assert [m["name"] for m in c["checks"]["metrics"]][-1] == "Units"
    assert c["mod"]["periods"] == {"q": "Q4 26E", "q_ly": "Q4 25", "fy": "2026E", "fy_ly": "2025", "fy1": "2027E"}
    assert c["mod"]["vals"]["3"]["q"] == pytest.approx(mf.series()["Q4 26E"]["rev"])
    assert c["mod"]["drivers"] == [{"name": "Units", "row": 13}]
    assert not any("already reported" in x for x in c["warnings"])


def test_warns_when_the_first_forecast_quarter_was_already_reported(tmp_path):
    """Px Events lists Q4 26's full-results release but MOD still forecasts Q4 26E: the preview would be of a print
    that already happened, so the user must enter the actuals first."""
    p = mf.build(str(tmp_path / "x.xlsx"))
    wb = openpyxl.load_workbook(p)
    ws = wb["Px Events"]
    r = ws.max_row + 1
    ws.cell(r, 1, "Q4 26")
    ws.cell(r, 2, mf.dt.date(2026, 11, 16))
    wb.save(p)
    w = tmp_path / "w"
    w.mkdir()
    (w / "earnings.json").write_text(json.dumps(mf.EARN))
    c = context.run(p, str(w), "TEST", values=p, research=RESEARCH, forecast_plan=FPLAN, today=TODAY)
    assert ("MOD's first forecast quarter, Q4 26E, was already reported on 2026-11-16: enter its actuals "
            "in MOD before previewing the next print") in c["warnings"]


def test_rerun_reads_the_users_thresholds_from_the_tab(model, work, tmp_path):
    """On a rerun the user may have changed band 8 (the rule's thresholds). The agent's stance is checked against
    code's answers and the rule, so both must use the user's thresholds, not the house defaults; text is ignored."""
    import build
    out = str(tmp_path / "out.xlsx")
    build.build(model, work, "TEST", out, variance="earnings")
    wb = openpyxl.load_workbook(out)                   # a test copy, standing in for the recalculated values copy
    ws = wb[build.TAB]
    rows = {ws.cell(r, 1).value: r for r in range(1, ws.max_row + 1)}
    ws.cell(rows[em.HOUSE_LABEL["pe_peak"]], 2).value = 0.95
    ws.cell(rows[em.HOUSE_LABEL["rel_perf"]], 2).value = "five percent"
    vals = str(tmp_path / "values.xlsx")
    wb.save(vals)
    w = tmp_path / "w2"
    w.mkdir()
    (w / "earnings.json").write_text(json.dumps(mf.EARN))
    c = context.run(out, str(w), "TEST", values=vals, research=RESEARCH, forecast_plan=FPLAN, today=TODAY)
    assert c["house"]["pe_peak"] == 0.95 and c["house"]["rel_perf"] == em.HOUSE["rel_perf"]
    assert c["code"]["blowups"]["peak_pe"] is False             # P/E percentile 0.85 is below the user's 0.95
    assert "pe_peak" in open(os.path.join(str(w), "context.md")).read().split("## House thresholds")[0]


def test_frozen_forecast_and_files(work):
    c = _ctx(work)
    s = mf.series()
    fr = {x["label"]: x for x in c["frozen"]}
    assert fr["INCOME STATEMENT | Revenue"]["q"] == pytest.approx(s["Q4 26E"]["rev"])
    assert fr["INCOME STATEMENT | Revenue"]["fy"] == pytest.approx(sum(s[p]["rev"] for p in ("Q1 26", "Q2 26", "Q3 26", "Q4 26E")))
    md = open(os.path.join(work, "context.md")).read()
    assert "Q4 26E" in md and "estimated" in md and "Investor Events/_md/TEST 2026-11-10 conference.md" in md
    assert os.path.exists(os.path.join(work, "rowmap.md"))


def test_yahoo_date_ahead_keeps_the_implied_move(fixture_model, tmp_path):
    w = tmp_path / "w"
    w.mkdir()
    (w / "earnings.json").write_text(json.dumps({**mf.EARN, "earnings_date": "2027-02-10", "implied_move": 0.06}))
    c = context.run(fixture_model, str(w), "TEST", values=fixture_model, research=RESEARCH, forecast_plan=FPLAN,
                    today=TODAY)
    assert c["report_date"]["estimated"] is False and c["report_date"]["value"] == "2027-02-10"
    assert c["yahoo"]["implied_move"] == 0.06


def test_yahoo_failure_falls_back_to_the_last_close(fixture_model, tmp_path):
    w = tmp_path / "w"
    w.mkdir()
    (w / "earnings.json").write_text(json.dumps({"ticker": "TEST", "asof": TODAY, "error": "boom"}))
    c = context.run(fixture_model, str(w), "TEST", values=fixture_model, research=RESEARCH, forecast_plan=FPLAN,
                    today=TODAY)
    assert c["price"]["value"] == pytest.approx(mf.closes()[0][-1]) and "Px Data" in c["price"]["source"]
    assert c["yahoo"]["surprises"] == [] and any("Yahoo" in x for x in c["warnings"])


def test_yahoo_failure_with_a_blank_last_close(tmp_path):
    p = mf.build(str(tmp_path / "x.xlsx"))
    wb = openpyxl.load_workbook(p)
    ws = wb["Px Data"]
    ws.cell(4 + len(mf.trading_days()), 2).value = None
    wb.save(p)
    w = tmp_path / "w"
    w.mkdir()
    (w / "earnings.json").write_text(json.dumps({"ticker": "TEST", "asof": TODAY, "error": "boom"}))
    c = context.run(p, str(w), "TEST", values=p, research=RESEARCH, forecast_plan=FPLAN, today=TODAY)
    assert c["price"]["value"] == pytest.approx(mf.closes()[0][-2])
    assert mf.trading_days()[-2].isoformat() in c["price"]["source"]


def test_missing_required_tab_names_the_skill(tmp_path):
    p = mf.build(str(tmp_path / "x.xlsx"))
    wb = openpyxl.load_workbook(p)
    del wb["Px Events"]
    wb.save(p)
    with pytest.raises(SystemExit, match="model-price-history"):
        context.run(p, str(tmp_path / "w"), "TEST", values=p, research=RESEARCH, forecast_plan=FPLAN, today=TODAY)


def test_no_forecast_plan_leaves_drivers_out_and_says_so(fixture_model, tmp_path):
    w = tmp_path / "w"
    w.mkdir()
    (w / "earnings.json").write_text(json.dumps(mf.EARN))
    c = context.run(fixture_model, str(w), "TEST", values=fixture_model, research=RESEARCH,
                    forecast_plan=str(tmp_path / "none.json"), today=TODAY)
    assert "Units" not in [m["name"] for m in c["checks"]["metrics"]]
    assert any("forecast plan" in x for x in c["warnings"])


def test_orientation_house_default_then_the_users_from_the_tab(work, model, tmp_path):
    """The agent writes the preview for the seat the user plays: neither (the three-year holder) by default, the
    user's typed orientation on a rerun (read from band 8 by its label), and an unknown word falls back to the default
    and says so."""
    import build
    c = json.load(open(os.path.join(work, "context.json")))
    assert c["orientation"] == {"value": "neither", "source": "house default"}
    out = str(tmp_path / "out.xlsx")
    build.build(model, work, "TEST", out, variance="earnings")
    wb = openpyxl.load_workbook(out)
    ws = wb[build.TAB]
    r = next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 1).value == build.ORIENT_LABEL)
    for typed, want in (("Offense", "offense"), ("attack", "neither")):
        ws.cell(r, 2).value = typed
        vals = str(tmp_path / f"v_{typed}.xlsx")
        wb.save(vals)
        w = tmp_path / f"w_{typed}"
        w.mkdir()
        (w / "earnings.json").write_text(json.dumps(mf.EARN))
        c = context.run(out, str(w), "TEST", values=vals, research=RESEARCH, forecast_plan=FPLAN, today=TODAY)
        assert c["orientation"]["value"] == want, typed
        assert f"Orientation: {want}" in open(os.path.join(str(w), "context.md")).read()
    assert any("attack" in x for x in c["warnings"])


def test_consensus_quarter_hockey_row_is_in_the_context(work):
    c = json.load(open(os.path.join(work, "context.json")))
    h = c["checks"]["consensus_hockey"]
    assert h["ref"] == "Consensus!$M$10" and h["cells"]["hockey"] in ("yes", "no", "?")


def _ng_eps(tmp_path, fy_ng):
    """The fixture plus a NON-GAAP METRICS 'Adjusted EPS, diluted' row (fy_ng in the fiscal year being previewed)."""
    p = mf.build(str(tmp_path / "ng.xlsx"))
    wb = openpyxl.load_workbook(p)
    ws = wb["MOD"]
    ws["B16"] = "Adjusted EPS, diluted"
    for c in range(4, ws.max_column + 1):
        if ws.cell(2, c).value == "2026E":
            ws.cell(16, c, fy_ng)
    wb.save(p)
    return p


def test_eps_basis_by_evidence(work, tmp_path):
    """R-905, say which E: our grid EPS is MOD's GAAP diluted; Yahoo's mean is usually adjusted. The Street's basis
    is read from the evidence (its current-year mean sits closer to our GAAP or our non-GAAP EPS) and the context
    says whether the two sides differ; with no non-GAAP row it says the Street's basis is unknown, not 'same'."""
    c = json.load(open(os.path.join(work, "context.json")))
    assert c["eps_basis"]["ours"] == "GAAP diluted" and c["eps_basis"]["status"] == "unknown"
    for fy_ng, street, status in ((2.46, "non-GAAP (adjusted)", "differ"), (9.0, "GAAP", "same")):
        p = _ng_eps(tmp_path, fy_ng)
        w = tmp_path / f"w{fy_ng}"
        w.mkdir()
        (w / "earnings.json").write_text(json.dumps(mf.EARN))
        b = context.run(p, str(w), "TEST", values=p, research=RESEARCH, forecast_plan=FPLAN, today=TODAY)["eps_basis"]
        assert (b["street"], b["status"]) == (street, status), fy_ng
        assert "EPS basis" in open(os.path.join(str(w), "context.md")).read()
