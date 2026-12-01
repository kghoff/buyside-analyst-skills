"""The monitor's weekly row (spec 4 step 3) from week.json. Pure math; the basket, the measures and the quadrant are
model-momentum's (live import, so the two never disagree; P-4: members from the universe snapshot, prices fetched
fresh this week). Named numbers_week, not numbers: `numbers` is a standard-library module.

Conventions (NOTES.md):
- The row is measured to row_end(): the latest of the stock's last 5 closes that the benchmark and at least 90% of the
  priced members have posted (house line), else the stock's last close.
- The since-period starts at the close on or before the last completed run's CSV row (dated on or before SINCE);
  with no such row (a first run, or no --csv) at the last close before SINCE, and idio days are then flagged only
  for the last 7 calendar days. The since-thesis and year-to-date returns run from the last close before their dates.
- Idio days (R-274): the stock's daily return minus beta x the group basket's, in daily idio sigmas. Beta is on the 104
  weeks before the period (model-momentum's ols on the equal-weighted basket); the sigma is the idio series' daily
  standard deviation over the 252 trading days before the period (the period's own moves would dilute it, as
  model-earnings-after measures the print against the days before it). Days beyond FLAG_SIGMAS (2.5) daily sigmas are flagged and dated.
- The quadrant (R-052) uses this week's prices and the snapshot's revisions (members.py): R-056 reads it for shorts.

Step 5 (compute; never writes the CSV; without --csv a run behaves as a first run: the 7-day idio window):
  python3 numbers_week.py --week WORK/week.json --brain BRAIN [--thesis-date D] [--members WORK/members.json]
                          [--csv Monitor/monitor.csv] --out WORK/row.json
Step 9 (append, beside the brain's monitor log entry, so the CSV and the log never disagree):
  python3 numbers_week.py --append-only WORK/row.json --append-csv Monitor/monitor.csv"""
import argparse
import bisect
import csv
import datetime as dt
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
# appended, not prepended: model-momentum has its own note.py, which must not shadow this skill's
sys.path.append(os.path.join(HERE, "..", "..", "model-momentum", "scripts"))
sys.path.append(os.path.join(HERE, "..", "..", "..", "lib", "brain"))
import momentum as mm  # noqa: E402

DAILY_DIVISOR = 15.87      # R-274: daily sigma = annual sigma / 15.87 (the square root of 252 trading days)
FLAG_SIGMAS = 2.5          # house line (user, 2026-11-30): a day beyond 2.5 daily sigmas is flagged
SIGMA_DAYS = 252
BENCHMARKS = ("SPY", "^SP500TR")


def _ret(s, a, b):
    return mm.window_return(s, a, b) if a and b else None


def _daily(s):
    c = s["adjclose"]
    return {d: (c[i] / c[i - 1] - 1) for i, d in enumerate(s["dates"]) if i and c[i - 1] and c[i - 1] > 0}


def _basket_daily(members, dates):
    ds = [_daily(m) for m in members]
    out = {}
    for d in dates:
        got = [x[d] for x in ds if d in x]
        if got:
            out[d] = statistics.fmean(got)
    return out


def idio(stock, members, start):
    """(flagged days on or after `start` [{date, move, group, idio, sigmas}], beta, daily idio sigma). No members: no
    idio measure ([], None, None)."""
    if not members:
        return [], None, None
    cal = stock["dates"]
    before = [d for d in cal if d < start]
    weeks = mm.fridays(before)[-(mm.WEEKS + 1):]
    beta = mm.ols(mm.weekly(stock, weeks), mm.basket_weekly(members, weeks))[0] if len(weeks) > 1 else None
    beta = 1.0 if beta is None else beta                     # too few weeks or a flat basket: the group one for one
    sd, gd = _daily(stock), _basket_daily(members, cal)
    res = {d: sd[d] - beta * gd[d] for d in cal if d in sd and d in gd}
    hist = [res[d] for d in before[-SIGMA_DAYS:] if d in res]
    sig = statistics.pstdev(hist) if len(hist) > 20 else None
    if not sig:
        return [], beta, None
    out = []
    for d in cal:
        if d >= start and d in res and abs(res[d] / sig) > FLAG_SIGMAS:
            out.append({"date": d, "move": sd[d], "group": gd[d], "idio": res[d], "sigmas": res[d] / sig})
    return out, beta, sig


def revisions(trend):
    out = {}
    for t in trend:
        e, r = t.get("eps") or {}, t.get("revisions") or {}
        now = e.get("current")

        def ch(k):
            return mm.revision(now, e.get(k))[1]     # model-momentum's: (now - ago) / |ago| on a negative base

        out[t["period"]] = {"end": t.get("end"), "now": now, "chg_7d": ch("7daysAgo"), "chg_30d": ch("30daysAgo"),
                            "chg_90d": ch("90daysAgo"), "up_30d": r.get("upLast30days"),
                            "down_30d": r.get("downLast30days")}
    return out


FIRST_RUN_DAYS = 7         # house: a first run flags idio days only in the last week (the period may be months)
AFTER_ALL = "9999-12-31"   # a start after every close: nothing in the period
END_SHARE = 0.9            # house: the row ends on a day at least 90% of the priced members have posted
END_LOOKBACK = 5           # ... looked for in the stock's last 5 closes


def _members(w):
    return [v for k, v in w["prices"].items() if k not in (w["ticker"], w["benchmark"], *BENCHMARKS)]


def row_end(stock, bench, members):
    """The day the row is measured to: the latest of the stock's last END_LOOKBACK closes that the benchmark has and at
    least END_SHARE of the priced members have. In the evening Yahoo posts some members' bars later than the stock's;
    ending at the stock's last close would leave them out of every short window. A share, not all, so one halted or
    stale member cannot hold the whole row back. None qualifies: the stock's last close."""
    have = [set(m["dates"]) for m in members if m.get("dates")]
    bench_days = set(bench["dates"])
    for d in reversed(stock["dates"][-END_LOOKBACK:]):
        if d in bench_days and sum(d in h for h in have) >= END_SHARE * len(have):
            return d
    return stock["dates"][-1]


def _cut(series, end):
    """The series up to and including `end`."""
    k = bisect.bisect_right(series["dates"], end)
    return {key: v[:k] if isinstance(v, list) else v for key, v in series.items()}


def row(w, levels, thesis_date, group=None, prev_as_of=None):
    """group = members.py's answer (members.json; None, empty or with an error = no group measures).
    prev_as_of = the as_of of the newest earlier monitor.csv row (None on a first run). The since-period starts
    at that row's close, so no day is counted in two weeks; with no row, at the last close before SINCE."""
    t = w["ticker"]
    s, b = w["prices"][t], w["prices"][w["benchmark"]]
    members = _members(w)
    last = s["dates"][-1]
    end = row_end(s, b, members)
    s = _cut(s, end)              # everything in the row (price, windows, levels, idio days) is measured to `end`
    since = w["since"]

    def last_before(d):
        return max([x for x in s["dates"] if x < d], default=None) if d else None

    def on_or_before(d):
        return max([x for x in s["dates"] if x <= d], default=None)

    base = on_or_before(prev_as_of) if prev_as_of else last_before(since)
    r = {"ticker": t, "as_of": end, "since": since, "thesis_date": thesis_date, "price": s["close"][-1],
         "since_base": base}
    used, left = {}, {}
    for key, start in (("since", None), ("thesis", thesis_date), ("ytd", f"{end[:4]}-01-01")):
        a = base if key == "since" else last_before(start)
        rs, rb = _ret(s, a, end), _ret(b, a, end)
        rg, used[key], left[key] = mm.group_return(members, a, end) if a and members else (None, 0, 0)
        r[f"ret_{key}"] = rs
        r[f"rel_spx_{key}"] = mm.relative(rs, rb)
        r[f"rel_group_{key}"] = mm.relative(rs, rg)
        r[f"group_{key}"] = rg
    win = mm.windows([d for d in b["dates"] if d <= end])      # the row's end, not the index's last bar
    g3, used["m3"], left["m3"] = mm.group_return(members, *win["m3"]) if members else (None, 0, 0)
    g12, used["m12_1"], left["m12_1"] = mm.group_return(members, *win["m12_1"]) if members else (None, 0, 0)
    r["group_rel_3m"] = mm.relative(g3, _ret(b, *win["m3"]))
    r["group_rel_12_1"] = mm.relative(g12, _ret(b, *win["m12_1"]))
    group = group or {}
    group_rev = None if group.get("error") else group.get("revisions")
    q = mm.quadrant(r["group_rel_3m"], r["group_rel_12_1"], group_rev) if group_rev else {"quadrant": "unknown"}
    r["quadrant"] = q["quadrant"]
    first = next((x for x in s["dates"] if (base is None or x > base) and (prev_as_of or x >= since)), AFTER_ALL)
    if not prev_as_of:
        cut = (dt.date.fromisoformat(end) - dt.timedelta(days=FIRST_RUN_DAYS)).isoformat()
        first = max(first, next((x for x in s["dates"] if x > cut), AFTER_ALL))
    r["idio_days"], r["beta"], r["idio_sigma_daily"] = idio(s, members, first)
    st = w["street"]
    r["revisions"] = revisions(st["trend"])
    r["changes"] = st["changes"]
    r["short"] = st["short"]
    r["next_earnings"] = st["next_earnings"]
    r["target_mean"] = st["target_mean"]
    r["analysts"] = st.get("analysts")
    for k in ("buy", "no_brainer", "trim"):
        lv = levels.get(k)
        r[f"to_{k}"] = (lv / r["price"] - 1) if lv else None
    r["levels"] = levels
    r["members"] = len(members)
    r["members_used"] = used
    r["member_problems"] = w["member_problems"]
    notes = [f"{m} left out of the group basket: {why}" for m, why in w["member_problems"].items()]
    if end < last:
        notes.append(f"measured to {end}, the last close most of the group has posted (the stock has {last})")
    if not members:
        notes.append("no group members with prices: no relative-to-group or idio measures")
    labels = {"since": "since-the-last-look", "thesis": "since-thesis", "ytd": "year-to-date", "m3": "3-month",
              "m12_1": "12-1"}
    for k, label in labels.items():
        if left.get(k):
            notes.append(f"{left[k]} of {len(members)} member(s) left out of the {label} group return (no full price "
                         "window)")
    if w.get("street_problem"):
        notes.append(f"the Street fields are missing (Yahoo quoteSummary failed: {w['street_problem']})")
    if w.get("news_problem"):
        notes.append(f"no headlines (Yahoo search failed: {w['news_problem']})")
    if not prev_as_of:
        notes.append(f"first monitor run: idiosyncratic days are flagged only for the last {FIRST_RUN_DAYS} calendar "
                     f"days (the period's returns still run from {since})")
    if not thesis_date:
        notes.append("no thesis version yet: the since-thesis measures and the levels are empty")
    if group.get("error"):
        notes.append(f"no group measures: {group['error']}")
    elif group_rev is None:
        notes.append("no group revisions from the universe snapshot: the quadrant is unknown")
    elif group.get("revisions_counted") is not None and group["revisions_counted"] != len(group.get("members") or []):
        notes.append(f"the quadrant's revisions count {group['revisions_counted']} of the "
                     f"{len(group.get('members') or [])} group members (the others have no estimates in the "
                     "snapshot), so it can differ from model-momentum's tab")
    r["data_notes"] = notes
    return r


CSV_COLS = ["as_of", "price", "ret_since", "rel_spx_since", "rel_group_since", "ret_thesis", "rel_spx_thesis",
            "rel_group_thesis", "ret_ytd", "group_rel_3m", "group_rel_12_1", "quadrant", "beta", "idio_days_flagged",
            "eps_fy1", "eps_fy1_chg_30d", "eps_fy2", "eps_fy2_chg_30d", "rating_changes", "short_pct_float",
            "days_to_cover", "next_earnings", "to_buy", "to_no_brainer", "to_trim", "missing"]


def csv_row(r):
    rv = r["revisions"]

    def g(p, k):
        return (rv.get(p) or {}).get(k)

    out = {"as_of": r["as_of"], "price": r["price"], "ret_since": r["ret_since"], "rel_spx_since": r["rel_spx_since"],
           "rel_group_since": r["rel_group_since"], "ret_thesis": r["ret_thesis"],
           "rel_spx_thesis": r["rel_spx_thesis"], "rel_group_thesis": r["rel_group_thesis"], "ret_ytd": r["ret_ytd"],
           "group_rel_3m": r["group_rel_3m"], "group_rel_12_1": r["group_rel_12_1"],
           "quadrant": None if r["quadrant"] == "unknown" else r["quadrant"], "beta": r["beta"],
           "idio_days_flagged": len(r["idio_days"]), "eps_fy1": g("0y", "now"), "eps_fy1_chg_30d": g("0y", "chg_30d"),
           "eps_fy2": g("+1y", "now"), "eps_fy2_chg_30d": g("+1y", "chg_30d"), "rating_changes": len(r["changes"]),
           "short_pct_float": r["short"].get("pct_float"), "days_to_cover": r["short"].get("days_to_cover"),
           "next_earnings": r["next_earnings"], "to_buy": r["to_buy"], "to_no_brainer": r["to_no_brainer"],
           "to_trim": r["to_trim"]}
    # Spec 8: a field Yahoo (or the thesis) could not give is left empty and named here. The levels are blank by
    # design when the thesis has none, so they are not "missing".
    out["missing"] = ";".join(k for k, v in out.items() if v is None and not k.startswith("to_"))
    return out


def append_csv(path, r):
    """One row per run. A file written under older columns is not mixed with new ones: that is an error to fix."""
    new = not os.path.exists(path)
    if not new:
        with open(path, newline="") as f:
            head = next(csv.reader(f), None)
        if head != CSV_COLS:
            raise SystemExit(f"track-monitor: {path} has other columns than this version writes; move it aside")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=CSV_COLS)
        if new:
            wr.writeheader()
        wr.writerow(csv_row(r))


def previous(path, before=None):
    """The newest row, or the newest dated before `before` (the tripwires compare with last week, not this run)."""
    if not os.path.exists(path):
        return None
    with open(path, newline="") as f:
        rows = [x for x in csv.DictReader(f) if before is None or x["as_of"] < before]
    return rows[-1] if rows else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--week")
    ap.add_argument("--brain")
    ap.add_argument("--thesis-date")
    ap.add_argument("--members")
    ap.add_argument("--csv", help="monitor.csv, read for the previous row (never written in this mode)")
    ap.add_argument("--out")
    ap.add_argument("--append-only", metavar="ROW", help="append this row.json to --append-csv and stop")
    ap.add_argument("--append-csv")
    a = ap.parse_args()
    if a.append_only:
        if not a.append_csv:
            ap.error("--append-only needs --append-csv")
        with open(a.append_only) as f:
            append_csv(a.append_csv, json.load(f))
        print(json.dumps({"appended": a.append_csv}))
        return
    if a.append_csv:
        ap.error("the row is appended in Step 9 with --append-only ROW --append-csv PATH, beside the monitor log entry")
    if not (a.week and a.brain and a.out):
        ap.error("--week, --brain and --out are required")
    import pages
    with open(a.week) as f:
        w = json.load(f)
    if w.get("error"):
        raise SystemExit(f"track-monitor: the fetch failed: {w['error']}")
    grp = {"error": "no members file", "members": []}
    if a.members and os.path.exists(a.members):
        try:
            with open(a.members) as f:
                grp = json.load(f) or {"error": "the members file is empty", "members": []}
        except json.JSONDecodeError:
            grp = {"error": "the members file is not JSON (members.py crashed)", "members": []}
    p = w["prices"]
    end = row_end(p[w["ticker"]], p[w["benchmark"]], _members(w))
    # The previous row is the last completed run's: dated on or before SINCE (its log day), never after it, so a row
    # left by a run that stopped before logging cannot start the period.
    cap = (dt.date.fromisoformat(w["since"]) + dt.timedelta(days=1)).isoformat()
    prev = previous(a.csv, before=min(end, cap)) if a.csv else None
    r = row(w, pages.latest_levels(a.brain), a.thesis_date or None, group=grp,
            prev_as_of=prev["as_of"] if prev else None)
    with open(a.out, "w") as f:
        json.dump(r, f, indent=1)
    print(json.dumps({k: r[k] for k in ("as_of", "price", "ret_since", "rel_group_since", "rel_spx_since", "quadrant")}))


if __name__ == "__main__":
    main()
