"""The post-mortem note (spec section 7): Post-mortems/<day> <T> post-mortem.md, then the PDF through research-
filings' render.py (page one, the answer, is the cover; the contents page follows it, house rule). Numbers come from
evidence.json and the checked plan only; {a.b.c} placeholders are filled from the evidence pack; rule ids are written
out from manual/rules.md (PM-9); anchors become numbered endnotes.
  python3 note.py --plan P --evidence E --ticker T --day D --out-dir <research_dir>/<T>/Post-mortems
                  [--chart PNG] [--rules manual/rules.md] [--calls calls.json]
--chart: the chart (name it '<day> <T> post-mortem.png'); it is copied beside the note. --calls: a JSON list of the
run's other judgment calls. Prints {"md", "pdf", "pdf_skipped"}."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

import rules as ledger

HERE = os.path.dirname(os.path.realpath(__file__))
RENDER = os.path.abspath(os.path.join(HERE, "..", "..", "research-filings", "scripts", "render.py"))
LEDGER = os.path.abspath(os.path.join(HERE, "..", "..", "..", "manual", "rules.md"))
HOLDER = re.compile(r"\{([a-z_]+(?:\.[a-z_]+)+)\}")
RID = re.compile(r"\bR-\d{3}\b")
MONEY_KEYS = {"pnl", "pnl_per_share", "avg_cost", "avg_exit", "price", "high", "low", "buy", "no_brainer", "trim",
              "ntm"}
PLAIN_KEYS = {"shares", "rows", "sigmas", "n", "known_entries"}


class Notes:
    """Anchors to numbered endnotes, in order of first use."""
    def __init__(self):
        self.items = []

    def ref(self, anchor):
        refs = []
        for a in (x.strip() for x in str(anchor or "").split(";") if x.strip()):
            if a.startswith("evidence:"):             # a figure only the evidence pack holds (code's measurement)
                a = "evidence pack: " + a[len("evidence:"):].strip()
            if a not in self.items:
                self.items.append(a)
            refs.append(f"[{self.items.index(a) + 1}]")
        return "".join(refs)


def _isnum(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _pct(v):
    return f"{v:+.1%}" if _isnum(v) else "n/a"


def _money(v):
    if not _isnum(v):
        return "n/a"
    return f"-${abs(v):,.2f}" if v < 0 else f"${v:,.2f}"


def _value(path, node):
    """A placeholder's value as the reader wants it: money for dollar fields (our exposure-weighted dollars, prices,
    P&L), a multiple for P/E, a plain number for counts, a signed percentage for every other number (returns)."""
    last = path[-1]
    if not _isnum(node):
        return str(node)
    if "exposure" in path or "ladder_vs_first_fill" in path or last in MONEY_KEYS:
        return _money(node)
    if last == "pe":
        return f"{node:.1f}x"
    if last in PLAIN_KEYS:
        return f"{node:g}"
    return _pct(node)


def _fill(text, ev, led):
    def one(m):
        path = m.group(1).split(".")
        node = ev
        for part in path:
            node = node.get(part) if isinstance(node, dict) else None
        return _value(path, node) if node is not None else m.group(0)
    return ledger.expand_text(HOLDER.sub(one, " ".join(str(text or "").split())), led)


def _bare(kind, text):
    """A lesson's text without a leading '<kind>:' (the note prints the kind itself)."""
    return re.sub(rf"^\s*{re.escape(str(kind))}\s*:\s*", "", str(text or ""), flags=re.I)


def _cell(x):
    return str(x).replace("|", "\\|")


def _image(path):
    name = os.path.basename(path)
    return f"<{name}>" if " " in name else name     # a space breaks a plain Markdown link target


def write(plan, ev, ticker, day, out_dir, led, chart=None, calls=()):
    n = Notes()
    f = lambda t: _cell(_fill(t, ev, led))      # noqa: E731
    att, trip = ev["attribution"], ev.get("trip") or {}
    v = plan.get("verdict") or {}
    fo = plan.get("four_outcomes") or {}
    # page one: the answer (the PDF's cover)
    L = [f"# {ticker} post-mortem ({ev['kind']}, {ev['period']['start']} to {ev['period']['end']})",
         f"**Verdict:** {f(v.get('line'))} Business {fo.get('business')}, stock {fo.get('stock')}. Overall: **{v.get('overall')}**.",
         "", "| | Time-weighted (the stock) | Exposure-weighted (our dollars) |", "|---|---|---|"]
    for k, name in (("total", "Total"), ("market", "Market"), ("group", "Group beyond the market"),
                    ("idio", "Idiosyncratic (ours)")):
        tw, ex = (att.get("time") or {}).get(k), (att.get("exposure") or {}).get(k)
        L.append(f"| {name} | {_pct(tw) if tw is not None else 'not measured'} | "
                 f"{_money(ex) if ex is not None else ('not measured' if att.get('time') is None else 'n/a')} |")
    if att.get("time") is None:
        L += ["", "**Not measured:** no monitor row covers the period, so the return was not split into market, "
                  "group and idiosyncratic parts."]
    if att.get("uncovered"):
        L += ["", "**Not measured:** " + "; ".join(f"{u['from']} to {u['to']} ({u['why']})"
                                                  for u in att["uncovered"]) + "."]
    if trip:
        mwr = _pct(trip.get("mwr")) + " a year" if trip.get("mwr") is not None else \
            f"n/a ({trip.get('mwr_note') or 'not solved'})"
        L += ["", f"{trip.get('side', '').capitalize()} {trip.get('shares')} shares: average cost "
                  f"{_money(trip.get('avg_cost'))}, average exit {_money(trip.get('avg_exit'))}, P&L "
                  f"{_money(trip.get('pnl'))} ({_money(trip.get('pnl_per_share'))} a share), money-weighted return "
                  f"{mwr}."]
    pva = plan.get("predicted_vs_actual") or []
    if pva:
        L += ["", "**Predicted against realized:**", "", "| Item | Predicted | Actual |", "|---|---|---|"]
        L += [f"| {f(x.get('item'))} | {f(x.get('predicted'))} {n.ref(x.get('predicted_anchor'))} | {f(x.get('actual'))} "
              f"{n.ref(x.get('actual_anchor'))} |" for x in pva]
    L += ["", "**Lessons that matter:**", ""]
    les = plan.get("lessons") or []
    for i in v.get("top_lessons") or []:
        if isinstance(i, int) and 1 <= i <= len(les):
            L.append(f"- {les[i - 1].get('kind')}: {f(_bare(les[i - 1].get('kind'), les[i - 1].get('text')))} {n.ref(les[i - 1].get('anchor'))}")
    # the rest
    if chart:
        L += ["", "## The period", "", f"![{ticker} over the period]({_image(chart)})"]
    L += ["", "## Where the return came from", "",
          f"Market, group and idiosyncratic parts compounded from {att['rows']} weekly monitor rows "
          f"({att.get('first_row') or 'n/a'} to {att.get('last_row') or 'n/a'}): for each week, idiosyncratic = "
          f"stock - beta x group; the group's part split into beta x S&P 500 (market) and beta x (group - S&P 500).",
          ""]
    L += [f"- Not measured: {u['from']} to {u['to']} ({u['why']})" for u in att.get("uncovered") or []]
    r3 = ev.get("three_rs")
    if r3:
        L += ["", f"Three R's ({r3['basis']}): price {_pct(r3['price_change'])} = EPS {_pct(r3['eps_change'])} and "
                  f"P/E {_pct(r3['pe_change'])} ({r3['start']['pe']:.1f}x to {r3['end']['pe']:.1f}x)."]
    path = ev.get("path")
    if path:
        L += ["", f"Weekly path: high {_money(path['high'])} ({path['high_date']}), low {_money(path['low'])} "
                  f"({path['low_date']}), worst move against us from the first fill "
                  f"{_pct(path['drawdown_from_first_fill'])}."]
    lab = {x.get("date"): x for x in plan.get("idio_days") or []}
    if ev.get("idio_days"):
        L += ["", "| Date | Sigmas | Label | Why |", "|---|---|---|---|"]
        for d in ev["idio_days"]:
            x = lab.get(d["date"], {})
            L.append(f"| {d['date']} | {d['sigmas']:+.1f} | {f(x.get('label', ''))} | {f(x.get('why', ''))} "
                     f"{n.ref(x.get('anchor'))} |")
    else:
        L += ["", "No idiosyncratic day beyond the monitor's threshold in the period."]
    if ev.get("events_before_monitor"):
        L += ["", "Before the first monitor run (reaction not itemised by the monitor):", ""]
        L += [f"- {e.get('date')}: {e.get('name') or ''}" for e in ev["events_before_monitor"]]
    L += ["", "## Thesis scorecard", "", "| Version | Point | Outcome | Evidence |", "|---|---|---|---|"]
    for x in plan.get("thesis_scorecard") or []:
        ev_txt = "; ".join(f"{f(e.get('text'))} {n.ref(e.get('anchor'))}" for e in x.get("evidence") or [])
        L.append(f"| v{x.get('version')} | {x.get('point')}. {f(x.get('head', ''))} | {x.get('outcome')} | {ev_txt} |")
    if plan.get("key_drivers"):
        L += ["", "| Key driver | Our base view | What happened |", "|---|---|---|"]
        for x in plan["key_drivers"]:
            refs = "".join(n.ref(e.get("anchor")) for e in x.get("evidence") or [])
            L.append(f"| {f(x.get('name'))} | {f(x.get('base_view'))} | {f(x.get('what_happened'))} {refs} |")
    L += ["", f"**Business {fo.get('business')}, stock {fo.get('stock')}.** {f(fo.get('why'))} {n.ref(fo.get('anchor'))}", "",
          "### Where we were wrong", ""]
    L += [f"- **{f(x.get('area'))}**: {f(x.get('text'))} {n.ref(x.get('anchor'))}" for x in plan.get("where_wrong") or []] \
        or ["- Nowhere named."]
    L += ["", "## Decisions: luck or process", "", "| Decision | Date | Process | Outcome | Cell | Why |",
          "|---|---|---|---|---|---|"]
    decs = {d["id"]: d for d in ev["decisions"]}
    for x in plan.get("decisions") or []:
        d = decs.get(x["id"], {})
        size = f" {d['shares']:g} @ {_money(d['price'])}" if _isnum(d.get("shares")) else ""
        refs = "".join(n.ref(e.get("anchor")) for e in x.get("process_evidence") or [])
        L.append(f"| {x.get('id')} {d.get('kind', '')}{size} | {d.get('date', '')} | {x.get('process')} | {x.get('outcome')} | "
                 f"**{x.get('cell')}** | {f(x.get('why'))} {refs} |")
    L += ["", "## The pre-mortem against what happened", ""]
    L += [f"- v{x.get('version')}: {f(x.get('item'))}: {'**happened**' if x.get('happened') else 'did not happen'}; first "
          f"sign {f(x.get('first_tell')) or 'n/a'}; we {f(x.get('what_we_did'))} {n.ref(x.get('anchor'))}"
          for x in plan.get("premortem") or []] or ["- The thesis had no pre-mortem."]
    L += ["", "## Discipline and execution", ""]
    disc = ev.get("discipline") or {}
    judged = {x.get("fired_id"): x for x in plan.get("discipline") or [] if x.get("fired_id")}
    if disc.get("fired"):
        L += ["| Date | Fired | Rule | Next version | Held +7d / +30d | Our read |", "|---|---|---|---|---|---|"]
        for x in disc["fired"]:
            nc = x.get("next_call")
            nxt = f"v{nc['n']} {nc['date']} {nc.get('call') or ''}".strip() if nc else "none"
            ha = x.get("held_after")
            held = f"{ha['7d']:g} / {ha['30d']:g}" if ha else "n/a"
            j = judged.get(x["fired_id"], {})
            read = (f"{f(j.get('what'))} ({'followed' if j.get('followed') else 'not followed'}) "
                    f"{n.ref(j.get('anchor'))}") if j else ""
            L.append(f"| {x.get('date')} | {f(x.get('says'))} | {f(x.get('rule'))} | {nxt} | {held} | {read} |")
    else:
        L.append("No tripwire, exit-plan row or sell signal fired in the period.")
    other = [x for x in plan.get("discipline") or [] if not x.get("fired_id")]
    if other:
        L.append("")
    L += [f"- {x.get('date', '')}: {f(x.get('what'))} ({'followed' if x.get('followed') else 'not followed'}) "
          f"{n.ref(x.get('anchor'))}" for x in other]
    yn = lambda b: "n/a" if b is None else ("yes" if b else "no")       # noqa: E731
    if disc.get("execution"):
        L += ["", "| Fill | Date | Side @ price | Version | At or below buy | At or below no-brainer | "
                  "At or above trim | After fires (30 days) |", "|---|---|---|---|---|---|---|---|"]
        for x in disc["execution"]:
            L.append(f"| {x.get('id')} | {x.get('date')} | {x.get('side')} @ {_money(x.get('price'))} | v{x.get('version')} | "
                     f"{yn(x.get('at_or_below_buy'))} | {yn(x.get('at_or_below_no_brainer'))} | "
                     f"{yn(x.get('at_or_above_trim'))} | {', '.join(x.get('after_fired') or []) or 'none'} |")
    lad = disc.get("ladder_vs_first_fill")
    if lad:
        L += ["", f"Ladder against the first fill: the actual fills made {_money(lad['actual'])}; the same "
                  f"{lad['shares']:g} shares opened at the first fill ({_money(lad['first_fill_price'])}) and closed "
                  f"at the actual exits would have made {_money(lad['first_fill'])} (difference "
                  f"{_money(lad['difference'])})."]
    L += ["", "## All lessons", ""]
    L += [f"- **{x.get('kind')}** ({x.get('decision')}; {f(', '.join(x.get('rules') or [])) or 'no rule'}; bucket "
          f"{f(x.get('bucket'))}; driver {f(x.get('driver'))}; stage {x.get('stage')}): {f(_bare(x.get('kind'), x.get('text')))} "
          f"{n.ref(x.get('anchor'))}" for x in les] or ["- None."]
    L += ["", "### Proposed process changes (yours to decide)", ""]
    L += [f"- {f(x.get('rule'))}: {f(x.get('proposal'))} Why: {f(x.get('why'))} {n.ref(x.get('anchor'))}"
          for x in plan.get("process_changes") or []] or ["- None proposed."]
    L += ["", "## The challenger and the replies", ""]
    L += [f"- Attack {x.get('attack')}: **{x.get('reply')}**. {f(x.get('text'))} {n.ref(x.get('anchor'))}"
          for x in plan.get("challenge_replies") or []] or ["- No attacks recorded."]
    opened = [x for x in plan.get("challenge_replies") or [] if x.get("reply") == "open"]
    if opened:
        L += ["", "**Open disagreements (yours to settle):** " + ", ".join(f"attack {x.get('attack')}" for x in opened)]
    L += ["", "## Judgment calls and caveats", ""]
    L += [f"- {f(c)}" for c in list(plan.get("judgment_calls") or []) + list(calls) + list(ev.get("caveats") or [])] \
        or ["- None."]
    fired_rules = [x.get("rule") for x in (ev.get("discipline") or {}).get("fired") or []]
    cited = sorted(set(RID.findall(json.dumps(plan) + json.dumps(fired_rules))))
    L += ["", "## Rules cited", ""]
    L += [f"- **{r}** ({led[r]['section']}): {led[r]['rule']}" for r in cited if r in led] or ["- None."]
    L += ["", "## Sources", ""] + ([f"{i}. {a}" for i, a in enumerate(n.items, 1)] or ["None cited."])
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"{day} {ticker} post-mortem.md")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    return out


def _with_cover(md):
    """render.py puts the contents page after a <div class="cover"> block, else first. The note's Markdown stays plain;
    for the PDF a copy beside it wraps page one (everything above the first '## ' section: the answer) as the cover,
    so the contents follow it (house rule)."""
    with open(md, encoding="utf-8") as f:
        lines = f.read().splitlines()
    if not lines or not lines[0].startswith("# ") or 'class="cover"' in "\n".join(lines):
        return md
    n = next((i for i, ln in enumerate(lines) if ln.startswith("## ")), len(lines))
    src = md[:-3] + ".render.md"
    with open(src, "w", encoding="utf-8") as f:
        f.write('<div class="cover" markdown="1">\n\n' + "\n".join(lines[:n]).rstrip() + "\n\n</div>\n\n"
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


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for k in ("plan", "evidence", "ticker", "day", "out-dir"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--chart")
    ap.add_argument("--rules", default=LEDGER)
    ap.add_argument("--calls")
    a = ap.parse_args(argv)
    with open(a.plan, encoding="utf-8") as fh:
        plan = json.load(fh)
    with open(a.evidence, encoding="utf-8") as fh:
        ev = json.load(fh)
    calls = []
    if a.calls:
        with open(a.calls, encoding="utf-8") as fh:
            calls = json.load(fh)
    chart = a.chart
    os.makedirs(a.out_dir, exist_ok=True)
    if chart:                                    # the PDF renderer resolves the image beside the Markdown
        dst = os.path.join(a.out_dir, os.path.basename(chart))
        if os.path.abspath(chart) != os.path.abspath(dst):
            shutil.copy(chart, dst)
        chart = dst
    t = a.ticker.upper()
    md = write(plan, ev, t, a.day, a.out_dir, ledger.load(a.rules), chart, calls)
    pdf, why = render(md, md[:-3] + ".pdf", f"{t} post-mortem · {a.day}")
    print(json.dumps({"md": md, "pdf": pdf, "pdf_skipped": why}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
