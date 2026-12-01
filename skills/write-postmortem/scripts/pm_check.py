"""Checks the post-mortem analyst's postmortem_plan.json (references/plan_schema.md; spec section 6).
  python3 pm_check.py --plan postmortem_plan.json --evidence evidence.json --ticker-dir <research_dir>/<T>
                      [--model M.xlsx] [--challenge challenge.md] [--rules manual/rules.md]
Prints one problem per line, or "plan OK"; exit 1 on any problem.
Anchors: a raw-source Markdown line under the ticker folder ('<path>.md:<line>[-<line>]', never Brain/ or a work
file; web excerpts in Post-mortems/_web/ are raw), a model cell ('Tab!A1'), a thesis version ('thesis v<n>', plan
P-6) or 'calc: <numbers and + - * / ( )>'; several separated by '; '."""
import argparse
import json
import os
import re
import sys
from decimal import InvalidOperation

import rules as ledger          # the skill's own scripts/rules.py: imported before lib/brain joins the path

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.append(os.path.abspath(os.path.join(HERE, "..", "..", "..", "lib", "brain")))   # appended: the skill wins
import check as brain_check  # noqa: E402
import lessons as brain_lessons  # noqa: E402
import sweep  # noqa: E402

LEDGER = os.path.abspath(os.path.join(HERE, "..", "..", "..", "manual", "rules.md"))
FORBIDDEN = ("call", "action", "buy", "target")
FILE_ANCHOR = re.compile(r"^(.+?\.md):(\d+)(?:-(\d+))?$")
CELL_ANCHOR = re.compile(r"^([A-Za-z][\w &'()-]*?)!\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?$")
VERSION_ANCHOR = re.compile(r"^thesis v(\d+)$")
PUBLISHED = re.compile(r"^Published:\s*(\d{4}-\d{2}-\d{2})\s*$", re.M)
CELLS = {("good", "good"): "earned", ("good", "bad"): "bad luck", ("bad", "good"): "dumb luck",
         ("bad", "bad"): "deserved"}
OUTCOMES = ("played out", "partly", "did not")
AREAS = ("estimates", "valuation", "quality", "management", "industry", "neighborhood", "expectations")
LABELS = ("thesis-driven", "against the thesis", "unrelated")
KINDS = ("keep", "stop", "start")
STAGES = ("formation", "validation", "violation", "reversal", "unknown")
REPLIES = ("conceded", "defended", "open")
ATTACK = re.compile(r"^## Attack (\d+)", re.M)
EVIDENCE = "evidence:"
HOLDER = re.compile(r"\{([a-z_]+(?:\.[a-z_]+)+)\}")
# Every key note.py reads as required, per section (one place; references/plan_schema.md lists the same). A value
# must be present and not empty; booleans must be true or false. note.py reads every other key with .get.
REQUIRED = {
    "thesis_scorecard": ("version", "point", "head", "outcome", "evidence"),
    "key_drivers": ("name", "base_view", "what_happened", "evidence"),
    "decisions": ("id", "process", "outcome", "cell", "why", "process_evidence"),
    "premortem": ("version", "item", "happened", "anchor"),
    "discipline": ("what", "anchor"),
    "lessons": ("kind", "decision", "stage", "text", "anchor"),
    "predicted_vs_actual": ("item", "predicted", "predicted_anchor", "actual", "actual_anchor"),
    "process_changes": ("rule", "proposal", "why", "anchor"),
    "challenge_replies": ("attack", "reply", "text"),
    "idio_days": ("date", "label", "why", "anchor"),
    "where_wrong": ("area", "text", "anchor"),
}
REQUIRED_OBJECTS = {"four_outcomes": ("business", "stock", "why", "anchor"), "verdict": ("line", "overall")}
BOOLS = {"happened", "followed"}


def _missing(x, keys):
    return [k for k in keys if x.get(k) is None or (k not in BOOLS and isinstance(x.get(k), str) and
                                                    not x[k].strip()) or (k in BOOLS and not isinstance(x[k], bool))]


def required(plan):
    out = []
    for sec, keys in REQUIRED.items():
        items = plan.get(sec)
        if items is None:
            continue
        if not isinstance(items, list):
            out.append(f"{sec}: must be a list")
            continue
        for i, x in enumerate(items, 1):
            if not isinstance(x, dict):
                out.append(f"{sec} {i}: must be an object")
                continue
            for k in _missing(x, keys):
                out.append(f"{sec} {i}: needs {k}")
    for sec, keys in REQUIRED_OBJECTS.items():
        x = plan.get(sec)
        if not isinstance(x, dict):
            out.append(f"{sec}: must be an object with {', '.join(keys)}")
            continue
        for k in _missing(x, keys):
            out.append(f"{sec}: needs {k}")
    return out


def _forbidden(x, path="plan"):
    out = []
    if isinstance(x, dict):
        for k, v in x.items():
            if str(k).lower() in FORBIDDEN:
                out.append(f"{path}.{k}")
            out += _forbidden(v, f"{path}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x, 1):
            out += _forbidden(v, f"{path}[{i}]")
    return out


def _split(anchor):
    return [x.strip() for x in str(anchor or "").split(";") if x.strip()]


def anchor_problems(anchor, where, td, sheets, versions, ev=None):
    """file:line (raw source), Tab!Cell, 'thesis v<n>', 'evidence:<dotted.key>' (a figure only the evidence pack
    holds; never process evidence or a lesson's anchor) or calc: ...; several separated by '; '."""
    if not isinstance(anchor, str) or not anchor.strip():
        return [f"{where}: no anchor"]
    out = []
    for a in _split(anchor):
        if a.startswith(EVIDENCE):
            if ev is not None and _get(ev, a[len(EVIDENCE):].strip()) is None:
                out.append(f"{where}: {a}: the evidence pack has no such key (or it is empty)")
            continue
        if a.startswith("calc:"):
            try:
                brain_check._calc_value(a[5:])
            except (ValueError, SyntaxError, ZeroDivisionError, InvalidOperation) as e:
                out.append(f"{where}: calc '{a}' does not evaluate ({e})")
            continue
        m = VERSION_ANCHOR.match(a)
        if m:
            if int(m.group(1)) not in versions:
                out.append(f"{where}: {a}: no such thesis version")
            continue
        m = FILE_ANCHOR.match(a)
        if m:
            rel, first, last = m.group(1), int(m.group(2)), int(m.group(3)) if m.group(3) else None
            if not brain_check._raw_source(rel):
                out.append(f"{where}: anchor {a} points into the brain or a work file; cite the raw source")
            elif brain_check._lines(td, rel, first, last) is None:
                out.append(f"{where}: anchor {a} does not resolve (no such file or line)")
            continue
        m = CELL_ANCHOR.match(a)
        if m:
            if sheets is not None and m.group(1) not in sheets:
                out.append(f"{where}: anchor {a}: the model has no sheet '{m.group(1)}'")
            continue
        out.append(f"{where}: anchor '{a}' is not file:line, Tab!Cell, thesis v<n>, evidence:<key> or calc: ...")
    return out


def source_date(td, rel, cal):
    """A raw source's own date: a web excerpt's 'Published:' line (track-monitor's web format); else sweep's dating
    (the name's date, else the fiscal quarter's release, else period end + 35 days; plan P-7)."""
    p = os.path.join(td, rel)
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8", errors="replace") as f:
        head = "".join(f.readline() for _ in range(12))
    m = PUBLISHED.search(head) if "_web" in rel.replace(os.sep, "/").split("/")[:-1] else None
    return m.group(1) if m else sweep._date_of(rel, os.path.getmtime(p), cal)


def hindsight(dec, items, td, versions, cal):
    """Each process-evidence item: a stated date on or before the decision; never earlier than its source's own date;
    a model cell never (plan P-6, P-7)."""
    out = []
    for j, e in enumerate(items, 1):
        where = f"decision {dec['id']} process evidence {j}"
        d = str(e.get("date") or "")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
            out.append(f"{where}: needs the date the evidence was published (YYYY-MM-DD)")
            continue
        if not any(FILE_ANCHOR.match(a) or VERSION_ANCHOR.match(a) for a in _split(e.get("anchor"))):
            out.append(f"{where}: needs a dated source: a raw-source line or 'thesis v<n>' (a calc or a cell alone "
                       f"has no date to check)")
        if d > dec["date"]:
            out.append(f"{where}: hindsight: dated {d}, after the decision ({dec['date']}); later evidence may explain "
                       f"the outcome, never judge the process")
        for a in _split(e.get("anchor")):
            if a.startswith(EVIDENCE):
                out.append(f"{where}: {a}: the evidence pack is measured after the fact, never process evidence")
                continue
            if CELL_ANCHOR.match(a):
                out.append(f"{where}: a model cell ({a}) is today's model, not the decision day's: cite the source")
                continue
            m = VERSION_ANCHOR.match(a)
            if m and int(m.group(1)) in versions:
                vd = versions[int(m.group(1))]
                if vd > dec["date"]:
                    out.append(f"{where}: hindsight: thesis v{m.group(1)} is dated {vd}, after the decision")
                elif d < vd:
                    out.append(f"{where}: dated {d}, but thesis v{m.group(1)} is dated {vd}")
                continue
            m = FILE_ANCHOR.match(a)
            if m:
                sd = source_date(td, m.group(1), cal)
                if sd and d < sd:
                    out.append(f"{where}: dated {d}, but {m.group(1)} is dated {sd}")
                if sd and sd > dec["date"]:
                    out.append(f"{where}: hindsight: {m.group(1)} is dated {sd}, after the decision ({dec['date']})")
    return out


def _norm(s):
    return " ".join(str(s or "").lower().split())


def _required(ev, field):
    """What the plan must judge (spec 6, coverage): the entry version's items and any added in a later version up to
    the period's end; an item repeated word for word in a later version is judged once. field: 'points' or
    'premortem'. Returns [(version, key, text)] with key the point number or the item text."""
    decs = [d["version"] for d in ev["decisions"] if d.get("version")]
    if not decs:
        return []
    entry, end = min(decs), ev["period"]["end"]
    out, seen = [], set()
    for v in sorted(ev["versions"], key=lambda x: x["n"]):
        if v["n"] < entry or (v["n"] > entry and v["date"] > end):
            continue
        for x in v.get(field) or []:
            text = x["head"] if field == "points" else x
            if _norm(text) in seen:
                continue
            seen.add(_norm(text))
            out.append((v["n"], x["point"] if field == "points" else x, text))
    return out


def _items(plan, key, td, sheets, versions, out, ev=None, anchor_key="anchor"):
    for i, x in enumerate(plan.get(key) or [], 1):
        out += anchor_problems(x.get(anchor_key) if isinstance(x, dict) else None, f"{key} {i}", td, sheets,
                               versions, ev)


def _evidence_lists(plan, key, td, sheets, versions, out, ev=None):
    for i, x in enumerate(plan.get(key) or [], 1):
        if not x.get("evidence"):
            out.append(f"{key} {i}: needs evidence")
        for j, e in enumerate(x.get("evidence") or [], 1):
            out += anchor_problems(e.get("anchor"), f"{key} {i} evidence {j}", td, sheets, versions, ev)


RID = re.compile(r"\bR-\d{3}\b")


def lesson_gate(lesson, i, day, td, sheets, led):
    """Each lesson as lib/brain/lessons.py will file it, through lib/brain/check.py's own entry check for
    lessons.md (a failure there would stop the render after the PDF is written): one raw-source line or one model
    cell as its anchor, no placeholder in its text, every number on the cited line, quotes verbatim."""
    where = f"lessons {i}"
    a = str(lesson.get("anchor") or "").strip()
    parts = _split(a)
    if len(parts) != 1 or not (FILE_ANCHOR.match(parts[0]) or CELL_ANCHOR.match(parts[0])):
        return [f"{where}: a lesson's anchor is one raw-source line or one model cell (not thesis v<n>, a calc, "
                f"evidence:<key> or several): it is filed in Brain/lessons.md as written"]
    out = []
    if HOLDER.search(str(lesson.get("text") or "")):
        out.append(f"{where}: no placeholder in a lesson's text (lessons.md is filed as written): write the words, "
                   f"or a number from the cited line")
    try:
        bullet = brain_lessons.line(lesson, day, lambda r: led[r]["rule"] if r in led else r)
    except (KeyError, TypeError) as e:
        return out + [f"{where}: cannot be written as a lessons.md line ({e})"]
    out += [f"{where}: brain check: {p}" for p in
            brain_check._entry_problems(td, "lessons.md", bullet[2:], sheets, True)]
    return out


def _usable(plan):
    """The plan with every malformed section or item dropped (required() has already named them), so the rest of the
    check never crashes on a wrong type."""
    p = dict(plan)
    for sec in list(REQUIRED) + ["discipline"]:
        if sec in p:
            p[sec] = [x for x in p[sec] if isinstance(x, dict)] if isinstance(p[sec], list) else []
    for sec in REQUIRED_OBJECTS:
        if not isinstance(p.get(sec), dict):
            p[sec] = {}
    return p


def _get(ev, path):
    node = ev
    for part in path.split("."):
        node = node.get(part) if isinstance(node, dict) else None
    return node


# The pack's figures the plan must cite by placeholder, never type: (placeholder, how the note shows it).
TYPED = ([(f"attribution.time.{k}", "pct") for k in ("total", "market", "group", "idio")]
         + [(f"attribution.exposure.{k}", "money") for k in ("total", "market", "group", "idio")]
         + [("trip.pnl", "money"), ("trip.mwr", "pct")]
         + [(f"three_rs.{k}", "pct") for k in ("price_change", "eps_change", "pe_change")]
         + [("three_rs.start.pe", "pe"), ("three_rs.end.pe", "pe")])
EDGE = r"(?<![\d.,]){}(?![\d%]|[.,]\d)"


def _forms(val, how):
    """The ways a figure could be typed: a percentage as the note prints it (sign aside); dollars as '$1,234.56',
    '1,234.56', '1234.56' and, from 100 up, '1,235' / '1235'; a P/E as '26.0x'."""
    a = abs(val)
    if how == "pct":
        s = f"{a:.1%}"
        return [] if s == "0.0%" else [s]
    if how == "pe":
        return [f"{a:.1f}x"]
    if round(a, 2) == 0:
        return []
    out = [f"${a:,.2f}", f"{a:,.2f}", f"{a:.2f}"]
    if a >= 100:
        out += [f"{a:,.0f}", f"{a:.0f}"]
    return list(dict.fromkeys(out))


ANCHOR_KEYS = ("anchor", "predicted_anchor", "actual_anchor")


def _plan_items(plan):
    """Each section entry (a list's items; a lone object or string as itself): the unit whose own anchors may vouch
    for a number it prints."""
    for k, v in plan.items():
        for x in (v if isinstance(v, list) else [v]):
            yield x


def _cited_text(item, td):
    """The text of every raw-source line the item cites by its own file anchors, at any depth (evidence:, calc:,
    thesis and cell anchors cite no printed line)."""
    lines = []

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ANCHOR_KEYS and isinstance(v, str):
                    for a in _split(v):
                        m = FILE_ANCHOR.match(a)
                        if m and brain_check._raw_source(m.group(1)):
                            got = brain_check._lines(td, m.group(1), int(m.group(2)),
                                                     int(m.group(3)) if m.group(3) else None)
                            lines.extend(got or [])
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(item)
    return "\n".join(lines)


def numbers(plan, ev, td=None):
    """Spec 6 'Numbers': {a.b.c} placeholders must name a value in the evidence pack; code's figures (the
    attribution in percent and dollars, the P&L, the money-weighted return, the three R's) are never typed: the plan
    writes the placeholder and the note fills it in from evidence.json. A printed form that also stands on a line the
    same item cites by its own file anchor is the source's number (a release that says 1.3% too), not a retyped pack
    figure, and is allowed; an item with no file anchor (or only evidence: / calc: anchors) gets no such pass."""
    out = []
    text = json.dumps(plan, ensure_ascii=False)
    for key in sorted(set(HOLDER.findall(text))):
        if _get(ev, key) is None:
            out.append(f"placeholder {{{key}}} is not in the evidence pack (or is empty there)")
    items = [(HOLDER.sub("", json.dumps(x, ensure_ascii=False)), x) for x in _plan_items(plan)]
    for key, how in TYPED:
        val = _get(ev, key)
        if not isinstance(val, (int, float)) or isinstance(val, bool):
            continue
        hit = None
        for s in _forms(val, how):
            pat = EDGE.format(re.escape(s))
            for bare, item in items:
                if re.search(pat, bare) and not (td and re.search(pat, _cited_text(item, td))):
                    hit = s
                    break
            if hit:
                break
        if hit:
            out.append(f"{key} ({hit}) is typed in the plan: write {{{key}}}")
    return out


def check(plan, ev, td, model=None, challenge=None, ledger_path=LEDGER):
    out = []
    if not isinstance(plan, dict):
        return ["the plan must be one JSON object"]
    out += required(plan)
    plan = _usable(plan)
    out += [f"{p}: the post-mortem judges the past; no call, action, buy or target field" for p in _forbidden(plan)]
    sheets = brain_check.sheets_of(model) if model else None
    versions = {v["n"]: v["date"] for v in ev["versions"]}
    cal = sweep._calendar(td)
    led = ledger.load(ledger_path)
    # coverage: every thesis point (entry version and any added later)
    have = {(x.get("version"), x.get("point")) for x in plan.get("thesis_scorecard") or []}
    heads = {_norm(x.get("head")) for x in plan.get("thesis_scorecard") or []}
    for vn, pt, head in _required(ev, "points"):
        if (vn, pt) not in have and _norm(head) not in heads:
            out.append(f"thesis_scorecard: v{vn} point {pt} ({head[:50]}) is not judged")
    for i, x in enumerate(plan.get("thesis_scorecard") or [], 1):
        if x.get("outcome") not in OUTCOMES:
            out.append(f"thesis_scorecard {i}: outcome must be one of {OUTCOMES}")
    _evidence_lists(plan, "thesis_scorecard", td, sheets, versions, out, ev)
    _evidence_lists(plan, "key_drivers", td, sheets, versions, out, ev)
    # decisions: every trade (or Watch version), each with a cell that follows process and outcome
    decs = {d["id"]: d for d in ev["decisions"]}
    got = {x.get("id"): x for x in plan.get("decisions") or []}
    for did in decs:
        if did not in got:
            out.append(f"decisions: {did} ({decs[did]['date']} {decs[did]['kind']}) has no luck-or-process verdict")
    for did, x in got.items():
        if did not in decs:
            out.append(f"decisions: {did} is not a decision in the evidence pack")
            continue
        cell = CELLS.get((x.get("process"), x.get("outcome")))
        if cell is None or x.get("cell") != cell:
            out.append(f"decisions {did}: cell must follow process / outcome ({cell or 'good|bad each'})")
        if not x.get("process_evidence"):
            out.append(f"decisions {did}: needs process evidence known at the decision")
        for j, e in enumerate(x.get("process_evidence") or [], 1):
            out += anchor_problems(e.get("anchor"), f"decision {did} process evidence {j}", td, sheets, versions, ev)
        out += hindsight(decs[did], x.get("process_evidence") or [], td, versions, cal)
    # pre-mortem: every item (entry version and any added later)
    pm_have = {(x.get("version"), _norm(x.get("item"))) for x in plan.get("premortem") or []}
    pm_items = {_norm(x.get("item")) for x in plan.get("premortem") or []}
    for vn, _, item in _required(ev, "premortem"):
        if (vn, _norm(item)) not in pm_have and _norm(item) not in pm_items:
            out.append(f"pre-mortem: v{vn} item '{item[:50]}' is not judged")
    _items(plan, "premortem", td, sheets, versions, out, ev)
    # idio days
    labelled = {x.get("date") for x in plan.get("idio_days") or []}
    for d in ev.get("idio_days") or []:
        if d["date"] not in labelled:
            out.append(f"idio_days: {d['date']} ({d['sigmas']:+.1f} sigma) is not labelled")
    for i, x in enumerate(plan.get("idio_days") or [], 1):
        if x.get("label") not in LABELS:
            out.append(f"idio_days {i}: label must be one of {LABELS}")
    _items(plan, "idio_days", td, sheets, versions, out, ev)
    # discipline: every fire in the period (evidence discipline.fired) judged by a plan entry whose fired_id is
    # "<id>@<date>" (the pack's fired_id); entries without fired_id (thesis creep, execution) are allowed
    fired = {x["fired_id"]: x for x in (ev.get("discipline") or {}).get("fired") or []}
    named = []
    for i, x in enumerate(plan.get("discipline") or [], 1):    # fired_id: one fire; fired_ids: a standing tripwire
        ids = ([x["fired_id"]] if "fired_id" in x else []) + (x.get("fired_ids") if "fired_ids" in x else [])
        if "fired_id" in x and not isinstance(x["fired_id"], str) or \
                "fired_ids" in x and not (isinstance(x["fired_ids"], list) and all(isinstance(y, str)
                                                                               for y in x["fired_ids"])):
            out.append(f"discipline {i}: fired_id must be one '<id>@<date>' text; fired_ids a list of them")
            continue
        named += ids
    for fid, x in fired.items():
        if fid not in named:
            out.append(f"discipline: fired {fid} ({x.get('says')}) is not judged: what followed it")
    for fid in named:
        if fid not in fired:
            out.append(f"discipline: fired_id {fid} is not a fire in the evidence pack")
    for k in ("where_wrong", "discipline", "lessons", "process_changes"):
        _items(plan, k, td, sheets, versions, out, ev)
    for i, x in enumerate(plan.get("where_wrong") or [], 1):
        if x.get("area") not in AREAS:
            out.append(f"where_wrong {i}: area must be one of {AREAS}")
    for i, x in enumerate(plan.get("predicted_vs_actual") or [], 1):
        for k in ("predicted_anchor", "actual_anchor"):
            out += anchor_problems(x.get(k), f"predicted_vs_actual {i} {k}", td, sheets, versions, ev)
    fo = plan.get("four_outcomes") or {}
    if fo.get("business") not in ("right", "wrong") or fo.get("stock") not in ("right", "wrong"):
        out.append("four_outcomes: business and stock must each be right or wrong")
    out += anchor_problems(fo.get("anchor"), "four_outcomes", td, sheets, versions, ev)
    # lessons and rules
    les = plan.get("lessons") or []
    for i, x in enumerate(les, 1):
        if x.get("kind") not in KINDS:
            out.append(f"lessons {i}: kind must be one of {KINDS}")
        if x.get("stage") not in STAGES:
            out.append(f"lessons {i}: stage must be one of {STAGES}")
        if x.get("decision") not in decs and x.get("decision") != "overall":
            out.append(f"lessons {i}: decision must be a decision id or 'overall'")
        out += lesson_gate(x, i, plan.get("as_of") or ev.get("as_of"), td, sheets, led)
    rids = [r for x in les for r in x.get("rules") or []]
    rids += [x.get("rule") for x in plan.get("process_changes") or []]
    for r in ledger.unknown([r for r in rids if r], led):
        out.append(f"rule {r} is not in manual/rules.md")
    v = plan.get("verdict") or {}
    line = str(v.get("line") or "")
    if HOLDER.search(line) or re.search(r"\d", RID.sub("", line)):
        out.append("verdict.line: no numbers and no placeholders (it is also the plate's '## Closed' line, which "
                   "nothing anchors); the numbers are on the note's page one")
    if v.get("overall") not in CELLS.values() or not str(v.get("line") or "").strip():
        out.append("verdict: needs a line and an overall cell")
    for n in v.get("top_lessons") or []:
        if not isinstance(n, int) or not 1 <= n <= len(les):
            out.append(f"verdict.top_lessons: {n} is not a lesson number (1 to {len(les)})")
    # the challenger's attacks
    if challenge:
        attacks = sorted({int(n) for n in ATTACK.findall(challenge)})
        answered = {x.get("attack") for x in plan.get("challenge_replies") or []}
        for n in attacks:
            if n not in answered:
                out.append(f"challenge_replies: attack {n} is not answered (concede or defend with an anchor)")
    for i, x in enumerate(plan.get("challenge_replies") or [], 1):
        if x.get("reply") not in REPLIES:
            out.append(f"challenge_replies {i}: reply must be one of {REPLIES}")
        if x.get("reply") == "defended":
            out += anchor_problems(x.get("anchor"), f"challenge_replies {i}", td, sheets, versions, ev)
    out += numbers(plan, ev, td)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--evidence", required=True)
    ap.add_argument("--ticker-dir", required=True)
    ap.add_argument("--model")
    ap.add_argument("--challenge")
    ap.add_argument("--rules", default=LEDGER)
    a = ap.parse_args()
    try:
        with open(a.plan, encoding="utf-8") as f:
            plan = json.load(f)
    except (OSError, ValueError) as e:
        print(f"the plan cannot be read as JSON: {e}")
        sys.exit(1)
    with open(a.evidence, encoding="utf-8") as f:
        ev = json.load(f)
    ch = None
    if a.challenge and os.path.exists(a.challenge):
        with open(a.challenge, encoding="utf-8") as f:
            ch = f.read()
    probs = check(plan, ev, a.ticker_dir, a.model, ch, a.rules)
    print("\n".join(probs) if probs else "plan OK")
    sys.exit(1 if probs else 0)


if __name__ == "__main__":
    main()
