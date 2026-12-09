"""Consensus from a snapshot: the broker table's consensus rows, the dated rows of the snapshot block, and what moved
since the last snapshot. Free sources only show today's consensus, so each run's snapshot file is what builds the
history. Revenue in $ millions; EPS per share; labels in the company's fiscal calendar."""
import calendar
import glob
import json
import os
from datetime import date, timedelta

import periods

CODES = {"q": "0q", "fy": "0y", "fy1": "+1y"}
MONTHS = {m: i for i, m in enumerate(calendar.month_abbr) if m}
TREND = ("current", "7daysAgo", "30daysAgo", "60daysAgo", "90daysAgo")           # Yahoo epsTrend
REVS = ("upLast7days", "upLast30days", "downLast7Days", "downLast30days")         # Yahoo epsRevisions (its spelling)
LOOKBACK = {"7daysAgo": 7, "30daysAgo": 30, "60daysAgo": 60, "90daysAgo": 90}


def load_all(work):
    return sorted((json.load(open(p)) for p in glob.glob(os.path.join(work, "snapshots", "*.json"))),
                  key=lambda s: s["asof"])


def num(x):
    if x is None or x == "":
        return None
    if isinstance(x, (int, float)):
        return float(x)
    t = str(x).replace("$", "").replace(",", "").strip()
    if t.startswith("(") and t.endswith(")"):
        t = "-" + t[1:-1].strip()
    try:
        return float(t)
    except ValueError:
        return None


def _label(t, fye):
    d = periods.end_date(t["endDate"])
    return periods.qlabel(d, fye) if t["period"].endswith("q") else periods.fylabel(d, fye)


def _est(e, scale=1.0):
    e = e or {}
    g = lambda k: num(e.get(k)) / scale if num(e.get(k)) is not None else None
    return {"mean": g("avg"), "low": g("low"), "high": g("high"), "n": e.get("numberOfAnalysts")}


def consensus(snap, fye):
    tr = {t["period"]: t for t in snap["yahoo"]["trend"] if t.get("endDate")}
    fin = snap["yahoo"].get("financial") or {}
    out = {"labels": {}, "ends": {}, "eps": {}, "rev": {},
           "pt": {"mean": fin.get("targetMeanPrice"), "high": fin.get("targetHighPrice"), "low": fin.get("targetLowPrice"),
                  "n": fin.get("numberOfAnalystOpinions")}}
    for k, code in CODES.items():
        t = tr.get(code)
        out["labels"][k] = _label(t, fye) if t and fye else None
        out["ends"][k] = periods.end_date(t["endDate"]).isoformat() if t else None
        out["eps"][k] = _est(t.get("earningsEstimate")) if t else _est(None)
        out["rev"][k] = _est(t.get("revenueEstimate"), 1e6) if t else _est(None)
    return out


def _counts(snap):
    r = next((x for x in snap["yahoo"].get("recommendation") or [] if x.get("period") == "0m"), None)
    if not r:
        return None, None, None
    return r.get("strongBuy", 0) + r.get("buy", 0), r.get("hold", 0), r.get("sell", 0) + r.get("strongSell", 0)


def _month_end(s):
    mon, yr = s.split()
    y, m = int(yr), MONTHS[mon[:3].title()]
    return date(y, m, calendar.monthrange(y, m)[1])


NASDAQ_BASIS_TOL = 0.10       # Zacks EPS more than 10% off Yahoo's on a shared period = a different EPS basis


def _nasdaq_rows(snap, fye):
    """(label, row) for every Nasdaq (Zacks) forecast row whose fiscal end reads; quarters first, then years."""
    fc = (snap.get("nasdaq") or {}).get("forecast") or {}
    out = []
    for key, lab in (("quarterlyForecast", periods.qlabel), ("yearlyForecast", periods.fylabel)):
        for x in (fc.get(key) or {}).get("rows") or []:
            try:
                p = lab(_month_end(x["fiscalEnd"]), fye) if fye else None
            except (KeyError, ValueError):
                continue
            if p:
                out.append((p, x))
    return out


def nasdaq_basis(snap, fye):
    """Is Nasdaq's (Zacks) EPS on Yahoo's basis? Zacks prints its own 'EPS before non-recurring items', which for some
    companies is far from the adjusted EPS most brokers (and so Yahoo) report: ServiceNow 2026-12-09, FY 26 Zacks 2.11
    vs Yahoo 3.95. Checked on the periods both sources carry (Yahoo's 0q / +1q / 0y / +1y): any one more than
    NASDAQ_BASIS_TOL apart and the Nasdaq-only periods are a different basis, so rows() leaves them out.
    {"ok": True / False / None (no shared period: unchecked), "pairs": [(label, yahoo, nasdaq)], "worst": gap}"""
    yh = {}
    for t in snap["yahoo"].get("trend") or []:
        if t.get("endDate") and fye and t["period"] in ("0q", "+1q", "0y", "+1y"):
            lab = _label(t, fye)
            v = _est(t.get("earningsEstimate"))["mean"]
            if v is not None and lab not in yh:
                yh[lab] = v
    pairs = [(p, yh[p], num(x.get("consensusEPSForecast"))) for p, x in _nasdaq_rows(snap, fye)
             if p in yh and num(x.get("consensusEPSForecast")) is not None]
    if not pairs:
        return {"ok": None, "pairs": [], "worst": None}
    gaps = [abs(n / y - 1) if y else (0.0 if n == y else float("inf")) for _, y, n in pairs]
    worst = max(gaps)
    return {"ok": worst <= NASDAQ_BASIS_TOL, "pairs": pairs, "worst": worst}


def rows(snap, fye):
    buy, hold, sell = _counts(snap)
    pt = (snap["yahoo"].get("financial") or {}).get("targetMeanPrice")
    out = []
    for t in snap["yahoo"]["trend"]:
        if not t.get("endDate") or not fye or t["period"] not in ("0q", "+1q", "0y", "+1y"):
            continue
        e, r = _est(t.get("earningsEstimate")), _est(t.get("revenueEstimate"), 1e6)
        rv = t.get("epsRevisions") or {}
        lab = _label(t, fye)
        if lab in {r["period"] for r in out}:        # Yahoo's +1q can share 0q's endDate
            continue
        out.append({"asof": snap["asof"], "period": lab, "eps_mean": e["mean"], "eps_low": e["low"],
                    "eps_high": e["high"], "eps_n": e["n"], "rev_mean": r["mean"], "rev_low": r["low"], "rev_high": r["high"],
                    "rev_n": r["n"], "up30": rv.get("upLast30days"), "down30": rv.get("downLast30days"), "mean_pt": pt,
                    "buy": buy, "hold": hold, "sell": sell, "source": "Yahoo"})
    if nasdaq_basis(snap, fye)["ok"] is False:     # Zacks on another EPS basis: its extra periods would mislead
        return out
    have = {r["period"] for r in out}
    for p, x in _nasdaq_rows(snap, fye):
        if p in have:
            continue
        have.add(p)
        out.append({"asof": snap["asof"], "period": p, "eps_mean": num(x.get("consensusEPSForecast")),
                    "eps_low": num(x.get("lowEPSForecast")), "eps_high": num(x.get("highEPSForecast")),
                    "eps_n": x.get("noOfEstimates"), "rev_mean": None, "rev_low": None, "rev_high": None, "rev_n": None,
                    "up30": x.get("up"), "down30": x.get("down"), "mean_pt": None, "buy": None, "hold": None,
                    "sell": None, "source": "Nasdaq (Zacks)"})
    return out


def changes(prev, cur, fye):
    """Plain-English lines: consensus moves by period and the mean target, since the previous snapshot."""
    p = {r["period"]: r for r in rows(prev, fye) if r["source"] == "Yahoo"}
    out = []
    for r in rows(cur, fye):
        o = p.get(r["period"])
        if not o or r["source"] != "Yahoo":
            continue
        for k, name, f in (("eps_mean", "EPS", "{:.2f}"), ("rev_mean", "revenue ($M)", "{:,.0f}")):
            if o[k] is not None and r[k] is not None and abs(r[k] - o[k]) > 1e-9:
                pct = f" ({r[k] / o[k] - 1:+.1%})" if o[k] else ""
                out.append(f"{r['period']} {name}: {f.format(o[k])} → {f.format(r[k])}{pct} since {prev['asof']}")
    a = (prev["yahoo"].get("financial") or {}).get("targetMeanPrice")
    b = (cur["yahoo"].get("financial") or {}).get("targetMeanPrice")
    if a and b and abs(a - b) > 1e-9:
        out.append(f"mean price target: {a:.2f} → {b:.2f} since {prev['asof']}")
    return out


def revisions(snap, fye):
    """The revisions band (R-152: direction, not level), one row per period of this snapshot (0q, +1q, 0y, +1y; Yahoo's
    +1q can share 0q's label: the first is kept): EPS consensus now and 7 / 30 / 60 / 90 days ago (epsTrend) and the
    analysts revising up / down over 7 and 30 days (epsRevisions), as printed. Yahoo's counts are not always nested
    (up 14 in 7 days, 12 in 30): never derive one from another. Yahoo has no revenue trend."""
    out = []
    for t in snap["yahoo"]["trend"]:
        if not t.get("endDate") or not fye or t["period"] not in ("0q", "+1q", "0y", "+1y"):
            continue
        lab = _label(t, fye)
        if lab in {r["period"] for r in out}:
            continue
        tr, rv = t.get("epsTrend") or {}, t.get("epsRevisions") or {}
        out.append({"period": lab, "code": t["period"], **{k: num(tr.get(k)) for k in TREND},
                    **{k: num(rv.get(k)) for k in REVS}})
    return out


def _has_trend(snap):
    return any(num((t.get("epsTrend") or {}).get("current")) is not None for t in snap["yahoo"].get("trend") or [])


def revision_history(snaps, fye):
    """The revision-history chart: EPS consensus for this year and next (the latest snapshot's 0y and +1y labels) by
    date. Points: every snapshot's epsTrend.current, plus the latest snapshot's 7 / 30 / 60 / 90-days-ago lookbacks
    dated snapshot date - n days. One point per date; an actual snapshot beats a lookback on the same date. A
    snapshot is matched by fiscal LABEL, not Yahoo's period code, so a line stays one fiscal year across the year
    roll. Snapshots without epsTrend (or with unreadable periods) are skipped and counted.
    {"labels": (fy0, fy1), "points": [{"date", "fy0", "fy1", "kind"}] oldest first, "skipped": n}"""
    latest = snaps[-1]
    by_code = {r["code"]: r for r in revisions(latest, fye)} if fye else {}
    labels = (by_code.get("0y", {}).get("period"), by_code.get("+1y", {}).get("period"))
    pts, skipped = {}, 0
    if not any(labels):
        return {"labels": labels, "points": [], "skipped": sum(not _has_trend(s) for s in snaps)}
    asof = date.fromisoformat(latest["asof"])
    for key, n in LOOKBACK.items():
        v0, v1 = (by_code.get(c, {}).get(key) for c in ("0y", "+1y"))
        if v0 is not None or v1 is not None:
            pts[(asof - timedelta(days=n)).isoformat()] = {"fy0": v0, "fy1": v1, "kind": f"{n} days before {latest['asof']}"}
    for s in snaps:
        if not _has_trend(s):
            skipped += 1
            continue
        try:
            f = periods.fye_month(s) or fye
            cur = {_label(t, f): num((t.get("epsTrend") or {}).get("current"))
                   for t in s["yahoo"]["trend"] if t.get("endDate") and t.get("period") in ("0y", "+1y")}
        except ValueError:
            skipped += 1
            continue
        v0, v1 = cur.get(labels[0]), cur.get(labels[1])
        if v0 is not None or v1 is not None:
            pts[s["asof"]] = {"fy0": v0, "fy1": v1, "kind": "snapshot"}
    return {"labels": labels, "points": [{"date": d, **pts[d]} for d in sorted(pts)], "skipped": skipped}
