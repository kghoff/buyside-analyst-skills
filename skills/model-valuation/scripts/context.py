"""Everything the valuation-analyst agent reads, in two files: context.json (for code and exact lookups) and
context.md (for the agent to read in one pass). Facts only: forward metrics, the DCF bridge (model-dcf's own math),
cell-by-cell dumps of the Multiples, Consensus and DCF tabs and of the MOD cells behind each forward metric (so
anchors can cite exact refs), the valuation brief, the house defaults and the agent's last plan.

usage: python3 context.py --model M --work W --ticker T [--research-dir D]"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys

import openpyxl

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import brief  # noqa: E402
import crosscheck  # noqa: E402
import lo  # noqa: E402
import metrics  # noqa: E402
import valmath  # noqa: E402
from modmap import ModMap  # noqa: E402

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "lib"))
import settings  # noqa: E402

SCENARIO_EVAL = os.path.join(HERE, "scenario_eval.py")
NEEDS = {"MOD": "/model-forecast", "Px Data": "/model-price-history", "DCF": "/model-dcf",
         "Multiples": "/model-multiples"}
HOUSE = {"hurdle": .20, "buy_rr": 2.0, "pound_rr": 3.0, "discount": .15, "horizon_months": 12,
         "position": "long", "mkt_rev": .05, "mkt_oi": .06, "mkt_eps": .07}     # R-192 (decided C1)
CONSENSUS_CAP = 250


def _fmt(v):
    if isinstance(v, float):
        return repr(round(v, 6))
    return repr(v) if isinstance(v, str) else str(v)


def dump(ws, stop=None, first=1, last=None, cap=None):
    """One line per non-empty row, each cell as REF=value. Stops before a row whose column A matches `stop`."""
    out, n, capped = [], 0, False
    for row in ws.iter_rows(min_row=first, max_row=last):
        cells = [c for c in row if c.value is not None and c.value != ""]
        if not cells:
            continue
        a = row[0].value
        if stop and isinstance(a, str) and re.match(stop, a):
            break
        if cap and n >= cap:
            capped = True
            break
        out.append(f"row {row[0].row}: " + " | ".join(f"{c.coordinate}={_fmt(c.value)}" for c in cells))
        n += 1
    if capped:
        out.append(f"[Capped at {cap} rows; the tab goes on past row {row[0].row - 1}.]")
    return "\n".join(out)


def _brief(work, ticker, research_dir):
    path = os.path.join(work, "valuation_brief.md")
    base = os.path.join(research_dir, ticker)
    reps = [p for p in (brief.newest(os.path.join(base, f)) for f in brief.FOLDERS) if p]
    newest_rep = max((os.path.getmtime(p) for p in reps), default=0)
    summary_path = path + ".json"
    if os.path.exists(path) and os.path.exists(summary_path) and os.path.getmtime(path) > newest_rep:
        s = json.load(open(summary_path))
        s["reused"] = True
    else:
        text, s = brief.build(ticker, research_dir)
        open(path, "w", encoding="utf-8").write(text)
        json.dump(s, open(summary_path, "w"), indent=1)
        s["reused"] = False
    s["path"] = path
    return s, [os.path.relpath(p, base).replace(os.sep, "/") for p in reps]


def _dcf_summary(dcf):
    yrs = dcf["input_years"]
    pick = [yrs[0], yrs[min(dcf["fade_years"], len(yrs) - 1)], yrs[-1]]
    lines = [f"| input | {pick[0]} (first) | {pick[1]} (after the fade) | {pick[2]} (long run) |",
             "|---|---|---|---|"]
    for n in dcf["names"]:
        v = dcf["inputs"].get(n)
        if isinstance(v, dict):
            lines.append(f"| {n} | " + " | ".join(_fmt(v.get(y)) for y in pick) + " |")
        else:
            lines.append(f"| {n} | {_fmt(v)} (all years) | | |")
    return lines


def _mod_metrics(m, mm, ws):
    """context.md lines: for each forward metric, the MOD cells (ref=value) behind NTM / NTM+1 / year 3 and the
    metric's cells in each forecast fiscal-year column."""
    L = ["## MOD metrics", "",
         "NTM, NTM+1 and year 3 are each the sum of four MOD quarters. Anchor the sum as `ntm:<metric>`, "
         "`ntm1:<metric>` or `y3:<metric>` (anchor_value = the sum below), or one cell by its ref.", ""]
    for k in valmath.METRIC.values():
        L += [f"### {k}", ""]
        rows = []
        for blk in ("ntm", "ntm1", "y3"):
            x = m[k][blk]
            cells = list(dict.fromkeys(re.findall(r"MOD!\$([A-Z]+)\$(\d+)", x["formula"])))
            rows += [r for r in dict.fromkeys(r for _, r in cells) if r not in rows]
            L.append(f"- {blk} ({', '.join(x['quarters'])}) = {_fmt(x['value'])}: "
                     + " | ".join(f"MOD!${c}${r}={_fmt(ws[f'{c}{r}'].value)}" for c, r in cells))
        for fy in mm.forecast_years():
            c = mm.col(fy)
            L.append(f"- {fy}: " + " | ".join(f"MOD!${c}${r}={_fmt(ws[f'{c}{r}'].value)}" for r in rows))
        L.append("")
    return L


def _md(ticker, m, dcf, dumps, b, reports, last_plan, mod_lines, xc_lines=(), market_md=()):
    def num(x, f="{:,.2f}"):
        return f.format(x) if isinstance(x, (int, float)) else "n/a"
    px = {k: f"${num(v['value'])} on {v['date']}" for k, v in dcf["price"].items()}
    L = [f"# {ticker} valuation context", "",
         "Facts only. Every number below is in context.json; every tab line carries its cell refs for anchors.", "",
         "## Today", "",
         f"- Price: {px['last']} ({dcf['refs']['price']}); 3-year high {px['high3y']}, low {px['low3y']}",
         f"- Net debt {dcf['refs']['net_debt']}, diluted shares {dcf['refs']['shares']}",
         f"- EPS basis: {m.get('eps_text') or ('non-GAAP' if m['basis'] == 'ng' else 'GAAP')}; annualized volatility "
         f"{num(m['vol']['value'], '{:.1%}')} (last 253 closes)",
         *[f"- {x}" for x in m.get("basis_why") or []],
         "- FCF: MOD's 'FCF after SBC' row" if not any("'FCF after SBC'" in x for x in m.get("warnings") or [])
         else "- FCF: plain FCF (SBC added back)"]
    L += [f"- Warning: {x}" for x in m.get("warnings") or []]
    L += [""] + list(market_md)
    L += [f"| metric | NTM | NTM+1 | year {m['years3']} |", "|---|---|---|---|"]
    for k in ("eps", "rev", "gp", "ebitda", "fcf"):
        L.append(f"| {k} | " + " | ".join(num(m[k][b_]["value"]) for b_ in ("ntm", "ntm1", "y3")) + " |")
    L += ["", "Growth from the last actual year (CAGR):", ""]
    for k, g in m["growth"].items():
        L.append(f"- {k}: {num(g['start'])} → {num(g['end'])} over {g['years']} years = {num(g['cagr'], '{:.1%}')} "
                 f"({g['start_ref']} → {g['end_ref']})")
    L += [""] + mod_lines + list(xc_lines)
    L += ["## DCF (model-dcf's math, the user's current inputs)", "",
          f"- Value per share at the price date ${num(dcf['value_per_share'])} ({dcf['refs']['vps']}): the value at "
          f"the valuation date {dcf.get('valuation_date')} (year 0's fiscal year end), "
          f"${num(dcf.get('value_year_end'))}, rolled back {num(dcf.get('tau'), '{:.3f}')} years at the WACC. Every "
          "scenario value below and in the eval results is at the price date, so it compares with prices directly; "
          f"terminal-value share {num(dcf.get('tv_share'), '{:.0%}')}"]
    L += [""] + _dcf_summary(dcf) + ["", "Reverse DCF (what each price implies):", "",
                                    "```", json.dumps(dcf["reverse"], indent=1), "```", ""]
    L += ["## Multiples (tab, down to its weekly data)", "", "```", dumps["Multiples"], "```", "",
          "## Consensus (tab)", "", "```", dumps["Consensus"] or "(no Consensus tab: /model-consensus not run)",
          "```", "", "## DCF (tab, rows 1-33)", "", "```", dumps["DCF"], "```", "",
          "## House defaults", "", "```", json.dumps(HOUSE, indent=1), "```", "",
          "## Brief", "", f"- File: {b['path']} ({b['words']} words; {'reused' if b['reused'] else 'rebuilt'})",
          f"- Reports (research anchors cite these paths): {', '.join(reports) or 'none found'}"]
    L += [f"- Missing section: {x}" for x in b["missing"]]
    L += [f"- Cut: {c['section']} ({c['kept']} of {c['words']} words; rest at {c['source']})" for c in b["cut"]]
    L += ["", "## Last plan", "",
          "Your previous valuation_plan.json is in context.json (`last_plan`); start from it." if last_plan
          else "None: first run."]
    return "\n".join(L) + "\n"


def _treasury(work):
    """W/treasury.json from fetch_treasury.mjs (the 10-year Treasury for the bond comparison), or why there is none."""
    p = os.path.join(work, "treasury.json")
    if not os.path.exists(p):
        return {"error": "fetch_treasury.mjs was not run"}
    try:
        return json.load(open(p))
    except ValueError as e:
        return {"error": f"treasury.json is not readable ({e})"}


MARKET_MAX_DAYS = 45


def market_now(research_dir, today=None):
    """market-model's reading (<research_dir>/_market/market_now.json), or {"error": why} (spec 7). Missing,
    unreadable or over 45 days old: said in the context, and the run goes on."""
    p = os.path.join(research_dir, "_market", "market_now.json")
    if not os.path.exists(p):
        return {"error": "no market reading yet (run /market-model)"}
    try:
        m = json.load(open(p))
        age = ((today or dt.date.today()) - dt.date.fromisoformat(m["date"])).days
    except (ValueError, KeyError, TypeError) as e:
        return {"error": f"market_now.json is not readable ({e}); rerun /market-model"}
    if age > MARKET_MAX_DAYS:
        return {"error": f"the market reading is from {m['date']}, {age} days old (over {MARKET_MAX_DAYS}): rerun "
                         "/market-model", "stale": m}
    return m


def market_lines(m):
    """The "The market today" block of context.md."""
    L = ["## The market today (market-model)", ""]
    if m.get("error"):
        return L + [f"- Market reading not available ({m['error']}). Judge against the book's ~16x (R-192) and say so.",
                    ""]
    f = lambda k, spec: format(m[k], spec) if isinstance(m.get(k), (int, float)) else "n/a"   # noqa: E731
    return L + [f"- {m['date']}: S&P 500 NTM P/E {f('pe_ntm', '.1f')}x ({f('percentile', '.0%')} of the history since "
                f"1991 is below it); implied WACC {f('implied_wacc', '.1%')}, ERP {f('erp', '.1%')}, 10-year "
                f"{f('tnx', '.1%')}",
                f"- Regime: {m.get('regime')} (P/E read {m.get('pe_read')}, ERP read {m.get('erp_read')}); NTM EPS "
                f"revisions {f('chg30', '.1%')} / {f('chg90', '.1%')} over 30 / 90 days",
                "- Judge superior or inferior to the market against both the long-run ~16x (R-192) and today's "
                "reading, and say which you used.", ""]


def clear_tries(work):
    """Remove an earlier run's scenarios_try_<n>.json and scenarios_result_<n>.json / .md. A stale try is evaluated
    when the agent's write fails, and build.py takes the highest-numbered result: an old run's round 5 would beat this
    run's final round 4. The last plan stays (context compares against it)."""
    gone = []
    for f in sorted(os.listdir(work)) if os.path.isdir(work) else []:
        if re.fullmatch(r"scenarios_(try|result)_\d+\.(json|md)", f):
            os.remove(os.path.join(work, f))
            gone.append(f)
    return gone


def run(model, work, ticker, research_dir=None):
    model = os.path.abspath(model)
    research_dir = research_dir or settings.research_dir()
    wb = openpyxl.load_workbook(model, read_only=True)   # read-only keeps the file open (Windows locks it)
    tabs = wb.sheetnames
    wb.close()
    missing = [f"{t} (run {s})" for t, s in NEEDS.items() if t not in tabs]
    if missing:
        raise SystemExit("model-valuation: the model is missing " + ", ".join(missing) + ".")
    os.makedirs(work, exist_ok=True)
    clear_tries(work)                                    # a new run: no try or result from the last one survives
    values = lo.recalc(model, os.path.join(work, "values"))

    dcf_json = os.path.join(work, "dcf_ctx.json")
    cmd = [sys.executable, SCENARIO_EVAL, "context", "--model", model, "--out", dcf_json, "--work", work]
    fplan = os.path.join(os.path.dirname(model), "_model_work", "forecast", "forecast_plan.json")
    if os.path.exists(fplan):
        cmd += ["--plan", fplan]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"model-valuation: the DCF bridge failed:\n{r.stderr.strip()}")
    dcf = json.load(open(dcf_json))
    if dcf.get("stale"):            # build and typecheck would type the scenarios into the wrong cells, or a stale value
        raise SystemExit(f"model-valuation: the DCF tab is out of date ({dcf['stale']}). Rerun /model-dcf, then rerun "
                         "/model-valuation.")
    dcf["net_debt"], dcf["shares"] = dcf["ctx"]["net_debt"], dcf["ctx"]["shares"]   # plan.py prices the Buy check
    dcf.pop("ctx", None)            # model-dcf's internal context: the eval step reads it from dcf_ctx.json

    m = metrics.collect(model, values)
    wb = openpyxl.load_workbook(values, data_only=True)
    dumps = {"Multiples": dump(wb["Multiples"], stop=r"^WEEKLY DATA"),
             "Consensus": dump(wb["Consensus"], cap=CONSENSUS_CAP) if "Consensus" in wb.sheetnames else None,
             "DCF": dump(wb["DCF"], last=33)}
    mod_lines = _mod_metrics(m, ModMap(model), wb["MOD"])
    b, reports = _brief(work, ticker, research_dir)
    lp = os.path.join(work, "valuation_plan.json")
    last_plan = json.load(open(lp)) if os.path.exists(lp) else None

    xd = crosscheck.collect(model, values, ModMap(model), m["rows"]["eps"], m["rows"]["fcf"])
    xd["treasury"] = _treasury(work)
    xr = crosscheck.results(xd, crosscheck.default_inputs(xd), dcf["price"]["last"]["value"], m["eps"]["ntm"]["value"],
                            HOUSE["hurdle"], dcf["shares"])
    xd_market = market_now(research_dir)
    ctx = {"ticker": ticker, "metrics": m, "dcf": dcf, "dumps": dumps, "brief": b, "reports": reports,
           "house": HOUSE, "last_plan": last_plan, "values": values, "crosscheck": xd, "crosscheck_results": xr,
           "market": xd_market}
    json.dump(ctx, open(os.path.join(work, "context.json"), "w"), indent=1, default=str)
    open(os.path.join(work, "context.md"), "w", encoding="utf-8").write(
        _md(ticker, m, dcf, dumps, b, reports, last_plan, mod_lines, crosscheck.md_lines(xd, xr),
            market_lines(xd_market)))
    return ctx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--ticker", required=True)
    ap.add_argument("--research-dir")
    a = ap.parse_args()
    ctx = run(a.model, a.work, a.ticker.upper(), a.research_dir)
    xd = ctx["crosscheck"]
    warns = ctx["metrics"]["warnings"] + (xd.get("warnings") or []) + \
        ([f"Cross-checks not run: {xd['why']}"] if not xd.get("ok") else []) + \
        ([f"No 10-year Treasury yield: {xd['treasury']['error']}"] if xd["treasury"].get("error") else []) + \
        ([f"No market reading: {ctx['market']['error']}"] if ctx["market"].get("error") else [])
    print(json.dumps({"wrote": os.path.join(a.work, "context.json"), "values": ctx["values"],
                      "brief_missing": ctx["brief"]["missing"], "warnings": warns,
                      "crosscheck_flag": ctx["crosscheck_results"].get("flag")}, indent=1))


if __name__ == "__main__":
    main()
