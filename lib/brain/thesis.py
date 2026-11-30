"""A thesis version rendered from the pitch plan (manual/brain.md section 6). No agent writes thesis.md by hand: the
pitch analyst writes pitch_plan.json and code turns it into the version (P-3). Stdlib only:
  python3 lib/brain/thesis.py from-plan --brain B --plan pitch_plan.json --kind pitch|review
                                        [--review-note PATH] [--pitch-md NAME]
Prints {"version": n}. --review-note is the /track-review note this version answers; --pitch-md the pitch's Markdown
copy in Pitch/ (its file name). Both become links relative to Brain/."""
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
    n = nums.get(key)
    v = n.get("value") if isinstance(n, dict) else None
    return "" if v is None or isinstance(v, bool) else f" {v}"


def _pct(x):
    return f"{x:+.0%}" if isinstance(x, (int, float)) and not isinstance(x, bool) else "?"


def _slide(plan, kind):
    return next((s for s in plan.get("slides") or [] if isinstance(s, dict) and s.get("type") == kind), {})


def _link(path, brain):
    """A Markdown link from Brain/thesis.md: an absolute path under the ticker folder becomes relative to Brain/."""
    if os.path.isabs(path):
        path = os.path.relpath(path, brain)
    elif not path.startswith(".."):
        path = os.path.join("..", path)
    return f"[{os.path.basename(path)}](<{path}>)"


def render(plan, n, kind, review_note=None, pitch_md=None, brain=None):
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
    status = {s.get("point"): s for s in plan.get("thesis_status") or [] if isinstance(s, dict)}
    for i, p in enumerate(_slide(plan, "thesis").get("points") or [], 1):
        line = f"{i}. {_fill(p.get('head'), nums)}"
        s = status.get(i)
        if s:
            line += f" — {s.get('status')}"
            if s.get("review_status") and s.get("review_status") != s.get("status"):
                line += f" (reviewer: {s['review_status']}): {_fill(s.get('reason'), nums)}"
        L.append(line)
    L.append("### Key drivers")
    drivers = [d for d in plan.get("key_drivers_status") or [] if isinstance(d, dict)]
    L += [f"- {_one_line(d.get('name'))} — {_one_line(d.get('status'))}"
          + (f": {_fill(d.get('note'), nums)}" if d.get("note") else "") for d in drivers]
    L.append("- The evidence on each key driver: [drivers/](<drivers/>)")
    L.append("### Risks and tripwires")
    risks = _slide(plan, "risks")
    for r in risks.get("risks") or []:
        prob = r.get("prob")
        L.append(f"- Risk: {_fill(r.get('head'), nums)}"
                 + (f" (our probability {prob:.0%})" if isinstance(prob, (int, float)) else ""))
    L += [f"- Tripwire: {_fill(t, nums)}" for t in risks.get("tripwires") or []]
    L.append("### Pre-mortem")
    for x in plan.get("stress_test") or []:
        prob = x.get("probability")
        L.append(f"- {_fill(x.get('what_kills_it'), nums)}"
                 + (f" (our probability {prob:.0%})" if isinstance(prob, (int, float)) else "")
                 + (f"; tell-tale: {_fill(x.get('tell_tale'), nums)}" if x.get("tell_tale") else ""))
    L.append("### Catalysts")
    for c in _slide(plan, "catalysts").get("calendar") or []:
        L.append(f"- {_one_line(c.get('date'))} {_fill(c.get('event'), nums)} (our estimate: up {_pct(c.get('up'))}, "
                 f"down {_pct(c.get('down'))})")
    L.append("### Links")
    if review_note:
        L.append(f"- The review: {_link(review_note, brain or '')}")
    if pitch_md:
        L.append(f"- The pitch: {_link(os.path.join('Pitch', pitch_md), brain or '')}")
    else:
        L.append("- The pitch: [Pitch/](<../Pitch/>) (the Markdown copy of that date)")
    return "\n".join(L) + "\n"


def add_from_plan(brain, plan, kind, review_note=None, pitch_md=None):
    """The next version from the plan; the same plan applied twice (a resumed run) adds nothing and returns the
    version it already made."""
    have = pages.versions(brain)
    if have and have[0]["text"].strip() == render(plan, have[0]["n"], kind, review_note, pitch_md, brain).strip():
        return have[0]["n"]
    n = (have[0]["n"] + 1) if have else 1
    return pages.add_version(brain, render(plan, n, kind, review_note, pitch_md, brain))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["from-plan"])
    ap.add_argument("--brain", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--kind", required=True, choices=KINDS)
    ap.add_argument("--review-note")
    ap.add_argument("--pitch-md")
    a = ap.parse_args()
    with open(a.plan, encoding="utf-8") as f:
        plan = json.load(f)
    print(json.dumps({"version": add_from_plan(a.brain, plan, a.kind, a.review_note, a.pitch_md)}))


if __name__ == "__main__":
    main()
