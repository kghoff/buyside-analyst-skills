# skills/market-momentum/scripts/screen.py
"""The screen math (spec 3.1-3.2; book: Finding Ideas > The Neighborhood Screen; R-050 to R-052). Pure apart from the
GICS lookup callable passed to all_codes.

One implementation of the math (spec 3.4): the measures, the quadrant, the label and the share-class fold are
model-momentum's own code, imported from its scripts folder. The same math, not always the same answer: the screen
measures each group with all its members, while a stock's Momentum tab measures the stock's group without the stock
(plus extras, needing 3 besides the stock, stepping up a level when thinner), so in small groups, or where the stock
dominates the group's earnings, the two quadrants can differ. model-momentum's folder goes at the END of sys.path:
this skill has its own layout.py, build.py and verify.py, and those names must resolve to this skill's files.

House extensions (market-momentum's; NOTES.md): the composite (the mean percentile rank of 12-1, 3-month and
breadth), and leaders / laggards ranked on 3-month relative return minus the group's."""
import datetime as dt
import importlib.util
import os
import statistics
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
MM = os.path.realpath(os.path.join(HERE, "..", "..", "model-momentum", "scripts"))
if MM not in sys.path:
    sys.path.append(MM)
import compute  # noqa: E402  model-momentum's: measures, _sub (folded shares), _px, _rel
import group as g  # noqa: E402  issuer / fold / the CLI wrappers
import momentum as m  # noqa: E402  one implementation of the math (spec 3.4)

LEVELS = ("sub_industry", "industry_group")
ORDER = ("confirmed", "early", "peak on peak", "off menu", "unknown")
LONG, SHORT = ("confirmed", "early"), ("peak on peak", "off menu")
MEASURES = ("m12_1", "m3", "breadth")


def _load(name, file):
    """A model-momentum module by path, under its own name, so its file names never shadow this skill's. Its own
    imports resolve as they do in model-momentum; sys.path is put back afterwards."""
    path = list(sys.path)
    spec = importlib.util.spec_from_file_location(name, os.path.join(MM, file))
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path[:] = path
    return mod


_mm_layout = _load("mm_layout", "layout.py")          # label_text and verdict_formulas: the Momentum tab's own


def all_codes(tickers, run):
    """model-momentum's build.all_codes: ({ticker: {level: code}}, {kept: [folded]}, [fold notes]), one GICS lookup,
    share classes folded. Loaded lazily (its module imports openpyxl and its tab helpers); the helper names it
    imports that this skill also has (layout, verify, tabkit, xlsx) are taken out of sys.modules afterwards when they
    came from model-momentum's folder, so this skill's own modules still load."""
    before = set(sys.modules)
    mod = _load("mm_build", "build.py")
    for k in set(sys.modules) - before:
        f = getattr(sys.modules[k], "__file__", None) or ""
        if os.path.dirname(os.path.realpath(f)) == MM and os.path.exists(os.path.join(HERE, k + ".py")):
            del sys.modules[k]
    return mod.all_codes(tickers, run)


def groups(snap, codes, level):
    """{code: [tickers]} at that level, for the tickers the snapshot has a row for (codes is all_codes' answer, so
    share classes are already folded)."""
    out = {}
    for t, c in sorted(codes.items()):
        if snap["rows"].get(t) is not None:
            out.setdefault(c[level], []).append(t)
    return out


def _day90(asof):
    return (dt.date.fromisoformat(asof) - dt.timedelta(days=90)).isoformat()


def measure(snap, tickers, folded=None):
    """The group's three measures and forward P/E, as model-momentum's compute.measures and momentum.forward_pe work
    them out (equal-weighted returns on the members with prices, revisions on every member, folded shares added)."""
    asof, bench = snap["as_of"], snap["benchmark_prices"]
    rows = compute._sub(snap, tickers, folded)
    x = compute.measures(rows, bench, m.windows(bench["dates"]), asof)
    rev = x["revisions"]
    pe_now, pe_90d, pe_chg = m.forward_pe(rows, rev["per"], _day90(asof))
    return {"m12_1": x["m12_1"], "m3": x["m3"], "revisions": rev, "breadth": rev["breadth"], "up": rev["up"],
            "down": rev["down"], "unchanged": rev["unchanged"], "agg_ntm_change": rev["agg_ntm_change"],
            "pe_now": pe_now, "pe_90d": pe_90d, "pe_change": pe_chg,
            "n_priced": len(compute._px(rows)), "n": len(rows)}


def table(snap, codes, level, folded=None, names=None):
    """(rows, thin). One row per group with 3+ priced members (momentum.MIN_MEMBERS): its measures, quadrant and
    label; thin = the groups with fewer, unranked. names = {GICS code: name}; parent = the industry group (for a
    sub-industry; the sector for an industry group is not shown)."""
    names = names or {}
    rows, thin = [], []
    for code, ts in sorted(groups(snap, codes, level).items()):
        x = measure(snap, ts, folded)
        parent = codes[ts[0]]["industry_group"] if level != "industry_group" else None
        row = {"code": code, "name": names.get(code, code), "level": level, "parent": parent,
               "parent_name": names.get(parent, parent) if parent else None, "members": ts, **x}
        if x["n_priced"] < m.MIN_MEMBERS:
            thin.append(row)
            continue
        q = m.quadrant(x["m3"], x["m12_1"], x["revisions"])
        row.update(quadrant=q["quadrant"], q=q, label=_mm_layout.label_text(q))
        rows.append(row)
    return rows, thin


PCT_SIG = 10   # PERCENTRANK.INC's significance on the tabs: Excel truncates to it, LibreOffice rounds (NOTES.md)


def percentrank_inc(vals, v, sig=PCT_SIG):
    """Excel's PERCENTRANK.INC(vals, v, sig) for a v that is in vals: the count of values strictly below v / (n - 1),
    cut (not rounded) to sig decimals, as Excel does; 1 when vals holds one value. Ties share the lower value. Integer
    arithmetic, so the cut is exact (7/10 is 0.7, not 0.6999999999)."""
    n = len(vals)
    if n == 1:
        return 1.0
    less = sum(x < v for x in vals)
    return (less * 10 ** sig // (n - 1)) / 10 ** sig


def rank_eq(vals, v):
    """Excel's RANK.EQ(v, vals, 0): 1 + the count of values above v (1 = strongest; ties share the better rank)."""
    return 1 + sum(x > v for x in vals)


def composite(rows):
    """Each row's percentile rank (0 to 1, higher = stronger) on 12-1, 3-month and breadth, exactly as the tab's
    PERCENTRANK.INC formulas work it out (percentrank_inc), the composite = their mean over the measures present x 100
    (a house extension; the tab's AVERAGE ignores an n/a), and each measure's rank (RANK.EQ: 1 = strongest; ties share
    the better rank). In place; returns rows."""
    for k in MEASURES:
        vals = [r[k] for r in rows if r.get(k) is not None]
        for r in rows:
            r.setdefault("pct", {})
            r.setdefault("rank", {})
            v = r.get(k)
            if v is None:
                r["pct"][k] = r["rank"][k] = None
                continue
            r["pct"][k] = percentrank_inc(vals, v)
            r["rank"][k] = rank_eq(vals, v)
    for r in rows:
        got = [p for p in r["pct"].values() if p is not None]
        r["composite"] = statistics.fmean(got) * 100 if got else None
    return rows


def blocks(rows):
    """[(quadrant, rows)] in the order Confirmed, Early, Peak on peak, Off menu, Unknown; composite descending within
    each block (no composite last). Empty blocks kept, so the tab always shows all five."""
    key = lambda r: (r.get("composite") is None, -(r.get("composite") or 0))   # noqa: E731
    return [(q, sorted((r for r in rows if r["quadrant"] == q), key=key)) for q in ORDER]


def turned(rows, tracker, as_of):
    """Sets each row's last (its quadrant on the newest earlier snapshot in the Tracker where it had one of the four;
    thin, unknown and absent snapshots are skipped), last_date (that snapshot) and turned (last known, now one of the
    four, and different). A group that was too thin or unknown has not turned. Returns the turned rows."""
    earlier = sorted(d for d in tracker.get("dates", []) if d < as_of)
    out = []
    for r in rows:
        hist = tracker.get("quadrant", {}).get(r["code"], {})
        when = next((d for d in reversed(earlier) if hist.get(d) in LONG + SHORT), None)
        last = hist[when] if when else None
        r["last"], r["last_date"] = last, when
        r["turned"] = last is not None and r["quadrant"] in LONG + SHORT and last != r["quadrant"]
        if r["turned"]:
            out.append(r)
    return out


def leaders(snap, rows, folded=None):
    """Per group in the four quadrants, in block order: its members ranked on their 3-month relative return minus the
    group's (longs: Confirmed / Early, strongest first; shorts: Peak on peak / Off menu, weakest first), with NTM
    revision (the group's breadth beside it), forward P/E vs the group median and the member's index. Members
    without prices go last."""
    bench = snap["benchmark_prices"]
    W = m.windows(bench["dates"])
    out = []
    for q, rs in blocks(rows):
        if q not in LONG + SHORT:
            continue
        side = "long" if q in LONG else "short"
        for r in rs:
            sub = compute._sub(snap, r["members"], folded)
            mem = []
            for t, row in sub.items():
                p = r["revisions"]["per"].get(t, {})
                v = row.get("valuation") or {}
                rel = compute._rel(row, bench, W["m3"])
                pe = v["price"] / p["ntm"] if v.get("price") and p.get("ntm") and p["ntm"] > 0 else None
                mem.append({"ticker": t, "index": row.get("index"), "m3": rel,
                            "m3_vs_group": rel - r["m3"] if rel is not None and r["m3"] is not None else None,
                            "ntm_rev": p.get("pct"), "pe": pe,
                            "pe_vs_group": pe / r["pe_now"] - 1 if pe and r["pe_now"] else None})
            sign = -1 if side == "long" else 1
            mem.sort(key=lambda y: (y["m3_vs_group"] is None, sign * (y["m3_vs_group"] or 0)))
            out.append({"code": r["code"], "name": r["name"], "level": r["level"], "quadrant": q, "side": side,
                        "m3": r["m3"], "breadth": r["breadth"], "pe_now": r["pe_now"], "members": mem})
    return out
