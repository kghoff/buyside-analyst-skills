"""A thesis version rendered from the pitch plan (manual/brain.md section 6). No agent writes thesis.md by hand: the
pitch analyst writes pitch_plan.json and code turns it into the version (P-3). Stdlib only:
  python3 lib/brain/thesis.py from-plan --brain B --plan pitch_plan.json --kind pitch|review
                                        [--review-note PATH] [--review-plan review_plan.json] [--pitch-md NAME]
Prints {"version": n, "notes": [...]}; the notes say where a section came from an older plan's slide or is
empty ("None in the pitch plan"), and the caller relays them to the user. --review-note is the /track-review note this version answers; --pitch-md the pitch's Markdown
copy in Pitch/ (its file name); both become links relative to Brain/. --review-plan is the thesis reviewer's
review_plan.json: its key_drivers (name, base_view_holds, turning) go under "### Key drivers". The plan's
thesis_status (keyed to the previous version's points) goes under "### Since the last version"."""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import pages  # noqa: E402

HOLDER = re.compile(r"\{(\w+)\}")
KINDS = ("pitch", "review")


def _one_line(text):
    """One line, and never a heading: pages.versions splits thesis.md on '## v<n>' lines."""
    return " ".join(str(text or "").split()).lstrip("#").strip()


def _fill(text, nums):
    """Each {key} becomes the number as the pitch showed it (numbers[key].shown)."""
    def one(m):
        n = nums.get(m.group(1))
        return n["shown"] if isinstance(n, dict) and n.get("shown") else m.group(0)
    return HOLDER.sub(one, _one_line(text))


def _level(nums, key):
    """A plain number, at the precision the pitch showed it ('$112.00' -> 112.00); blank when absent."""
    n = nums.get(key)
    v = n.get("value") if isinstance(n, dict) else None
    if v is None or isinstance(v, bool) or not isinstance(v, (int, float)):
        return ""
    m = re.search(r"\d[\d,]*(?:\.(\d+))?", str(n.get("shown") or ""))
    return f" {v:.{len(m.group(1) or '')}f}" if m else f" {v}"


def _pct(x):
    return f"{x:+.0%}" if isinstance(x, (int, float)) and not isinstance(x, bool) else "?"


def _slide(plan, kind):
    return next((s for s in plan.get("slides") or [] if isinstance(s, dict) and s.get("type") == kind), {})


PREMORTEM = re.compile(r"pre-?mortem", re.I)
NONE = "- None in the pitch plan."


def _old_premortem(plan, nums):
    """Plans written before 2026-11-29 have no stress_test: the pre-mortem was an ordinary slide titled
    'Pre-mortem' (bullets, or a two_column layout with a head and bullets on each side). Empty when there is none."""
    for s in plan.get("slides") or []:
        if not (isinstance(s, dict) and PREMORTEM.search(str(s.get("title") or ""))):
            continue
        L = [f"- {_fill(s['takeaway'], nums)}"] if s.get("takeaway") else []
        L += [f"- {_fill(b, nums)}" for b in s.get("bullets") or []]
        for side in (s.get("left"), s.get("right")):
            if isinstance(side, dict):
                L += [f"- {_one_line(side.get('head'))}: {_fill(b, nums)}" for b in side.get("bullets") or []]
        if L:
            return L
    return []


def _old_catalysts(plan, nums):
    return [f"- {_fill(b, nums)}" for b in _slide(plan, "catalysts").get("bullets") or []]


def plan_notes(plan):
    """What the user must hear: where a section came from a fallback or is empty in the plan."""
    nums = plan.get("numbers") or {}
    notes = []
    if not plan.get("stress_test"):
        notes.append("pre-mortem taken from the pitch's pre-mortem slide (an older plan)"
                     if _old_premortem(plan, nums) else "no pre-mortem in the pitch plan")
    if not _slide(plan, "catalysts").get("calendar"):
        notes.append("catalysts taken from the pitch's catalysts slide (an older plan)"
                     if _old_catalysts(plan, nums) else "no catalysts in the pitch plan")
    return notes


def _link(path, brain):
    """A Markdown link from Brain/thesis.md: an absolute path under the ticker folder becomes relative to Brain/."""
    if os.path.isabs(path):
        path = os.path.relpath(path, brain)
    elif not path.startswith(".."):
        path = os.path.join("..", path)
    path = path.replace(os.sep, "/")   # links in the brain use "/" on every platform (Windows' relpath gives "\")
    return f"[{os.path.basename(path)}](<{path}>)"


def _yes(x):
    return "yes" if x is True else "no" if x is False else "?"


def render(plan, n, kind, review_note=None, pitch_md=None, brain=None, review_plan=None):
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}, not {kind!r}")
    nums = plan.get("numbers") or {}
    price = nums.get("price") or {}
    L = [f"## v{n} {plan['as_of']} ({kind})",
         "### Call",
         f"Call: {_one_line(plan.get('call'))}",
         f"Action: {_fill(plan.get('action'), nums)}",
         f"Price: {price.get('shown') or price.get('value') or ''}".rstrip(),
         "### Levels",
         f"buy:{_level(nums, 'buy_price')}",
         f"no-brainer:{_level(nums, 'nobrainer_price')}",
         f"trim:{_level(nums, 'trim_price')}",
         "### Thesis points"]
    for i, p in enumerate(_slide(plan, "thesis").get("points") or [], 1):
        L.append(f"{i}. {_fill(p.get('head'), nums)}")
    status = [s for s in plan.get("thesis_status") or [] if isinstance(s, dict)]
    if status:
        # every point of the previous version once, as it was headed there: a dropped or replaced point leaves a trace
        L.append("### Since the last version")
        for s in status:
            st, rs = _one_line(s.get("status")), _one_line(s.get("review_status"))
            line = f"- v{n - 1} point {s.get('point')}, {_fill(s.get('head'), nums)} — {st}"
            line += f" (reviewer: {rs})" if rs else ""
            if s.get("reason") and (st != rs or st == "dropped" or st.startswith("replaced")):
                line += f": {_fill(s.get('reason'), nums)}"
            L.append(line)
    L.append("### Key drivers")
    drivers = [d for d in (review_plan or {}).get("key_drivers") or [] if isinstance(d, dict)]
    L += [f"- {_one_line(d.get('name'))} — base view holds: {_yes(d.get('base_view_holds'))}; "
          f"turning: {_yes(d.get('turning'))}" for d in drivers]
    L.append("- The evidence on each key driver: [drivers/](<drivers/>)")
    L.append("### Risks and tripwires")
    risks = _slide(plan, "risks")
    for r in risks.get("risks") or []:
        prob = r.get("prob")
        L.append(f"- Risk: {_fill(r.get('head'), nums)}"
                 + (f" (our probability {prob:.0%})" if isinstance(prob, (int, float)) else ""))
    L += [f"- Tripwire: {_fill(t, nums)}" for t in risks.get("tripwires") or []]
    L.append("### Pre-mortem")
    if plan.get("stress_test"):
        for x in plan["stress_test"]:
            prob = x.get("probability")
            L.append(f"- {_fill(x.get('what_kills_it'), nums)}"
                     + (f" (our probability {prob:.0%})" if isinstance(prob, (int, float)) else "")
                     + (f"; tell-tale: {_fill(x.get('tell_tale'), nums)}" if x.get("tell_tale") else ""))
    else:
        old = _old_premortem(plan, nums)
        L += (["- (from the pitch's pre-mortem slide: this plan predates the structured pre-mortem, so no "
               "probabilities or tell-tales)"] + old) if old else [NONE]
    L.append("### Catalysts")
    cal = _slide(plan, "catalysts").get("calendar")
    if cal:
        for c in cal:
            L.append(f"- {_one_line(c.get('date'))} {_fill(c.get('event'), nums)} (our estimate: up {_pct(c.get('up'))}, "
                     f"down {_pct(c.get('down'))})")
    else:
        old = _old_catalysts(plan, nums)
        L += (["- (from the pitch's catalysts slide: no per-catalyst estimates in this older plan)"] + old) if old \
            else [NONE]
    L.append("### Links")
    if review_note:
        L.append(f"- The review: {_link(review_note, brain or '')}")
    if pitch_md:
        L.append(f"- The pitch: {_link(os.path.join('Pitch', pitch_md), brain or '')}")
    else:
        L.append("- The pitch: [Pitch/](<../Pitch/>) (the Markdown copy of that date)")
    return "\n".join(L) + "\n"


def add_from_plan(brain, plan, kind, review_note=None, pitch_md=None, review_plan=None):
    """The next version from the plan; the same plan applied twice (a resumed run) adds nothing and returns the
    version it already made."""
    have = pages.versions(brain)
    if have and have[0]["text"].strip() == render(plan, have[0]["n"], kind, review_note, pitch_md, brain,
                                                  review_plan).strip():
        return have[0]["n"]
    n = (have[0]["n"] + 1) if have else 1
    return pages.add_version(brain, render(plan, n, kind, review_note, pitch_md, brain, review_plan))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["from-plan"])
    ap.add_argument("--brain", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--kind", required=True, choices=KINDS)
    ap.add_argument("--review-note")
    ap.add_argument("--pitch-md")
    ap.add_argument("--review-plan")
    a = ap.parse_args()
    with open(a.plan, encoding="utf-8") as f:
        plan = json.load(f)
    rp = None
    if a.review_plan:
        with open(a.review_plan, encoding="utf-8") as f:
            rp = json.load(f)
    n = add_from_plan(a.brain, plan, a.kind, a.review_note, a.pitch_md, rp)
    print(json.dumps({"version": n, "notes": plan_notes(plan)}))


if __name__ == "__main__":
    main()
