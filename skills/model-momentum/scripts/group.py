# skills/model-momentum/scripts/group.py
"""Which group the stock is measured against (spec 4.1 step 2; R-050). Through the repo's layers only:
lib/marketdata/gics-cli.mjs for classification and members, lib/marketdata/universe-cli.mjs for the snapshot, and
refresh_universe.mjs --extras for neighbours outside the universe. Never the snapshot folders directly.

The rule (decided 2026-11-29): the sub-industry's members besides the stock; under 3 in the universe (the S&P 1500),
fetch the sub-industry's members outside it as extras (rare: an index addition after the snapshot, a user-classified
name); still under 3, the industry (6-digit), then the industry group, within the universe plus extras. The level used and why are always said. The industry group is also returned as the trade
wind (R-050), measured alongside whatever level the group lands on.

Share classes (decided 2026-11-29): two listings of one company (GOOG / GOOGL, FOX / FOXA) count once. The stock's own
other classes are dropped (a twin is not a neighbour); of a neighbour's classes one is kept (the one in the universe
first, then the first by sort) and the others are folded into it (compute.py adds their shares to the kept row's).
The company is Wikipedia's security name without its "(Class X)" (issuer()). Every fold is said."""
import json
import os
import re
import subprocess

from momentum import MIN_MEMBERS

LIB = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", "lib", "marketdata")
GICS = os.path.join(LIB, "gics-cli.mjs")
UNIV = os.path.join(LIB, "universe-cli.mjs")
REFRESH = os.path.join(os.path.dirname(os.path.realpath(__file__)), "refresh_universe.mjs")
LEVELS = ("sub_industry", "industry", "industry_group")


def node(script, *args, timeout=1800):
    """(exit code, stdout JSON or None, stderr)."""
    try:
        p = subprocess.run(["node", script, *args], capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        raise SystemExit("model-momentum: node was not found; the data layers need Node.js on the PATH")
    except subprocess.TimeoutExpired:
        raise SystemExit(f"model-momentum: {os.path.basename(script)} did not answer within {timeout // 60} minutes")
    try:
        out = json.loads(p.stdout) if p.stdout.strip() else None
    except json.JSONDecodeError:
        out = None
    return p.returncode, out, p.stderr.strip()


def classify(ticker, run=node):
    code, out, err = run(GICS, "lookup", ticker)
    if code != 0 or not out or ticker not in out:
        raise SystemExit(f"model-momentum: the GICS layer gave no answer for {ticker}: {err or 'no output'}")
    c = out[ticker]
    if c["status"] == "not_classified":
        raise SystemExit(f"model-momentum: {ticker} has no GICS classification ({c.get('reason')}). Ask the user for its "
                         f"sub-industry and record it: node {GICS} override {ticker} \"<sub-industry>\" --source \"<why>\"")
    if not (c.get("sub_industry") or {}).get("code") or not c.get("industry_group"):
        raise SystemExit(f"model-momentum: {ticker}'s sub-industry did not join the GICS hierarchy ({c.get('problem')})")
    return c


def issuer(security):
    """The company behind a listing: "Alphabet Inc. (Class C)" -> "Alphabet Inc." ("" when there is no name)."""
    return re.sub(r"\s*\((Class|Series) [A-Z0-9]+\)\s*$", "", security or "").strip()


def fold(listings, ticker, own, universe):
    """listings = [{ticker, security}]. Drops the stock and its own other classes (issuer == own); keeps one listing
    per company: the one in the universe first, then the first by sort. Returns (kept tickers in list order,
    {kept: [folded]}, [the stock's twins]). A listing with no security name (a user override) is its own company."""
    twins = [x["ticker"] for x in listings if x["ticker"] != ticker and own and issuer(x.get("security")) == own]
    by = {}
    for x in listings:
        if x["ticker"] != ticker and x["ticker"] not in twins:
            by.setdefault(issuer(x.get("security")) or x["ticker"], []).append(x["ticker"])
    folded, keep = {}, set()
    for ts in by.values():
        best = sorted(ts, key=lambda t: (t not in universe, t))[0]
        keep.add(best)
        if len(ts) > 1:
            folded[best] = sorted(t for t in ts if t != best)
    return [x["ticker"] for x in listings if x["ticker"] in keep], folded, twins


def fold_notes(folded, twins, ticker):
    """The judgment calls a fold makes, in plain words."""
    return ([f"{', '.join(v)} folded into {k}: one company, counted once" for k, v in folded.items()]
            + [f"{t} dropped: {ticker}'s own other share class, not a neighbour" for t in twins])


def members(level, code, run=node):
    rc, out, err = run(GICS, "members", level, code, "--include-user")
    if rc != 0 or not out:
        raise SystemExit(f"model-momentum: no members for {level} {code}: {err or 'no output'}")
    return out


def choose(ticker, cls, universe, run=node, unpriced=()):
    """{level, code, name, members, extras, why, folded, folds, trade_wind: {code, name, members, folded}}. universe =
    the set of tickers in the snapshot; unpriced = members known to have no prices in it (they stay members, for the
    revisions, but do not count toward the 3). The stock and its own other share classes are never its neighbours."""
    why, extras = [], []
    picked, own = None, None
    ok = lambda ts: [t for t in ts if t not in unpriced]   # noqa: E731
    for level in LEVELS:
        m = members(level, cls[level]["code"], run)
        if own is None:                                  # the stock's company, from its sub-industry's list
            mine = next((x.get("security") for x in m["members"] if x["ticker"] == ticker), None)
            own = issuer(mine or cls.get("security"))
        names, folded, twins = fold(m["members"], ticker, own, universe)
        inside = [t for t in names if t in universe]
        if level == "sub_industry" and len(ok(inside)) < MIN_MEMBERS:
            extras = [t for t in names if t not in universe]
            if extras:
                why.append(f"{len(ok(inside))} other {m['name']} member(s) with prices in the universe; fetched "
                           f"{len(extras)} from outside the universe as extras ({', '.join(extras)})")
        pool = inside + (extras if level == "sub_industry" else [t for t in names if t in extras])
        if len(ok(pool)) >= MIN_MEMBERS:
            folded = {k: v for k, v in folded.items() if k in pool}
            picked = {"level": level, "code": m["code"], "name": m["name"], "members": pool, "folded": folded,
                      "folds": fold_notes(folded, twins, ticker)}
            break
        nopx = len(pool) - len(ok(pool))
        why.append(f"{m['name']} ({level.replace('_', ' ')}) has {len(ok(pool))} member(s) besides {ticker}"
                   f"{f' ({nopx} more without prices in the snapshot)' if nopx else ''}; under {MIN_MEMBERS}, so one "
                   "level up")
    if picked is None:
        raise SystemExit(f"model-momentum: even {ticker}'s industry group has under {MIN_MEMBERS} other members: "
                         + "; ".join(why))
    tw = members("industry_group", cls["industry_group"]["code"], run)
    tw_names, tw_folded, tw_twins = fold(tw["members"], ticker, own, universe)
    tw_members = [t for t in tw_names if t in universe]
    tw_folded = {k: v for k, v in tw_folded.items() if k in tw_members}
    picked.update(extras=[t for t in picked["members"] if t not in universe], why=why,
                  folds=list(dict.fromkeys(picked["folds"] + fold_notes(tw_folded, tw_twins, ticker))),
                  trade_wind={"code": tw["code"], "name": tw["name"], "members": tw_members, "folded": tw_folded})
    return picked


def ensure_universe(run=node):
    """(status, the refresh's answer or None). Refreshed first when there is none or it is over 35 days old (about 25
    minutes for the S&P 1500). A rejected refresh exits 0 with refreshed false (the older snapshot is kept): the answer says so."""
    rc, s, err = run(UNIV, "status")
    if rc == 0 and s and not s.get("stale"):
        return s, None
    rc2, r, err2 = run(REFRESH, timeout=3600)
    if rc2 != 0:
        raise SystemExit(f"model-momentum: the universe refresh failed: {err2 or 'no output'}")
    rc, s, err = run(UNIV, "status")
    if rc != 0:
        raise SystemExit(f"model-momentum: no universe snapshot after the refresh: {err}")
    return s, r or {}


def fetch_extras(tickers, run=node):
    """The fetch's answer {as_of, rows: {ticker: {problems, ...}}}; each row says what it lacks (not gated)."""
    if not tickers:
        return None
    rc, r, err = run(REFRESH, "--extras", *tickers)
    if rc != 0:
        raise SystemExit(f"model-momentum: fetching the extras ({', '.join(tickers)}) failed: {err or 'no output'}")
    return r


def read(tickers, run=node, since=None, prices=True):
    """The snapshot rows for those tickers, extras included (null for a ticker in neither); every member, and no
    extras, when tickers is empty; prices=False for the list. A member whose price fetch failed has prices null."""
    args = ["read", *(["--since", since] if since else []), *([] if prices else ["--no-prices"]), *tickers]
    rc, out, err = run(UNIV, *args, timeout=600)
    if rc != 0 or not out:
        raise SystemExit(f"model-momentum: the universe read failed: {err or 'no output'}")
    return out
