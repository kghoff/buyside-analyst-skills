"""The post-mortem's brain writes (manual/brain.md): lessons.md entries and the plate's '## Closed' section. Code
only: the plan is checked by write-postmortem's pm_check.py before this runs, and lib/brain/check.py --writer
postmortem gates the result.
  python3 lib/brain/lessons.py append --brain B --plan postmortem_plan.json --day D --rules manual/rules.md
  python3 lib/brain/lessons.py closed --brain B --day D --verdict TEXT [--rules manual/rules.md] --link MD [--link MD ...]"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pages  # noqa: E402

HEAD = "## Closed"
CLOSED = re.compile(r"^## Closed$", re.M)
H2 = re.compile(r"^## ", re.M)
# A lesson line's tags up to its rules, then the rules segment (the book's words, written out) up to bucket:. The rule
# text may hold parentheses, so each rule's text runs to the ')' that is followed by ', R-###' or ' · bucket:'.
RULES_SEG = re.compile(r"^(\[\d{4}-\d{2}-\d{2}\] \w+ \u00b7 decision: [^\u00b7]*\u00b7 )"
                       r"rules: (?:none|R-\d{3} \(.*?\)(?:, R-\d{3} \(.*?\))*) \u00b7 (?=bucket:)")
DATE = re.compile(r"^\[\d{4}-\d{2}-\d{2}\] ")


def _one(x):
    return " ".join(str(x or "").split())


def _tag(x):
    """A tag value never holds the ' · ' separator (it would break the rules segment and the dedupe key)."""
    return _one(x).replace("\u00b7", "-")


def line(lesson, day, expand):
    rules = ", ".join(f"{r} ({_one(expand(r))})" for r in lesson.get("rules") or []) or "none"
    return (f"- [{day}] {lesson['kind']} · decision: {_tag(lesson['decision'])} · rules: {rules} · "
            f"bucket: {_tag(lesson.get('bucket')) or 'none'} · driver: {_tag(lesson.get('driver')) or 'none'} · "
            f"stage: {_tag(lesson.get('stage')) or 'unknown'} · {_one(lesson['text'])} [{_one(lesson['anchor'])}]")


def key(bullet):
    """A lesson's identity: its line without the day filed and without the rules written out (a rerun on another day,
    or a reworded rules.md, is the same lesson)."""
    return DATE.sub("", RULES_SEG.sub(r"\1", bullet.strip()))


def append(brain, items, day, expand):
    p = os.path.join(brain, "lessons.md")
    if not os.path.exists(p):
        with open(p, "w", encoding="utf-8") as f:
            f.write(f"# {os.path.basename(os.path.dirname(os.path.abspath(brain)))} Lessons\n\n## Timeline\n")
    with open(p, encoding="utf-8") as f:
        have = {key(ln[2:]) for ln in f.read().splitlines() if ln.startswith("- ")}
    new = []
    for ln in (line(x, day, expand) for x in items):
        if key(ln[2:]) not in have:
            have.add(key(ln[2:]))
            new.append(ln)
    if new:
        with open(p, "a", encoding="utf-8") as f:
            f.write("".join(ln + "\n" for ln in new))
    return len(new)


def closed_section(brain, day, verdict, links):
    """Write (or replace, on a rerun) the plate's own '## Closed' section above the first other section. Only the
    blank lines around the block are touched; the rest of the plate is left as it was."""
    p = os.path.join(brain, "plate.md")
    with open(p, encoding="utf-8") as f:
        t = f.read()
    core = f"{HEAD}\nClosed {day}. {_one(verdict)}\n" + "".join(f"- {x}\n" for x in links)
    m = CLOSED.search(t)
    if m:
        nxt = H2.search(t, m.end())
        end = nxt.start() if nxt else len(t)
        t = t[:m.start()] + core + ("\n" + t[end:] if nxt else "")
    else:
        first = H2.search(t)
        if first:
            pre = t[:first.start()].rstrip("\n")
            t = (pre + "\n\n" if pre else "") + core + "\n" + t[first.start():]
        else:
            t = t.rstrip("\n") + "\n\n" + core
    with open(p, "w", encoding="utf-8") as f:
        f.write(t)


def _ledger(rules_md):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(rules_md)), "..", "skills", "write-postmortem",
                                    "scripts"))
    import rules  # noqa: E402  (the skill's ledger reader; one copy, called with the ledger path)
    return rules.load(rules_md)


def _expander(rules_md):
    led = _ledger(rules_md)
    return lambda rid: led[rid]["rule"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["append", "closed"])
    ap.add_argument("--brain", required=True)
    ap.add_argument("--day", required=True)
    ap.add_argument("--plan")
    ap.add_argument("--rules")
    ap.add_argument("--verdict")
    ap.add_argument("--link", action="append", default=[])
    a = ap.parse_args()
    if a.cmd == "append":
        with open(a.plan, encoding="utf-8") as f:
            plan = json.load(f)
        print(json.dumps({"added": append(a.brain, plan.get("lessons") or [], a.day, _expander(a.rules))}))
    else:
        verdict = a.verdict
        if a.rules:     # the plate is read by the user: rule ids are written out, as in append
            led = _ledger(a.rules)
            import rules  # noqa: E402  (on the path after _ledger)
            verdict = rules.expand_text(_one(verdict), led)
        closed_section(a.brain, a.day, verdict, a.link)
        print(json.dumps({"ok": True}))


if __name__ == "__main__":
    main()
