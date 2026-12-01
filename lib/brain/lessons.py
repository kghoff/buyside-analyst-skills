"""The post-mortem's brain writes (manual/brain.md): lessons.md entries and the plate's '## Closed' section. Code
only: the plan is checked by write-postmortem's pm_check.py before this runs, and lib/brain/check.py --writer
postmortem gates the result.
  python3 lib/brain/lessons.py append --brain B --plan postmortem_plan.json --day D --rules manual/rules.md
  python3 lib/brain/lessons.py closed --brain B --day D --verdict TEXT --link MD [--link MD ...]"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pages  # noqa: E402

HEAD = "## Closed"


def _one(x):
    return " ".join(str(x or "").split())


def line(lesson, day, expand):
    rules = ", ".join(f"{r} ({_one(expand(r))})" for r in lesson.get("rules") or []) or "none"
    return (f"- [{day}] {lesson['kind']} · decision: {_one(lesson['decision'])} · rules: {rules} · "
            f"bucket: {_one(lesson.get('bucket')) or 'none'} · driver: {_one(lesson.get('driver')) or 'none'} · "
            f"stage: {_one(lesson.get('stage')) or 'unknown'} · {_one(lesson['text'])} [{_one(lesson['anchor'])}]")


def append(brain, items, day, expand):
    p = os.path.join(brain, "lessons.md")
    if not os.path.exists(p):
        with open(p, "w", encoding="utf-8") as f:
            f.write(f"# {os.path.basename(os.path.dirname(os.path.abspath(brain)))} Lessons\n\n## Timeline\n")
    with open(p, encoding="utf-8") as f:
        have = f.read()
    new = [ln for ln in (line(x, day, expand) for x in items) if ln not in have]
    if new:
        with open(p, "a", encoding="utf-8") as f:
            f.write("".join(ln + "\n" for ln in new))
    return len(new)


def closed_section(brain, day, verdict, links):
    p = os.path.join(brain, "plate.md")
    with open(p, encoding="utf-8") as f:
        t = f.read()
    block = f"{HEAD}\nClosed {day}. {_one(verdict)}\n" + "".join(f"- {x}\n" for x in links) + "\n"
    if HEAD + "\n" in t:                       # replace this skill's own section (a rerun of the same round trip)
        start = t.index(HEAD + "\n")
        end = t.find("\n## ", start + len(HEAD))
        t = t[:start] + block + t[end + 1:]
    else:
        first = t.find("\n## ")
        t = t[:first + 1] + "\n" + block + t[first + 1:] if first >= 0 else t + "\n" + block
        t = re.sub(r"\n{3,}", "\n\n", t)
    with open(p, "w", encoding="utf-8") as f:
        f.write(t)


def _expander(rules_md):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(rules_md)), "..", "skills", "write-postmortem",
                                    "scripts"))
    import rules  # noqa: E402  (the skill's ledger reader; one copy, called with the ledger path)
    led = rules.load(rules_md)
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
        closed_section(a.brain, a.day, a.verdict, a.link)
        print(json.dumps({"ok": True}))


if __name__ == "__main__":
    main()
