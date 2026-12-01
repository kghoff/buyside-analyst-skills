# skills/model-momentum/scripts/note.py
"""The neighborhood note, at every stage (with or without a model): Markdown, then a PDF through research-filings'
render.py, as model-short's note does. Every number comes from W/momentum.json (build.py's result); nothing is
retyped. The contents table follows the cover in the Markdown itself (house rule), so the PDF is rendered with
--no-toc and the Markdown stands alone when the PDF cannot be made ("pdf_skipped" says why).

usage: python3 note.py --work W --ticker T --out-dir "<research_dir>/<T>/Momentum" [--date YYYY-MM-DD]"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from layout import label_text as label  # noqa: E402

RENDER = os.path.abspath(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "research-filings",
                                      "scripts", "render.py"))
SECTIONS = ("Verdict", "Measures", "The stock and its group", "Neighbors", "Flags", "Decoupling", "Data and caveats")


def pct(v):
    return "n/a" if v is None else f"{v:.1%}"


def num(v, f="{:.2f}"):
    return "n/a" if v is None else f.format(v)


def mult(v):
    return "n/a" if v is None else f"{v:.1f}x"


def write_md(work, ticker, out_dir, date):
    R = json.load(open(os.path.join(work, "momentum.json")))
    G, T, S, q, ov, snap, rk = (R[k] for k in ("group", "trade_wind", "stock", "quadrant", "overlay", "snapshot",
                                               "ranks"))
    rv = G["revisions"]
    h2 = lambda t: f"## {t} {{: .nobreak }}"   # noqa: E731
    L = [f'<div class="cover"><h1>{ticker} momentum: the neighborhood check</h1><p>{date} · universe snapshot '
         f'{snap["as_of"]} ({snap["universe"]}) · {R["gics_path"]}</p></div>', "",
         "**Contents**", "", *[f"{i + 1}. {s}" for i, s in enumerate(SECTIONS)], "",
         h2("Verdict"), "",
         f"**{q['quadrant']}** ({label(q)}). Overlay: long **{ov['long']}** (R-055), short **{ov['short']}** "
         f"(R-056).", "",
         "| | |", "|---|---|",
         f"| Measured at | the {G['level'].replace('_', ' ')}: {G['name']} ({G['n']} members besides {ticker}) |",
         f"| Why this level | {'; '.join(G['why']) or 'the sub-industry has 3 or more members in the universe'} |",
         f"| Extras (outside the universe) | {', '.join(G['extras']) or 'none'} |",
         f"| Ranks among {rk['of']} groups at this level (this group as measured here, ex-stock; other groups with "
         f"all members) | 12-1 {rk['m12_1'] or 'n/a'}, 3-month "
         f"{rk['m3'] or 'n/a'}, breadth {rk['breadth'] or 'n/a'} |",
         f"| The stock if the group falls 15% | {pct(R['fall15'])} |",
         f"| Since the last run | {R['flip'] or 'no flip'} |",
         f"| Stage | {R['stage']['line']} |", "",
         h2("Measures"), "", "Relative to the S&P 500 (R-051): (1 + return) / (1 + S&P) - 1.", "",
         "| | 12-1 | 3-month |", "|---|---|---|",
         f"| Group ({G['name']}) | {pct(G['m12_1'])} | {pct(G['m3'])} |",
         f"| Industry group, the trade wind ({T['name']}) | {pct(T['m12_1'])} | {pct(T['m3'])} |",
         f"| {ticker} | {pct(S['m12_1'])} | {pct(S['m3'])} |", "",
         "| | |", "|---|---|",
         f"| Names revised up / down / unchanged (NTM EPS vs 90 days ago, ±1%) | {rv['up']} / {rv['down']} / "
         f"{rv['unchanged']} |",
         f"| Revision breadth | {pct(rv['breadth'])} |",
         f"| Group NTM earnings, 3-month change | {pct(rv['agg_ntm_change'])} |",
         f"| Group forward P/E now / 90 days ago (median) | {mult(G['pe_now'])} / {mult(G['pe_90d'])} |",
         f"| Group forward P/E, median name's 3-month change | {pct(G.get('pe_change'))} |",
         f"| Left out: 12-1 / 3-month (no full window) / revisions (no estimates) / returns (no prices) | "
         f"{G['m12_1_left_out']} / {G['m3_left_out']} / {G['n'] - rv['counted']} / {G.get('prices_left_out', 0)} |",
         "",
         h2("The stock and its group"), "", "| | Stock | Group |", "|---|---|---|",
         f"| Beta / R² to the group (104 weeks) | {num(S['beta'])} / {num(S['r2'])} | |",
         f"| Beta / R² to the industry group | {num(S['beta_tw'])} / {num(S['r2_tw'])} | |",
         f"| NTM EPS revision, 3 months (group: NTM earnings change) | {pct(S['ntm_rev'])} | "
         f"{pct(rv['agg_ntm_change'])} |",
         f"| Forward P/E (group: median) | {mult(S['pe'])} | {mult(G['pe_now'])} |", "",
         h2("Neighbors"), "", "| Ticker | 12-1 | 3-month | NTM revision | Fwd P/E | Fwd P/E 90d ago | Source |",
         "|---|---|---|---|---|---|---|"]
    for n in R["neighbors"]:
        L.append(f"| {n['ticker']} | {pct(n['m12_1'])} | {pct(n['m3'])} | {pct(n['ntm_rev'])} | {mult(n['pe'])} | "
                 f"{mult(n['pe_90d'])} | {'extra (outside the universe)' if n['extra'] else 'universe'} |")
    L += ["", h2("Flags"), ""]
    L += [f"> [!WATCH] {f}" for f in R["stage"]["flags"]] or ["None: the later work agrees with the neighborhood."]
    L += [""] + [f"- {x}" for x in R.get("warnings") or []]
    L += ["", h2("Decoupling"), "", "What makes this stock move apart from its group, the catalyst and its date "
          "(R-053 / R-054). Against the group with no dated catalyst: not quite yet.", ""]
    for k, v in (R.get("decoupling") or {}).items():
        L.append(f"- {k}: {v if v not in (None, '') else '**unanswered** (yours, or the agents\' in the Momentum tab)'}")
    L += ["", h2("Data and caveats"), "", snap["survivorship"], "",
          f"Universe snapshot {snap['as_of']}{' (STALE: over 35 days old)' if snap.get('stale') else ''}; benchmark "
          f"{snap['benchmark']}. Equal-weighted baskets; NTM EPS = days-weighted FY1 and FY2, the same weight now and "
          "90 days ago. Share classes of one company count once."]
    if snap.get("stale_reason"):
        L += ["", f"Why the snapshot may not be current: {snap['stale_reason']}."]
    for t, probs in (R.get("extras_problems") or {}).items():
        L += ["", f"Extra {t}: {'; '.join(probs)}."]
    os.makedirs(out_dir, exist_ok=True)
    p = os.path.join(out_dir, f"{ticker}_momentum_{date}.md")
    open(p, "w").write("\n".join(L) + "\n")
    return p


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
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--work", required=True)
    ap.add_argument("--ticker", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--date", default=dt.date.today().isoformat())
    a = ap.parse_args()
    md = write_md(a.work, a.ticker.upper(), a.out_dir, a.date)
    pdf, why = render(md, md[:-3] + ".pdf", f"{a.ticker.upper()} momentum · {a.date}")
    print(json.dumps({"md": md, "pdf": pdf, "pdf_skipped": why}, indent=1))


if __name__ == "__main__":
    main()
