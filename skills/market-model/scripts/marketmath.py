"""The S&P 500, bottom-up, from one universe snapshot (spec 5.1). Pure functions: universe-cli's read answer in,
index-level numbers out. A member's NTM EPS blends its FY1 and FY2 consensus by the months left in FY1; the index's
earnings are Σ EPS × shares over the members that have it, and its P/E is Σ cap ÷ Σ earnings over the same members.
A member's cap is its own price × its own shares, never Yahoo's market_cap: that field is the whole company on every
share class while shares are per class, so twin classes (GOOG / GOOGL, FOX / FOXA, NWS / NWSA) would count the
company's cap twice against earnings counted once. Index points (the way an index aggregate EPS is quoted) = S&P 500
level ÷ that P/E. Members whose EPS is in another currency are left out of the sums (their earnings would be added in
the wrong unit) but stay in coverage's denominator when their price is in dollars (coverage = the share of the index's
dollar cap whose NTM EPS was used; a cap in another currency would add a foreign amount to dollars);
every member left out is listed. Dividend yield is cap-weighted over the members that report one (a zero stays a
zero; an unknown is left out of the weights); None when none does."""
import datetime as dt

INDEX = "S&P 500"
DAYS_PER_MONTH = 365.25 / 12
BASIS = "own, bottom-up (Yahoo)"


def months_left(end, as_of):
    days = (dt.date.fromisoformat(end) - dt.date.fromisoformat(as_of)).days
    return min(12.0, max(0.0, days / DAYS_PER_MONTH))


def ntm(est, as_of, key="now"):
    """FY1 × (months left in FY1 ÷ 12) + FY2 × the rest, on the consensus as of now (key "now") or 30 / 90 days ago
    ("d30" / "d90"). None without both years."""
    fy1, fy2 = (est or {}).get("fy1"), (est or {}).get("fy2")
    if not fy1 or not fy2 or not fy1.get("end") or fy1.get(key) is None or fy2.get(key) is None:
        return None
    w = months_left(fy1["end"], as_of) / 12
    return w * fy1[key] + (1 - w) * fy2[key]


def _usd(row):
    v, e = row.get("valuation") or {}, row.get("estimates") or {}
    cur = {(e.get(k) or {}).get("currency") for k in ("fy1", "fy2")} - {None}
    return v.get("currency") in (None, "USD") and cur <= {"USD"}


def close_on_or_before(series, day):
    """(date, close) of the last close on or before day, or None."""
    best = None
    for d, c in zip(series["dates"], series["close"]):
        if d <= day:
            best = (d, c)
    return best


def aggregate(snap, level):
    """The S&P 500 as of the snapshot, at this index level (the ^GSPC close on or before the snapshot's date)."""
    as_of = snap["as_of"]
    rows = {t: r for t, r in snap["rows"].items() if r and not r.get("extra") and r.get("index") == INDEX}
    left = {"no_valuation": [], "not_usd": [], "no_ntm": [], "no_trailing": []}
    mcap_all = mcap_ntm = e_now = mcap_tr = e_tr = dy_w = dy_cap = 0.0
    pair = {"d30": [0.0, 0.0], "d90": [0.0, 0.0]}    # [Σ now × shares, Σ then × shares] over names with both
    up = down = counted = 0
    for t in sorted(rows):
        r = rows[t]
        v = r.get("valuation") or {}
        px, sh = v.get("price"), v.get("shares")
        if not px or not sh:
            left["no_valuation"].append(t)
            continue
        mcap = px * sh                     # this class's own cap (Yahoo's market_cap is the whole company)
        if v.get("currency") in (None, "USD"):
            mcap_all += mcap               # coverage's denominator: dollar caps only (a USD price with foreign EPS is in)
        if not _usd(r):
            left["not_usd"].append(t)
            continue
        if v.get("dividend_yield") is not None:
            dy_cap += mcap
            dy_w += mcap * v["dividend_yield"]
        est = r.get("estimates") or {}
        n0 = ntm(est, as_of)
        if n0 is None:
            left["no_ntm"].append(t)
        else:
            mcap_ntm += mcap
            e_now += n0 * sh
            for k in pair:
                nk = ntm(est, as_of, k)
                if nk is not None:
                    pair[k][0] += n0 * sh
                    pair[k][1] += nk * sh
        if v.get("trailing_eps") is None:
            left["no_trailing"].append(t)
        else:
            mcap_tr += mcap
            e_tr += v["trailing_eps"] * sh
        f1 = est.get("fy1") or {}
        if f1.get("up30") is not None and f1.get("down30") is not None:
            counted += 1
            up += f1["up30"] > f1["down30"]
            down += f1["down30"] > f1["up30"]
    if not e_now or not e_tr:
        raise SystemExit("market-model: no S&P 500 member has both its EPS and a market cap in the snapshot")
    pe, pe_tr = mcap_ntm / e_now, mcap_tr / e_tr
    chg = {k: (a / b - 1 if b else None) for k, (a, b) in pair.items()}
    return {"as_of": as_of, "basis": BASIS, "level": level, "members": len(rows), "pe_ntm": pe, "pe_trailing": pe_tr,
            "ntm_eps": level / pe, "trailing_eps": level / pe_tr, "coverage": mcap_ntm / mcap_all,
            "div_yield": dy_w / dy_cap if dy_cap else None, "chg30": chg["d30"], "chg90": chg["d90"],
            "breadth": (up - down) / counted if counted else None, "up": up, "down": down, "counted": counted,
            "left_out": left}
