"""The review's step log (spec 5): a stopped /track-review resumes where it left off, never redoing a model write or
skipping a gate.

usage: python3 state.py next --work W --day D
       python3 state.py done --work W --day D --step S [--facts JSON]
       python3 state.py stop --work W --day D --step S --why TEXT
The log is <W>/<D>/state.json: {"day", "steps": {step: facts}, "stops": [{"step", "why", "at"}]}. `next` prints
{"next": <the first step not done, or null>, "done": {...}, "stops": [...]}. Steps are done in order only."""
import argparse
import datetime as dt
import json
import os
import sys

STEPS = ["monitor", "lint", "prints", "street", "review", "roll", "valuation", "pitch", "note"]


def _path(work, day):
    return os.path.join(work, day, "state.json")


def load(work, day):
    p = _path(work, day)
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            s = json.load(f)
    else:
        s = {"day": day, "steps": {}, "stops": []}
    if "brain" in s["steps"]:            # a log from before the brain step became monitor + lint (both were done)
        facts = s["steps"].pop("brain")
        s["steps"] = {"monitor": facts, "lint": {}, **s["steps"]}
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


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["next", "done", "stop"])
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
    except (ValueError, json.JSONDecodeError) as e:
        print(json.dumps({"error": str(e)}))
        return 1
    print(json.dumps({"next": next_step(s), "done": s["steps"], "stops": s["stops"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
