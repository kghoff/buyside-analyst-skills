"""The post-mortem's step log (spec 8): a stopped /write-postmortem resumes where it left off, never redoing an
agent round or filing lessons twice.

usage: python3 state.py next --work W --day D
       python3 state.py done --work W --day D --step S [--facts JSON]
       python3 state.py stop --work W --day D --step S --why TEXT
       python3 state.py undo --work W --day D --step S
The log is <W>/<D>/state.json: {"day", "steps": {step: facts}, "stops": [{"step", "why", "at"}]}. `next` prints
{"next": <the first step not done, or null>, "done": {...}, "stops": [...]}. Steps are done in order only.
`undo` takes a step and every later one off the log, so `next` returns to it: a render the brain check refused sends
the plan back to the analyst (its lessons failed the gate), and the challenge then runs on the revised plan."""
import argparse
import datetime as dt
import json
import os
import sys

STEPS = ["preflight", "catchup", "evidence", "questions", "web", "plan", "challenge", "render"]


def _path(work, day):
    return os.path.join(work, day, "state.json")


def load(work, day):
    p = _path(work, day)
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            s = json.load(f)
    else:
        s = {"day": day, "steps": {}, "stops": []}
    s["_path"] = p
    return s


def _save(s):
    os.makedirs(os.path.dirname(s["_path"]), exist_ok=True)
    tmp = s["_path"] + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({k: v for k, v in s.items() if k != "_path"}, f, indent=1)
    os.replace(tmp, s["_path"])


def next_step(s):
    return next((x for x in STEPS if x not in s["steps"]), None)


def done(s, step, facts=None):
    if step not in STEPS:
        raise ValueError(f"unknown step {step!r}; steps are {STEPS}")
    want = next_step(s)
    if step != want and step not in s["steps"]:
        raise ValueError(f"step {step!r} cannot be done before {want!r}")
    s["steps"][step] = facts or {}
    _save(s)


def stopped(s, step, why):
    if step not in STEPS:
        raise ValueError(f"unknown step {step!r}; steps are {STEPS}")
    s["stops"].append({"step": step, "why": why, "at": dt.datetime.now().isoformat(timespec="seconds")})
    _save(s)


def undo(s, step):
    if step not in STEPS:
        raise ValueError(f"unknown step {step!r}; steps are {STEPS}")
    for x in STEPS[STEPS.index(step):]:
        s["steps"].pop(x, None)
    _save(s)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["next", "done", "stop", "undo"])
    ap.add_argument("--work", required=True)
    ap.add_argument("--day", required=True)
    ap.add_argument("--step")
    ap.add_argument("--facts")
    ap.add_argument("--why")
    a = ap.parse_args(argv)
    s = load(a.work, a.day)
    try:
        if a.cmd == "done":
            done(s, a.step, json.loads(a.facts) if a.facts else {})
        elif a.cmd == "stop":
            stopped(s, a.step, a.why or "")
        elif a.cmd == "undo":
            undo(s, a.step)
    except (ValueError, json.JSONDecodeError) as e:
        print(json.dumps({"error": str(e)}))
        return 1
    print(json.dumps({"next": next_step(s), "done": s["steps"], "stops": s["stops"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
