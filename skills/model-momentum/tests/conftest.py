"""Fixture universe: a 6-year weekday calendar, a benchmark, five members in the stock's group and five in other
groups (two sub-industries), each row shaped like the universe CLI's: {prices, estimates, valuation}."""
import datetime as dt
import random

import pytest

AS_OF = "2026-11-27"


def cal():
    out, d = [], dt.date(2021, 1, 4)
    while d <= dt.date(2026, 11, 27):
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += dt.timedelta(1)
    return out


def series(cal, shocks, beta, drift, seed):
    rnd = random.Random(seed)
    px = [100.0]
    for g in shocks:
        px.append(px[-1] * (1 + drift + beta * g + rnd.gauss(0, 0.004)))
    return {"dates": cal, "close": px, "adjclose": px}


def _est(now, d90):
    return {"fy1": {"end": "2026-12-31", "now": now, "d90": d90}, "fy2": {"end": "2027-12-31", "now": now * 1.1, "d90": d90 * 1.1}}


def _row(prices, now, d90, extra=False):
    return {"prices": prices, "estimates": _est(now, d90), "extra": extra,
            "valuation": {"price": prices["close"][-1], "shares": 1e8}}


@pytest.fixture(scope="session")
def fixture():
    c = cal()
    rnd = random.Random(3)
    shocks = [rnd.gauss(0, 0.01) for _ in c[1:]]
    bench = series(c, shocks, 1.0, 0.0002, 1)
    rows, codes = {}, {}
    rows["AAA"] = _row(series(c, shocks, 1.5, 0.0002, 10), 3.0, 2.9)
    codes["AAA"] = {"sub_industry": "G1"}
    for i in range(5):                                   # the stock's group: strong tape, estimates rising
        rows[f"G{i}"] = _row(series(c, shocks, 1.0, 0.0010, 20 + i), 2.0, 1.8, extra=(i == 4))
        codes[f"G{i}"] = {"sub_industry": "G1"}
    for i in range(5):                                   # elsewhere: weak tape; G2 has 3 members, G3 has 2 (too few to rank)
        rows[f"O{i}"] = _row(series(c, shocks, 1.0, -0.0006, 40 + i), 2.0, 2.2)
        codes[f"O{i}"] = {"sub_industry": "G2" if i < 3 else "G3"}
    snap = {"as_of": AS_OF, "universe": "S&P 500", "benchmark": "^SP500TR", "survivorship": "x", "stale": False,
            "benchmark_prices": bench, "rows": rows}
    cls = {k: {"code": "1", "name": n} for k, n in (("sector", "Sec"), ("industry_group", "IG"), ("industry", "Ind"),
                                                    ("sub_industry", "Sub"))}
    grp = {"level": "sub_industry", "code": "G1", "name": "Sub", "members": [f"G{i}" for i in range(5)],
           "extras": ["G4"], "why": ["fixture"],
           "trade_wind": {"code": "IG", "name": "IG", "members": [f"G{i}" for i in range(4)] + ["O0", "O1"]}}
    return snap, cls, grp, codes


def trim(series, since):
    """A price series from `since` on, as the universe CLI's read --since trims it."""
    if not series or not since:
        return series
    i = next((k for k, d in enumerate(series["dates"]) if d >= since), len(series["dates"]))
    return {k: v[i:] for k, v in series.items()}


def fake_node(fixture, calls=None, status=None, refresh=None, extras=None, security=None):
    """Stands in for group.node: answers the universe and GICS CLIs from the fixture snapshot (no Node, no network),
    shaped as the real ones answer: a read with no tickers is every member and no extras; a ticker in neither is a
    null row; --since trims every price series, the benchmark's too. Every universe member is in G1 / G2 / G3 under
    one industry and industry group (I1 / IG1) unless its codes entry names another `industry` / `industry_group`;
    G4 is an earlier extra. status / refresh / extras = the universe status, refresh and --extras answers; security =
    {ticker: name}."""
    import os
    snap, _, _, codes = fixture
    name_of = lambda t: (security or {}).get(t, f"{t} Inc.")   # noqa: E731
    level_of = lambda t, lv: codes[t].get(lv, {"industry": "I1", "industry_group": "IG1"}.get(lv))   # noqa: E731

    def cls(t):
        sub = codes[t]["sub_industry"]
        return {"status": "official", "security": name_of(t), "sector": {"code": "S1", "name": "Sec"},
                "industry_group": {"code": level_of(t, "industry_group"), "name": "IG"},
                "industry": {"code": level_of(t, "industry"), "name": "Ind"},
                "sub_industry": {"code": sub, "name": f"Sub {sub}"}}

    def run(script, *args, timeout=None):
        name, (cmd, *rest) = os.path.basename(script), (args or ("",))
        if calls is not None:
            calls.append((name, *args))
        if name == "universe-cli.mjs" and cmd == "status":
            return 0, status or {"as_of": snap["as_of"], "stale": False}, ""
        if name == "universe-cli.mjs" and cmd == "read":
            prices = "--no-prices" not in rest
            since = rest[rest.index("--since") + 1] if "--since" in rest else None
            want = [t for i, t in enumerate(rest) if not t.startswith("--") and (i == 0 or rest[i - 1] != "--since")]
            if not want:
                want = [t for t, r in snap["rows"].items() if not r.get("extra")]
            rows = {t: None if snap["rows"].get(t) is None else
                    ({**snap["rows"][t], "prices": trim(snap["rows"][t]["prices"], since)} if prices
                     else {k: v for k, v in snap["rows"][t].items() if k != "prices"})
                    for t in want}
            return 0, {**snap, "benchmark_prices": trim(snap["benchmark_prices"], since), "rows": rows}, ""
        if name == "gics-cli.mjs" and cmd == "lookup":
            return 0, {t: cls(t) for t in rest if t in codes}, ""
        if name == "gics-cli.mjs" and cmd == "members":
            level, code = rest[0], rest[1]
            ts = [t for t in codes if (codes[t]["sub_industry"] if level == "sub_industry" else level_of(t, level)) == code]
            return 0, {"code": code, "name": f"{level} {code}",
                       "members": [{"ticker": t, "security": name_of(t)} for t in ts]}, ""
        if name == "refresh_universe.mjs" and cmd == "--extras":
            return 0, {"as_of": snap["as_of"], "rows": {t: (extras or {}).get(t, {"problems": []}) for t in rest}}, ""
        if name == "refresh_universe.mjs":
            return 0, refresh or {"refreshed": True, "as_of": snap["as_of"]}, ""
        raise AssertionError(f"unexpected node call {name} {args}")
    return run
