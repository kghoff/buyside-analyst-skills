"""Checks the thesis reviewer's review_plan.json (references/review_schema.md).

usage: python3 review_check.py --plan review_plan.json --ticker-dir <research_dir>/<T> [--model <T>_model.xlsx]
Prints one problem per line, or "review OK"; exit 1 on any problem. Anchors are checked the way lib/brain/check.py
checks the brain's: a file line exists in a raw source (never Brain/ or a work file), a Tab!Cell names a sheet in the
model, a calc holds only numbers and + - * / ( ). Without --model a cell anchor is checked for its shape only."""
import argparse
import json
import os
import re
import sys

LIB = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", "lib", "brain")
sys.path.append(os.path.abspath(LIB))   # appended: the skill's own modules win
import check as brain_check  # noqa: E402
import pages  # noqa: E402

FORBIDDEN = ("call", "verdict", "action", "buy")
STATUSES = ("intact", "weakened", "broken")
FILE_ANCHOR = re.compile(r"^(.+?\.md):(\d+)(?:-(\d+))?$")
CELL_ANCHOR = re.compile(r"^([A-Za-z][\w &'()-]*?)!\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?$")
ROLL_KEYS = ("assumption", "was", "proposed", "anchor", "reason")
SIGNALS = ("thesis_invalid", "views_converged", "story_over")


def _forbidden(x, path="plan"):
    """Every place a call-shaped key appears, at any depth."""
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


def _anchor_problems(anchor, where, td, sheets):
    if not isinstance(anchor, str) or not anchor.strip():
        return [f"{where}: no anchor"]
    out = []
    for a in (x.strip() for x in anchor.split(";")):
        if not a:
            continue
        if a.startswith("calc:"):
            try:
                brain_check._calc_value(a[5:])
            except (ValueError, SyntaxError, ZeroDivisionError) as e:
                out.append(f"{where}: calc '{a}' does not evaluate ({e})")
            continue
        m = FILE_ANCHOR.match(a)
        if m:
            rel, first, last = m.group(1), int(m.group(2)), int(m.group(3)) if m.group(3) else None
            if not brain_check._raw_source(rel):
                out.append(f"{where}: anchor {a} points into the brain or a work file; cite the raw source it cites")
            elif brain_check._lines(td, rel, first, last) is None:
                out.append(f"{where}: anchor {a} does not resolve (no such file or line under the ticker folder)")
            continue
        m = CELL_ANCHOR.match(a)
        if m:
            if sheets is not None and m.group(1) not in sheets:
                out.append(f"{where}: anchor {a}: the model has no sheet '{m.group(1)}'")
            continue
        out.append(f"{where}: anchor '{a}' is not file:line, Tab!Cell or calc: ...")
    return out


def _version_points(td):
    """(latest version number, {point: head}) through pages.version_points, the parser write-pitch's plan.py uses."""
    b = os.path.join(td, "Brain")
    v = pages.versions(b)
    if not v:
        return None, {}
    return v[0]["n"], {p["point"]: _norm(p["head"]) for p in pages.version_points(b)}


def _premortem_items(td):
    v = pages.versions(os.path.join(td, "Brain"))
    sec = v[0]["text"].split("\n### Pre-mortem\n", 1) if v else []
    body = sec[1].split("\n### ", 1)[0] if len(sec) > 1 else ""
    return [ln for ln in body.splitlines() if ln.strip().startswith("- ")]


def _norm(s):
    return " ".join(str(s or "").split())


def _bool(d, k, where, out):
    if not isinstance(d.get(k), bool):
        out.append(f"{where}: {k} must be true or false")


def _evidence(items, where, td, sheets, out):
    if not isinstance(items, list) or not items:
        out.append(f"{where}: needs at least one evidence item with an anchor")
        return
    for j, e in enumerate(items, 1):
        if not isinstance(e, dict) or not str(e.get("text") or "").strip():
            out.append(f"{where} evidence {j}: needs text and an anchor")
            continue
        out += _anchor_problems(e.get("anchor"), f"{where} evidence {j}", td, sheets)


def check(plan, td, model=None):
    out = []
    if not isinstance(plan, dict):
        return ["the plan must be one JSON object"]
    for p in _forbidden(plan):
        out.append(f"{p}: the reviewer does not make the call (no call, verdict, action or buy field); the pitch "
                   f"analyst makes it after the valuation refresh")
    sheets = brain_check.sheets_of(model) if model else None

    latest, points = _version_points(td)
    if latest is None:
        out.append("Brain/thesis.md has no thesis version to review against")
    elif plan.get("since_version") != latest:
        out.append(f"since_version is {plan.get('since_version')!r}; the latest thesis version is v{latest}")

    for i, w in enumerate(plan.get("what_changed") or [], 1):
        if not isinstance(w, dict) or not str(w.get("text") or "").strip():
            out.append(f"what_changed {i}: needs text and an anchor")
            continue
        out += _anchor_problems(w.get("anchor"), f"what_changed {i}", td, sheets)

    tp = plan.get("thesis_points")
    if not isinstance(tp, list):
        out.append("thesis_points: must be a list, one entry per thesis point of the latest version")
        tp = []
    seen = []
    for i, t in enumerate(tp, 1):
        if not isinstance(t, dict):
            out.append(f"thesis_points {i}: must be an object")
            continue
        where = f"thesis point {t.get('point', i)}"
        seen.append(t.get("point"))
        if t.get("point") in points and _norm(t.get("head")) != points[t.get("point")]:
            out.append(f"{where}: head {t.get('head')!r} is not the head v{latest} prints for it "
                       f"({points[t.get('point')]!r}); write it as the version wrote it")
        if t.get("status") not in STATUSES:
            out.append(f"{where}: status {t.get('status')!r} must be one of {', '.join(STATUSES)}")
        if not str(t.get("would_change_it") or "").strip():
            out.append(f"{where}: would_change_it is empty (name the development that would move the status)")
        _evidence(t.get("evidence"), where, td, sheets, out)
    for n in points:
        if n not in seen:
            out.append(f"thesis point {n} of v{latest} is not judged (thesis_points must cover every point)")
    for n in sorted(set(seen), key=str):
        if points and n not in points:
            out.append(f"thesis point {n!r} is not a point of v{latest} (it has {sorted(points)})")
        elif seen.count(n) > 1:
            out.append(f"thesis point {n} is judged more than once")

    for i, d in enumerate(plan.get("key_drivers") or [], 1):
        if not isinstance(d, dict) or not str(d.get("name") or "").strip():
            out.append(f"key_drivers {i}: needs a name")
            continue
        where = f"key driver '{d['name']}'"
        _bool(d, "base_view_holds", where, out)
        _bool(d, "turning", where, out)
        _evidence(d.get("evidence"), where, td, sheets, out)

    judged = {_norm(d.get("name")).lower() for d in plan.get("key_drivers") or [] if isinstance(d, dict)}
    for name in pages.key_drivers(td):
        if _norm(name).lower() not in judged:
            out.append(f"key driver '{name}' (the filings research's name) is not judged in key_drivers")

    ss = plan.get("sell_signals") or {}
    for k in SIGNALS:
        s = ss.get(k)
        if not isinstance(s, dict):
            out.append(f"sell_signals.{k}: missing (all three sell signals are judged, R-300)")
            continue
        _bool(s, "fires", f"sell_signals.{k}", out)
        out += _anchor_problems(s.get("anchor"), f"sell_signals.{k}", td, sheets)
    vc = ss.get("views_converged") if isinstance(ss.get("views_converged"), dict) else {}
    for k in ("ours_vs_street_now", "at_last_version"):
        v = vc.get(k)
        if k not in vc or (v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)))):
            out.append(f"sell_signals.views_converged.{k}: a fraction (0.039 = 3.9%), or null with the reason in "
                       f"judgment_calls")

    if not plan.get("premortem") and _premortem_items(td):
        out.append(f"premortem: empty, but v{latest} lists {len(_premortem_items(td))} pre-mortem item(s); judge each")
    if not plan.get("exit_plan"):
        out.append("exit_plan: empty; go through every row of the written exit plan (R-301)")
    for i, p in enumerate(plan.get("premortem") or [], 1):
        if not isinstance(p, dict) or not str(p.get("item") or "").strip():
            out.append(f"premortem {i}: needs an item")
            continue
        _bool(p, "started", f"premortem {i}", out)
        out += _anchor_problems(p.get("anchor"), f"premortem {i}", td, sheets)

    for i, e in enumerate(plan.get("exit_plan") or [], 1):
        if not isinstance(e, dict) or not str(e.get("trigger") or "").strip():
            out.append(f"exit_plan {i}: needs a trigger")
            continue
        _bool(e, "hit", f"exit_plan {i}", out)
        if e.get("anchor"):
            out += _anchor_problems(e.get("anchor"), f"exit_plan {i}", td, sheets)

    roll = plan.get("roll")
    if not isinstance(roll, list):
        out.append("roll: must be a list ([] when nothing is proposed)")
        roll = []
    for i, r in enumerate(roll, 1):
        if not isinstance(r, dict):
            out.append(f"roll {i}: must be an object")
            continue
        for k in ROLL_KEYS:
            if not str(r.get(k) or "").strip():
                out.append(f"roll {i}: no {k}")
        if r.get("anchor"):
            out += _anchor_problems(r.get("anchor"), f"roll {i}", td, sheets)
    if not isinstance(plan.get("judgment_calls", []), list):
        out.append("judgment_calls: must be a list")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--plan", required=True)
    ap.add_argument("--ticker-dir", required=True)
    ap.add_argument("--model")
    a = ap.parse_args(argv)
    try:
        with open(a.plan, encoding="utf-8") as f:
            plan = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"{a.plan}: cannot read the plan ({e})")
        return 1
    probs = check(plan, a.ticker_dir, a.model)
    print("\n".join(probs) if probs else "review OK")
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main())
