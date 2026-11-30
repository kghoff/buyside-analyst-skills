# skills/model-momentum/scripts/build.py
"""Build the Momentum tab into a copy of the user's model, or (no model yet) only the result the note reads.
Universe -> group -> compute -> tab -> work files. Every fetch goes through lib/marketdata's CLIs (group.py); the
model is edited as raw XML parts, every other part byte-identical; the yellow decoupling boxes are kept on reruns
(found by label).

usage: python3 build.py --model M --work W --ticker T --out W/out.xlsx
       python3 build.py --no-model --ticker T --work W               (the note only; no workbook)
Prints the report's facts as JSON. Writes W/momentum.json.next and W/history.json.next (copyover.py promotes both to
momentum.json / history.json after the verified copy, so model-short and write-pitch never read a run that is not on
the tab; with no model both are written in place at once) and, with a model, W/layout.json (expected values, kinds,
notes)."""
import argparse
import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "lib"))
import openpyxl  # noqa: E402

import build_parts  # noqa: E402
import charts  # noqa: E402
import compute  # noqa: E402
import group  # noqa: E402
import layout  # noqa: E402
import momentum  # noqa: E402
import stage  # noqa: E402
import verify  # noqa: E402
from tabkit import BLUE, W, changed_parts  # noqa: E402
from xlsx import Package, Styles, colname  # noqa: E402

TAB = "Momentum"
SERIES_COL = 39            # AM: the chart series (dates, group vs S&P, stock vs group; then the rolling R²)
HIDE = range(26, 45)       # Z:AR, the data block and the chart series: width 0 and hidden="1" (see hide_columns)
CHART_COL, CHART_ROW = 9, 1    # charts from column J (0-based 9), row 2, stacked one above the other
EPOCH = dt.date(1899, 12, 30)


def hide_columns(pkg):
    """xlsx.Sheet writes widths only; add hidden="1" to the width-0 columns (LibreOffice draws a width-0 column
    without it). Only the Momentum sheet part changes."""
    part = {s[0]: s for s in pkg.sheets()}[TAB][3]
    pkg.put(part, pkg.text(part).replace('width="0" customWidth="1"/>', 'width="0" customWidth="1" hidden="1"/>'))


def read_existing(model):
    """{label: value} in the decoupling boxes of the current Momentum tab (None: no tab)."""
    wb = openpyxl.load_workbook(model, read_only=True)
    try:
        if TAB not in wb.sheetnames:
            return None
        out = {}
        for row in wb[TAB].iter_rows(min_col=1, max_col=2, values_only=True):
            if isinstance(row[0], str) and row[0].strip() in layout.DECOUPLE:
                out[row[0].strip()] = row[1]
        return out
    finally:
        wb.close()


def all_codes(tickers, run, ticker=None):
    """({ticker: {level: code}}, {kept: [folded]}, [notes]) for every classified universe member: one GICS lookup
    call. Share classes of one company count once in the ranks (the first by sort is kept); the stock's own company
    is not noted (its group is ranked as measured, group.choose's folds)."""
    rc, out, err = run(group.GICS, "lookup", *tickers)
    if rc != 0 or not out:
        raise SystemExit(f"model-momentum: the GICS lookup of the universe failed: {err or 'no output'}")
    ok = {t: c for t, c in out.items() if c.get("status") != "not_classified" and all(c.get(lv) for lv in group.LEVELS)}
    kept, folded, _ = group.fold([{"ticker": t, "security": c.get("security")} for t, c in sorted(ok.items())],
                                 None, "", set(ok))
    mine = {t for k, v in folded.items() for t in (k, *v) if ticker in (k, *v)}
    notes = group.fold_notes({k: v for k, v in folded.items() if k not in mine}, [], ticker)
    return {t: {lv: ok[t][lv]["code"] for lv in group.LEVELS} for t in kept}, folded, notes


def warnings_for(R, facts, snap):
    """Every line the user must hear about this run's data (the report's warnings, the note's flags)."""
    G, S_ = R["group"], R["snapshot"]
    out = []
    if S_.get("stale_reason"):
        out.append(f"The universe snapshot ({S_['as_of']}): {S_['stale_reason']}.")
    elif S_.get("stale"):
        out.append(f"The universe snapshot ({S_['as_of']}) is over 35 days old and the refresh did not replace it: "
                   "every measure is as of that date.")
    ref = facts.get("refresh")
    if ref is not None and not ref.get("refreshed"):
        why = "; ".join(ref.get("rejected") or []) or ref.get("reason") or "no reason given"
        out.append(f"The universe refresh ran but did not replace the snapshot ({why}); the {S_['as_of']} snapshot "
                   "is used.")
    if not facts["in_universe"]:
        out.append(f"{R['ticker']} is not in the universe ({S_['universe']}); its prices and estimates were fetched "
                   "as an extra.")
    for t, probs in facts.get("extras_problems", {}).items():
        out.append(f"Extra {t}: {'; '.join(probs)}.")
    if G["prices_left_out"]:
        out.append(f"{G['prices_left_out']} member(s) had no prices in the snapshot and were left out of the returns, "
                   f"beta and R² (kept in the revisions): {', '.join(G['no_prices'])}.")
    if G["m12_1_left_out"] or G["m3_left_out"]:
        out.append(f"Members without a full price window were left out: {G['m12_1_left_out']} of the 12-1, "
                   f"{G['m3_left_out']} of the 3-month.")
    noest = G["n"] - G["revisions"]["counted"]
    if noest:
        out.append(f"{noest} member(s) had no usable estimates and were left out of the revision measures.")
    one = sorted(t for t, p in G["revisions"]["per"].items() if (p.get("note") or "").startswith("one fiscal year"))
    if one:
        out.append(f"{len(one)} member(s) had one fiscal year of estimates only, so their NTM is that year alone: "
                   f"{', '.join(one)}.")
    tickers = [R["ticker"], *G["revisions"]["per"], *facts.get("trade_wind", [])]
    cur = sorted({t for t in tickers if _not_usd((snap["rows"].get(t) or {}))})
    if cur:
        out.append(f"Estimates or prices not in USD (the P/Es are right, but the group's NTM earnings sum mixes "
                   f"currencies): {', '.join(cur)}.")
    for f in R.get("folds", []):
        out.append(f"Share classes: {f}.")
    if R["quadrant"]["quadrant"] == "unknown":
        out.append(f"The quadrant is unknown: {R['quadrant']['why']}.")
    if R["flip"]:
        out.append(R["flip"])
    out += R["stage"].get("warnings", [])
    return out


def _not_usd(row):
    e = row.get("estimates") or {}
    cs = [(e.get(k) or {}).get("currency") for k in ("fy1", "fy2")] + [(row.get("valuation") or {}).get("currency")]
    return any(c and c != "USD" for c in cs)


def extras_problems(snap, answers, tickers):
    """{ticker: [problems]} for every fetched extra the read or the fetch says lacks something, or that is stale."""
    out = {}
    for t in tickers:
        r = snap["rows"].get(t)
        if r is not None and not r.get("extra"):
            continue
        probs = [p for a in answers for p in (((a or {}).get("rows") or {}).get(t) or {}).get("problems") or []]
        if r is None:
            probs.append("no row in the snapshot or its extras")
        else:
            probs += r.get("problems") or []
            if r.get("stale"):
                probs.append(f"fetched {r.get('as_of')}, {r.get('age_days')} days old (stale)")
        probs = list(dict.fromkeys(probs))
        if probs:
            out[t] = probs
    return out


def series_block(w, cs, rr, src):
    """The chart data in AM onward, blue typed numbers with one source note per column header. Returns the charts."""
    def serial(d):
        return (dt.date.fromisoformat(d) - EPOCH).days

    c = [colname(SERIES_COL + k) for k in range(5)]
    heads = ("Week", "Group vs S&P 500 (cumulative)", "Stock vs group (cumulative)", "Week (5 years)",
             "Rolling 52-week R² to the group")
    for col, h in zip(c, heads):
        w.typed_text(f"{col}1", h, src)
    blue = {f: w.style(BLUE, f) for f in ("yyyy-mm-dd", layout.PCT, layout.NUM)}

    def put(col, vals, fmt):
        for i, v in enumerate(vals):
            if isinstance(v, (int, float)):
                w.sh.set(f"{col}{i + 2}", "n", v, blue[fmt])

    days = [serial(d) for d in cs["dates"]]
    put(c[0], days, "yyyy-mm-dd")
    put(c[1], cs["group_vs_spx"], layout.PCT)
    put(c[2], cs["stock_vs_group"], layout.PCT)
    days5 = [serial(d) for d in rr["weeks"]]
    put(c[3], days5, "yyyy-mm-dd")
    put(c[4], rr["r2"], layout.NUM)
    n, n5 = len(days) + 1, len(days5) + 1
    ref = lambda col, last: f"{TAB}!${col}$2:${col}${last}"   # noqa: E731
    return [
        charts.line("Group vs the S&P 500: cumulative relative return (10 years)", (ref(c[0], n), days),
                    [{"name": "Group / S&P 500", "ref": ref(c[1], n), "vals": cs["group_vs_spx"], "color": "1F4E79"}],
                    "0%"),
        charts.line("Stock vs its group: cumulative relative return (10 years)", (ref(c[0], n), days),
                    [{"name": "Stock / group", "ref": ref(c[2], n), "vals": cs["stock_vs_group"], "color": "C00000"}],
                    "0%"),
        charts.line("Rolling 52-week R² of the stock to its group (5 years)", (ref(c[3], n5), days5),
                    [{"name": "R²", "ref": ref(c[4], n5), "vals": rr["r2"], "color": "1F4E79"}], "0.00"),
    ]


RANK_DAYS = 400   # the ranks' read: the 12-1 window (about 365 calendar days) plus slack for holidays


def gather(ticker, run, research_dir, model, history):
    """Universe -> group -> compute. (result, facts for the report). After the read, members without prices do not
    count toward the 3: too few left and the group is chosen again with them known (one level up, or a stop).
    Two reads (a 10-year read of 1,500 members is about 100 MB of JSON): every member from RANK_DAYS before the
    snapshot for the ranks, and the stock, its group, the trade wind and their folded listings in full for the
    10-year views; the full rows (and the full benchmark calendar compute.windows needs) win the merge."""
    status, refresh = group.ensure_universe(run=run)
    cls = group.classify(ticker, run=run)
    snap0 = group.read([], run=run, prices=False)          # every member of the universe, no extras
    universe = {t for t, r in snap0["rows"].items() if r and not r.get("extra")}
    since = (dt.date.fromisoformat(snap0["as_of"]) - dt.timedelta(days=RANK_DAYS)).isoformat()
    ranks = group.read([], run=run, since=since)            # every member, 13 months
    if ranks["as_of"] != snap0["as_of"]:
        raise SystemExit(f"model-momentum: the universe snapshot changed during the run ({snap0['as_of']} to "
                         f"{ranks['as_of']}); run again")
    unpriced, fetched, answers = set(), [], []
    for _ in range(len(universe) + 1):
        grp = group.choose(ticker, cls, universe, run=run, unpriced=unpriced)
        tw = grp["trade_wind"]
        folded_out = [t for f in (grp["folded"], tw.get("folded", {})) for v in f.values() for t in v]
        want = grp["extras"] + [t for t in folded_out if t not in universe] + ([ticker] if ticker not in universe else [])
        new = [t for t in want if t not in fetched]
        answers.append(group.fetch_extras(new, run=run))
        fetched += new
        full = group.read(sorted(set(grp["members"]) | set(tw["members"]) | set(folded_out) | {ticker}), run=run)
        if full["as_of"] != ranks["as_of"]:
            raise SystemExit(f"model-momentum: the universe snapshot changed during the run ({ranks['as_of']} to "
                             f"{full['as_of']}); run again")
        snap = {**full, "rows": {**ranks["rows"], **{t: r for t, r in full["rows"].items() if r}}}
        now = {t for t in grp["members"] if not (snap["rows"].get(t) or {}).get("prices")}
        if len(grp["members"]) - len(now) >= momentum.MIN_MEMBERS:
            break
        if now <= unpriced:
            raise SystemExit("model-momentum: the group has under 3 members with prices and choosing again did not "
                             "help: " + "; ".join(grp["why"]))
        unpriced |= now
    codes, rank_folded, rank_notes = all_codes(sorted(universe), run, ticker)
    R = compute.result(ticker, snap, cls, grp, codes, history, folded=rank_folded)
    R["folds"] = R["folds"] + [f"{n} (in the ranks)" for n in rank_notes if n not in R["folds"]]
    R["stage"] = stage.detect(model, ticker, research_dir, R)
    facts = {"refreshed": bool(refresh and refresh.get("refreshed")), "refresh": refresh, "fetched": fetched,
             "in_universe": ticker in universe, "trade_wind": grp["trade_wind"]["members"],
             "extras_problems": extras_problems(snap, answers, fetched),
             "series": compute.chart_series(ticker, snap, grp["members"])}
    return R, facts, snap


def build(model, work, ticker, out, research_dir, run=None, today=None):
    run = run or group.node
    if model and out and os.path.abspath(out) == os.path.abspath(model):
        raise SystemExit("model-momentum: --out must be a copy, not the model itself.")
    os.makedirs(work, exist_ok=True)
    hp = os.path.join(work, "history.json")
    history = json.load(open(hp)) if os.path.exists(hp) else []
    R, facts, full = gather(ticker, run, research_dir, model, history)
    R["run_date"] = (today or dt.date.today()).isoformat()
    G, snap = R["group"], R["snapshot"]
    snap["refreshed"] = facts["refreshed"]
    R["extras_problems"] = facts["extras_problems"]
    warnings = warnings_for(R, facts, full)
    noest = G["n"] - G["revisions"]["counted"]

    users, users_kept, lay = {}, [], None
    if model:
        existing = read_existing(model) or {}
        users = {k: v for k, v in existing.items() if v not in (None, "")}
        users_kept = sorted(users)
        pkg = Package(model)
        st = Styles(pkg.text("xl/styles.xml"))
        old = verify.tab_parts(model)                     # the old tab with its drawing, charts and notes
        if old:
            pkg.remove_sheet(TAB)
        w = W(st, users)
        refs = layout.lay_out(w, R, users)
        chart_list = series_block(w, facts["series"], R["rolling_r2"], layout.NOTE_SRC.format(**snap))
        w.sh.comments = w.notes
        w.sh.widths.update({1: 58, 2: 30, **{k: 12 for k in range(3, 9)}, **{k: 0 for k in HIDE}})
        build_parts.write_parts(pkg, st, w.sh, chart_list, TAB, col0=CHART_COL, row0=CHART_ROW, across=1)
        hide_columns(pkg)
        pkg.save(out)
        import notebox
        notebox.fix(out, out, since=model)
        bad = changed_parts(model, out, old | verify.tab_parts(out))
        if bad:
            os.remove(out)
            raise SystemExit("model-momentum: the build changed parts it must not touch: " + ", ".join(bad))
        lay = {"refs": refs, "expected": w.expected, "kinds": w.kinds, "notes": w.notes, "fmt": w.fmt}
        json.dump(lay, open(os.path.join(work, "layout.json"), "w"), indent=0, default=str)

    R["decoupling"] = {lab: users.get(lab) for lab in layout.DECOUPLE}
    R["cells"] = layout.SHORT_CELLS if model else None
    R["warnings"] = warnings
    keep = {k: v for k, v in R.items() if k != "rolling_r2"}          # the result minus the price-sized arrays
    keep["group"] = {k: v for k, v in G.items() if k != "revisions"} | {
        "revisions": {k: v for k, v in G["revisions"].items() if k != "per"}}
    mj = os.path.join(work, "momentum.json")
    json.dump(keep, open(mj + ".next" if model else mj, "w"), indent=1, default=str)   # copyover promotes .next
    nxt = os.path.join(work, "history.json.next")
    json.dump(R["history"], open(nxt, "w"), indent=1)
    if not model:
        os.replace(nxt, hp)                                               # nothing to copy over: keep the run now

    q, ov = R["quadrant"], R["overlay"]
    return {"tab": TAB if model else None, "out": out if model else None,
            "momentum_json": mj,
            "snapshot": {"as_of": snap["as_of"], "stale": snap.get("stale"), "stale_reason": snap.get("stale_reason"),
                         "rejected": snap.get("rejected"), "age_days": snap.get("age_days"),
                         "refreshed": facts["refreshed"], "universe": snap["universe"],
                         "survivorship": snap["survivorship"]},
            "level": G["level"], "group": G["name"], "members": G["n"], "why": G["why"], "extras": G["extras"],
            "fetched": facts["fetched"], "extras_problems": facts["extras_problems"], "folds": R["folds"],
            "left_out": {"m12_1": G["m12_1_left_out"], "m3": G["m3_left_out"], "estimates": noest,
                         "prices": G["prices_left_out"]},
            "quadrant": q["quadrant"], "label": layout.label_text(q), "overlay": ov,
            "rolling_over": layout.rolling_text(ov["short"]), "fall15": R["fall15"], "flip": R["flip"],
            "ranks": R["ranks"], "stage": R["stage"]["line"], "flags": R["stage"]["flags"],
            "short_cells": R["cells"], "users_kept": users_kept, "history_rows": len(R["history"]),
            "warnings": warnings}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model")
    ap.add_argument("--no-model", action="store_true")
    ap.add_argument("--work", required=True)
    ap.add_argument("--ticker", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.no_model == bool(a.model) or (a.model and not a.out):
        ap.error("give --model M --out W/out.xlsx, or --no-model")
    import settings
    print(json.dumps(build(a.model, a.work, a.ticker.upper(), a.out, settings.research_dir()), indent=1, default=str))


if __name__ == "__main__":
    main()
