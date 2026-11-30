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
    n = 560
    s = series([100 * 1.001 ** i for i in range(n)])
    g = [series([100.0] * n) for _ in range(3)]
    b = series([100.0] * n)
    since = s["dates"][-5]        # measured from the last close before `since` (dates[-6]): five daily steps
    r = nw.row(week(s, g, b, since), levels=NO_LEVELS, thesis_date=s["dates"][-60])
    assert math.isclose(r["ret_since"], 1.001 ** 5 - 1, rel_tol=1e-6)
    assert math.isclose(r["rel_spx_since"], r["ret_since"], rel_tol=1e-9)
    assert math.isclose(r["rel_group_since"], r["ret_since"], rel_tol=1e-9)
    assert math.isclose(r["ret_thesis"], 1.001 ** 60 - 1, rel_tol=1e-6)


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
    assert nw.row(w, NO_LEVELS, s["dates"][-60], group_rev=good)["quadrant"] == "confirmed"
    assert nw.row(w, NO_LEVELS, s["dates"][-60], group_rev=bad)["quadrant"] == "peak on peak"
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
