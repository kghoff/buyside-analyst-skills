# skills/market-momentum/scripts/build.py
"""Build the four screen tabs into a copy of the dedicated workbook, <research_dir>/_market.xlsx (spec 3.1;
shared with market-model, each skill rebuilding only its own tabs).
Universe -> one GICS lookup -> every member read from 13 months back -> both levels' tables -> the tabs. Every fetch
goes through lib/marketdata's CLIs (model-momentum's group.py wrappers); the workbook is edited as raw XML parts
(book.write), every other part byte-identical. The workbook is created (README only) when it does not exist; the sha
is then of that new file.

usage: python3 build.py --work W --out W/out.xlsx [--scheduled]
--scheduled (the monthly job): Excel has the workbook open (~$_market.xlsx) -> print {"skipped": why}, write
nothing, exit 0. By hand the same case stops with the reason.
Prints the report as JSON and writes it, with each level's blocks for the note, to W/screen.json; the formula cells'
expected values (Python's) go to W/layout.json for verify."""
import argparse
import datetime as dt
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "lib"))
import book  # noqa: E402
import layout  # noqa: E402
import screen  # noqa: E402  (puts model-momentum's scripts at the END of sys.path)
from tabkit import W  # noqa: E402

g = screen.g
UNIVERSE = "S&P 1500"
RANK_DAYS = 400            # model-momentum's build.RANK_DAYS: the 12-1 window plus slack for holidays
WORKBOOK, LOCK = "_market.xlsx", "~$_market.xlsx"
TOP = 5


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def ensure_universe(run):
    """(status, the refresh's answer or None): model-momentum's ensure_universe (refresh when missing or over 35
    days old), plus a refresh when the snapshot is of another universe (the older S&P 500 shape)."""
    s, r = g.ensure_universe(run=run)
    if r is None and s.get("universe") != UNIVERSE:
        rc, r, err = run(g.REFRESH, timeout=3600)          # about 25 minutes for the S&P 1500
        if rc != 0:
            raise SystemExit(f"market-momentum: the universe refresh failed: {err or 'no output'}")
        rc, s, err = run(g.UNIV, "status")
        if rc != 0 or not s:
            raise SystemExit(f"market-momentum: no universe snapshot after the refresh: {err}")
        r = r or {}
    return s, r


def codes_and_names(tickers, run):
    """screen.all_codes (one GICS lookup, share classes folded) and {code: name} from that same lookup's answer."""
    seen = {}

    def keep(script, *args, **kw):
        out = run(script, *args, **kw)
        if os.path.basename(script) == "gics-cli.mjs" and args[:1] == ("lookup",):
            seen["lookup"] = out[1] or {}
        return out

    codes, folded, notes = screen.all_codes(tickers, keep)
    names = {}
    for c in seen.get("lookup", {}).values():
        for lv in ("sub_industry", "industry_group"):
            x = c.get(lv) or {}
            if x.get("code") and x.get("name"):
                names[x["code"]] = x["name"]
    return codes, folded, notes, names


def left_out(snap, codes, folded, rows):
    """Members the screen could not use, by why: not classified by GICS (in no group), no prices (out of the returns,
    kept in the revisions), no usable estimates (out of the revisions). The sub-industry rows cover every member."""
    twins = {t for v in folded.values() for t in v}
    universe = {t for t, r in snap["rows"].items() if r and not r.get("extra")}
    no_px, no_est = set(), set()
    for x in rows:
        for t in x["members"]:
            if not (snap["rows"].get(t) or {}).get("prices"):
                no_px.add(t)
            if (x["revisions"]["per"].get(t) or {}).get("revision") is None:
                no_est.add(t)
    return {"not_classified": sorted(universe - set(codes) - twins), "no_prices": sorted(no_px),
            "no_estimates": sorted(no_est)}


def warnings_for(status, refresh, snap):
    out = []
    if snap.get("stale_reason"):
        out.append(f"The universe snapshot ({snap['as_of']}): {snap['stale_reason']}.")
    elif snap.get("stale"):
        out.append(f"The universe snapshot ({snap['as_of']}) is over 35 days old and the refresh did not replace it: "
                   "every measure is as of that date.")
    if refresh is not None and not refresh.get("refreshed"):
        why = "; ".join(refresh.get("rejected") or []) or refresh.get("reason") or "no reason given"
        out.append(f"The universe refresh ran but did not replace the snapshot ({why}); the {snap['as_of']} snapshot "
                   "is used.")
    if snap.get("universe") != UNIVERSE:
        out.append(f"The snapshot is of the {snap.get('universe')}, not the {UNIVERSE}: the screen covers fewer names.")
    return out


LOST = {"Screen": "the yellow Notes of the sub-industries listed there",
        "Industry Groups": "the yellow Notes of the industry groups listed there",
        "Tracker": "its history (every earlier snapshot's quadrant and forward P/E column, so no group can be "
                   "flagged as turned) and the Notes of the groups no longer listed",
        "Leaders & Laggards": None}


def missing_tabs(order):
    """A warning for each of our tabs the workbook no longer has (renamed or deleted): the build finds them by name,
    so what it reads from them is lost and a new tab is built. A renamed one stays in the workbook as the user's."""
    out = []
    for n in book.TABS:
        if n in order:
            continue
        lost = LOST[n]
        out.append(f"The {n} tab is missing from the workbook (renamed or deleted): a new one is built"
                   + (f", and {lost} could not be read and are lost from it. If you renamed it, rename it back "
                      f"(deleting the new {n} tab first if it was already copied over) and rerun to recover them."
                      if lost else "; nothing is read from it, so nothing is lost."))
    return out


def _brief(x):
    return {k: x.get(k) for k in ("code", "name", "parent_name", "quadrant", "label", "composite", "m12_1", "m3",
                                  "breadth", "agg_ntm_change", "pe_now", "pe_change", "n_priced", "n", "last",
                                  "last_date", "turned")}


def build(work, out, research_dir, run=None, scheduled=False, today=None):
    run = run or g.node
    P = os.path.join(research_dir, WORKBOOK)
    if os.path.abspath(out) == os.path.abspath(P):
        raise SystemExit("market-momentum: --out must be a copy, not the workbook itself.")
    if os.path.exists(os.path.join(research_dir, LOCK)):
        why = f"Excel has {P} open ({LOCK} exists); nothing was built or written"
        if scheduled:
            return {"skipped": why, "workbook": P}
        raise SystemExit(f"market-momentum: {why}. Close Excel, then rerun.")
    created = not os.path.exists(P)
    sha = None if created else sha256(P)               # before anything is read (house rule)

    status, refresh = ensure_universe(run)
    since = (dt.date.fromisoformat(status["as_of"]) - dt.timedelta(days=RANK_DAYS)).isoformat()
    snap = g.read([], run=run, since=since)            # every member, 13 months
    if snap["as_of"] != status["as_of"]:
        raise SystemExit(f"market-momentum: the universe snapshot changed during the run ({status['as_of']} to "
                         f"{snap['as_of']}); run again")
    universe = sorted(t for t, r in snap["rows"].items() if r and not r.get("extra"))
    codes, folded, fold_notes, names = codes_and_names(universe, run)

    os.makedirs(work, exist_ok=True)
    if created:
        book.create(P)
        sha = sha256(P)
    state = book.read_state(P)
    levels, turned = {}, []
    for lv in screen.LEVELS:
        rows, thin = screen.table(snap, codes, lv, folded=folded, names=names)
        screen.composite(rows)
        turned += screen.turned(rows, state["tracker"], snap["as_of"])
        levels[lv] = (rows, thin)

    st = book.styles(P)
    T = {n: W(st) for n in book.TABS}
    layout.lay_screen(T["Screen"], *levels["sub_industry"], state, snap)
    layout.lay_groups(T["Industry Groups"], *levels["industry_group"], state, snap)
    ranked = levels["sub_industry"][0] + levels["industry_group"][0]
    thin = levels["sub_industry"][1] + levels["industry_group"][1]
    # leaders per sub-industry only, the ranking unit (R-050); an industry group would list every member again
    layout.lay_leaders(T["Leaders & Laggards"], screen.leaders(snap, levels["sub_industry"][0], folded), snap)
    tracker = layout.lay_tracker(T["Tracker"], state, ranked + thin, snap["as_of"])
    book.write(P, out, T)
    # verify's expected values: every formula cell (percentile ranks, ranks, composite, quadrant, label) = Python's
    json.dump({"expected": {n: {ref: w.expected[ref] for ref, k in w.kinds.items() if k == "formula"}
                            for n, w in T.items()}}, open(os.path.join(work, "layout.json"), "w"), indent=1)

    listed = {x["code"] for x in ranked + thin} | set(tracker["rows"])
    snap_rep = {"as_of": snap["as_of"], "universe": snap.get("universe"), "stale": snap.get("stale"),
                "stale_reason": snap.get("stale_reason"), "refreshed": bool(refresh and refresh.get("refreshed")),
                "survivorship": snap.get("survivorship")}
    rep = {"workbook": P, "out": out, "created": created, "sha": sha, "snapshot": snap_rep,
           "groups": {lv: {"ranked": len(r), "thin": len(t)} for lv, (r, t) in levels.items()},
           "turned": [{"code": x["code"], "name": x["name"], "level": x["level"], "from": x["last"],
                       "from_date": x["last_date"], "to": x["quadrant"]} for x in turned],
           "top": {lv: {q: [{"code": x["code"], "name": x["name"], "composite": x["composite"]} for x in rs[:TOP]]
                        for q, rs in screen.blocks(r)} for lv, (r, _) in levels.items()},
           "folds": fold_notes, "left_out": left_out(snap, codes, folded, [*levels["sub_industry"][0],
                                                                          *levels["sub_industry"][1]]),
           "notes_kept": sorted(c for c in state["notes"] if c in listed),
           "tracker_columns": tracker["dates"], "warnings": warnings_for(status, refresh, snap) + ([] if created else missing_tabs(state["order"])),
           "run_date": (today or dt.date.today()).isoformat()}
    full = {**rep, "levels": {lv: {"blocks": {q: [_brief(x) for x in rs] for q, rs in screen.blocks(r)},
                                   "thin": [_brief(x) for x in t]} for lv, (r, t) in levels.items()}}
    json.dump(full, open(os.path.join(work, "screen.json"), "w"), indent=1, default=str)
    return rep


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--scheduled", action="store_true")
    a = ap.parse_args()
    import settings
    print(json.dumps(build(a.work, a.out, settings.research_dir(), scheduled=a.scheduled), indent=1, default=str))


if __name__ == "__main__":
    main()
