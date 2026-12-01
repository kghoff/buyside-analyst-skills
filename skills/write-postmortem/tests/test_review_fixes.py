"""The chunk-3 review's findings, each kept as a test so it cannot come back. The reviewer's tests come first (some
adapted where the fix changed the contract: see each docstring), then the tests the review asked for."""
import copy
import datetime as dt
import json
import math
import os
import subprocess
import sys

import chart
import evidence as ev
import note
import pm_check
import rules
from test_evidence import ROUND_TRIP, ROWS, _ticker
from test_pm_check import EARLY, LATE, case  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER = os.path.join(HERE, "..", "..", "..", "manual", "rules.md")


# ---------------------------------------------------------------- the reviewer's tests

def test_a_row_long_after_the_exit_is_not_counted_as_our_return(tmp_path):
    """PM-5: no closing run, the next monitor row 5 weeks after the exit. Those 5 weeks are not ours: they are
    reported unmeasured, not compounded into the period's return with the full position's dollars."""
    rows = [dict(ROWS[0], as_of="2027-01-15"),
            dict(ROWS[1], as_of="2027-02-26", ret_since=0.30, rel_spx_since=0.25, rel_group_since=0.25)]
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed", rows=rows)
    a = ev.build(td, "2028-01-25", events_path="")["attribution"]
    assert a["rows"] == 1 and a["last_row"] == "2027-01-15"
    assert a["uncovered"] == [{"from": "2027-01-15", "to": "2027-01-22",
                               "why": "closing run 35 days after the exit: not measured"}]


def test_a_closing_row_within_a_week_of_the_exit_is_counted(tmp_path):
    """The closing run a few days after the exit holds the exit's week: it stays in, with the caveat that its week is
    counted whole."""
    rows = [dict(ROWS[0], as_of="2027-01-15"), dict(ROWS[1], as_of="2027-01-27")]
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed", rows=rows)
    e = ev.build(td, "2028-01-25", events_path="")
    assert e["attribution"]["rows"] == 2 and e["attribution"]["uncovered"] == []
    assert any("runs past" in c for c in e["caveats"])


def test_a_dropped_csv_row_is_not_silently_lost(tmp_path):
    """A row with no ret_since (a week whose numbers were missing) cannot be compounded; the next row runs from its
    as_of, so that week's return is gone. It must be named as not measured."""
    rows = [dict(ROWS[0], as_of="2027-01-15"), dict(ROWS[1], as_of="2027-01-22", ret_since=""),
            dict(ROWS[1], as_of="2027-01-29")]
    td = _ticker(tmp_path, trades=[("2027-01-08", "buy", 100, 100.0), ("2027-01-29", "sell", 100, 99.0)],
                 status="closed", rows=rows)
    e = ev.build(td, "2028-01-25", events_path="")
    assert {"from": "2027-01-15", "to": "2027-01-22",
            "why": "monitor row with no return (that week's numbers were missing): not measured"} \
        in e["attribution"]["uncovered"]
    assert any("2027-01-22" in c for c in e["caveats"])


def test_no_monitor_rows_is_not_shown_as_a_zero_return_on_page_one(tmp_path):
    """Fail loud: with no monitor row the attribution was never measured; page one says so and never prints
    +0.0% / $0.00."""
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed", rows=[])
    e = ev.build(td, "2028-01-25", events_path="")
    assert e["attribution"]["time"] is None and e["attribution"]["exposure"] is None
    plan = {"verdict": {"line": "x", "overall": "bad luck", "top_lessons": []},
            "four_outcomes": {"business": "right", "stock": "wrong"}}
    head = open(note.write(plan, e, "T", "2028-01-25", str(tmp_path), rules.load(LEDGER))).read().split("\n## ")[0]
    assert "+0.0%" not in head and "$0.00" not in head
    assert "not measured" in head and "no monitor row in the period" in head


def test_a_calc_alone_is_not_dated_process_evidence(case):
    """Hindsight rule: process evidence must be dated by a source; a bare calc has no date to check."""
    td, e, plan = case
    p = copy.deepcopy(plan)
    p["decisions"][0]["process_evidence"] = [{"text": "x", "anchor": "calc: 1 + 1", "date": "2027-01-03"}]
    assert any("dated source" in x for x in pm_check.check(p, e, td))


def test_a_dot_slash_brain_anchor_is_refused(case):
    """'./Brain/...' is the brain all the same: anchors must cite the raw layer."""
    td, e, plan = case
    p = copy.deepcopy(plan)
    p["where_wrong"][0]["anchor"] = "./Brain/thesis.md:1"
    assert any("raw source" in x for x in pm_check.check(p, e, td))


def test_a_scorecard_row_without_version_and_point_is_refused(case):
    """Adapted from the reviewer's 'a plan pm_check accepts renders': the fix makes every key note.py reads required,
    so a row with no version / point is now refused instead of accepted and crashing the note."""
    td, e, plan = case
    p = copy.deepcopy(plan)
    for x in p["thesis_scorecard"]:
        del x["version"], x["point"]
    del p["premortem"][0]["version"]
    out = pm_check.check(p, e, td)
    assert "thesis_scorecard 1: needs version" in out and "premortem 1: needs version" in out


def test_a_plan_pm_check_accepts_always_renders(case, tmp_path):
    """The note must never crash on a plan the gate passed: a plan cut down to exactly the required keys (every
    optional one gone) passes and renders."""
    td, e, plan = case
    p = {sec: [{k: x[k] for k in keys} for x in plan[sec]] for sec, keys in pm_check.REQUIRED.items()}
    p["decisions"] = [dict(x, process_evidence=[{"anchor": EARLY, "date": "2027-01-03"}]) for x in p["decisions"]]
    for sec, keys in pm_check.REQUIRED_OBJECTS.items():
        p[sec] = {k: plan[sec][k] for k in keys}
    p["key_drivers"] = [{"name": "GM", "base_view": "up", "what_happened": "down", "evidence": [{"anchor": EARLY}]}]
    p["discipline"] = [{"what": "x", "anchor": EARLY}]
    p["predicted_vs_actual"] = [{"item": "x", "predicted": "y", "predicted_anchor": "thesis v1", "actual": "z",
                                 "actual_anchor": EARLY}]
    p["process_changes"] = [{"rule": "R-301", "proposal": "x", "why": "y", "anchor": EARLY}]
    p["challenge_replies"] = [{"attack": 1, "reply": "conceded", "text": "x"}]
    p["idio_days"] = [{"date": "2027-01-19", "label": "unrelated", "why": "x", "anchor": EARLY}]
    e = dict(e, idio_days=[{"date": "2027-01-19", "sigmas": -2.8}])
    assert set(p) == set(pm_check.REQUIRED) | set(pm_check.REQUIRED_OBJECTS)
    assert pm_check.check(p, e, td) == []
    assert os.path.exists(note.write(p, e, "T", "2028-01-25", str(tmp_path), rules.load(LEDGER)))


def test_fired_id_as_a_list_is_a_problem_not_a_crash(case):
    td, e, plan = case
    fire = {"id": "long_trim", "date": "2027-01-15", "fired_id": "long_trim@2027-01-15", "says": "at trim"}
    e = dict(e, discipline=dict(e["discipline"], fired=[fire]))
    p = copy.deepcopy(plan)
    p["discipline"] = [{"fired_id": ["long_trim@2027-01-15"], "what": "x", "anchor": EARLY}]
    assert any("fired_id must be" in x for x in pm_check.check(p, e, td))


def test_retyped_exposure_dollars_are_refused(case):
    """Spec 6: no retyped attribution figures; the exposure-weighted dollars are attribution figures too."""
    td, e, plan = case
    p = copy.deepcopy(plan)
    p["four_outcomes"]["why"] = f"We made {note._money(e['attribution']['exposure']['total'])}."
    assert any("attribution" in x for x in pm_check.check(p, e, td))


def test_ladder_dollars_placeholder_is_money_not_a_percentage():
    """pm_check accepts {discipline.ladder_vs_first_fill.difference}; the note must show dollars, not +117000.0%."""
    ev_ = {"discipline": {"ladder_vs_first_fill": {"actual": 1170.0, "difference": 1170.0}}}
    out = note._fill("ladder gained {discipline.ladder_vs_first_fill.difference}", ev_, {})
    assert "$1,170.00" in out, out


def test_three_rs_and_the_attribution_agree_on_the_price_move(tmp_path):
    """No monitor row before the first trade: the three R's start at the first row's start price (backed out by its
    week's return), so they explain the same move as the attribution, and say how."""
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed")
    e = ev.build(td, "2028-01-25", events_path="")
    assert math.isclose(e["three_rs"]["price_change"], e["attribution"]["time"]["total"], abs_tol=1e-9)
    assert any("three R's start" in c for c in e["caveats"])


def test_one_late_anchor_among_several_is_caught(case):
    td, e, plan = case
    p = copy.deepcopy(plan)
    p["decisions"][0]["process_evidence"] = [{"text": "x", "anchor": f"{EARLY}; {LATE}", "date": "2027-01-03"}]
    assert any("hindsight" in x for x in pm_check.check(p, e, td))


def test_a_range_anchor_is_dated_by_its_file(case):
    td, e, plan = case
    p = copy.deepcopy(plan)
    p["decisions"][0]["process_evidence"] = [{"text": "x", "anchor": LATE.replace(":1", ":1-1"),
                                              "date": "2027-01-05"}]
    assert any("hindsight" in x or "dated" in x for x in pm_check.check(p, e, td))


def test_a_short_s_exposure_loses_when_the_stock_rises():
    rows = [{"as_of": "2027-01-15", "price": 105.0, "ret_since": 0.05, "rel_spx_since": 0.0, "rel_group_since": 0.0,
             "beta": 1.0}]
    a = ev.attribute(rows, "short", [{"date": "2027-01-08", "side": "short", "shares": 100, "price": 100.0},
                                      {"date": "2027-01-15", "side": "cover", "shares": 100, "price": 105.0}])
    assert abs(a["exposure"]["total"] - (-500.0)) < 1e-6


# ---------------------------------------------------------------- the tests the review asked for

def test_a_re_entry_is_judged_on_its_own_round_trip(tmp_path):
    """Spec 3: the latest round trip only; the earlier one had its own post-mortem. Its decisions are the ones the
    plan must cover."""
    trades = ROUND_TRIP + [("2027-02-01", "buy", 50, 90.0), ("2027-02-10", "sell", 50, 95.0)]
    td = _ticker(tmp_path, trades=trades, status="closed")
    e = ev.build(td, "2028-01-25", events_path="")
    assert e["period"] == {"start": "2027-02-01", "end": "2027-02-10"}
    assert [(d["id"], d["date"]) for d in e["decisions"]] == [("t1", "2027-02-01"), ("t2", "2027-02-10")]
    assert e["trip"]["shares"] == 50 and e["attribution"]["rows"] == 0
    out = pm_check.check({"decisions": []}, e, td)
    assert any("t1 (2027-02-01 buy)" in x for x in out)


def test_a_short_s_dollars_equal_its_pnl(tmp_path):
    """A short earns the opposite: weighted by the shares short at each week's start, the dollars add up to the
    trade log's own P&L when the weeks line up with the fills."""
    td = _ticker(tmp_path, trades=[("2027-01-08", "short", 100, 100.0), ("2027-01-22", "cover", 100, 99.75)],
                 status="closed")
    e = ev.build(td, "2028-01-25", events_path="")
    assert e["side"] == "short"
    assert math.isclose(e["attribution"]["exposure"]["total"], e["trip"]["pnl"], abs_tol=1e-6)
    assert math.isclose(e["trip"]["pnl"], 25.0)
    assert any("written for a long" in c for c in e["caveats"])


def test_a_row_on_the_entry_date_measures_the_week_before(tmp_path):
    """A row dated on the first trade measures the week before we owned it: it is the three R's starting point, not
    part of our return."""
    rows = [dict(ROWS[0], as_of="2027-01-08", price=100.0)] + ROWS
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed", rows=rows)
    e = ev.build(td, "2028-01-25", events_path="")
    assert e["attribution"]["first_row"] == "2027-01-15" and e["three_rs"]["start"]["as_of"] == "2027-01-08"


def _set_mtime(path, day):
    ts = dt.datetime.fromisoformat(day + "T12:00:00").timestamp()
    os.utime(path, (ts, ts))


def test_a_source_with_no_date_in_its_name_is_dated_by_its_file_time(case):
    """Plan P-7: a source named without a date is dated by its modified time, so it cannot be claimed as known
    before it existed."""
    td, e, plan = case
    os.makedirs(os.path.join(td, "Analyst Notes"))
    f = os.path.join(td, "Analyst Notes", "channel check.md")
    open(f, "w").write("Checks weak.\n")
    _set_mtime(f, "2027-01-20")
    p = copy.deepcopy(plan)
    p["decisions"][0]["process_evidence"] = [{"text": "x", "anchor": "Analyst Notes/channel check.md:1",
                                              "date": "2027-01-05"}]
    assert any("dated 2027-01-20" in x for x in pm_check.check(p, e, td))
    _set_mtime(f, "2027-01-02")
    p["decisions"][0]["process_evidence"][0]["date"] = "2027-01-03"
    assert pm_check.check(p, e, td) == []


def test_a_published_line_counts_only_in_a_web_excerpt(case):
    """Only the researcher's saved excerpts carry a 'Published:' date the check trusts; a company file is dated by its
    name, whatever its text says."""
    td, e, plan = case
    f = os.path.join(td, "Press Releases", "_md", "2027 Q1 T release 2027-01-20.md")
    open(f, "w").write("Published: 2027-01-01\nGM 60%.\n")
    p = copy.deepcopy(plan)
    p["decisions"][0]["process_evidence"] = [{"text": "x", "anchor": LATE, "date": "2027-01-05"}]
    assert any("is dated 2027-01-20" in x for x in pm_check.check(p, e, td))


def test_one_entry_may_cover_a_standing_tripwire_s_fires(case):
    """A trim tripwire that fires every week is one decision to judge: fired_ids lists them; coverage accepts it."""
    td, e, plan = case
    fires = [{"id": "long_trim", "date": d, "fired_id": f"long_trim@{d}", "says": "at trim", "rule": "R-301"}
             for d in ("2027-01-15", "2027-01-22")]
    e = dict(e, discipline=dict(e["discipline"], fired=fires))
    p = copy.deepcopy(plan)
    p["discipline"] = [{"fired_ids": ["long_trim@2027-01-15", "long_trim@2027-01-22"], "what": "held through",
                        "anchor": EARLY}]
    assert pm_check.check(p, e, td) == []


def test_suffixed_monitor_runs_fire_once(tmp_path):
    """Two runs on one day (a suffixed work folder) are one week's tripwires: dated by the folder's first ten
    characters, counted once."""
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed")
    for d in ("2027-01-15", "2027-01-15-run2"):
        os.makedirs(os.path.join(td, "Monitor", "_work", d))
        json.dump([{"id": "long_trim", "rule": "R-301", "says": "at trim", "suggests": "/track-review"}],
                  open(os.path.join(td, "Monitor", "_work", d, "trips.json"), "w"))
    fired = ev.build(td, "2028-01-25", events_path="")["discipline"]["fired"]
    assert [x["fired_id"] for x in fired] == ["long_trim@2027-01-15"]


def test_other_code_figures_are_not_typed(case):
    """Spec 6 'Numbers': the P&L, the money-weighted return and the three R's are code's figures too."""
    td, e, plan = case
    for typed, key in ((note._money(e["trip"]["pnl"]), "trip.pnl"), (f"{e['trip']['mwr']:+.1%}", "trip.mwr"),
                       (f"{e['three_rs']['end']['pe']:.1f}x", "three_rs.end.pe")):
        p = copy.deepcopy(plan)
        p["four_outcomes"]["why"] = f"It was {typed} in the end."
        assert any(key in x for x in pm_check.check(p, e, td)), key


def test_trip_placeholders_are_money():
    out = note._fill("{trip.pnl} on {trip.avg_cost}", {"trip": {"pnl": -25.0, "avg_cost": 100.0}}, {})
    assert out == "-$25.00 on $100.00"


def test_rules_from_the_fires_are_cited_and_tags_are_written_out(case, tmp_path):
    """PM-9: every rule in the PDF is written out, including the rules of the tripwires that fired and a rule id
    the analyst put in a tag field."""
    td, e, plan = case
    led = rules.load(LEDGER)
    e = dict(e, discipline=dict(e["discipline"], fired=[{"id": "long_trim", "date": "2027-01-15", "says": "at trim",
                                                         "fired_id": "long_trim@2027-01-15", "rule": "R-301"}]))
    p = copy.deepcopy(plan)
    p["discipline"] = [{"fired_id": "long_trim@2027-01-15", "what": "x", "anchor": EARLY}]
    p["lessons"][0]["bucket"] = "R-023 bucket"
    text = open(note.write(p, e, "T", "2028-01-25", str(tmp_path), led)).read()
    cited = text.split("## Rules cited", 1)[1]
    assert "**R-301**" in cited
    assert f"R-023 ({led['R-023']['rule']}) bucket" in text


def test_the_chart_draws_a_missing_group_with_the_market_and_says_so(tmp_path):
    rows = [dict(r, rel_group_since="") for r in ROWS]
    s, g, m = chart._series(rows)
    assert g == m
    evd = {"ticker": "T", "period": {"start": "2027-01-08", "end": "2027-01-22"}, "trades": [], "versions": [],
           "idio_days": []}
    out = chart.draw(evd, rows, str(tmp_path / "c.png"))
    assert len(out["notes"]) == 2 and "group" in out["notes"][0]


def test_the_cli_stops_cleanly(tmp_path):
    """A missing thesis or a pass without its close date is a stop said to the user, never a traceback."""
    script = os.path.join(HERE, "..", "scripts", "evidence.py")
    td = tmp_path / "T"
    (td / "Brain").mkdir(parents=True)
    r = subprocess.run([sys.executable, script, "--ticker-dir", str(td), "--as-of", "2028-01-25", "--out",
                        str(tmp_path / "e.json"), "--events", ""], capture_output=True, text=True)
    assert r.returncode == 1 and "stop" in json.loads(r.stdout) and "Traceback" not in r.stderr
    td2 = _ticker(tmp_path / "p", status="watch", versions=(("2027-01-05", "Watch"),))
    t = open(os.path.join(td2, "Brain", "thesis.md")).read().replace("status: watch", "status: closed") \
        .replace("since: 2027-01-05", "since:")
    open(os.path.join(td2, "Brain", "thesis.md"), "w").write(t)
    r = subprocess.run([sys.executable, script, "--ticker-dir", td2, "--as-of", "2028-01-25", "--out",
                        str(tmp_path / "e.json"), "--events", ""], capture_output=True, text=True)
    assert r.returncode == 1 and "date it was closed" in json.loads(r.stdout)["stop"]
