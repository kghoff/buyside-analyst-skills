import pytest

import compute as c
import momentum as m


def run(fixture, **kw):
    snap, cls, grp, codes = fixture
    return c.result("AAA", snap, cls, grp, codes, **kw)


def test_group_measure_is_the_relative_equal_weighted_return(fixture):
    snap, cls, grp, codes = fixture
    r = run(fixture)
    W = m.windows(snap["benchmark_prices"]["dates"])
    series = [snap["rows"][t]["prices"] for t in grp["members"]]
    g, _, _ = m.group_return(series, *W["m3"])
    assert r["group"]["m3"] == pytest.approx(m.relative(g, m.window_return(snap["benchmark_prices"], *W["m3"])))
    assert r["group"]["m3"] > 0, "the fixture's group is built to be in favor"


def test_quadrant_and_overlay_follow_the_group_measures(fixture):
    r = run(fixture)
    q = m.quadrant(r["group"]["m3"], r["group"]["m12_1"], r["group"]["revisions"])
    assert r["quadrant"] == q and r["overlay"] == m.overlay(q, r["group"]["m12_1"])
    assert q["quadrant"] == "confirmed" and r["overlay"]["short"] == "confirmed"


def test_the_stronger_group_ranks_first_of_two(fixture):
    r = run(fixture)
    assert r["ranks"]["of"] == 2, "the 2-member sub-industry is too thin to rank"
    assert r["ranks"]["m3"] == 1 and r["ranks"]["m12_1"] == 1


def test_neighbors_exclude_the_stock_and_are_relative_returns(fixture):
    snap = fixture[0]
    r = run(fixture)
    assert "AAA" not in [n["ticker"] for n in r["neighbors"]]
    n = next(x for x in r["neighbors"] if x["ticker"] == "G0")
    W = m.windows(snap["benchmark_prices"]["dates"])
    want = m.relative(m.window_return(snap["rows"]["G0"]["prices"], *W["m3"]), m.window_return(snap["benchmark_prices"], *W["m3"]))
    assert n["m3"] == pytest.approx(want)
    assert next(x for x in r["neighbors"] if x["ticker"] == "G4")["extra"] is True


def test_a_same_day_rerun_replaces_that_days_history_row(fixture):
    first = run(fixture)
    again = run(fixture, history=first["history"])
    assert len(again["history"]) == 1 and again["history"][0]["as_of"] == "2026-11-27"
    older = [{"as_of": "2026-10-30", "m3": -0.02, "quadrant": "early", "label": "x", "long": "half", "short": "mixed"}]
    r = run(fixture, history=older)
    assert len(r["history"]) == 2 and "turned positive" in r["flip"]


def test_fall15_is_minus_15_percent_times_beta(fixture):
    r = run(fixture)
    assert r["stock"]["beta"] is not None and 1.0 < r["stock"]["beta"] < 2.0
    assert r["fall15"] == pytest.approx(-0.15 * r["stock"]["beta"])


def test_a_stock_missing_from_the_snapshot_stops_and_names_it(fixture):
    snap, cls, grp, codes = fixture
    with pytest.raises(SystemExit, match="ZZZ"):
        c.result("ZZZ", snap, cls, grp, codes)
