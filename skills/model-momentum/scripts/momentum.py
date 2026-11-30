# skills/model-momentum/scripts/momentum.py
"""The neighborhood math (spec section 4.2; book: Finding Ideas > The Neighborhood Screen, Understanding > The
Neighborhood Check, Owning > The Group Overlay; rules R-050 to R-056). Pure: no files, no network. Input rows are the
universe CLI's (lib/marketdata/universe-cli.mjs read): {estimates: {fy1, fy2}, valuation, prices: {dates, close,
adjclose}}.

House extensions the user approved 2026-11-29 (listed in NOTES.md): the 1% revision band, the quadrant mapping (the
3-month sets the tape, the 12-1 labels it), 3+ members besides the stock, 104 weeks, today's weights for both NTMs,
the overlay mapping, equal-weighted baskets."""
import bisect
import datetime as dt
import statistics

BAND = 0.01            # revised up / down: NTM now vs 90 days ago beyond +/- 1%
MIN_MEMBERS = 3        # a group needs this many members besides the stock
WEEKS = 104            # beta and R² window
ROLL = 52              # rolling R² window
D_12, D_1, D_3 = 252, 21, 63   # trading days: 12-1 = t-252 to t-21; 3-month = t-63 to t


def _d(s):
    return dt.date.fromisoformat(s)


def ntm(est, asof):
    """(NTM EPS now, NTM EPS 90 days ago, note). w = days left in FY1 / 365, the same w for both, so the change is the
    analysts' revision and not the roll into next year. FY1 already ended (Yahoo not rolled yet) -> FY2 alone; one year
    missing (or FY1's end date missing, so no weight) -> one year alone, said in the note; nothing -> (None, None,
    why)."""
    if not est:
        return None, None, "no estimates"
    f1, f2 = est.get("fy1"), est.get("fy2")
    ok = lambda f: f and f.get("now") is not None and f.get("d90") is not None   # noqa: E731
    if ok(f1) and ok(f2) and f1.get("end"):                # no FY1 end date: no weight, so the one-year path
        w = min(max((_d(f1["end"]) - _d(asof)).days / 365, 0.0), 1.0)
        return w * f1["now"] + (1 - w) * f2["now"], w * f1["d90"] + (1 - w) * f2["d90"], None
    one = f2 if ok(f2) else f1 if ok(f1) else None
    if one is None:
        return None, None, "no 90-day-ago estimate"
    return one["now"], one["d90"], f"one fiscal year only ({'FY2' if one is f2 else 'FY1'})"


def revision(now, ago, band=BAND):
    """('up' | 'down' | 'unchanged' | None, % change). A base at or near zero has no meaningful % change: None."""
    if now is None or ago is None or abs(ago) < 1e-9:
        return None, None
    pct = now / abs(ago) - 1 if ago > 0 else (now - ago) / abs(ago)
    return ("up" if pct > band else "down" if pct < -band else "unchanged"), pct


def at(series, day, key="adjclose"):
    """The close on or before day, or None."""
    i = bisect.bisect_right(series["dates"], day) - 1
    return series[key][i] if i >= 0 else None


def window_return(series, start, end):
    a, b = at(series, start), at(series, end)
    if a is None or b is None or a <= 0 or series["dates"][0] > start or series["dates"][-1] < end:
        return None                                    # no full window: left out of the measure, counted
    return b / a - 1


def windows(cal):
    """{'m12_1': (start, end), 'm3': (start, end)} on the benchmark's trading calendar (its dates)."""
    n = len(cal)
    if n <= D_12:
        raise ValueError(f"the benchmark has {n} days; the 12-1 measure needs more than {D_12}")
    return {"m12_1": (cal[n - 1 - D_12], cal[n - 1 - D_1]), "m3": (cal[n - 1 - D_3], cal[n - 1])}


def relative(rg, rs):
    """R-051: (1 + group) / (1 + S&P) - 1."""
    return None if rg is None or rs is None else (1 + rg) / (1 + rs) - 1


def group_return(members, start, end):
    """Equal-weighted: the mean of the members' returns over the window. (value, used, left_out)."""
    rs = [window_return(s, start, end) for s in members]
    got = [r for r in rs if r is not None]
    return (statistics.fmean(got) if got else None), len(got), len(rs) - len(got)


def fridays(cal):
    """The last trading day of each week on the calendar (week ending Friday), oldest first."""
    out, last = [], None
    for d in cal:
        wk = _d(d).isocalendar()[:2]
        if wk != last:
            out.append(d)
            last = wk
        else:
            out[-1] = d
    return out


def weekly(series, weeks):
    """Weekly returns on the given week-end days (None where a close is missing)."""
    px = [at(series, d) for d in weeks]
    return [None if a is None or b is None or a <= 0 else b / a - 1 for a, b in zip(px, px[1:])]


def basket_weekly(members, weeks):
    """The equal-weighted basket's weekly return: the mean of the members that have both closes."""
    cols = [weekly(s, weeks) for s in members]
    out = []
    for i in range(len(weeks) - 1):
        got = [c[i] for c in cols if c[i] is not None]
        out.append(statistics.fmean(got) if got else None)
    return out


def ols(y, x):
    """(beta, R², n) of y on x over the pairs where both exist; (None, None, n) under 20 pairs."""
    p = [(a, b) for a, b in zip(y, x) if a is not None and b is not None]
    if len(p) < 20:
        return None, None, len(p)
    ys, xs = [a for a, _ in p], [b for _, b in p]
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    sxx = sum((b - mx) ** 2 for b in xs)
    syy = sum((a - my) ** 2 for a in ys)
    sxy = sum((a - my) * (b - mx) for a, b in p)
    if sxx == 0 or syy == 0:
        return None, None, len(p)
    return sxy / sxx, sxy * sxy / (sxx * syy), len(p)


def rolling_r2(y, x, n=ROLL):
    """R² over each trailing n-week window (None until n weeks exist)."""
    return [None if i + 1 < n else ols(y[i + 1 - n:i + 1], x[i + 1 - n:i + 1])[1] for i in range(len(y))]


def group_revisions(rows, asof):
    """Revision breadth and the group's NTM earnings change (R-051). rows = {ticker: universe row}.
    breadth = up / members with a revision; agg = sum(NTM now x shares) / sum(NTM 90d ago x shares) - 1."""
    up = down = flat = 0
    now_sum = ago_sum = 0.0
    per = {}
    for t, r in rows.items():
        n, a, note = ntm((r or {}).get("estimates"), asof)
        d, pct = revision(n, a)
        per[t] = {"ntm": n, "ntm_90d": a, "revision": d, "pct": pct, "note": note}
        if d is None:
            continue
        up, down, flat = up + (d == "up"), down + (d == "down"), flat + (d == "unchanged")
        sh = ((r or {}).get("valuation") or {}).get("shares")
        if sh:
            now_sum, ago_sum = now_sum + n * sh, ago_sum + a * sh
    k = up + down + flat
    agg = now_sum / ago_sum - 1 if ago_sum > 0 else None
    return {"up": up, "down": down, "unchanged": flat, "counted": k, "breadth": up / k if k else None,
            "agg_ntm_change": agg, "per": per}


def forward_pe(rows, per, day_90):
    """(median P/E now, median P/E 90 days ago, median of each name's own P/E change). P/E = price / NTM EPS now, and
    the close 90 days ago / NTM EPS 90 days ago; positive EPS only, on the plain close (the P/E basis).
    Expanding or compressing is read from the per-name change, never from the two medians: the middle name differs
    between the two dates, so the medians can fall while nearly every name's multiple rises (DXCM's group on
    2026-11-29: medians 19.4x -> 18.3x, median name +11%)."""
    now, ago, chg = [], [], []
    for t, r in rows.items():
        p = per.get(t) or {}
        v = (r or {}).get("valuation") or {}
        if p.get("ntm") and p["ntm"] > 0 and v.get("price"):
            now.append(v["price"] / p["ntm"])
        px = at(r["prices"], day_90, "close") if r and r.get("prices") else None
        a = px / p["ntm_90d"] if p.get("ntm_90d") and p["ntm_90d"] > 0 and px else None
        if a:
            ago.append(a)
        if a and p.get("ntm") and p["ntm"] > 0 and v.get("price"):
            chg.append(v["price"] / p["ntm"] / a - 1)
    med = lambda xs: statistics.median(xs) if xs else None   # noqa: E731
    return med(now), med(ago), med(chg)


def quadrant(m3, m12_1, rev):
    """R-052 with the user's mapping (2026-11-29). Tape = the 3-month sign; the 12-1 labels it. Numbers improving =
    more names up than down AND group NTM earnings up; deteriorating = more names down than up AND group NTM earnings
    not up; anything else (a split, or a tie in the counts) = 'revisions mixed', placed by the group NTM sign."""
    if m3 is None or rev["agg_ntm_change"] is None:
        return {"quadrant": "unknown", "tape": None, "revisions": None,
                "why": "no 3-month return" if m3 is None else "no group NTM earnings change"}
    tape_up = m3 > 0
    tape = (None if m12_1 is None else "in favor" if tape_up and m12_1 > 0 else "turning" if tape_up
            else "rolling over" if m12_1 > 0 else "out of favor")
    agg_up = rev["agg_ntm_change"] > 0
    revs = ("improving" if rev["up"] > rev["down"] and agg_up else
            "deteriorating" if rev["down"] > rev["up"] and not agg_up else "mixed")   # a tie in counts is mixed
    good = agg_up if revs == "mixed" else revs == "improving"
    q = ("confirmed" if good else "peak on peak") if tape_up else ("early" if good else "off menu")
    return {"quadrant": q, "tape": tape, "revisions": revs, "why": None}


def overlay(q, m12_1):
    """R-055 (long) and R-056 (short). Long: full = confirmed (and not revisions-mixed); wait or pair = off menu with
    the 12-1 also down (all against); half otherwise. Short (the value Short Check reads): off menu = rolling over;
    confirmed = confirmed; peak on peak and early = mixed."""
    k = q["quadrant"]
    if k == "unknown":
        return {"long": "unknown", "short": "unknown"}
    if k == "confirmed" and q["revisions"] != "mixed":
        long_ = "full"
    elif k == "off menu" and m12_1 is not None and m12_1 < 0:
        long_ = "wait or pair"
    else:
        long_ = "half"
    short = {"off menu": "rolling over", "confirmed": "confirmed"}.get(k, "mixed")
    return {"long": long_, "short": short}


def flip(prev, now):
    """R-055: a 3-month flip against the side since the last run is a re-underwrite trigger, not a sell."""
    if not prev or prev.get("m3") is None or now.get("m3") is None:
        return None
    if prev["m3"] > 0 >= now["m3"]:
        return "3-month relative momentum turned negative since the last run: re-underwrite the decoupling case (longs)"
    if prev["m3"] <= 0 < now["m3"]:
        return "3-month relative momentum turned positive since the last run: re-check the short's catalyst (shorts)"
    return None
