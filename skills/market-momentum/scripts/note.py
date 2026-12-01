# skills/market-momentum/scripts/note.py
"""The monthly market note, "<date> market pulse": the problems this month (each half of the monthly job that
failed), market-model's section (when its half landed) and the momentum screen's sections under one heading.
Markdown, then a PDF through research-filings' render.py (model-momentum's note.py pattern). Every number comes
from W/screen.json (build.py's result) and market-model's W/market.json; nothing is retyped. The contents table follows the cover in the Markdown
itself (house rule), so the PDF is rendered with --no-toc and the Markdown stands alone when the PDF cannot be made
("pdf_skipped" says why). Run it after copyover: the note describes the workbook.

usage: python3 note.py --work W --out-dir "<research_dir>/_market/notes" [--date YYYY-MM-DD; default: the snapshot's date]
       [--market <research_dir>/_market/work/market-model/market.json] [--no-screen] [--problem TEXT ...]"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys

RENDER = os.path.abspath(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "research-filings",
                                      "scripts", "render.py"))
SECTIONS = ("Turned since the last snapshot", "Top five of each block", "Industry groups", "Too thin to rank",
            "Members left out", "Share-class folds", "Warnings", "Survivorship", "House extensions")
TITLE = "The momentum screen"   # the note's level-2 heading over SECTIONS (market-model adds its section in front)
MARKET = "The market"           # market-model's section (from its W/market.json), first when it landed
PROBLEMS = "Problems this month"   # each half of the monthly job that failed, right after the contents
LEVEL = {"sub_industry": "sub-industry", "industry_group": "industry group"}
EXTENSIONS = ("The composite (the mean percentile rank of 12-1, 3-month and revision breadth) orders the groups "
              "within each quadrant block; the 1% revision band; breadth over the names with a usable revision (not every "
              "member); 3+ priced members to rank a group; equal-weighted "
              "baskets; the tape is the 3-month sign, the 12-1 labels it; leaders and laggards ranked on 3-month "
              "relative return minus the group's. These are house extensions the user approved, not the book's "
              "numbers.")


def pct(v):
    return "n/a" if v is None else f"{v:.1%}"


def mult(v):
    return "n/a" if v is None else f"{v:.1f}x"


def score(v):
    return "n/a" if v is None else f"{v:.0f}"


def _table(rows):
    L = ["| Code | Group | 12-1 | 3-month | Breadth | Fwd P/E | Composite |", "|---|---|---|---|---|---|---|"]
    L += [f"| {x['code']} | {x['name']} | {pct(x['m12_1'])} | {pct(x['m3'])} | {pct(x['breadth'])} | "
          f"{mult(x['pe_now'])} | {score(x['composite'])} |" for x in rows]
    return L


def h2(t):
    return f"## {t} {{: .nobreak }}"


def h3(t):
    return f"### {t} {{: .nobreak }}"   # the momentum sections, under TITLE


def market_section(path):
    """market-model's reading (W/market.json from its build), every number from it."""
    m = json.load(open(path))
    n = m["now"]
    L = [h2(MARKET), "",
         f"S&P 500 {n['level']:,.0f} on {n['date']}: NTM EPS {n['ntm_eps']:.2f}, NTM P/E {mult(n['pe_ntm'])} "
         f"({pct(n['percentile'])} of the history since 1991 is below it). 10-year {pct(n['tnx'])}; implied WACC "
         f"{pct(n['implied_wacc'])} on the fixed median company; ERP {pct(n['erp'])}.", "",
         f"- Regime: {n['regime']} (P/E read {n['pe_read']}, ERP read {n['erp_read']})",
         f"- Revisions: NTM EPS {pct(n['chg30'])} over 30 days, {pct(n['chg90'])} over 90; breadth {pct(n['breadth'])}",
         f"- NTM EPS growth (the Street's) {pct(n['ntm_growth'])}; dividend yield {pct(n['div_yield'])}; market proxy "
         f"return {pct(n['proxy_return'])} (the book: about 8%)",
         f"- Coverage {pct(n['coverage'])} of the S&P 500's market cap"
         + (f"; our series sits {pct(n['splice_gap'])} from FE's last FactSet point"
            if n.get("splice_gap") is not None else "")]
    L += [f"- Warning: {x}" for x in m.get("warnings") or []]
    return L + [""]


def momentum_section(R):
    S, lv = R["snapshot"], R["levels"]
    L = [h3(SECTIONS[0]), ""]
    if R["turned"]:
        L += ["| Code | Group | Level | From | To |", "|---|---|---|---|---|"]
        L += [f"| {t['code']} | {t['name']} | {LEVEL.get(t['level'], t['level'])} | {t['from']} "
              f"({t['from_date']}) | {t['to']} |"
              for t in R["turned"]]
    else:
        L.append("None: no group changed quadrant since the last snapshot in the Tracker (or this is the first).")
    L += ["", h3(SECTIONS[1]), "", "Sub-industries, composite descending within each block.", ""]
    for q, rows in lv["sub_industry"]["blocks"].items():
        L += [f"**{q.capitalize()}** ({len(rows)} groups)", ""]
        L += (_table(rows[:5]) if rows else ["None."]) + [""]
    L += [h3(SECTIONS[2]), ""]
    for q, rows in lv["industry_group"]["blocks"].items():
        L += [f"**{q.capitalize()}** ({len(rows)})", ""]
        L += (_table(rows) if rows else ["None."]) + [""]
    L += [h3(SECTIONS[3]), "", "Under 3 priced members: listed at the bottom of each tab, unranked.", ""]
    thin = [x for k in ("sub_industry", "industry_group") for x in lv[k]["thin"]]
    L += [f"- {x['code']} {x['name']} ({x['n_priced']} priced of {x['n']})" for x in thin] or ["None."]
    lo = R["left_out"]
    L += ["", h3(SECTIONS[4]), "",
          f"- Not classified by GICS (in no group): {', '.join(lo['not_classified']) or 'none'}",
          f"- No prices (out of the returns, kept in the revisions): {', '.join(lo['no_prices']) or 'none'}",
          f"- No usable estimates (out of the revisions): {', '.join(lo['no_estimates']) or 'none'}", "",
          h3(SECTIONS[5]), ""]
    L += [f"- {f}" for f in R["folds"]] or ["None."]
    L += ["", h3(SECTIONS[6]), ""]
    L += [f"- {w}" for w in R["warnings"]] or ["None."]
    L += ["", h3(SECTIONS[7]), "", S.get("survivorship") or "", ""]
    L += [h3(SECTIONS[8]), "", EXTENSIONS, ""]
    return L


def write_md(work, out_dir, date, market=None, problems=(), screen=True):
    """The note: the cover, the contents, the problems this month (each half of the monthly job that failed), the
    market's section (when market-model's half landed: its W/market.json), then the momentum screen (or "not built
    this month" when its W/screen.json is missing, or screen=False: the monthly job's momentum half did not land, so
    an older screen.json is not this month's)."""
    sp = os.path.join(work, "screen.json")
    R = json.load(open(sp)) if screen and os.path.exists(sp) else None
    if R:
        S = R["snapshot"]
        sub = (f'universe snapshot {S["as_of"]} ({S["universe"]}) · {R["groups"]["sub_industry"]["ranked"]} '
               f'sub-industries and {R["groups"]["industry_group"]["ranked"]} industry groups ranked')
    else:
        sub = "the momentum screen was not built this month"
    top = ([PROBLEMS] if problems else []) + ([MARKET] if market else [])
    L = [f'<div class="cover"><h1>Market pulse</h1><p>{date} · {sub}</p></div>', "",
         "**Contents**", "", *[f"{i + 1}. {t}" for i, t in enumerate(top)], f"{len(top) + 1}. {TITLE}",
         *([f"    {i + 1}. {s}" for i, s in enumerate(SECTIONS)] if R else []), ""]
    if problems:
        L += [h2(PROBLEMS), "", *[f"- {x}" for x in problems], ""]
    if market:
        L += market_section(market)
    L += [h2(TITLE), ""]
    L += momentum_section(R) if R else ["The screen was not built this month; see Problems this month.", ""]
    os.makedirs(out_dir, exist_ok=True)
    p = os.path.join(out_dir, f"{date} market pulse.md")
    open(p, "w").write("\n".join(L) + "\n")
    return p


def snapshot_date(work, market=None, screen=True):
    """The universe snapshot's date from W/screen.json (or market-model's W/market.json when the screen was not
    built; today when neither is, so a month where both halves failed never overwrites an older note). The note was named by the run date, which can differ (the
    first run, at 00:30 New York time on 2026-11-30, was named 11-29 by the Mac's own date)."""
    sp = os.path.join(work, "screen.json")
    if screen and os.path.exists(sp):
        return json.load(open(sp))["snapshot"]["as_of"]
    if market:
        return json.load(open(market))["as_of"]
    return dt.date.today().isoformat()      # neither half landed: never reuse (and overwrite) an older note's date


def render(md, pdf, footer):
    """(pdf path, None) or (None, the reason the PDF was not made)."""
    if not os.path.exists(RENDER):
        return None, f"research-filings' render.py is not at {RENDER}"
    r = subprocess.run([sys.executable, RENDER, md, pdf, "--footer", footer, "--no-toc"], capture_output=True, text=True)
    if r.returncode or not os.path.exists(pdf):
        tail = (r.stderr or r.stdout).strip().splitlines()
        why = next((x for x in reversed(tail) if "WeasyPrint" in x or "Error" in x), tail[-1] if tail else "")
        return None, f"render.py failed ({why.strip()}); install WeasyPrint (pip install weasyprint, plus pango: see the README's setup for your platform)"
    return pdf, None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--work", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--date", default=None, help="the file's date (default: the snapshot's, so note and Tracker column match)")
    ap.add_argument("--market", default=None, help="market-model's W/market.json, when its half landed")
    ap.add_argument("--problem", action="append", default=[], help="a half of the monthly job that failed (repeatable)")
    ap.add_argument("--no-screen", action="store_true", help="the screen did not land this month: leave it out")
    a = ap.parse_args()
    a.date = a.date or snapshot_date(a.work, a.market, not a.no_screen)
    md = write_md(a.work, a.out_dir, a.date, market=a.market, problems=a.problem, screen=not a.no_screen)
    pdf, why = render(md, md[:-3] + ".pdf", f"Market pulse · {a.date}")
    print(json.dumps({"md": md, "pdf": pdf, "pdf_skipped": why}, indent=1))


if __name__ == "__main__":
    main()
