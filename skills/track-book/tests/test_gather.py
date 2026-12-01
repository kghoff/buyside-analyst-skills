"""One name's facts. The levels and the call come from the thesis version (the call actually made), never the
Valuation tab; a short reads Short Check; a missing piece is None with a problem line, never a guess."""
import json
import os

import pytest

import gather
from conftest import TODAY


def fake_values(grids):
    return lambda model: grids


def test_watch_name_from_thesis_monitor_and_sum(rd, grids):
    n = gather.name(rd, "WAT", "/m.xlsx", TODAY, values=fake_values(grids), gics=lambda t: {"industry_group": "HC Eq",
                                                                                          "sub_industry": "HC Equip"})
    assert n["status"] == "watch" and n["version"] == {"n": 1, "date": "2026-11-30", "kind": "pitch", "call": "Watch",
                                                       "action": "Wait for $64.41", "price": 82.51}
    assert n["levels"] == {"buy": 64.41, "no_brainer": 50.66, "trim": 85.28}
    assert n["monitor"]["quadrant"] == "peak on peak" and n["monitor"]["eps_fy1"] == 2.70
    assert n["monitor"]["next_earnings"] == "2027-02-11"
    assert n["sum"]["target3"] == 122.29 and n["short"] is None
    assert n["catalysts"] == [{"date": "2026-12-10", "text": "Investor day (our estimate: up +3%, down -5%)"},
                              {"date": "2027-06-30", "text": "Far away (our estimate: up +1%, down -1%)"}]
    assert n["position"] == {"shares": None, "avg_cost": None}
    assert n["version_old"] is False and n["problems"] == []


def test_long_with_fills_has_house_average_cost(rd, grids):
    n = gather.name(rd, "LNG", "/m.xlsx", TODAY, values=fake_values(grids), gics=lambda t: {})
    assert n["position"] == {"shares": 200, "avg_cost": 49.0}


def test_short_reads_short_check(rd, grids):
    n = gather.name(rd, "SHT", "/m.xlsx", TODAY, values=fake_values(grids), gics=lambda t: {})
    assert n["short"] == {"price_then": 30.0, "reward_px": 21.0, "risk_case": 0.25, "irr": 0.03}
    assert n["position"] == {"shares": -50, "avg_cost": 30.0}
    assert "no monitor row: run /track-monitor SHT" in n["problems"]


def test_no_model_leaves_model_numbers_blank_with_a_reason(rd):
    n = gather.name(rd, "WAT", None, TODAY, values=None, gics=lambda t: {})
    assert set(n["sum"].values()) == {None} and "no model" in " ".join(n["problems"])


def test_a_failed_recalculation_is_a_problem_not_a_crash(rd):
    def boom(model):
        raise RuntimeError("LibreOffice crashed")
    n = gather.name(rd, "WAT", "/m.xlsx", TODAY, values=boom, gics=lambda t: {})
    assert any("LibreOffice crashed" in p for p in n["problems"]) and n["sum"]["target3"] is None


def test_age_is_the_calls_not_sums(rd, grids):
    # P-11: SUM's price and date link to the DCF tab's live price, so a /model-dcf rerun makes them look fresh while
    # the targets are old. The age is measured from the newest thesis version (the call), never from SUM.
    import datetime as dt
    from conftest import sum_grid
    g = dict(grids, SUM=sum_grid(day=dt.datetime(2026, 8, 1)))
    assert gather.name(rd, "WAT", "/m.xlsx", TODAY, values=fake_values(g), gics=lambda t: {})["version_old"] is False
    write_name(rd, "OLD", thesis("OLD", versions=[dict(V_WATCH, date="2026-08-01")]))
    assert _g(rd, "OLD", grids)["version_old"] is True                       # 122 days since the call


def test_a_version_without_a_price_line_is_said(rd, grids):
    write_name(rd, "NPX", thesis("NPX", versions=[V_WATCH]).replace("Price: $82.51\n", ""))
    n = _g(rd, "NPX", grids)
    assert n["version"]["price"] is None
    assert any(p.startswith("thesis v1 has no 'Price:' line") for p in n["problems"])


# --- one bad name never stops the refresh: its cells go blank and a problem line tells the user why ---

from conftest import V_LONG, V_WATCH, mon_row, thesis, write_name  # noqa: E402


def _g(rd, t, grids=None, gics=lambda t: {"industry_group": "IG", "sub_industry": "SI"}, values=None):
    return gather.name(rd, t, "/m.xlsx" if grids else None, TODAY, values=values or fake_values(grids), gics=gics)


@pytest.mark.parametrize("trades,heading", [
    (["2026-11-28 buy lots @ 50.00"], True),                 # a malformed trade line
    (["2026-11-28 sell 10 @ 50.00"], True),                  # selling more than held
    ([], False),                                             # no "## Position (yours)" block at all
])
def test_an_unreadable_trade_log_blanks_the_position_not_the_refresh(rd, grids, trades, heading):
    text = thesis("BAD", "long", "2026-11-28", trades, [V_LONG])
    if not heading:
        text = text.replace("## Position (yours)", "## Something else")
    write_name(rd, "BAD", text)
    n = _g(rd, "BAD", grids)
    assert n["status"] is None and n["position"] == {"shares": None, "avg_cost": None}
    assert any(p.startswith("trade log unreadable (") and p.endswith("): fix Brain/thesis.md") for p in n["problems"])
    assert not any(p.startswith("status not set") for p in n["problems"])     # one cause, one line


def test_the_trade_log_is_read_once(rd, grids, monkeypatch):
    calls = []
    real = gather.pages.read_position
    monkeypatch.setattr(gather.pages, "read_position", lambda b: calls.append(b) or real(b))
    _g(rd, "LNG", grids)
    assert len(calls) == 1


def test_monitor_takes_the_newest_row_and_blanks_a_bad_number(rd, grids):
    # rows out of order (a rerun appended an older week): the newest as_of wins, not the last line
    write_name(rd, "MON", thesis("MON", versions=[V_WATCH]),
               [mon_row("2026-11-30", "early", "n/a", 3.14, "2027-02-11"),
                mon_row("2026-11-23", "off menu", 2.50, 3.00, "2027-02-11")])
    n = _g(rd, "MON", grids)
    assert n["monitor"]["as_of"] == "2026-11-30" and n["monitor"]["quadrant"] == "early"
    assert n["monitor"]["eps_fy1"] is None and n["monitor"]["eps_fy2"] == 3.14
    assert any("eps_fy1" in p and "'n/a'" in p for p in n["problems"])


def test_a_missing_libreoffice_is_a_problem_not_a_crash(rd):
    def no_lo(model):
        raise SystemExit("LibreOffice not found. Install it once with: brew install --cask libreoffice")
    n = _g(rd, "WAT", {"SUM": None}, values=no_lo)
    assert any("LibreOffice not found" in p for p in n["problems"]) and n["sum"]["target3"] is None


def test_unreadable_levels_are_blank_with_a_reason(rd, grids):
    write_name(rd, "LVL", thesis("LVL", versions=[dict(V_WATCH, buy="n/a")]))
    n = _g(rd, "LVL", grids)
    assert n["levels"] == {"buy": None, "no_brainer": None, "trim": None}
    assert any(p.startswith("levels unreadable (") for p in n["problems"])


def test_no_gics_classification_is_said_with_the_fix(rd, grids):
    n = _g(rd, "WAT", grids, gics=lambda t: {})
    assert "no GICS classification (run: node lib/marketdata/gics-cli.mjs override WAT <sub-industry code>)" in n["problems"]


def test_gics_lookup_failing_to_run_is_empty_not_a_crash(monkeypatch):
    for err in (OSError("node not found"), gather.subprocess.TimeoutExpired("node", 300)):
        def boom(*a, err=err, **k):
            raise err
        monkeypatch.setattr(gather.subprocess, "run", boom)
        assert gather.gics_lookup("WAT") == {} and gather.gics_many(["WAT", "LNG"]) == {}


def test_gics_many_asks_once_for_every_ticker(monkeypatch):
    calls = []
    ans = {"WAT": {"status": "official", "industry_group": {"name": "HC Eq"}, "sub_industry": {"name": "HC Equip"}},
           "LNG": {"status": "not_classified"}}

    class P:
        stdout = json.dumps(ans)
    monkeypatch.setattr(gather.subprocess, "run", lambda args, **k: calls.append(args) or P())
    got = gather.gics_many(["WAT", "LNG"])
    assert len(calls) == 1 and calls[0][-2:] == ["WAT", "LNG"]
    assert got == {"WAT": {"industry_group": "HC Eq", "sub_industry": "HC Equip"}, "LNG": {}}


def test_a_version_without_a_call_line_is_said(rd, grids):
    write_name(rd, "NOC", thesis("NOC", versions=[V_WATCH]).replace("Call: Watch\n", ""))
    n = _g(rd, "NOC", grids)
    assert n["version"]["call"] is None and "thesis v1 has no 'Call:' line" in n["problems"]


def test_a_pitched_name_with_no_status_is_said(rd, grids):
    write_name(rd, "NST", thesis("NST", status="", versions=[V_WATCH]))
    n = _g(rd, "NST", grids)
    assert "status not set: run /track-monitor NST or pages.py position" in n["problems"]


def test_a_sum_without_its_price_date_is_said(rd, grids):
    from conftest import sum_grid
    n = _g(rd, "WAT", dict(grids, SUM=sum_grid(day=None)))
    assert any(p.startswith("SUM has no price date") for p in n["problems"])


@pytest.mark.parametrize("trades,shares,avg", [
    # P-12: the running average cost of the shares still held. A cover or sell leaves it; an add re-weights it.
    # trip_summary would give (30x100 + 20x40) / 140 = 27.14 on the short: an average of fills no longer held.
    (["2026-11-20 short 100 @ 30.00", "2026-11-21 cover 40 @ 25.00", "2026-11-22 short 40 @ 20.00"], -100, 26.00),
    (["2026-11-20 buy 100 @ 50.00", "2026-11-21 sell 50 @ 60.00", "2026-11-22 buy 50 @ 40.00"], 100, 45.00),
])
def test_average_cost_is_the_running_basis_of_the_shares_held(rd, grids, trades, shares, avg):
    side = "short" if "short" in trades[0] else "long"
    write_name(rd, "AVG", thesis("AVG", side, "2026-11-20", trades, [V_LONG]))
    n = _g(rd, "AVG", grids)
    assert n["position"]["shares"] == shares and n["position"]["avg_cost"] == pytest.approx(avg)


def test_a_closed_then_reopened_position_averages_only_the_open_trip(rd, grids):
    trades = ["2026-11-01 buy 100 @ 10.00", "2026-11-02 sell 100 @ 12.00", "2026-11-03 buy 10 @ 20.00"]
    write_name(rd, "RE", thesis("RE", "long", "2026-11-03", trades, [V_LONG]))
    assert _g(rd, "RE", grids)["position"] == {"shares": 10, "avg_cost": 20.0}


def test_a_status_outside_the_four_is_said_and_shown_on_pipeline(rd, grids):
    # "Long" is not "long": placing it silently (or guessing) would hide a typo in the user's own block
    write_name(rd, "CAP", thesis("CAP", "Long", versions=[V_LONG]))
    n = _g(rd, "CAP", grids)
    assert n["status"] == "Long"
    assert ("status 'Long' is not one of long/short/watch/closed: shown on Pipeline; fix Brain/thesis.md"
            in n["problems"])


def test_a_watch_whose_call_is_short_is_said(rd, grids):
    # P-6: Pipeline uses the long formulas; a watch on a short reads wrong and the user must hear it
    write_name(rd, "WSH", thesis("WSH", "watch", versions=[dict(V_WATCH, call="Short")]))
    assert "call is Short but status is watch: long formulas shown (P-6)" in _g(rd, "WSH", grids)["problems"]


def test_a_models_json_path_that_does_not_exist_is_said_without_libreoffice(rd, grids):
    def no_lo(model):
        pytest.fail("LibreOffice started for a path that does not exist")
    n = gather.name(rd, "WAT", None, TODAY, values=no_lo, gics=lambda t: {"industry_group": "IG"},
                    why_no_model="models.json path does not exist: /x/gone.xlsx")
    assert "models.json path does not exist: /x/gone.xlsx" in n["problems"]
    assert not any(p.startswith("no model found") for p in n["problems"])
