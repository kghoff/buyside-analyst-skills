"""The monitor's numbers decide which tripwires fire, so each is pinned on a hand-built series: the relative moves,
the idio days in daily sigmas (R-274), the revisions, the group's quadrant (R-052, for R-056) and the distance to the
thesis levels."""
import datetime as dt
import math
import random

import numbers_week as nw


def series(closes, start="2024-01-01"):
    d0 = dt.date.fromisoformat(start)
    days, d = [], d0
    while len(days) < len(closes):
        if d.weekday() < 5:
            days.append(d.isoformat())
        d += dt.timedelta(days=1)
    return {"dates": days, "close": closes, "adjclose": closes}


def flat_then(n, last):
    return [100.0] * (n - 1) + [last]


NO_LEVELS = {"buy": None, "no_brainer": None, "trim": None}


def week(stock, group_members, bench, since):
    return {"ticker": "X", "as_of": stock["dates"][-1], "since": since, "benchmark": "^SP500TR",
            "prices": {"X": stock, "^SP500TR": bench, **{f"M{i}": m for i, m in enumerate(group_members)}},
            "member_problems": {}, "street": {"trend": [], "changes": [], "short": {}, "next_earnings": None,
                                                "target_mean": None, "analysts": None, "price": stock["close"][-1]},
            "news": []}


def test_relative_moves_since_and_week():
    """The relative moves decide the group-flip tripwire and lead the note, so they must be R-051's ratio, (1 + stock)
    / (1 + benchmark) - 1, not a difference, and each against its own benchmark. A rising S&P keeps the two apart: with
    a flat one, a wrong formula or the wrong benchmark would still pass."""
    n = 560
    s = series([100 * 1.001 ** i for i in range(n)])
    g = [series([100.0] * n) for _ in range(3)]
    b = series([100 * 1.0005 ** i for i in range(n)])
    since = s["dates"][-5]        # first run: from the last close before `since` (dates[-6]), five daily steps
    r = nw.row(week(s, g, b, since), levels=NO_LEVELS, thesis_date=s["dates"][-60])
    assert math.isclose(r["ret_since"], 1.001 ** 5 - 1, rel_tol=1e-6)
    assert math.isclose(r["rel_spx_since"], 1.001 ** 5 / 1.0005 ** 5 - 1, rel_tol=1e-6)
    assert math.isclose(r["rel_group_since"], r["ret_since"], rel_tol=1e-9)
    assert math.isclose(r["ret_thesis"], 1.001 ** 60 - 1, rel_tol=1e-6)
    assert math.isclose(r["rel_spx_thesis"], 1.001 ** 60 / 1.0005 ** 60 - 1, rel_tol=1e-6)


def drop_series(n=560, drop_at=-1):
    """The group moves +/-1% a day; the stock follows with its own small noise and drops 10% on one day."""
    rnd = random.Random(7)
    base, stock = [100.0], [100.0]
    for i in range(1, n):
        g = 0.01 if i % 2 else -0.01
        base.append(base[-1] * (1 + g))
        stock.append(stock[-1] * (1 + g + rnd.gauss(0, 0.003)))
    k = n + drop_at if drop_at < 0 else drop_at
    stock[k] = stock[k - 1] * 0.90
    for i in range(k + 1, n):
        stock[i] = stock[i - 1] * (base[i] / base[i - 1])
    return series(stock), [series(base) for _ in range(3)], series(base)


def test_no_close_in_the_period_flags_no_day():
    """A run before the period has a single close (SINCE after the last bar) must not flag the last bar again."""
    s, g, b = drop_series()
    r = nw.row(week(s, g, b, "2099-01-01"), NO_LEVELS, s["dates"][-60])
    assert r["idio_days"] == []


def test_the_period_starts_at_the_last_rows_close_so_no_day_counts_twice():
    """Last week's run saw the close of its own as_of day; this week's return and idio days start after it."""
    n = 560
    s = series([100 * 1.001 ** i for i in range(n)])
    flat = series([100.0] * n)
    r = nw.row(week(s, [flat] * 3, flat, s["dates"][-5]), NO_LEVELS, s["dates"][-60], prev_as_of=s["dates"][-5])
    assert math.isclose(r["ret_since"], 1.001 ** 4 - 1, rel_tol=1e-6)
    s2, g2, b2 = drop_series()
    r2 = nw.row(week(s2, g2, b2, s2["dates"][-1]), NO_LEVELS, None, prev_as_of=s2["dates"][-1])
    assert r2["idio_days"] == []                       # last week's as_of day was already reported


def test_first_run_flags_idio_days_only_in_the_last_seven_days():
    """With no earlier row the period runs from the thesis, possibly months: flagging every old drop would set off the
    long tripwire for moves the thesis already knew. The note says so."""
    s, g, b = drop_series(drop_at=-20)
    first = nw.row(week(s, g, b, s["dates"][-60]), NO_LEVELS, None)
    assert first["idio_days"] == []
    assert any("last 7 calendar days" in x for x in first["data_notes"])
    later = nw.row(week(s, g, b, s["dates"][-60]), NO_LEVELS, None, prev_as_of=s["dates"][-61])
    assert s["dates"][-20] in [d["date"] for d in later["idio_days"]]


def test_idio_day_beyond_two_sigma_is_flagged():
    """A 10% drop on a day the group moves 1% is many daily idio sigmas (R-274): it must be flagged and dated. The
    stock carries its own small daily noise so its idio sigma is a real number, as it always is in the market."""
    n = 560
    rnd = random.Random(7)
    base, stock = [100.0], [100.0]
    for i in range(1, n):
        g = 0.01 if i % 2 else -0.01
        base.append(base[-1] * (1 + g))
        stock.append(stock[-1] * (1 + g + rnd.gauss(0, 0.003)))
    stock[-1] = stock[-2] * 0.90          # a 10% drop on the last day while the group moves +/-1%
    s, g = series(stock), [series(base) for _ in range(3)]
    r = nw.row(week(s, g, series(base), s["dates"][-3]), levels=NO_LEVELS, thesis_date=s["dates"][-60])
    assert r["idio_days"] and r["idio_days"][-1]["date"] == s["dates"][-1] and r["idio_days"][-1]["sigmas"] < -2
    assert all(d["date"] >= s["dates"][-3] for d in r["idio_days"])      # only days in the period
    assert 0.002 < r["idio_sigma_daily"] < 0.004                         # measured before the period, not diluted by it


def test_levels_distance():
    n = 560
    s = series(flat_then(n, 63.0))
    r = nw.row(week(s, [series([100.0] * n)] * 3, series([100.0] * n), s["dates"][-6]),
               levels={"buy": 62.84, "no_brainer": 49.43, "trim": 112.0}, thesis_date=s["dates"][-60])
    assert math.isclose(r["to_buy"], 62.84 / 63.0 - 1)
    assert r["price"] == 63.0


def test_revisions_from_trend():
    t = [{"period": "+1y", "end": "2027-12-31", "eps": {"current": 3.26, "7daysAgo": 3.25, "30daysAgo": 3.2,
          "90daysAgo": 3.1}, "revisions": {"upLast30days": 4, "downLast30days": 1}}]
    rv = nw.revisions(t)
    assert math.isclose(rv["+1y"]["chg_30d"], 3.26 / 3.2 - 1) and rv["+1y"]["up_30d"] == 4


def test_group_quadrant_is_model_momentums():
    """R-056 asks whether the short's group is 'confirmed'. That word is model-momentum's quadrant (R-052): the group's
    3-month move relative to the S&P sets the tape and the snapshot's revisions decide the numbers. A rising group
    with rising estimates is confirmed; the same tape with falling estimates is peak on peak."""
    n = 560
    up = series([100 * 1.002 ** i for i in range(n)])
    flat = series([100.0] * n)
    s = series([100.0] * n)
    w = week(s, [up] * 3, flat, s["dates"][-5])
    good = {"up": 3, "down": 0, "unchanged": 0, "counted": 3, "breadth": 1.0, "agg_ntm_change": 0.05}
    bad = {"up": 0, "down": 3, "unchanged": 0, "counted": 3, "breadth": 0.0, "agg_ntm_change": -0.05}
    assert nw.row(w, NO_LEVELS, s["dates"][-60], group={"revisions": good, "members": ["M0", "M1", "M2"], "revisions_counted": 3})["quadrant"] == "confirmed"
    assert nw.row(w, NO_LEVELS, s["dates"][-60], group={"revisions": bad, "members": ["M0", "M1", "M2"], "revisions_counted": 3})["quadrant"] == "peak on peak"
    assert nw.row(w, NO_LEVELS, s["dates"][-60])["quadrant"] == "unknown"        # no revisions, no quadrant


def test_missing_street_and_thesis_date_are_said_not_invented():
    """Spec 8: Yahoo failing part of the way leaves the fields empty and says so; nothing is filled in."""
    n = 560
    s = series([100.0] * n)
    w = week(s, [s] * 3, s, s["dates"][-5])
    w["street_problem"] = "quote down"
    w["member_problems"] = {"BAD": "No data"}
    r = nw.row(w, NO_LEVELS, None)
    assert r["ret_thesis"] is None
    assert any("quote down" in x for x in r["data_notes"]) and any("BAD" in x for x in r["data_notes"])
    c = nw.csv_row(r)
    assert c["eps_fy1"] is None and "eps_fy1" in c["missing"] and "ret_thesis" in c["missing"]


def test_csv_appends_one_header_and_reads_back_the_last_row(tmp_path):
    n = 560
    s = series([100.0] * n)
    r = nw.row(week(s, [s] * 3, s, s["dates"][-5]), NO_LEVELS, s["dates"][-60])
    p = str(tmp_path / "Monitor" / "monitor.csv")
    nw.append_csv(p, r)
    nw.append_csv(p, {**r, "as_of": "2099-01-01"})
    lines = open(p).read().splitlines()
    assert lines[0].split(",") == nw.CSV_COLS and len(lines) == 3
    assert nw.previous(p)["as_of"] == "2099-01-01"
    assert nw.previous(p, before="2099-01-01")["as_of"] == r["as_of"]
    assert nw.previous(str(tmp_path / "none.csv")) is None


def test_csv_with_other_columns_is_not_mixed(tmp_path):
    import pytest
    p = tmp_path / "monitor.csv"
    p.write_text("as_of,price\n2026-11-30,80\n")
    n = 560
    s = series([100.0] * n)
    with pytest.raises(SystemExit, match="other columns"):
        nw.append_csv(str(p), nw.row(week(s, [s] * 3, s, s["dates"][-5]), NO_LEVELS, None))


def _cli(*args):
    import subprocess
    import sys
    out = subprocess.run([sys.executable, nw.__file__, *map(str, args)], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out


def _brain(tmp_path, buy="90"):
    import os
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "lib", "brain"))
    import pages
    pages.ensure(str(tmp_path), "X")
    br = str(tmp_path / "Brain")
    pages.add_version(br, f"## v1 2026-01-02 (pitch)\n### Call\nCall: Watch\n### Levels\nbuy: {buy}\nno-brainer:\ntrim:\n")
    return br


def test_cli_reads_the_levels_and_appends_only_when_asked(tmp_path):
    """Step 5 computes the row; Step 9 appends it together with the brain's monitor log entry, so a run that stops in
    between leaves no CSV row the next run would start from."""
    import json
    br = _brain(tmp_path)
    csvp = tmp_path / "Monitor" / "monitor.csv"
    n = 560
    s = series([100.0] * n)
    (tmp_path / "week.json").write_text(json.dumps(week(s, [s] * 3, s, s["dates"][-5])))
    (tmp_path / "members.json").write_text(json.dumps({"revisions": {"up": 3, "down": 0, "agg_ntm_change": 0.02}}))
    _cli("--week", tmp_path / "week.json", "--brain", br, "--thesis-date", s["dates"][-60], "--members",
         tmp_path / "members.json", "--csv", csvp, "--out", tmp_path / "row.json")
    r = json.loads((tmp_path / "row.json").read_text())
    assert r["levels"]["buy"] == 90 and math.isclose(r["to_buy"], 90 / 100 - 1)
    assert any("first monitor run" in x for x in r["data_notes"])
    assert not csvp.exists()                                    # Step 5 never appends
    _cli("--append-only", tmp_path / "row.json", "--append-csv", csvp)
    assert nw.previous(str(csvp))["as_of"] == r["as_of"]
    # the next week: SINCE is the logged day of that run; the period starts at that row's close
    s2 = series([100.0] * n + [101.0])
    (tmp_path / "week.json").write_text(json.dumps(week(s2, [s2] * 3, s2, r["as_of"])))
    _cli("--week", tmp_path / "week.json", "--brain", br, "--csv", csvp, "--out", tmp_path / "row2.json")
    r2 = json.loads((tmp_path / "row2.json").read_text())
    assert r2["since_base"] == r["as_of"] and math.isclose(r2["ret_since"], 0.01)


def test_a_stopped_runs_row_does_not_start_the_period(tmp_path):
    """Belt and braces: a row written by a run that never logged (an older version, a hand edit) is dated after SINCE.
    The period must still start at the last logged run's close, so a 2-sigma drop between the two is flagged."""
    import csv
    import json
    br = _brain(tmp_path, buy="")
    s, g, b = drop_series(drop_at=-8)
    s0, x = s["dates"][-12], s["dates"][-4]
    csvp = tmp_path / "monitor.csv"
    with open(csvp, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=nw.CSV_COLS)
        wr.writeheader()
        wr.writerow({"as_of": s0})
        wr.writerow({"as_of": x})                               # the stopped run: no note, no log entry
    (tmp_path / "week.json").write_text(json.dumps(week(s, g, b, s0)))
    _cli("--week", tmp_path / "week.json", "--brain", br, "--csv", csvp, "--out", tmp_path / "row.json")
    r = json.loads((tmp_path / "row.json").read_text())
    assert r["since_base"] == s0
    assert s["dates"][-8] in [d["date"] for d in r["idio_days"]]


def test_normal_mode_refuses_to_append(tmp_path):
    import subprocess
    import sys
    out = subprocess.run([sys.executable, nw.__file__, "--week", "w.json", "--brain", "b", "--out", "r.json",
                          "--append-csv", "m.csv"], capture_output=True, text=True, cwd=tmp_path)
    assert out.returncode != 0 and "--append-only" in out.stderr


def test_revisions_keep_the_sign_on_a_negative_base():
    """A loss narrowing from -1.00 to -0.50 is an upward revision; now / ago - 1 would print it as -50%. The house
    measure is model-momentum's revision(): (now - ago) / |ago| on a negative base."""
    t = [{"period": "0y", "eps": {"current": -0.5, "30daysAgo": -1.0, "90daysAgo": 0.0}, "revisions": {}}]
    rv = nw.revisions(t)["0y"]
    assert math.isclose(rv["chg_30d"], 0.5)
    assert rv["chg_90d"] is None                     # no meaningful % change from zero


def test_members_without_a_full_window_are_counted_and_said():
    """A group return quietly built from fewer names than the basket misleads: a newly listed member has no 12-1
    window. The row keeps how many members each window used, and the data notes name the shortfall."""
    n = 560
    flat = series([100.0] * n)
    young = {k: v[-100:] for k, v in series([100.0] * n).items()}       # listed about 100 trading days ago
    s = series([100.0] * n)
    r = nw.row(week(s, [flat, flat, young], flat, s["dates"][-5]), NO_LEVELS, s["dates"][-60])
    assert r["members_used"]["since"] == 3 and r["members_used"]["m12_1"] == 2
    assert any("1 of 3 member(s) left out of the 12-1" in x for x in r["data_notes"])
    assert not any("left out of the since" in x for x in r["data_notes"])


def test_benchmark_a_day_ahead_of_the_stocks_keeps_the_group_quadrant():
    """After the close Yahoo posts the index's bar for the day before the stocks' (seen 2026-11-30: ^SP500TR had the
    day, SFM and every member stopped at the Friday). The 3-month window must end at the stock's last close, not the
    benchmark's: ending a day later leaves every member without a full window, the group's 3-month move is lost and
    the quadrant R-056 reads turns 'unknown' on every evening run."""
    n = 560
    up = series([100 * 1.002 ** i for i in range(n)])
    s = series([100.0] * n)
    ahead = series([100.0] * (n + 1))                     # the benchmark has one more day than the stock and members
    good = {"up": 3, "down": 0, "unchanged": 0, "counted": 3, "breadth": 1.0, "agg_ntm_change": 0.05}
    r = nw.row(week(s, [up] * 3, ahead, s["dates"][-5]), NO_LEVELS, s["dates"][-60],
               group={"revisions": good, "members": ["M0", "M1", "M2"], "revisions_counted": 3})
    assert r["members_used"]["m3"] == 3
    assert r["group_rel_3m"] is not None and r["group_rel_3m"] > 0
    assert r["quadrant"] == "confirmed"


def test_group_problems_become_data_notes():
    """members.py failing, or a quadrant built from fewer names than the group, must be visible in the note: the
    reader compares it with model-momentum's tab."""
    n = 560
    s = series([100.0] * n)
    w = week(s, [], s, s["dates"][-5])
    r = nw.row(w, NO_LEVELS, None, group={"error": "no universe snapshot", "members": []})
    assert r["quadrant"] == "unknown"
    assert any("no group measures: no universe snapshot" in x for x in r["data_notes"])
    rev = {"up": 2, "down": 0, "unchanged": 0, "counted": 2, "breadth": 1.0, "agg_ntm_change": 0.02}
    r2 = nw.row(week(s, [s] * 3, s, s["dates"][-5]), NO_LEVELS, None,
                group={"revisions": rev, "members": ["A", "B", "C"], "revisions_counted": 2})
    assert any("revisions count 2 of the 3 group members" in x for x in r2["data_notes"])


def _drop_last(m):
    return {k: v[:-1] for k, v in m.items()}


def test_members_yet_to_post_the_last_close_move_the_row_back_a_day():
    """DXCM, the evening of 2026-11-30: the stock and the S&P had the day, 10 of 33 members did not yet. Ending the
    windows at the stock's last close left those 10 out of every short window (since, since-thesis, YTD, 3-month), so
    the group return quietly rested on 23 names. The row ends instead at the last close most of the group has posted,
    and everything in it (price, windows, idio days) is measured to that day; the stock's late close waits for next
    week, whose period starts after this row's as_of."""
    s, g, b = drop_series(drop_at=-1)                  # the stock's 10% drop is on the day most members lack
    members = [g[0]] * 23 + [_drop_last(g[0])] * 10
    r = nw.row(week(s, members, b, s["dates"][-3]), NO_LEVELS, s["dates"][-60], prev_as_of=s["dates"][-4])
    end = s["dates"][-2]
    assert r["as_of"] == end
    assert r["price"] == s["close"][-2]
    assert r["members_used"] == {"since": 33, "thesis": 33, "ytd": 33, "m3": 33, "m12_1": 33}
    assert not any("left out" in x for x in r["data_notes"])
    assert f"measured to {end}, the last close most of the group has posted (the stock has {s['dates'][-1]})" \
        in r["data_notes"]
    assert all(d["date"] <= end for d in r["idio_days"])      # the late day is next week's, not flagged twice
    assert math.isclose(r["ret_since"], s["close"][-2] / s["close"][-4] - 1, rel_tol=1e-9)


def test_one_stale_member_does_not_drag_the_row_back():
    """A halted or stale member must not hold the whole row a day behind: 9 of 10 (90%) have the stock's last close, so
    the row ends there and the stale member is left out and named, as before."""
    n = 560
    s = series([100 * 1.001 ** i for i in range(n)])
    flat = series([100.0] * n)
    stale = {k: v[:-3] for k, v in flat.items()}
    r = nw.row(week(s, [flat] * 9 + [stale], flat, s["dates"][-5]), NO_LEVELS, s["dates"][-60])
    assert r["as_of"] == s["dates"][-1] and r["price"] == s["close"][-1]
    assert r["members_used"]["since"] == 9
    assert any("1 of 10 member(s) left out of the since-the-last-look" in x for x in r["data_notes"])
    assert not any(x.startswith("measured to") for x in r["data_notes"])


def test_the_row_falls_back_to_the_stocks_last_close_when_the_group_never_catches_up():
    """No day in the stock's last 5 has 90% of the group: the row keeps the stock's last close (the shortfall is
    reported member by member) rather than reaching back weeks."""
    n = 560
    s = series([100.0] * n)
    flat = series([100.0] * n)
    old = {k: v[:-10] for k, v in flat.items()}
    r = nw.row(week(s, [flat] * 2 + [old] * 8, flat, s["dates"][-5]), NO_LEVELS, s["dates"][-60])
    assert r["as_of"] == s["dates"][-1]
