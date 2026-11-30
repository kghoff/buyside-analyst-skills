# Copied from skills/model-summary/scripts/copyover.py (shared helper; keep in sync).
"""(Changes: model-momentum messages; it promotes momentum.json.next and history.json.next, the run's result and the
Momentum tab's run history.) Copy the verified build over the user's model only if the model is unchanged since the
build started (its shasum) and Excel does not have it open; then promote momentum.json.next (what model-short and
write-pitch read: never a run that is not on the tab) and history.json.next. No backup copy is kept.

usage: python3 copyover.py --model M --built W/out.xlsx --sha SHA256 --work W"""
import argparse
import hashlib
import os
import shutil


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def run(model, built, sha, work):
    lock = os.path.join(os.path.dirname(model), "~$" + os.path.basename(model))
    if os.path.exists(lock):
        raise SystemExit("model-momentum: Excel has the model open. Close it, then rerun this step.")
    if sha256(model) != sha:
        raise SystemExit("model-momentum: the model changed since the build started (it was saved). Nothing was "
                         "copied; rerun /model-momentum.")
    shutil.copyfile(built, model)
    for name in ("momentum.json", "history.json"):
        nxt = os.path.join(work, name + ".next")
        if os.path.exists(nxt):
            os.replace(nxt, os.path.join(work, name))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for k in ("--model", "--built", "--sha", "--work"):
        ap.add_argument(k, required=True)
    a = ap.parse_args()
    run(a.model, a.built, a.sha, a.work)
    print("copied")


if __name__ == "__main__":
    main()
