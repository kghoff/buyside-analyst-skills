"""Each tripwire only suggests a step (spec 4 step 6). Every test names the rule it encodes; a tripwire that fires for
the wrong status (a trim alert on a watch name) teaches the user to ignore them."""
import json
import os

import pages
import tripwires as tw

BASE = {"price": 80.0, "to_buy": None, "to_no_brainer": None, "to_trim": None, "idio_days": [], "group_rel_3m": 0.02,
        "quadrant": "unknown", "next_earnings": None, "as_of": "2026-12-07", "short": {}}


def fire(status, row=None, prev=None, **kw):
    r = {**BASE, **(row or {})}
    ctx = {"status": status, "today": "2026-12-07", "last_version_date": "2026-11-19", "prints_since": 0,
           "flags": [], **kw}
    return {x["id"] for x in tw.check(r, prev, ctx)}


def test_quiet_week_fires_nothing_for_any_status():
    for s in ("long", "short", "watch"):
        assert fire(s) == set(), s


def test_r214_watch_at_or_below_buy_price_suggests_review():
    assert "watch_buy" in fire("watch", {"price": 62.0, "to_buy": 62.84 / 62 - 1})
    assert "watch_buy" not in fire("watch", {"price": 64.0, "to_buy": 62.84 / 64 - 1})
    assert "watch_buy" not in fire("long", {"price": 62.0, "to_buy": 62.84 / 62 - 1})


def test_r215_watch_at_no_brainer_says_so():
    assert "watch_no_brainer" in fire("watch", {"price": 49.0, "to_buy": 0.28, "to_no_brainer": 49.43 / 49 - 1})
    assert "watch_no_brainer" not in fire("short", {"price": 49.0, "to_buy": 0.28, "to_no_brainer": 49.43 / 49 - 1})


def test_r301_long_at_trim_level():
    assert "long_trim" in fire("long", {"price": 113.0, "to_trim": 112 / 113 - 1})
    assert "long_trim" not in fire("long", {"price": 100.0, "to_trim": 112 / 100 - 1})
    assert "long_trim" not in fire("watch", {"price": 113.0, "to_trim": 112 / 113 - 1})


def test_r274_long_idio_drop_beyond_two_sigma():
    assert "long_idio_drop" in fire("long", {"idio_days": [{"date": "2026-12-04", "sigmas": -3.1}]})
    assert "long_idio_drop" not in fire("long", {"idio_days": [{"date": "2026-12-04", "sigmas": 3.1}]})
    assert "long_idio_drop" not in fire("watch", {"idio_days": [{"date": "2026-12-04", "sigmas": -3.1}]})


def test_r055_long_group_flip_against():
    assert "long_group_flip" in fire("long", {"group_rel_3m": -0.01}, prev={"group_rel_3m": "0.02"})
    assert "long_group_flip" not in fire("long", {"group_rel_3m": -0.01}, prev=None)
    assert "long_group_flip" not in fire("long", {"group_rel_3m": -0.01}, prev={"group_rel_3m": "-0.02"})
    assert "long_group_flip" not in fire("short", {"group_rel_3m": -0.01}, prev={"group_rel_3m": "0.02"})
    # model-momentum's boundary (momentum.flip): prev > 0 >= now. From exactly flat is no flip; down to flat is one.
    assert "long_group_flip" not in fire("long", {"group_rel_3m": -0.01}, prev={"group_rel_3m": "0"})
    assert "long_group_flip" in fire("long", {"group_rel_3m": 0.0}, prev={"group_rel_3m": "0.02"})


def test_r056_short_group_turns_confirmed():
    """'Confirmed' is model-momentum's quadrant (R-052), not just a rising tape: a rising group with falling estimates
    (peak on peak) has not turned against the short."""
    assert "short_group_confirmed" in fire("short", {"quadrant": "confirmed"}, prev={"quadrant": "peak on peak"})
    assert "short_group_confirmed" not in fire("short", {"quadrant": "peak on peak"}, prev={"quadrant": "off menu"})
    assert "short_group_confirmed" not in fire("short", {"quadrant": "confirmed"}, prev={"quadrant": "confirmed"})
    assert "short_group_confirmed" not in fire("long", {"quadrant": "confirmed"}, prev={"quadrant": "off menu"})


def test_r056_first_run_in_a_confirmed_group_still_warns_the_short():
    """No earlier row: a short already sitting in a confirmed neighborhood is the case R-056 warns about. The "first
    row" wording depends on there being no earlier row, not on last week's quadrant being blank."""
    def says(prev):
        return next(t["says"] for t in tw.check({**BASE, "quadrant": "confirmed"}, prev,
                                               {"status": "short", "today": "2026-12-07", "last_version_date": None,
                                                "prints_since": 0, "flags": []}) if t["id"] == "short_group_confirmed")
    assert "first monitor row" in says(None)
    assert "first monitor row" not in says({"as_of": "2026-11-30", "quadrant": ""})


def test_r320_short_crowding():
    assert "short_crowded" in fire("short", {"short": {"pct_float": 0.11, "days_to_cover": 4}})
    assert "short_crowded" not in fire("short", {"short": {"pct_float": 0.05, "days_to_cover": 4}})
    assert "short_crowded" not in fire("long", {"short": {"pct_float": 0.11, "days_to_cover": 4}})


def test_r320_short_days_to_cover_rising():
    """'Rising' is a house line beside the book's 10% (R-320); its label says so."""
    t = tw.check({**BASE, "short": {"days_to_cover": 4.5}}, {"days_to_cover": "3.2"},
                 {"status": "short", "today": "2026-12-07", "last_version_date": None, "prints_since": 0, "flags": []})
    assert t[0]["rule"] == "R-320 (rising: house line)"
    assert "short_dtc_rising" in fire("short", {"short": {"days_to_cover": 4.5}}, prev={"days_to_cover": "3.2"})
    assert "short_dtc_rising" not in fire("short", {"short": {"days_to_cover": 3.0}}, prev={"days_to_cover": "3.2"})
    assert "short_dtc_rising" not in fire("short", {"short": {"days_to_cover": 4.5}}, prev=None)
    assert "short_dtc_rising" not in fire("long", {"short": {"days_to_cover": 4.5}}, prev={"days_to_cover": "3.2"})


def test_r299_any_status_print_since_version_and_stale_review():
    for s in ("long", "short", "watch"):
        assert "print_since" in fire(s, prints_since=1)
        assert "review_due" in fire(s, last_version_date="2026-08-01")
        assert "driver_turning" in fire(s, flags=[{"kind": "driver_turning", "driver": "gross margin", "what": "x"}])
    assert "review_due" not in fire("watch", last_version_date="2026-11-19")
    assert "driver_turning" not in fire("long", flags=[{"kind": "tone_shift", "driver": None, "what": "x"}])


def test_r269_earnings_within_14_days():
    assert "earnings_soon" in fire("watch", {"next_earnings": "2026-12-15"})
    assert "earnings_soon" not in fire("watch", {"next_earnings": "2027-02-11"})
    s = [x for x in tw.check({**BASE, "next_earnings": "2026-12-15"}, None,
                             {"status": "long", "today": "2026-12-07", "last_version_date": "2026-11-19",
                              "prints_since": 0, "flags": []})]
    assert s[0]["suggests"] == "/model-earnings-before"


def test_every_trip_names_a_rule_or_says_it_is_a_house_line():
    r = {**BASE, "price": 49.0, "to_buy": 0.3, "to_no_brainer": 0.01}
    trips = tw.check(r, None, {"status": "watch", "today": "2026-12-07", "last_version_date": "2026-01-01",
                               "prints_since": 2, "flags": [{"kind": "driver_turning", "driver": "d", "what": "w"}]})
    assert trips and all(t["rule"].startswith("R-") or t["rule"].startswith("house") for t in trips)


def test_r299_prints_since_counts_releases_dated_after_the_version(tmp_path):
    pr = tmp_path / "Press Releases"
    pr.mkdir()
    for f in ("2027 Q4 DXCM release 2027-02-11.pdf", "2026 Q3 DXCM release 2026-10-29.pdf", "undated release.pdf",
              "2027 Q4 DXCM release 2027-02-11.md"):
        (pr / f).write_text("x")
    assert tw.prints_since(str(tmp_path), "2026-11-19") == 1
    assert tw.prints_since(str(tmp_path / "nowhere"), "2026-11-19") == 0


def test_r299_one_8k_with_two_exhibits_is_one_print(tmp_path):
    """collect-documents saves one file per 8-K exhibit (the release and, say, the CFO commentary as EX-99.2), so the
    count is of distinct release dates, not files: one print must not read as two."""
    pr = tmp_path / "Press Releases"
    pr.mkdir()
    for f in ("2026 Q4 DXCM release 2027-02-11.pdf", "2026 Q4 DXCM 2027-02-11 EX-99.2.pdf"):
        (pr / f).write_text("x")
    assert tw.prints_since(str(tmp_path), "2026-11-19") == 1
    trips = tw.check({**BASE}, None, {"status": "watch", "today": "2026-12-07", "last_version_date": "2026-11-19",
                                      "prints_since": 1, "flags": []})
    assert trips[0]["says"].startswith("1 earnings release date(s) since the last thesis version")


def test_cli_compares_with_the_newest_row_before_this_run(tmp_path):
    """Step 5 appends this run's row before the tripwires run, so 'previous' must be the newest row dated before this
    one: compared with itself, a flip could never fire."""
    import json
    import subprocess
    import sys
    import numbers_week as nw
    csvp = tmp_path / "monitor.csv"
    with open(csvp, "w", newline="") as f:
        import csv
        w = csv.DictWriter(f, fieldnames=nw.CSV_COLS)
        w.writeheader()
        w.writerow({"as_of": "2026-11-30", "group_rel_3m": "0.02"})
        w.writerow({"as_of": "2026-12-07", "group_rel_3m": "-0.01"})
    assert nw.previous(str(csvp), before="2026-12-07")["as_of"] == "2026-11-30"
    row = {**BASE, "group_rel_3m": -0.01}
    (tmp_path / "row.json").write_text(json.dumps(row))
    out = subprocess.run([sys.executable, tw.__file__, "--row", str(tmp_path / "row.json"), "--previous", str(csvp),
                          "--status", "long", "--last-version-date", "2026-11-19", "--ticker-dir", str(tmp_path),
                          "--today", "2026-12-07", "--out", str(tmp_path / "trips.json")],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert [t["id"] for t in json.loads((tmp_path / "trips.json").read_text())] == ["long_group_flip"]


def test_r299_without_numbers_the_document_and_age_tripwires_still_run(tmp_path):
    """Spec 8: Yahoo down must not hide a print since the last version or a stale thesis."""
    import json
    import subprocess
    import sys
    pr = tmp_path / "Press Releases"
    pr.mkdir()
    (pr / "2027 Q4 X release 2027-02-11.pdf").write_text("x")
    out = subprocess.run([sys.executable, tw.__file__, "--previous", str(tmp_path / "none.csv"), "--status", "long",
                          "--last-version-date", "2026-11-19", "--ticker-dir", str(tmp_path), "--today", "2027-02-20",
                          "--out", str(tmp_path / "trips.json")], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert {t["id"] for t in json.loads((tmp_path / "trips.json").read_text())} == {"print_since", "review_due"}


def test_tripwires_compare_with_the_last_completed_run_not_a_stopped_row(tmp_path):
    """A row dated after SINCE belongs to a run that never logged; last week's comparison is the logged run's row."""
    import csv
    import json
    import subprocess
    import sys
    import numbers_week as nw
    csvp = tmp_path / "monitor.csv"
    with open(csvp, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=nw.CSV_COLS)
        w.writeheader()
        w.writerow({"as_of": "2026-11-30", "group_rel_3m": "0.02"})
        w.writerow({"as_of": "2026-12-03", "group_rel_3m": "-0.03"})       # stopped run
    (tmp_path / "row.json").write_text(json.dumps({**BASE, "since": "2026-11-30", "group_rel_3m": -0.01}))
    subprocess.run([sys.executable, tw.__file__, "--row", str(tmp_path / "row.json"), "--previous", str(csvp),
                    "--status", "long", "--ticker-dir", str(tmp_path), "--today", "2026-12-07", "--out",
                    str(tmp_path / "trips.json")], check=True, capture_output=True)
    assert [t["id"] for t in json.loads((tmp_path / "trips.json").read_text())] == ["long_group_flip"]


def test_r274_idio_line_is_two_and_a_half_sigma():
    """The user set the idio line at 2.5 sigma on 2026-11-30: at 2 sigma noise alone suggested a review about every
    nine weeks per long; at 2.5 about every thirty. A -2.2 sigma day must not fire; a -2.6 sigma day must."""
    assert "long_idio_drop" not in fire("long", {"idio_days": [{"date": "2026-12-04", "sigmas": -2.2}]})
    assert "long_idio_drop" in fire("long", {"idio_days": [{"date": "2026-12-04", "sigmas": -2.6}]})


SFM_BACKFILL_FLAG = {"kind": "driver_turning", "driver": "Comparable store sales",
                     "what": "4Q26 is guided at -2% to -4%",
                     "entries": ["drivers/comparable-store-sales.md: 2026-10-28 4Q26 comps guided -2% to -4%",
                                 "guidance.md: 2026-10-28 Walk-down of the 4Q26 breadcrumb"]}


def test_r301_a_driver_turn_the_thesis_already_knew_suggests_no_review():
    """SFM's first live run: the librarian, filling an empty brain from history, flagged guide changes from October;
    the thesis version (2026-11-29) was written after them. Suggesting a review for news the thesis already priced
    teaches the user to ignore the tripwire. A flag counts only when one of its entries is dated after the version."""
    assert "driver_turning" not in fire("long", last_version_date="2026-11-29", flags=[SFM_BACKFILL_FLAG])
    later = {**SFM_BACKFILL_FLAG, "entries": SFM_BACKFILL_FLAG["entries"] + ["guidance.md: 2026-12-03 Guide cut"]}
    assert "driver_turning" in fire("long", last_version_date="2026-11-29", flags=[later])
    same_day = {**SFM_BACKFILL_FLAG, "entries": ["guidance.md: 2026-11-29 Guide cut"]}
    assert "driver_turning" not in fire("long", last_version_date="2026-11-29", flags=[same_day])


def test_r301_an_undated_driver_flag_still_counts_and_says_so():
    """Fail open: a flag whose entries carry no date cannot be shown to be old news, so it still suggests a review, and
    the trip says it was undated so the user knows why."""
    undated = {**SFM_BACKFILL_FLAG, "entries": ["guidance.md: the walk-down of the breadcrumb"]}
    trips = tw.check({**BASE}, None, {"status": "long", "today": "2026-12-07", "last_version_date": "2026-11-29",
                                      "prints_since": 0, "flags": [undated]})
    t = [x for x in trips if x["id"] == "driver_turning"]
    assert t and "undated" in t[0]["says"]
    assert "driver_turning" in fire("long", last_version_date="2026-11-29", flags=[{**SFM_BACKFILL_FLAG,
                                                                                    "entries": []}])


def test_r301_without_a_thesis_version_every_driver_flag_counts():
    """No version to compare with: nothing is known yet, so every driver flag counts."""
    assert "driver_turning" in fire("long", last_version_date=None, flags=[SFM_BACKFILL_FLAG])


def test_flag_dates_read_the_first_date_in_each_entry():
    assert tw.flag_is_new(SFM_BACKFILL_FLAG, "2026-10-27") == (True, False)
    assert tw.flag_is_new(SFM_BACKFILL_FLAG, "2026-10-28") == (False, False)
    assert tw.flag_is_new({"entries": ["management.md: no date here"]}, "2026-10-28") == (True, True)


def test_r909_a_tested_assumption_suggests_a_review_once_it_is_news():
    """R-909: when a source settles the catalyst behind a forecast assumption (a CMS decision against a base case that
    assumed none), the model and the call rest on something that is no longer true: suggest the re-underwrite. A
    backfill flag on history the thesis already knew is not news (the same rule as a turning driver)."""
    new = {"kind": "assumption_tested", "driver": None, "what": "CMS decided: base case assumed no decision",
           "entries": ["assumptions.md: 2026-12-20 CMS proposes coverage"]}
    old = {**new, "entries": ["assumptions.md: 2026-10-01 something the thesis knew"]}
    for s in ("long", "short", "watch"):
        assert "assumption_tested" in fire(s, flags=[new]), s
        assert "assumption_tested" not in fire(s, flags=[old]), s
    trip = [t for t in tw.check(BASE, None, {"status": "watch", "today": "2026-12-21", "last_version_date": "2026-11-19",
                                             "prints_since": 0, "flags": [new]}) if t["id"] == "assumption_tested"][0]
    assert trip["rule"] == "R-909" and trip["suggests"] == "/track-review"


def test_r909_a_thesis_resting_on_a_misread_assumption_suggests_a_new_pitch():
    """R-909: when the librarian finds the current thesis version states our base wrong (DXCM v2: 'a measured CMS ramp
    is already in our base' against a forecast that assumed no decision), the call and its levels rest on a premise our
    own files contradict. That is the pitch's to fix, not a re-underwrite: suggest /write-pitch. It counts whatever the
    entries' dates: the source that settles it (the forecast write-up) is usually older than the thesis it corrects."""
    f = {"kind": "premise_wrong", "driver": None, "what": "v2 point 1 says a CMS ramp is in the base; the forecast "
         "assumes no decision", "entries": ["debate.md: 2026-11-11 Settled: no CMS decision in the base"]}
    for s in ("long", "short", "watch"):
        assert "premise_wrong" in fire(s, flags=[f]), s
    trip = [t for t in tw.check(BASE, None, {"status": "watch", "today": "2026-12-07", "last_version_date": "2026-11-30",
                                             "prints_since": 0, "flags": [f]}) if t["id"] == "premise_wrong"][0]
    assert trip["rule"] == "R-909" and trip["suggests"] == "/write-pitch"


def test_closing_run_fires_only_the_way_on_to_the_postmortem():
    """The run on the day of the last sale only records the closing row (PM-5): any trim, buy, print or review
    suggestion on a position we no longer hold is noise; the one useful thing to say is to run the post-mortem."""
    r = {"as_of": "2028-01-22", "price": 120.0, "to_trim": -0.1, "to_buy": 0.2, "to_no_brainer": 0.1,
         "next_earnings": "2028-01-25", "idio_days": [{"date": "2028-01-20", "sigmas": -3.0}], "group_rel_3m": -0.01}
    flags = [{"kind": "driver_turning", "driver": "x", "what": "w", "entries": ["a: 2028-01-10 x"]},
             {"kind": "premise_wrong", "what": "w"},
             {"kind": "assumption_tested", "what": "w", "entries": ["a: 2028-01-10 x"]}]
    trips = tw.check(r, {"group_rel_3m": 0.02}, {"status": "closed", "today": "2028-01-22", "flags": flags,
                                                 "prints_since": 2, "last_version_date": "2027-01-01"})
    assert trips == [{"id": "postmortem_due", "rule": "R-256", "suggests": "/write-postmortem",
                      "says": "the position is closed: the closing row is recorded; run the post-mortem"}]


def test_closed_is_a_valid_cli_status():
    """A closing run must not crash the CLI on its own status."""
    import subprocess, sys, tempfile, os
    d = tempfile.mkdtemp()
    out = os.path.join(d, "t.json")
    p = subprocess.run([sys.executable, tw.__file__, "--previous", os.path.join(d, "none.csv"), "--status", "closed",
                        "--ticker-dir", d, "--today", "2028-01-22", "--out", out], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr


def test_monitor_plan_follows_the_trade_log():
    """Why each case: a name sold out gets one last row (the post-mortem reads its price path), then stops; a pass
    is never monitored; an open log is monitored on the side it holds, whatever the typed status."""
    trades = [{"date": "2027-01-10", "side": "buy", "shares": 10, "price": 5.0},
              {"date": "2027-03-01", "side": "sell", "shares": 10, "price": 6.0}]
    assert tw.monitor_plan("long", trades, last_row="2027-02-20") == {"run": True, "status": "closed",
                                                                     "why": "closing run"}
    assert tw.monitor_plan("long", trades, last_row="2027-03-01")["run"] is False
    assert tw.monitor_plan("closed", [], last_row="2027-03-01")["run"] is False
    assert tw.monitor_plan("long", trades[:1], last_row="2027-02-20") == {"run": True, "status": "long", "why": ""}
    assert tw.monitor_plan("long", [], last_row=None) == {"run": True, "status": "long", "why": ""}
    short = [{"date": "2027-01-10", "side": "short", "shares": 10, "price": 5.0}]
    assert tw.monitor_plan("watch", short, last_row=None)["status"] == "short"


def test_monitor_plan_share_math_is_exact():
    """Fractional fills that net to zero in Decimal but not in floats (0.1 + 0.2 - 0.3) are still a closed name."""
    t = [{"date": "2027-01-01", "side": "buy", "shares": 0.1, "price": 1, "shares_text": "0.1"},
         {"date": "2027-01-02", "side": "buy", "shares": 0.2, "price": 1, "shares_text": "0.2"},
         {"date": "2027-01-03", "side": "sell", "shares": 0.3, "price": 1, "shares_text": "0.3"}]
    assert tw.monitor_plan("long", t, last_row=None)["status"] == "closed"


def test_watch_after_a_close_keeps_being_monitored():
    """After the exit the user may keep watching the name (since on or after the last sale): it must not be skipped as
    closed forever, but it still gets the one closing row if no row covers the exit yet."""
    trades = [{"date": "2027-01-10", "side": "buy", "shares": 10, "price": 5.0},
              {"date": "2027-03-01", "side": "sell", "shares": 10, "price": 6.0}]
    assert tw.monitor_plan("watch", trades, "2027-03-01", since="2027-03-05") == {"run": True, "status": "watch",
                                                                                 "why": ""}
    assert tw.monitor_plan("watch", trades, "2027-02-20", since="2027-03-05")["status"] == "closed"
    assert tw.monitor_plan("watch", trades, None, since="2027-03-05")["why"] == "closing run"


def _plan_cli(tmp, csv_text="as_of,price\n2027-03-01,6\n"):
    import subprocess, sys
    (tmp / "m.csv").write_text(csv_text)
    p = subprocess.run([sys.executable, tw.__file__, "plan", "--brain", str(tmp / "Brain"), "--csv", str(tmp / "m.csv")],
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def test_plan_cli_reads_the_brain(tmp_path):
    """The skill acts on this JSON, so the CLI must agree with monitor_plan on a real brain."""
    import pages
    pages.ensure(str(tmp_path), "XYZ")
    b = str(tmp_path / "Brain")
    pages.add_trade(b, "2027-01-10", "buy", "10", "5")
    assert _plan_cli(tmp_path) == {"run": True, "status": "long", "why": ""}
    pages.add_trade(b, "2027-03-01", "sell", "10", "6")
    assert _plan_cli(tmp_path)["run"] is False        # the closing row of 2027-03-01 is recorded


def test_plan_cli_unreadable_block_skips_the_name_and_says_why(tmp_path):
    """A broken position block must skip the name with a reason, not crash the weekly run for every other ticker."""
    import pages
    pages.ensure(str(tmp_path), "XYZ")
    b = str(tmp_path / "Brain")
    t = open(os.path.join(b, "thesis.md")).read().replace("trades:", "trades:\n- garbage line")
    open(os.path.join(b, "thesis.md"), "w").write(t)
    r = _plan_cli(tmp_path)
    assert r["run"] is False and r["why"].startswith("position block unreadable")


def test_plan_cli_no_status_no_trades_waits_for_the_question(tmp_path):
    """An empty block means the position question was not answered yet; skip and say so."""
    import pages
    pages.ensure(str(tmp_path), "XYZ")
    r = _plan_cli(tmp_path)
    assert r == {"run": False, "status": None, "why": "no position status: answer the position question first"}


def test_r163_new_vendor_export_suggests_refreshing_the_street_models_tab(tmp_path):
    # Why: a new Canalyst or Visible Alpha file changes what the Street expects; the tab and the brain's expectations
    # page are stale until /model-street reruns, and the monitor is the run that notices new files.
    import os
    d = tmp_path / "Sellside Research" / "_Street Data"
    d.mkdir(parents=True)
    (d / "2026-11-06 Canalyst financial model - x.xlsx").write_bytes(b"x")
    (d / "_md").mkdir()
    (d / "_md" / "2026-11-06 Canalyst financial model - x.md").write_text("converted")
    assert tw.street_data_since(str(tmp_path), "2000-01-01") == 1          # the Markdown twin is not a second export
    assert tw.street_data_since(str(tmp_path), "2999-01-01") == 0
    assert tw.street_data_since(str(tmp_path), None) == 0
    trips = tw.check(BASE, None, {"status": "watch", "today": "2026-12-07", "street_data_new": 1, "since": "2026-11-30"})
    t = next(x for x in trips if x["id"] == "street_data_new")
    assert t["suggests"] == "/model-street" and t["rule"] == "R-163" and "2026-11-30" in t["says"]
