"""The non-print forecast roll's file handling (spec 5 step 5, U-10). The dry run itself is model-update step 6's
scripts, run from track-review's SKILL.md on a temp copy of the model; this only stages the plan and, after the
user's approval, puts the result in place under the house model-safety rules.

usage: python3 roll.py prepare --model M --mw <model dir>/_model_work/forecast --work W
       python3 roll.py finish --model M --built <dry-run laid.xlsx> --sha <shasum of M taken before the run> --mw MWF --work W
       python3 roll.py resumed --model M --work W
prepare: copies MWF/forecast_plan.json to W/forecast_plan.json (the planner revises this one) and
         W/forecast_plan.before.json, and MWF/forecast_headlines.md to W/headlines.before.md. Refuses (exit 1) when
         there is no forecast plan: /model-forecast has not run.
finish:  refuses (exit 1) while Excel holds the model (~$ lock) or when its shasum differs from --sha (the user saved
         it meanwhile: rerun the roll); else copies --built over the model, then W/forecast_plan.json and
         W/headlines.after.md (when present) into MWF, and writes W/finished.json (the model's sha after the write and
         the number of changes). Keeps no backup copy.
resumed: exit 0 with {"status": "done", ...the marker} when W/finished.json exists and the model's sha equals it (the
         roll was written; a resume marks the step done); exit 1 with "changed since" (written, then the model
         changed) or "none" (not written)."""
import argparse
import hashlib
import json
import os
import shutil
import sys


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def prepare(mw, work):
    plan = os.path.join(mw, "forecast_plan.json")
    if not os.path.isfile(plan):
        return f"no forecast plan at {plan}: run /model-forecast first (a roll revises its plan)"
    os.makedirs(work, exist_ok=True)
    shutil.copyfile(plan, os.path.join(work, "forecast_plan.json"))
    shutil.copyfile(plan, os.path.join(work, "forecast_plan.before.json"))
    head = os.path.join(mw, "forecast_headlines.md")
    if os.path.isfile(head):
        shutil.copyfile(head, os.path.join(work, "headlines.before.md"))
    else:
        with open(os.path.join(work, "headlines.before.md"), "w", encoding="utf-8") as f:
            f.write("No headline table from the last /model-forecast run.\n")
    return None


def finish(model, built, sha, mw, work):
    lock = os.path.join(os.path.dirname(model), "~$" + os.path.basename(model))
    if os.path.exists(lock):
        return f"{lock} exists: Excel has the model open. Ask the user to close it, then rerun finish"
    if _sha(model) != sha.split()[0]:
        return "the model changed since the roll started (the user saved it): nothing written; rerun the roll"
    if not os.path.isfile(built):
        return f"no built model at {built}"
    shutil.copyfile(built, model)
    shutil.copyfile(os.path.join(work, "forecast_plan.json"), os.path.join(mw, "forecast_plan.json"))
    after = os.path.join(work, "headlines.after.md")
    if os.path.isfile(after):
        shutil.copyfile(after, os.path.join(mw, "forecast_headlines.md"))
    n = 0
    ch = os.path.join(work, "changes.json")
    if os.path.isfile(ch):
        with open(ch, encoding="utf-8") as f:
            n = len(json.load(f) or [])
    with open(os.path.join(work, "finished.json"), "w", encoding="utf-8") as f:
        json.dump({"sha": _sha(model), "changes": n}, f)
    return None


def resumed(model, work):
    p = os.path.join(work, "finished.json")
    if not os.path.isfile(p):
        return {"status": "none"}
    with open(p, encoding="utf-8") as f:
        mark = json.load(f)
    return {**mark, "status": "done" if _sha(model) == mark.get("sha") else "changed since"}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["prepare", "finish", "resumed"])
    ap.add_argument("--model", required=True)
    ap.add_argument("--mw")
    ap.add_argument("--work", required=True)
    ap.add_argument("--built")
    ap.add_argument("--sha")
    a = ap.parse_args(argv)
    if a.cmd == "resumed":
        r = resumed(a.model, a.work)
        print(json.dumps(r))
        return 0 if r["status"] == "done" else 1
    if a.cmd == "prepare":
        err = prepare(a.mw, a.work) if a.mw else "prepare needs --mw"
    elif not (a.built and a.sha and a.mw):
        err = "finish needs --built, --sha and --mw"
    else:
        err = finish(a.model, a.built, a.sha, a.mw, a.work)
    print(json.dumps({"ok": err is None, "error": err}))
    return 1 if err else 0


if __name__ == "__main__":
    sys.exit(main())
