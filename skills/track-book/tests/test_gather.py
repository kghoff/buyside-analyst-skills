"""One name's facts. The levels and the call come from the thesis version (the call actually made), never the
Valuation tab; a short reads Short Check; a missing piece is None with a problem line, never a guess."""
import os

import gather
from conftest import TODAY


def fake_values(grids):
    return lambda model: grids


def test_watch_name_from_thesis_monitor_and_sum(rd, grids):
    n = gather.name(rd, "WAT", "/m.xlsx", TODAY, values=fake_values(grids), gics=lambda t: {"industry_group": "HC Eq",
                                                                                          "sub_industry": "HC Equip"})
    assert n["status"] == "watch" and n["version"] == {"n": 1, "date": "2026-11-30", "kind": "pitch", "call": "Watch",
                                                       "action": "Wait for $64.41"}
    assert n["levels"] == {"buy": 64.41, "no_brainer": 50.66, "trim": 85.28}
    assert n["monitor"]["quadrant"] == "peak on peak" and n["monitor"]["eps_fy1"] == 2.70
    assert n["monitor"]["next_earnings"] == "2027-02-11"
    assert n["sum"]["target3"] == 122.29 and n["short"] is None
    assert n["catalysts"] == [{"date": "2026-12-10", "text": "Investor day (our estimate: up +3%, down -5%)"},
                              {"date": "2027-06-30", "text": "Far away (our estimate: up +1%, down -1%)"}]
    assert n["position"] == {"shares": None, "avg_cost": None}
    assert n["valuation_old"] is False and n["problems"] == []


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


def test_valuation_older_than_ninety_days_is_old(rd, grids):
    import datetime as dt
    from conftest import sum_grid
    g = dict(grids, SUM=sum_grid(day=dt.datetime(2026, 8, 1)))
    n = gather.name(rd, "WAT", "/m.xlsx", TODAY, values=fake_values(g), gics=lambda t: {})
    assert n["valuation_old"] is True
