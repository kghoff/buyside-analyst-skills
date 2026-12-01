"""Check the reader's resegment_plan.json against the model and the documents, and write the kpi-format plan that
model-kpis' snippet / check scripts read.

usage: python3 plan_check.py --plan <W>/resegment_plan.json --model MODEL.xlsx --src <source folder> --work <W>
Prints {"problems": [...], "kpi_plan": path}; exit 1 on any problem (kpi_plan.json is then not written).

Refused: an old row or reconciling row that is not a MOD row key (see rowmap.md); old rows in more than one section;
a `last` that is not a reported quarter in the model, or not before `effective`; an old row whose label repeats in its
section (a '#2' key: renaming it would move the other row's key); a cited file that doesn't exist or
whose line doesn't contain its quote; a new label already used by a row in the target section; a new metric missing
key / label / units / kind (flow, stock, rate) / patterns; no new metric marked segment_revenue (the tie needs one)
unless `revenue_unchanged` cites the line showing the change left revenue reporting as it was (a
profit-only re-segment: the tie is then skipped, and said so)."""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "model-forecast", "scripts"))
from modmap import ModMap  # noqa: E402

QTR = re.compile(r"^Q([1-4]) (\d\d)$")
KINDS = {"flow", "stock", "rate"}
UNITS = {"%", "$ M", "$", "M", "#", "x"}
KPI_FIELDS = ("key", "label", "units", "kind", "definition", "why", "patterns", "doc_types")
DEFAULT_SECTION = "KEY OPERATING METRICS"


def qkey(p):
    m = QTR.match(p or "")
    return (int(m.group(2)), int(m.group(1))) if m else None


def _norm(t):
    return " ".join(str(t or "").lower().split())


def _cite(src, c, what):
    """'' when file c['file'] has c['quote'] on line c['line'] (1-based), else the problem."""
    p = os.path.join(src, c.get("file") or "")
    if not c.get("file") or not os.path.isfile(p):
        return f"{what}: no file '{c.get('file')}' under the source folder"
    lines = open(p, encoding="utf-8", errors="replace").read().split("\n")
    n = c.get("line")
    if not isinstance(n, int) or not 1 <= n <= len(lines):
        return f"{what}: line {n} is not in {c['file']} ({len(lines)} lines)"
    if not c.get("quote") or _norm(c["quote"]) not in _norm(lines[n - 1]):
        return f"{what}: the quote '{c.get('quote')}' is not on {c['file']} line {n}"
    return ""


def section_of(plan):
    olds = plan.get("old_rows") or []
    return olds[0]["key"].split(" | ", 1)[0] if olds else plan.get("section") or DEFAULT_SECTION


def check(plan, keys, reported, src):
    """keys: MOD row keys; reported: the model's reported quarter labels ('Q1 26'). Returns the problems."""
    probs = []
    eff = qkey(plan.get("effective"))
    if eff is None:
        probs.append(f"effective '{plan.get('effective')}' is not a quarter like 'Q1 27'")
    for i, c in enumerate(plan.get("evidence") or []):
        probs.append(_cite(src, c, f"evidence {i + 1}"))
    if not plan.get("evidence"):
        probs.append("evidence: cite at least one line that states the change")
    olds = plan.get("old_rows") or []
    for o in olds:
        k = o.get("key")
        if k not in keys:
            probs.append(f"old row '{k}': no MOD row with that key (see rowmap.md)")
        elif re.search(r" #\d+$", k or ""):
            probs.append(f"old row '{k}': its label repeats in the section, so renaming it would move the other "
                         f"row's key; ask the user to give the rows distinct labels first")
        if o.get("last") not in reported:
            probs.append(f"old row '{k}': last '{o.get('last')}' is not a reported period in the model")
        elif eff and qkey(o["last"]) >= eff:
            probs.append(f"old row '{k}': last '{o['last']}' must be before the effective quarter {plan.get('effective')}")
        probs.append(_cite(src, o, f"old row '{k}'"))
    if len({o.get("key", "").split(" | ", 1)[0] for o in olds}) > 1:
        probs.append("old rows: they must sit in one section (the new block goes below them)")
    for r in plan.get("reconciling") or []:
        if r.get("key") not in keys:
            probs.append(f"reconciling row '{r.get('key')}': no MOD row with that key (see rowmap.md)")
    sec = section_of(plan)
    taken = {_norm(k.split(" | ", 1)[1].split(" #")[0]) for k in keys if k.split(" | ", 1)[0] == sec}
    mets = plan.get("new_metrics") or []
    if not mets:
        probs.append("new_metrics: none")
    seen = set()
    for m in mets:
        name = m.get("key") or m.get("label") or "?"
        for f in ("key", "label", "units", "kind", "patterns"):
            if not m.get(f):
                probs.append(f"new metric '{name}': missing {f}")
        if m.get("kind") and m["kind"] not in KINDS:
            probs.append(f"new metric '{name}': kind '{m['kind']}' must be flow, stock or rate")
        if m.get("units") and m["units"] not in UNITS:
            probs.append(f"new metric '{name}': units '{m['units']}' must be one of {sorted(UNITS)}")
        if m.get("label") and _norm(m["label"]) in taken:
            probs.append(f"new metric '{name}': '{m['label']}' is already a row in {sec}")
        if m.get("key") in seen:
            probs.append(f"new metric '{name}': key used twice")
        seen.add(m.get("key"))
    seg = any(m.get("segment_revenue") for m in mets)
    same = plan.get("revenue_unchanged")
    if same and seg:
        probs.append("revenue_unchanged: the plan has both new segment revenue rows and revenue_unchanged; it is one "
                     "or the other")
    elif same:
        probs.append(_cite(src, same, "revenue_unchanged"))
    elif mets and not seg:
        probs.append("new_metrics: mark the segment revenue rows segment_revenue: true (they must tie to Revenue), or, "
                     "when the change leaves revenue reporting as it was (only segment profit moved), cite the line "
                     "that shows it in revenue_unchanged {file, line, quote}")
    return [p for p in probs if p]


def check_model(plan, model, src):
    m = ModMap(model)
    reported = [p for p in m.order if m.is_q(p) and not p.endswith("E")]
    return check(plan, set(m.keys), reported, src)


def to_kpi_plan(plan):
    """model-kpis' plan format. prefer_restated: a re-segment is about the NEW basis, so the newest document wins
    (a segment name that existed before with another scope must not take its old, as-first-reported figure)."""
    mets = []
    for m in plan.get("new_metrics") or []:
        k = {f: m[f] for f in KPI_FIELDS if f in m}
        k.update(group=f"Re-segment {plan.get('effective')}", prefer_restated=True)
        mets.append(k)
    return {"metrics": mets, "not_tracked": [], "notes": list(plan.get("notes") or [])}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--plan", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--src", required=True)
    ap.add_argument("--work", required=True)
    a = ap.parse_args()
    plan = json.load(open(a.plan, encoding="utf-8"))
    probs = check_model(plan, a.model, a.src)
    out = os.path.join(a.work, "kpi_plan.json")
    if not probs:
        json.dump(to_kpi_plan(plan), open(out, "w"), indent=1)
    print(json.dumps({"problems": probs, "kpi_plan": None if probs else out}, indent=1))
    sys.exit(1 if probs else 0)


if __name__ == "__main__":
    main()
