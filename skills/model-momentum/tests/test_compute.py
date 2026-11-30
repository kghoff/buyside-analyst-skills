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


def _copy(fixture, **rows):
    """The fixture with some rows replaced (a deep-enough copy: the session fixture stays as it is)."""
    snap, cls, grp, codes = fixture
    return {**snap, "rows": {**snap["rows"], **rows}}, cls, grp, codes


def test_the_own_group_is_ranked_on_the_numbers_the_tab_shows(fixture):
    """I1: the rank sits beside the group's measures on the tab, so it must rank those numbers (ex-stock, extras in),
    not a different basket. Here the universe's G1 code holds the stock and three weak names (O0-O2): ranked on that
    basket the group would come last; ranked on the tab's numbers (G0-G4, strong) it comes first."""
    snap, cls, grp, _ = fixture
    codes = {"AAA": {"sub_industry": "G1"}, **{f"O{i}": {"sub_industry": "G1"} for i in range(3)},
             **{t: {"sub_industry": "G9"} for t in ("O3", "O4", "G0")}}
    r = c.result("AAA", snap, cls, grp, codes)
    assert r["ranks"]["of"] == 2
    assert r["ranks"]["m3"] == 1 and r["ranks"]["m12_1"] == 1


def test_a_folded_share_class_adds_its_shares_to_the_group_ntm_earnings(fixture):
    """C1: one company's NTM earnings are its EPS times every class's shares; counting only the kept class would
    under-weight it in the group's NTM earnings change."""
    snap, cls, grp, codes = fixture
    rows = dict(snap["rows"])
    rows["G0"] = {**rows["G0"], "estimates": {"fy1": {"end": "2026-12-31", "now": 3.0, "d90": 2.0},
                                               "fy2": {"end": "2027-12-31", "now": 3.3, "d90": 2.2}}}
    rows["GX"] = {**rows["G0"], "valuation": {"price": 50.0, "shares": 3e8}}      # G0's other class
    s2 = {**snap, "rows": rows}
    r = c.result("AAA", s2, cls, {**grp, "folded": {"G0": ["GX"]}}, codes)
    want = {t: rows[t] for t in grp["members"]}
    want["G0"] = {**rows["G0"], "valuation": {**rows["G0"]["valuation"], "shares": 1e8 + 3e8}}
    assert r["group"]["revisions"]["agg_ntm_change"] == pytest.approx(
        m.group_revisions(want, snap["as_of"])["agg_ntm_change"])
    assert "GX" not in [n["ticker"] for n in r["neighbors"]]


def test_a_member_without_prices_stays_in_the_revisions_and_is_counted_out_of_the_returns(fixture):
    """I2: a failed price fetch must not make a member vanish uncounted; its estimates still say how the numbers
    moved."""
    snap, cls, grp, codes = _copy(fixture, G1={**fixture[0]["rows"]["G1"], "prices": None})
    r = c.result("AAA", snap, cls, grp, codes)
    G = r["group"]
    assert G["n"] == 5 and G["revisions"]["counted"] == 5
    assert G["prices_left_out"] == 1 and G["no_prices"] == ["G1"]
    nb = next(x for x in r["neighbors"] if x["ticker"] == "G1")
    assert nb["m3"] is None and nb["pe_90d"] is None and nb["ntm_rev"] is not None


def test_the_snapshot_carries_why_it_may_not_be_current(fixture):
    """I3: a rejected newer run leaves stale_reason set though the snapshot is young: it must reach the report."""
    snap, cls, grp, codes = fixture
    s2 = {**snap, "stale_reason": "the 2026-11-28 snapshot was rejected (x)", "rejected": [{"day": "2026-11-28"}],
          "age_days": 2}
    r = c.result("AAA", s2, cls, grp, codes)
    assert r["snapshot"]["stale_reason"].startswith("the 2026-11-28 snapshot was rejected")
    assert r["snapshot"]["rejected"] == [{"day": "2026-11-28"}] and r["snapshot"]["age_days"] == 2


def test_a_kept_share_class_without_estimates_takes_its_twins():
    """The fold keeps a class before the data is read; on 2026-11-30 it kept FOX (no Yahoo estimates) over FOXA,
    which dropped Fox from every revision count. The company now takes FOXA's estimates and still counts once."""
    est = {"fy1": {"end": "2026-12-31", "now": 2.0, "d90": 1.8}, "fy2": {"end": "2027-12-31", "now": 2.2, "d90": 2.0}}
    px = {"dates": ["2026-11-27"], "close": [10.0], "adjclose": [10.0]}
    snap = {"rows": {"FOX": {"estimates": None, "prices": px, "valuation": {"shares": 200.0, "price": 10.0}},
                     "FOXA": {"estimates": est, "prices": px, "valuation": {"shares": 300.0, "price": 10.0}}}}
    out = c._sub(snap, ["FOX"], {"FOX": ["FOXA"]})
    assert list(out) == ["FOX"]
    assert out["FOX"]["estimates"] == est and out["FOX"]["borrowed"] == {"estimates": "FOXA"}
    assert out["FOX"]["valuation"]["shares"] == 500.0, "both classes' shares, counted once"


def test_a_kept_class_with_its_own_estimates_borrows_nothing():
    est = {"fy1": {"end": "2026-12-31", "now": 2.0, "d90": 1.8}, "fy2": None}
    snap = {"rows": {"GOOG": {"estimates": est, "prices": {"dates": []}, "valuation": {"shares": 5.0}},
                     "GOOGL": {"estimates": {"fy1": None}, "prices": {"dates": []}, "valuation": {"shares": 6.0}}}}
    out = c._sub(snap, ["GOOG"], {"GOOG": ["GOOGL"]})
    assert "borrowed" not in out["GOOG"] and out["GOOG"]["estimates"] == est
    assert out["GOOG"]["valuation"]["shares"] == 11.0
