# skills/model-momentum/scripts/build.py
"""Build the Momentum tab into a copy of the user's model, or (no model yet) only the result the note reads.
Universe -> group -> compute -> tab -> work files. Every fetch goes through lib/marketdata's CLIs (group.py); the
model is edited as raw XML parts, every other part byte-identical; the yellow decoupling boxes are kept on reruns
(found by label).

usage: python3 build.py --model M --work W --ticker T --out W/out.xlsx
       python3 build.py --no-model --ticker T --work W               (the note only; no workbook)
Prints the report's facts as JSON. Writes W/momentum.json (what the note, model-short and write-pitch read),
W/history.json.next (copyover.py promotes it; with no model it is promoted at once) and, with a model,
W/layout.json (expected values, kinds, notes)."""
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


def all_codes(tickers, run):
    """{ticker: {level: code}} for every classified universe member: one GICS lookup call."""
    rc, out, err = run(group.GICS, "lookup", *tickers)
    if rc != 0 or not out:
        raise SystemExit(f"model-momentum: the GICS lookup of the universe failed: {err or 'no output'}")
    return {t: {lv: c[lv]["code"] for lv in group.LEVELS}
            for t, c in out.items() if c.get("status") != "not_classified" and all(c.get(lv) for lv in group.LEVELS)}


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


def gather(ticker, run, research_dir, model, history):
    """Universe -> group -> compute. (result, facts for the report)."""
    status, refreshed = group.ensure_universe(run=run)
    cls = group.classify(ticker, run=run)
    snap0 = group.read([], run=run, prices=False)
    universe = {t for t, r in snap0["rows"].items() if not r.get("extra")}
    grp = group.choose(ticker, cls, universe, run=run)
    fetch = grp["extras"] + ([ticker] if ticker not in universe else [])
    group.fetch_extras(fetch, run=run)
    codes = all_codes(sorted(universe), run)
    snap = group.read(sorted(universe | set(grp["members"]) | {ticker}), run=run)
    R = compute.result(ticker, snap, cls, grp, codes, history)
    R["stage"] = stage.detect(model, ticker, research_dir, R)
    facts = {"refreshed": refreshed, "fetched": fetch, "in_universe": ticker in universe,
             "series": compute.chart_series(ticker, snap, grp["members"])}
    return R, facts


def build(model, work, ticker, out, research_dir, run=None, today=None):
    run = run or group.node
    if model and out and os.path.abspath(out) == os.path.abspath(model):
        raise SystemExit("model-momentum: --out must be a copy, not the model itself.")
    os.makedirs(work, exist_ok=True)
    hp = os.path.join(work, "history.json")
    history = json.load(open(hp)) if os.path.exists(hp) else []
    R, facts = gather(ticker, run, research_dir, model, history)
    R["run_date"] = (today or dt.date.today()).isoformat()
    G, snap = R["group"], R["snapshot"]

    warnings = []
    if snap.get("stale"):
        warnings.append(f"The universe snapshot ({snap['as_of']}) is over 35 days old and the refresh did not replace "
                        "it: every measure is as of that date.")
    if not facts["in_universe"]:
        warnings.append(f"{ticker} is not in the universe ({snap['universe']}); its prices and estimates were fetched "
                        "as an extra.")
    if G["m12_1_left_out"] or G["m3_left_out"]:
        warnings.append(f"Members without a full price window were left out: {G['m12_1_left_out']} of the 12-1, "
                        f"{G['m3_left_out']} of the 3-month.")
    noest = G["n"] - G["revisions"]["counted"]
    if noest:
        warnings.append(f"{noest} member(s) had no usable estimates and were left out of the revision measures.")
    if R["quadrant"]["quadrant"] == "unknown":
        warnings.append(f"The quadrant is unknown: {R['quadrant']['why']}.")
    if R["flip"]:
        warnings.append(R["flip"])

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
    json.dump(keep, open(os.path.join(work, "momentum.json"), "w"), indent=1, default=str)
    nxt = os.path.join(work, "history.json.next")
    json.dump(R["history"], open(nxt, "w"), indent=1)
    if not model:
        os.replace(nxt, hp)                                               # nothing to copy over: keep the run now

    q, ov = R["quadrant"], R["overlay"]
    return {"tab": TAB if model else None, "out": out if model else None,
            "momentum_json": os.path.join(work, "momentum.json"),
            "snapshot": {"as_of": snap["as_of"], "stale": snap.get("stale"), "refreshed": facts["refreshed"],
                         "universe": snap["universe"], "survivorship": snap["survivorship"]},
            "level": G["level"], "group": G["name"], "members": G["n"], "why": G["why"], "extras": G["extras"],
            "fetched": facts["fetched"],
            "left_out": {"m12_1": G["m12_1_left_out"], "m3": G["m3_left_out"], "estimates": noest},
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
