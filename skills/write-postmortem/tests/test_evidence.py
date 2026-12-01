"""The attribution is the post-mortem's core number (spec 5.2): it must equal what track-monitor measured, split
exactly into market, group-beyond-market and idiosyncratic, compounded without losing or inventing return. The rest
of the pack (spec 5) is what the agents judge from: the period, the decisions with the thesis version standing on
each day, the three R's, the idio days with their sources and the dated entries the hindsight rule needs."""
import csv
import json
import math
import os
import sys

import pytest

import evidence as ev

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "..", "..", "lib", "brain"))
import pages  # noqa: E402

ROWS = [  # as_of, price, ret_since, rel_spx_since, rel_group_since, beta, eps_fy1, eps_fy2
    {"as_of": "2027-01-15", "price": 105.0, "ret_since": 0.05, "rel_spx_since": 0.05 / 1.0, "rel_group_since": 0.03,
     "beta": 1.0, "eps_fy1": 4.0, "eps_fy2": 5.0},
    {"as_of": "2027-01-22", "price": 99.75, "ret_since": -0.05, "rel_spx_since": -0.04, "rel_group_since": -0.02,
     "beta": 1.2, "eps_fy1": 4.0, "eps_fy2": 5.0},
]


def test_one_period_splits_exactly():
    p = ev.split_row({"ret_since": 0.10, "rel_spx_since": 0.0476190476, "rel_group_since": 0.0185185185,
                      "beta": 1.0})
    # stock 10%; S&P = 1.10/1.0476 - 1 = 5%; group = 1.10/1.0185 - 1 = 8%
    assert math.isclose(p["market"], 0.05, abs_tol=1e-6)
    assert math.isclose(p["group"], 0.03, abs_tol=1e-6)
    assert math.isclose(p["idio"], 0.02, abs_tol=1e-6)
    assert math.isclose(p["market"] + p["group"] + p["idio"], 0.10, abs_tol=1e-9)


def test_a_row_with_no_group_move_keeps_its_total_and_says_so():
    """No group members that week (track-monitor leaves rel_group_since empty): the return is not lost; the group
    part is zero and the assumption is named, never silent."""
    p = ev.split_row({"as_of": "2027-01-15", "ret_since": 0.10, "rel_spx_since": 0.0476190476, "rel_group_since": "",
                      "beta": ""})
    assert math.isclose(p["market"] + p["group"] + p["idio"], 0.10, abs_tol=1e-9) and p["group"] == 0
    assert p["assumed"]


def test_compounding_keeps_the_total():
    a = ev.attribute(ROWS, side="long")
    total = (1.05) * (0.95) - 1
    assert math.isclose(a["time"]["total"], total, abs_tol=1e-9)
    assert math.isclose(sum(a["time"][k] for k in ("market", "group", "idio")), total, abs_tol=1e-9)


def test_a_short_earns_the_opposite():
    lg, sh = ev.attribute(ROWS, side="long"), ev.attribute(ROWS, side="short")
    for k in ("total", "market", "group", "idio"):
        assert math.isclose(sh["time"][k], -lg["time"][k], abs_tol=1e-12)


def test_exposure_weighting_counts_only_shares_held():
    """Held 100 shares in week one, none in week two: we earned week one's return in dollars only."""
    trades = [{"date": "2027-01-08", "side": "buy", "shares": 100, "price": 100.0},
              {"date": "2027-01-15", "side": "sell", "shares": 100, "price": 105.0}]
    a = ev.attribute(ROWS, side="long", trades=trades)
    start_price = 105.0 / 1.05
    assert math.isclose(a["exposure"]["total"], 100 * start_price * 0.05, abs_tol=1e-6)
    assert isinstance(a["exposure"]["total"], float)          # Decimal share counts never reach the JSON


def _ticker(tmp_path, trades=(), status="long", versions=(("2027-01-05", "Long"),), rows=ROWS):
    """A ticker folder with a brain, versions, a trade log and a monitor.csv (columns as track-monitor writes them)."""
    td = str(tmp_path / "T")
    b = pages.ensure(td, "T")
    for i, (d, call) in enumerate(versions, 1):
        pages.add_version(b, f"## v{i} {d} (pitch)\n### Call\nCall: {call}\nAction: x\nPrice: $100.00\n### Levels\n"
                             f"buy: 90.00\nno-brainer: 80.00\ntrim: 130.00\n### Thesis points\n1. Runway.\n2. Margin.\n"
                             f"### Pre-mortem\n- Margin misses. (our probability 25%); tell-tale: Q4 GM.\n"
                             f"### Risks and tripwires\n- Tripwire: Q4 GM under 63%.\n")
    for t in trades:
        pages.add_trade(b, *t)
    pages.write_position(b, status, "2028-01-22" if status == "closed" else "2027-01-05")
    os.makedirs(os.path.join(td, "Monitor"))
    cols = ["as_of", "price", "ret_since", "rel_spx_since", "rel_group_since", "ret_thesis", "rel_spx_thesis",
            "rel_group_thesis", "ret_ytd", "group_rel_3m", "group_rel_12_1", "quadrant", "beta", "idio_days_flagged",
            "eps_fy1", "eps_fy1_chg_30d", "eps_fy2", "eps_fy2_chg_30d", "rating_changes", "short_pct_float",
            "days_to_cover", "next_earnings", "to_buy", "to_no_brainer", "to_trim", "missing"]
    with open(os.path.join(td, "Monitor", "monitor.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        for r in rows:
            w.writerow({**{c: "" for c in cols}, **r})
    with open(os.path.join(td, "_manifest.json"), "w") as f:
        json.dump({"fiscalYearEnd": "1231"}, f)
    return td


ROUND_TRIP = [("2027-01-08", "buy", 100, 100.0), ("2027-01-22", "sell", 100, 99.75)]


def test_position_period_runs_first_to_last_trade(tmp_path):
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed")
    e = ev.build(td, "2028-01-25", events_path="")
    assert e["kind"] == "position" and e["period"] == {"start": "2027-01-08", "end": "2027-01-22"}
    assert [d["id"] for d in e["decisions"]] == ["t1", "t2"] and e["decisions"][0]["version"] == 1
    assert e["attribution"]["rows"] == 2 and e["attribution"]["uncovered"] == []
    v = e["versions"][0]
    assert (v["call"], v["price"], v["buy"], v["no_brainer"], v["trim"]) == ("Long", 100.0, 90.0, 80.0, 130.0)
    assert [p["head"] for p in v["points"]] == ["Runway.", "Margin."]
    assert v["premortem"] == ["Margin misses. (our probability 25%); tell-tale: Q4 GM."]
    assert v["tripwires"] == ["Tripwire: Q4 GM under 63%."]


def test_the_pack_is_plain_json(tmp_path):
    """evidence.json is written with json.dump: no Decimal (the trade log's exact share math) may leak into it."""
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed")
    e = ev.build(td, "2028-01-25", events_path="")
    assert json.loads(json.dumps(e)) == e


def test_a_pass_runs_from_the_first_watch_call_to_the_close(tmp_path):
    td = _ticker(tmp_path, status="closed", versions=(("2027-01-05", "Watch"), ("2027-01-20", "Watch")))
    e = ev.build(td, "2028-01-25", events_path="")
    assert e["kind"] == "pass" and e["period"]["start"] == "2027-01-05" and e["period"]["end"] == "2028-01-22"
    assert [d["id"] for d in e["decisions"]] == ["w1", "w2"]
    assert e["attribution"]["exposure"] is None
    assert e["attribution"]["uncovered"][0]["from"] == "2027-01-22"      # no monitor row up to the close


def test_not_closed_is_refused(tmp_path):
    td = _ticker(tmp_path, trades=[("2027-01-08", "buy", 100, 100.0)], status="long")
    with pytest.raises(ev.Stop, match="closed"):
        ev.build(td, "2028-01-25", events_path="")


def test_a_round_trip_before_any_thesis_is_a_finding_not_a_crash(tmp_path):
    """Spec 3: no thesis version on or before the first trade means there is no recorded thesis to judge."""
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed", versions=(("2027-01-10", "Long"),))
    with pytest.raises(ev.Stop, match="no recorded thesis"):
        ev.build(td, "2028-01-25", events_path="")


def test_three_rs_split_price_into_eps_and_multiple():
    """Price +10% on NTM EPS +20% means the multiple fell: (1.20)(1 + pe) = 1.10."""
    r = ev.three_rs({"as_of": "2027-12-31", "price": 100.0, "eps_fy1": 4.0, "eps_fy2": 5.0},
                    {"as_of": "2028-12-31", "price": 110.0, "eps_fy1": 5.0, "eps_fy2": 6.0}, fye=(12, 31))
    # on the fiscal year end the blend weight is 0, so NTM = FY2: 5.0 then 6.0, EPS +20%, P/E -8.33%
    assert math.isclose(r["price_change"], 0.10, abs_tol=1e-9)
    assert math.isclose(r["eps_change"], 0.20, abs_tol=1e-9)
    assert math.isclose((1 + r["eps_change"]) * (1 + r["pe_change"]), 1.10, abs_tol=1e-9)
    assert r["basis"] == "NTM, blended from FY1/FY2 consensus"


def test_ntm_blends_by_the_share_of_the_fiscal_year_left():
    """Half way through the fiscal year NTM is half FY1, half FY2 (P-3); a February year end still works."""
    assert math.isclose(ev.ntm({"as_of": "2027-07-02", "eps_fy1": 4.0, "eps_fy2": 6.0}, (12, 31)), 5.0, abs_tol=0.02)
    assert ev.ntm({"as_of": "2027-03-10", "eps_fy1": 4.0, "eps_fy2": 6.0}, (2, 29)) is not None


def test_idio_days_are_read_from_the_weekly_notes(tmp_path):
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed")
    with open(os.path.join(td, "Monitor", "2027-01-22 T monitor.md"), "w") as f:
        f.write("Idiosyncratic days beyond 2.5 daily sigmas in the period:\n\n"
                "| Date | Stock | Group | Idio | Sigmas |\n|---|---|---|---|---|\n"
                "| 2027-01-19 | -6.0% | -0.5% | -5.4% | -2.8 |\n")
    os.makedirs(os.path.join(td, "News Releases", "_md"))
    open(os.path.join(td, "News Releases", "_md", "2027-01-19 T guidance cut.md"), "w").write("x\n")
    e = ev.build(td, "2028-01-25", events_path="")
    d = e["idio_days"][0]
    assert d["date"] == "2027-01-19" and d["sigmas"] == -2.8 and d["source"] == "monitor"
    assert math.isclose(d["idio"], -0.054)
    assert "News Releases/_md/2027-01-19 T guidance cut.md" in d["sources"]
    assert "Monitor/2027-01-22 T monitor.md" in e["monitor_notes"]


def test_an_idio_day_with_nothing_dated_near_it_is_flagged_for_the_web(tmp_path):
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed")
    with open(os.path.join(td, "Monitor", "2027-01-22 T monitor.md"), "w") as f:
        f.write("| Date | Stock | Group | Idio | Sigmas |\n|---|---|---|---|---|\n"
                "| 2027-01-12 | 5.0% | 0.5% | 4.4% | 2.6 |\n")
    d = ev.build(td, "2028-01-25", events_path="")["idio_days"][0]
    assert d["sources"] == [] and d["no_source"] is True


def test_entries_carry_their_dates_for_the_hindsight_rule(tmp_path):
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed")
    with open(os.path.join(td, "Brain", "debate.md"), "a") as f:
        f.write("- [2027-01-19] bear · new · rising · stage: violation · guide cut [x.md:1]\n")
    e = ev.build(td, "2028-01-25", events_path="")
    assert {"date": "2027-01-19", "page": "debate.md", "known_at": ["t2"],
            "text": "bear · new · rising · stage: violation · guide cut [x.md:1]"} in e["entries"]
    # spec 5.6: known at the sale (2027-01-22), learned after the buy (2027-01-08)
    assert [(d["id"], d["known_entries"], d["known_until"]) for d in e["decisions"]] == [
        ("t1", 0, "2027-01-08"), ("t2", 1, "2027-01-22")]


def test_events_before_the_first_monitor_window_are_listed(tmp_path):
    """P-2: the first monitor run flags idio days only in its last 7 days; price-history's events before that window
    are listed for the analyst, the ones inside it are not (the monitor itemised them)."""
    td = _ticker(tmp_path, status="closed", versions=(("2027-01-05", "Watch"),))
    p = tmp_path / "events.json"
    p.write_text(json.dumps({"events": [
        {"date": "2027-01-06", "type": "Earnings", "name": "Q4 earnings", "source": "a.md"},
        {"date": "2027-01-10", "type": "Investor event", "name": "Day", "source": "b.md"}]}))
    e = ev.build(td, "2028-01-25", events_path=str(p))
    assert [x["date"] for x in e["events_before_monitor"]] == ["2027-01-06"]


def test_three_rs_start_at_the_last_look_before_the_period(tmp_path):
    """The three R's must explain the whole period's price change: when a monitor row precedes the first trade, the
    split starts there, not a week into the holding."""
    rows = [dict(ROWS[0], as_of="2027-01-08", price=100.0, eps_fy1=4.0, eps_fy2=5.0)] + ROWS
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed", rows=rows)
    r = ev.build(td, "2028-01-25", events_path="")["three_rs"]
    assert r["start"]["as_of"] == "2027-01-08" and math.isclose(r["price_change"], -0.0025, abs_tol=1e-9)


# ---------------------------------------------------------------- discipline (spec 5.7)

def _trips(td, day, trips):
    d = os.path.join(td, "Monitor", "_work", day)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "trips.json"), "w") as f:
        json.dump(trips, f)


LADDER = [("2027-01-08", "buy", 100, 100.0), ("2027-01-12", "buy", 100, 88.0), ("2027-01-20", "sell", 100, 131.0),
          ("2027-01-22", "sell", 100, 99.75)]


def test_fired_tripwires_come_from_the_monitor_and_review_work_files(tmp_path):
    """Spec 5.7: discipline is judged against what actually fired; code lists every fire in the period with its
    source, so the analyst cannot skip one."""
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed")
    _trips(td, "2027-01-09", [{"id": "long_trim", "rule": "R-301", "says": "at trim", "suggests": "/track-review"}])
    _trips(td, "2026-12-01", [{"id": "review_due", "rule": "house", "says": "old", "suggests": "/track-review"}])
    rw = os.path.join(td, "Reviews", "_work", "2027-01-18")
    os.makedirs(rw)
    with open(os.path.join(rw, "review_plan.json"), "w") as f:
        json.dump({"exit_plan": [{"trigger": "second miss", "hit": True, "why": "Q4 missed"},
                                 {"trigger": "CEO leaves", "hit": False, "why": "no"}],
                   "sell_signals": {"thesis_invalid": {"fires": False, "why": "x"},
                                    "views_converged": {"fires": True, "why": "gap under 5%"}}}, f)
    fired = ev.build(td, "2028-01-25", events_path="")["discipline"]["fired"]
    assert [(x["id"], x["date"], x["rule"]) for x in fired] == [
        ("long_trim", "2027-01-09", "R-301"), ("exit_1", "2027-01-18", "R-301"),
        ("views_converged", "2027-01-18", "R-300")]
    assert fired[0]["source"] == "Monitor/_work/2027-01-09/trips.json"
    assert fired[0]["fired_id"] == "long_trim@2027-01-09"
    assert fired[0]["held_after"] == {"7d": 100.0, "30d": 0.0}     # sold on 2027-01-22


def test_a_fire_from_the_weekly_note_when_the_work_file_is_gone(tmp_path):
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed")
    with open(os.path.join(td, "Monitor", "2027-01-15 T monitor.md"), "w") as f:
        f.write("# T monitor, 2027-01-15\n\n**Review suggested:** the price 105.00 is at or above the trim level "
                "(R-301); the last thesis version is from x, 90+ days ago (house (90-day review)). Running "
                "`/track-review` is your call.\nAlso: `/model-earnings-before`: the print is on 2027-01-25 (R-269).\n")
    fired = ev.build(td, "2028-01-25", events_path="")["discipline"]["fired"]
    assert [(x["rule"], x["says"]) for x in fired] == [
        ("R-301", "the price 105.00 is at or above the trim level"),
        ("house (90-day review)", "the last thesis version is from x, 90+ days ago"),
        ("R-269", "the print is on 2027-01-25")]
    assert fired[0]["source"] == "Monitor/2027-01-15 T monitor.md"


def test_what_followed_a_fire_is_the_next_thesis_version(tmp_path):
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed",
                 versions=(("2027-01-05", "Long"), ("2027-01-17", "Watch")))
    _trips(td, "2027-01-15", [{"id": "long_trim", "rule": "R-301", "says": "at trim", "suggests": "/track-review"}])
    f = ev.build(td, "2028-01-25", events_path="")["discipline"]["fired"][0]
    assert f["next_call"] == {"n": 2, "date": "2027-01-17", "call": "Watch", "action": "x"}


def test_execution_against_the_standing_levels_and_the_first_fill(tmp_path):
    """Each fill against the version's buy / no-brainer / trim; the ladder against putting it all on at the first
    fill: 200 shares at 100 would have made 200 x 100 less than the ladder's cost of 100 + 88."""
    td = _ticker(tmp_path, trades=LADDER, status="closed")
    _trips(td, "2027-01-15", [{"id": "long_trim", "rule": "R-301", "says": "at trim", "suggests": "/track-review"}])
    d = ev.build(td, "2028-01-25", events_path="")["discipline"]
    ex = {x["id"]: x for x in d["execution"]}
    assert ex["t1"]["at_or_below_buy"] is False and ex["t2"]["at_or_below_buy"] is True
    assert ex["t2"]["at_or_below_no_brainer"] is False
    assert ex["t3"]["at_or_above_trim"] is True and ex["t4"]["at_or_above_trim"] is False
    assert ex["t1"]["at_or_above_trim"] is None and ex["t3"]["at_or_below_buy"] is None
    assert ex["t3"]["after_fired"] == ["long_trim@2027-01-15"] and ex["t1"]["after_fired"] == []
    lad = d["ladder_vs_first_fill"]
    assert math.isclose(lad["actual"], 100 * 131.0 + 100 * 99.75 - 100 * 100.0 - 100 * 88.0)
    assert math.isclose(lad["first_fill"], 100 * 131.0 + 100 * 99.75 - 200 * 100.0)


def test_a_pass_has_fires_but_no_execution(tmp_path):
    td = _ticker(tmp_path, status="closed", versions=(("2027-01-05", "Watch"),))
    _trips(td, "2027-01-15", [{"id": "watch_buy", "rule": "R-214", "says": "at buy", "suggests": "/write-pitch"}])
    d = ev.build(td, "2028-01-25", events_path="")["discipline"]
    assert d["fired"][0]["held_after"] is None and d["execution"] == [] and d["ladder_vs_first_fill"] is None


def _chain(tmp_path, rows):
    base = {"rel_spx_since": 0.0, "rel_group_since": 0.0, "beta": 1.0, "eps_fy1": 4.0, "eps_fy2": 5.0}
    rs = [{**base, "as_of": d, "price": p, "ret_since": r} for d, p, r in rows]
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed", rows=rs)
    return ev.build(td, "2028-01-25", events_path="")


def test_a_move_missing_from_the_chain_is_flagged_never_a_measured_zero(tmp_path):
    """A row whose ret_since started somewhere other than the previous close drops that move from the attribution
    while the price-based three R's still show it: it must be named as uncovered, not read as a flat week."""
    e = _chain(tmp_path, [("2027-01-15", 85.15, 0.0), ("2027-01-22", 82.51, -0.00012)])
    gaps = [u for u in e["attribution"]["uncovered"] if "do not chain" in u["why"]]
    assert len(gaps) == 1 and gaps[0]["from"] == "2027-01-15" and gaps[0]["to"] == "2027-01-22"
    assert "-3.1%" in gaps[0]["why"] and any("does not chain" in c for c in e["caveats"])
    assert e["attribution"]["rows"] == 2          # the row is kept: it measured its own period truthfully


def test_rows_that_chain_are_not_flagged(tmp_path):
    e = _chain(tmp_path, [("2027-01-15", 100.0, 0.0), ("2027-01-22", 105.0, 0.05)])
    assert not [u for u in e["attribution"]["uncovered"] if "do not chain" in u["why"]]


def test_a_small_gap_from_dividends_or_adjusted_closes_is_normal(tmp_path):
    e = _chain(tmp_path, [("2027-01-15", 100.0, 0.0), ("2027-01-22", 105.0, 0.0521)])   # 0.2% off
    assert not [u for u in e["attribution"]["uncovered"] if "do not chain" in u["why"]]


def test_a_note_about_where_the_premortem_came_from_is_not_a_failure_mode(tmp_path):
    """The brain's thesis version may open its Pre-mortem with a provenance note (from an older plan's slide, or
    recovered) or say 'None in the pitch plan.'; pm_check makes the analyst judge every pre-mortem item, and a note
    about the section is not a failure mode to judge."""
    td = str(tmp_path / "T")
    b = pages.ensure(td, "T")
    pages.add_version(b, "## v1 2027-01-05 (pitch)\n### Call\nCall: Long\n### Pre-mortem\n"
                         "- (from the pitch's pre-mortem slide: this plan predates the structured pre-mortem)\n"
                         "- (recovered 2026-12-01 from the pitch's pre-mortem slide, [x]: y)\n"
                         "- Pricing fails\n- Most likely reason: ASP erodes\n### Risks and tripwires\n")
    pages.add_version(b, "## v2 2027-02-05 (pitch)\n### Call\nCall: Long\n### Pre-mortem\n- None in the pitch plan.\n"
                         "### Risks and tripwires\n")
    got = {v["n"]: v["premortem"] for v in ev._versions(b)}
    assert got == {1: ["Pricing fails", "Most likely reason: ASP erodes"], 2: []}
