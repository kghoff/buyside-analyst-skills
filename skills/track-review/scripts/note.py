"""The review note (spec 5 step 8): Reviews/<day> <T> review.md, then a PDF through research-filings' render.py with
its table of contents on (house rule: every report has one after the cover). Every claim and number comes from the
reviewer's review_plan.json (checked by review_check.py), the roll's changes.json and the before / after values the
skill reads from the thesis versions and the Valuation tab; nothing is retyped.

usage: python3 note.py --plan review_plan.json --ticker T --day D --out-dir "<research_dir>/<T>/Reviews"
                       --before before.json --after after.json [--changes changes.json] [--calls calls.json] [--roll declined]
       python3 note.py --draft --plan review_plan.json --ticker T --day D --out "<the note path>" [--changes changes.json] [--roll declined]
before / after.json: {"call", "buy", "irr", "rr", "eps": {"<year>": value}}. --changes: the approved roll's
changes.json (leave it out when no roll ran); --roll declined when the user declined it. --calls: a JSON list of the other steps' judgment calls.
The draft (before the pitch rerun) holds only the review's sections: the call is the pitch analyst's, not the
reviewer's. Prints {"md", "pdf", "pdf_skipped"}."""
import argparse
import json
import os
import subprocess
import sys

RENDER = os.path.abspath(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "research-filings",
                                      "scripts", "render.py"))
STATUSES = ("intact", "weakened", "broken")
DRAFT_MARK = "<!-- draft: track-review -->"
SIGNALS = (("thesis_invalid", "thesis invalid"), ("views_converged", "views converged"), ("story_over", "story over"))


def cell(x):
    return " ".join(str("" if x is None else x).split()).replace("|", "\\|")


def yn(b):
    return "yes" if b is True else "no" if b is False else "?"


def pct(v):
    return "n/a" if not isinstance(v, (int, float)) or isinstance(v, bool) else f"{v:.0%}"


def pct1(v):
    return "n/a" if not isinstance(v, (int, float)) or isinstance(v, bool) else f"{v:+.1%}"


def money(v):
    return "n/a" if not isinstance(v, (int, float)) or isinstance(v, bool) else f"${v:,.2f}"


def times(v):
    return "n/a" if not isinstance(v, (int, float)) or isinstance(v, bool) else f"{v:.1f}x"


def num(v):
    return "n/a" if not isinstance(v, (int, float)) or isinstance(v, bool) else f"{v:,.2f}"


def ev(items):
    return "; ".join(f"{cell(e.get('text'))} [{cell(e.get('anchor'))}]" for e in items or [] if isinstance(e, dict))


def counts(plan):
    st = [t.get("status") for t in plan.get("thesis_points") or []]
    return {s: st.count(s) for s in STATUSES}


def fired(plan):
    ss = plan.get("sell_signals") or {}
    return [name for k, name in SIGNALS if (ss.get(k) or {}).get("fires") is True]


def conclusion(plan, before, after):
    c, f = counts(plan), fired(plan)
    return (f"**Conclusion:** {before.get('call') or 'n/a'} → {after.get('call') or 'n/a'}; {c['intact']} thesis points "
            f"intact, {c['weakened']} weakened, {c['broken']} broken; sell signals: {', '.join(f) if f else 'none'}")


def review_sections(plan, changes, roll=None):
    L = ["", "## What changed", ""]
    L += [f"- {cell(w.get('text'))} [{cell(w.get('anchor'))}]" for w in plan.get("what_changed") or []] or \
        ["- Nothing material since the last thesis version."]
    L += ["", "## Thesis points", "",
          f"Judged against thesis version v{plan.get('since_version')} of {plan.get('since_date')}.", "",
          "| # | Point | Status | Evidence | What would change it |", "|---|---|---|---|---|"]
    L += [f"| {cell(t.get('point'))} | {cell(t.get('head'))} | {cell(t.get('status'))} | {ev(t.get('evidence'))} | "
          f"{cell(t.get('would_change_it'))} |" for t in plan.get("thesis_points") or []]
    L += ["", "## Key drivers", "", "| Driver | Base view holds | Turning | Evidence |", "|---|---|---|---|"]
    L += [f"| {cell(d.get('name'))} | {yn(d.get('base_view_holds'))} | {yn(d.get('turning'))} | {ev(d.get('evidence'))} |"
          for d in plan.get("key_drivers") or []]
    ss = plan.get("sell_signals") or {}
    L += ["", "## Sell signals", "", "The three sell signals (R-300).", "", "| Signal | Fires | Why |", "|---|---|---|"]
    for k, name in SIGNALS:
        s = ss.get(k) or {}
        L.append(f"| {name} | {yn(s.get('fires'))} | {cell(s.get('why'))} [{cell(s.get('anchor'))}] |")
    vc = ss.get("views_converged") or {}
    L += ["", f"Our estimate against consensus: {pct1(vc.get('ours_vs_street_now'))} now, "
              f"{pct1(vc.get('at_last_version'))} at the last version (R-154: under about 5% is no variance)."]
    L += ["", "## Pre-mortem and the exit plan", "", "| Pre-mortem item | Started | Evidence |", "|---|---|---|"]
    L += [f"| {cell(p.get('item'))} | {yn(p.get('started'))} | {cell(p.get('evidence'))} [{cell(p.get('anchor'))}] |"
          for p in plan.get("premortem") or []]
    L += ["", "The written exit plan (R-301), row by row:", "", "| Trigger | Hit | Why |", "|---|---|---|"]
    L += [f"| {cell(e.get('trigger'))} | {yn(e.get('hit'))} | {cell(e.get('why'))}"
          + (f" [{cell(e.get('anchor'))}]" if e.get("anchor") else "") + " |" for e in plan.get("exit_plan") or []]
    L += ["", "## Forecast changes", ""]
    props = plan.get("roll") or []
    if roll == "declined":
        L.append("The user declined the forecast roll; the model's forecast was not changed.")
    elif changes is None:
        L.append("No forecast roll ran." + (" The reviewer's proposals:" if props else " The reviewer proposed none."))
    elif changes:
        L += ["Approved and written to the model:", "", "| Line | Was | Now | Thesis | Why |", "|---|---|---|---|---|"]
        L += [f"| {cell(c.get('key'))} | {cell(c.get('was'))} | {cell(c.get('now'))} | {cell(c.get('thesis'))} | "
              f"{cell(c.get('reason'))} [{cell(c.get('anchor'))}] |" for c in changes]
    else:
        L.append("The roll changed no assumption.")
    if props:
        taken = {c.get("key") for c in changes or []}
        L += ["", "The reviewer's proposals:", "", "| Assumption | Was | Proposed | Outcome | Why |",
              "|---|---|---|---|---|"]
        for r in props:
            out = ("declined by the user" if roll == "declined" else "taken" if r.get("assumption") in taken
                   else "not taken" if changes is not None else "not run")
            L.append(f"| {cell(r.get('assumption'))} | {cell(r.get('was'))} | {cell(r.get('proposed'))} | {out} | "
                     f"{cell(r.get('reason'))} [{cell(r.get('anchor'))}] |")
    return L


def valuation_section(before, after):
    L = ["", "## Valuation and the call, before and after", "", "| | Before | After |", "|---|---|---|",
         f"| Call | {cell(before.get('call') or 'n/a')} | {cell(after.get('call') or 'n/a')} |",
         f"| Buy price | {money(before.get('buy'))} | {money(after.get('buy'))} |",
         f"| 3-year IRR | {pct(before.get('irr'))} | {pct(after.get('irr'))} |",
         f"| Risk / reward | {times(before.get('rr'))} | {times(after.get('rr'))} |"]
    eb, ea = before.get("eps") or {}, after.get("eps") or {}
    for y in sorted(set(eb) | set(ea)):
        L.append(f"| EPS {cell(y)} | {num(eb.get(y))} | {num(ea.get(y))} |")
    return L


def write(plan, ticker, day, out_dir, before=None, after=None, changes=None, calls=None, draft=False, out=None,
          roll=None):
    title = f"# {ticker} review, {day}"
    if draft:
        # the marker keeps the brain's sweep off the draft (lib/brain/sweep.py DRAFT_MARK); the full note has none
        L = [DRAFT_MARK, title, "", "Draft for the pitch analyst: the thesis reviewer's findings, before the call."]
        L += review_sections(plan, changes, roll)
        path = out
    else:
        before, after = before or {}, after or {}
        L = [title, conclusion(plan, before, after)]
        L += review_sections(plan, changes, roll)
        L += valuation_section(before, after)
        L += ["", "## Judgment calls", ""]
        L += [f"- {cell(c)}" for c in list(plan.get("judgment_calls") or []) + list(calls or [])] or ["- None."]
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, f"{day} {ticker} review.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    return path


def _with_cover(md):
    """render.py puts the contents page after a <div class="cover"> block, else first. The note's Markdown stays plain
    (title, then the conclusion line); for the PDF a copy beside it wraps those two lines as the cover, so the contents
    follow the cover (house rule)."""
    with open(md, encoding="utf-8") as f:
        lines = f.read().splitlines()
    if not lines or not lines[0].startswith("# ") or 'class="cover"' in "\n".join(lines):
        return md
    n = 2 if len(lines) > 1 and lines[1].startswith("**Conclusion:**") else 1
    src = md[:-3] + ".render.md"
    with open(src, "w", encoding="utf-8") as f:
        f.write('<div class="cover" markdown="1">\n\n' + "\n\n".join(lines[:n]) + "\n\n</div>\n\n"
                + "\n".join(lines[n:]) + "\n")
    return src


def render(md, pdf, footer):
    """(pdf path, None) or (None, the reason the PDF was not made). Contents page on (no --no-toc)."""
    if not os.path.exists(RENDER):
        return None, f"research-filings' render.py is not at {RENDER}"
    src = _with_cover(md)
    try:
        r = subprocess.run([sys.executable, RENDER, src, pdf, "--footer", footer], capture_output=True, text=True)
    finally:
        if src != md and os.path.exists(src):
            os.remove(src)
    if r.returncode or not os.path.exists(pdf):
        tail = (r.stderr or r.stdout).strip().splitlines()
        why = next((x for x in reversed(tail) if "WeasyPrint" in x or "Error" in x), tail[-1] if tail else "")
        return None, f"render.py failed ({why.strip()}); install WeasyPrint (pip install weasyprint, plus pango: see the README's setup for your platform)"
    return pdf, None


def _load(p, default=None):
    if not p:
        return default
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--plan", required=True)
    ap.add_argument("--ticker", required=True)
    ap.add_argument("--day", required=True)
    ap.add_argument("--out-dir")
    ap.add_argument("--out")
    ap.add_argument("--before")
    ap.add_argument("--after")
    ap.add_argument("--changes")
    ap.add_argument("--calls")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--roll", choices=["declined"], help="the user declined the forecast roll")
    a = ap.parse_args(argv)
    t = a.ticker.upper()
    plan, changes = _load(a.plan), _load(a.changes)
    if a.draft:
        if not a.out:
            ap.error("--draft needs --out")
        md = write(plan, t, a.day, None, changes=changes, draft=True, out=a.out, roll=a.roll)
        print(json.dumps({"md": md, "pdf": None, "pdf_skipped": "draft"}))
        return 0
    if not (a.out_dir and a.before and a.after):
        ap.error("the note needs --out-dir, --before and --after")
    md = write(plan, t, a.day, a.out_dir, _load(a.before, {}), _load(a.after, {}), changes, _load(a.calls, []),
               roll=a.roll)
    pdf, why = render(md, md[:-3] + ".pdf", f"{t} review · {a.day}")
    print(json.dumps({"md": md, "pdf": pdf, "pdf_skipped": why}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
