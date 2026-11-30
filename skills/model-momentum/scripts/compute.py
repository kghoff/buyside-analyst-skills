# skills/model-momentum/scripts/compute.py
"""Snapshot -> the result dict the tab, the note and model-short read (spec 4.1-4.2). Pure apart from the reader
callables passed in (group.py's), so the tests feed it fixture snapshots.

usage (from build.py): result(ticker, snap, cls, grp, all_codes, history, folded=...)
  snap      = universe read for the stock, the group, the industry group and every universe member (ranks)
  cls       = GICS classification of the stock
  grp       = group.choose(...)
  all_codes = {ticker: {level: code}} for every universe member (one gics lookup call), share classes folded
  history   = earlier runs from W/history.json (one row per universe snapshot)
  folded    = {kept: [folded listings]} of the ranks' share-class folds (build.all_codes)

A member with no prices (its fetch failed) stays in the revision measures and is counted out of the returns."""
import datetime as dt

import momentum as m


def _sub(snap, tickers, folded=None):
    """The snapshot rows of those tickers that have one, prices or not. A kept share class carries its folded
    listings' shares (one company: its NTM earnings are EPS x every class's shares). The fold picks the kept class
    before anything is read, so when the kept class has no estimates or no prices on Yahoo and a folded class does
    (FOX vs FOXA, UA vs UAA on 2026-11-30), the company takes them from that class (`borrowed` says which): one
    company's classes trade together and share one EPS."""
    out = {}
    for t in tickers:
        r = snap["rows"].get(t)
        if not r:
            continue
        twins = [snap["rows"].get(f) for f in (folded or {}).get(t, ())]
        twins = [(f, x) for f, x in zip((folded or {}).get(t, ()), twins) if x]
        borrowed = {}
        for key in ("estimates", "prices"):
            if not r.get(key):
                src = next(((f, x) for f, x in twins if x.get(key)), None)
                if src:
                    r = {**r, key: src[1][key]}
                    borrowed[key] = src[0]
        if not (r.get("valuation") or {}).get("shares"):
            src = next(((f, x) for f, x in twins if (x.get("valuation") or {}).get("shares")), None)
            if src:
                r = {**r, "valuation": {**(r.get("valuation") or {}), **src[1]["valuation"]}}
                borrowed["valuation"] = src[0]
                twins = [(f, x) for f, x in twins if f != src[0]]
        add = [((x.get("valuation") or {}).get("shares")) for f, x in twins]
        add = [x for x in add if x]
        if add and (r.get("valuation") or {}).get("shares"):
            r = {**r, "valuation": {**r["valuation"], "shares": r["valuation"]["shares"] + sum(add)}}
        if borrowed:
            r = {**r, "borrowed": borrowed}
        out[t] = r
    return out


def _px(rows):
    """The price series of the rows that have prices (basket_weekly takes series, not rows)."""
    return [r["prices"] for r in rows.values() if r.get("prices")]


def _rel(r, bench, w):
    return m.relative(m.window_return(r["prices"], *w), m.window_return(bench, *w)) if r.get("prices") else None


def measures(rows, bench, W, asof):
    """Returns on the rows with prices; revisions on every row."""
    series = _px(rows)
    out = {}
    for k in ("m12_1", "m3"):
        g, used, left = m.group_return(series, *W[k])
        out[k], out[f"{k}_left_out"] = m.relative(g, m.window_return(bench, *W[k])), left
    out["revisions"] = m.group_revisions(rows, asof)
    return out


def result(ticker, snap, cls, grp, all_codes, history=(), stage=None, folded=None):
    asof = snap["as_of"]
    bench = snap["benchmark_prices"]
    cal = bench["dates"]
    W = m.windows(cal)
    day90 = (dt.date.fromisoformat(asof) - dt.timedelta(days=90)).isoformat()
    stock_row = snap["rows"].get(ticker)
    if not stock_row or not stock_row.get("prices"):
        raise SystemExit(f"model-momentum: {ticker} has no prices in the universe or its extras")

    folds = {**(folded or {}), **grp.get("folded", {}), **grp["trade_wind"].get("folded", {})}
    G_rows = _sub(snap, grp["members"], folds)
    T_rows = _sub(snap, grp["trade_wind"]["members"], folds)
    G = {**measures(G_rows, bench, W, asof), "level": grp["level"], "code": grp["code"], "name": grp["name"],
         "n": len(grp["members"]), "extras": grp["extras"], "why": grp["why"]}
    G["prices_left_out"] = G["n"] - len(_px(G_rows))
    G["no_prices"] = [t for t in grp["members"] if not (G_rows.get(t) or {}).get("prices")]
    G["pe_now"], G["pe_90d"], G["pe_change"] = m.forward_pe(G_rows, G["revisions"]["per"], day90)
    T = {**measures(T_rows, bench, W, asof), "name": grp["trade_wind"]["name"], "n": len(grp["trade_wind"]["members"])}

    weeks = m.fridays(cal)[-(m.WEEKS + 1):]
    ys = m.weekly(stock_row["prices"], weeks)
    beta, r2, _ = m.ols(ys, m.basket_weekly(_px(G_rows), weeks))
    beta_tw, r2_tw, _ = m.ols(ys, m.basket_weekly(_px(T_rows), weeks))
    weeks5 = m.fridays(cal)[-(5 * 52 + 1):]
    roll = m.rolling_r2(m.weekly(stock_row["prices"], weeks5), m.basket_weekly(_px(G_rows), weeks5))
    n_now, n_ago, _ = m.ntm(stock_row.get("estimates"), asof)
    _, ntm_rev = m.revision(n_now, n_ago)
    price = (stock_row.get("valuation") or {}).get("price")
    S = {"m12_1": m.relative(m.window_return(stock_row["prices"], *W["m12_1"]), m.window_return(bench, *W["m12_1"])),
         "m3": m.relative(m.window_return(stock_row["prices"], *W["m3"]), m.window_return(bench, *W["m3"])),
         "beta": beta, "r2": r2, "beta_tw": beta_tw, "r2_tw": r2_tw, "ntm_rev": ntm_rev,
         "pe": price / n_now if price and n_now and n_now > 0 else None}

    # ranks among every universe group at the same level (no composite: screen-momentum's decision). The own group
    # is ranked on the numbers the tab shows (ex-stock, extras in); every other group with all its members.
    lv = grp["level"]
    by = {}
    for t, codes in all_codes.items():
        by.setdefault(codes[lv], []).append(t)
    table = []
    for code, ts in by.items():
        rows = _sub(snap, ts, folds)
        if code == grp["code"] or len(_px(rows)) < m.MIN_MEMBERS:
            continue
        x = measures(rows, bench, W, asof)
        table.append((code, x["m12_1"], x["m3"], x["revisions"]["breadth"]))
    table.append((grp["code"], G["m12_1"], G["m3"], G["revisions"]["breadth"]))

    def rank(i):
        vals = sorted([row for row in table if row[i] is not None], key=lambda row: -row[i])
        return next((k + 1 for k, row in enumerate(vals) if row[0] == grp["code"]), None)

    q = m.quadrant(G["m3"], G["m12_1"], G["revisions"])
    ov = m.overlay(q, G["m12_1"])
    history = [h for h in history if h["as_of"] != asof]    # a same-day rerun replaces that day's row
    prev = history[-1] if history else None
    neighbors = []
    for t, r in G_rows.items():
        p = G["revisions"]["per"].get(t, {})
        v = r.get("valuation") or {}
        px90 = m.at(r["prices"], day90, "close") if r.get("prices") else None
        neighbors.append({"ticker": t, "extra": r.get("extra", False),
                          "m12_1": _rel(r, bench, W["m12_1"]), "m3": _rel(r, bench, W["m3"]),
                          "ntm_rev": p.get("pct"),
                          "pe": v["price"] / p["ntm"] if v.get("price") and p.get("ntm") and p["ntm"] > 0 else None,
                          "pe_90d": px90 / p["ntm_90d"] if px90 and p.get("ntm_90d") and p["ntm_90d"] > 0 else None})
    neighbors.sort(key=lambda x: -(x["m3"] if x["m3"] is not None else -9))
    path = " > ".join(cls[k]["name"] for k in ("sector", "industry_group", "industry", "sub_industry"))
    return {"ticker": ticker, "gics_path": path,
            "snapshot": {**{k: snap[k] for k in ("as_of", "universe", "benchmark", "survivorship", "stale")},
                         **{k: snap.get(k) for k in ("stale_reason", "rejected", "age_days")}},
            "folds": grp.get("folds", []),
            "group": G, "trade_wind": T, "stock": S, "quadrant": q, "overlay": ov,
            "fall15": -0.15 * beta if beta is not None else None, "flip": m.flip(prev, {"m3": G["m3"]}),
            "ranks": {"of": len(table), "m12_1": rank(1), "m3": rank(2), "breadth": rank(3)},
            "neighbors": neighbors, "rolling_r2": {"weeks": weeks5[1:], "r2": roll},
            "stage": stage or {"line": "model only", "flags": []},
            "history": [*history, {"as_of": asof, "quadrant": q["quadrant"],
                                   "label": f"{q['tape']} · revisions {q['revisions']}", "long": ov["long"],
                                   "short": ov["short"], "m3": G["m3"]}]}


def chart_series(ticker, snap, members, years=10):
    """The chart data, weekly over the last `years` years: the group's cumulative return relative to the S&P
    (equal-weighted basket) and the stock's cumulative return relative to the group. A week where a side has no
    return carries the line flat; the stock's line starts at its first weekly return (None before)."""
    bench = snap["benchmark_prices"]
    weeks = m.fridays(bench["dates"])
    start = (dt.date.fromisoformat(weeks[-1]) - dt.timedelta(days=round(365.25 * years))).isoformat()
    weeks = [d for d in weeks if d >= start]
    basket = m.basket_weekly(_px(_sub(snap, members)), weeks)
    bw = m.weekly(bench, weeks)
    sw = m.weekly(snap["rows"][ticker]["prices"], weeks)
    g = b = s = gs = 1.0
    seen = False
    g_rel, s_rel = [], []
    for x, y, z in zip(basket, bw, sw):
        if x is not None and y is not None:
            g, b = g * (1 + x), b * (1 + y)
        g_rel.append(g / b - 1)
        if z is not None and x is not None:
            s, gs, seen = s * (1 + z), gs * (1 + x), True
        s_rel.append(s / gs - 1 if seen else None)
    return {"dates": weeks[1:], "group_vs_spx": g_rel, "stock_vs_group": s_rel}
