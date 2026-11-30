# skills/model-momentum/scripts/group.py
"""Which group the stock is measured against (spec 4.1 step 2; R-050). Through the repo's layers only:
lib/marketdata/gics-cli.mjs for classification and members, lib/marketdata/universe-cli.mjs for the snapshot, and
refresh_universe.mjs --extras for neighbours outside the universe. Never the snapshot folders directly.

The rule (decided 2026-11-29): the sub-industry's members besides the stock; under 3 in the universe, fetch the
sub-industry's S&P 1500 members as extras; still under 3, the industry (6-digit), then the industry group, within
the universe plus extras. The level used and why are always said. The industry group is also returned as the trade
wind (R-050), measured alongside whatever level the group lands on."""
import json
import os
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


def members(level, code, run=node):
    rc, out, err = run(GICS, "members", level, code, "--include-user")
    if rc != 0 or not out:
        raise SystemExit(f"model-momentum: no members for {level} {code}: {err or 'no output'}")
    return out


def choose(ticker, cls, universe, run=node):
    """{level, code, name, members, extras, why, trade_wind: {code, name, members}}. universe = the set of tickers in
    the snapshot. The stock itself is never its own neighbour."""
    why, extras = [], []
    picked = None
    for level in LEVELS:
        m = members(level, cls[level]["code"], run)
        names = [x["ticker"] for x in m["members"] if x["ticker"] != ticker]
        inside = [t for t in names if t in universe]
        if level == "sub_industry" and len(inside) < MIN_MEMBERS:
            extras = [t for t in names if t not in universe]
            if extras:
                why.append(f"{len(inside)} other {m['name']} member(s) in the universe; fetched {len(extras)} from the "
                           f"S&P 1500 as extras ({', '.join(extras)})")
        pool = inside + (extras if level == "sub_industry" else [t for t in names if t in extras])
        if len(pool) >= MIN_MEMBERS:
            picked = {"level": level, "code": m["code"], "name": m["name"], "members": pool}
            break
        why.append(f"{m['name']} ({level.replace('_', ' ')}) has {len(pool)} member(s) besides {ticker}; under "
                   f"{MIN_MEMBERS}, so one level up")
    if picked is None:
        raise SystemExit(f"model-momentum: even {ticker}'s industry group has under {MIN_MEMBERS} other members: "
                         + "; ".join(why))
    tw = members("industry_group", cls["industry_group"]["code"], run)
    picked.update(extras=[t for t in picked["members"] if t not in universe], why=why,
                  trade_wind={"code": tw["code"], "name": tw["name"],
                              "members": [x["ticker"] for x in tw["members"] if x["ticker"] != ticker and x["ticker"] in universe]})
    return picked


def ensure_universe(run=node):
    """The snapshot's status; refreshed first when there is none or it is over 35 days old (about 6 minutes)."""
    rc, s, err = run(UNIV, "status")
    if rc == 0 and s and not s.get("stale"):
        return s, False
    rc2, r, err2 = run(REFRESH)
    if rc2 != 0:
        raise SystemExit(f"model-momentum: the universe refresh failed: {err2 or 'no output'}")
    rc, s, err = run(UNIV, "status")
    if rc != 0:
        raise SystemExit(f"model-momentum: no universe snapshot after the refresh: {err}")
    return s, True


def fetch_extras(tickers, run=node):
    if not tickers:
        return None
    rc, r, err = run(REFRESH, "--extras", *tickers)
    if rc != 0:
        raise SystemExit(f"model-momentum: fetching the extras ({', '.join(tickers)}) failed: {err or 'no output'}")
    return r


def read(tickers, run=node, since=None, prices=True):
    """The snapshot rows for those tickers (every member when empty), extras included; prices=False for the list."""
    args = ["read", *(["--since", since] if since else []), *([] if prices else ["--no-prices"]), *tickers]
    rc, out, err = run(UNIV, *args, timeout=600)
    if rc != 0 or not out:
        raise SystemExit(f"model-momentum: the universe read failed: {err or 'no output'}")
    return out
