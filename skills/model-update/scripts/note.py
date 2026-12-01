"""The update note: what a print-night (or 10-Q) run did, written where the brain files it (R-909).

usage: python3 note.py --work QW --ticker T --quarter "Q3 26" --day YYYY-MM-DD --out-dir <research>/<T>/Model Updates
                       [--calls calls.json] [--tenq]
It reads what the run already wrote in QW (actual_vs_frozen.md, approval.md, changes.json; the 10-Q pass's
*_10q files are not summarised beyond the calls) and writes '<day> <T> <Q> update.md' (or '... update (10-Q).md').
Prints {"md": path}. Code only: it copies the run's own tables, so every number in it is one the run already checked."""
import argparse
import json
import os


def _read(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return f.read().strip()


def build(work, ticker, quarter, day, calls=None, tenq=False):
    title = f"# {ticker} {quarter} update{' (10-Q)' if tenq else ''}, {day}"
    out = [title, "",
           ("The 10-Q (or 10-K) pass: the filing's numbers replaced the orange placeholders and checked the release's."
            if tenq else "Print night: the quarter entered from the release, then the forecast roll."), ""]
    if not tenq:
        avf = _read(os.path.join(work, "actual_vs_frozen.md"))
        out += ["## The quarter against the frozen forecast", "", avf or "Not written this run.", ""]
        changes = _read(os.path.join(work, "changes.json"))
        approval = _read(os.path.join(work, "approval.md"))
        out += ["## Forecast roll", ""]
        if changes is not None and json.loads(changes) == []:
            out += ["No forecast assumption changed: the print left every assumption standing (the plan the user "
                    "approved before stays).", ""]
            if approval:
                out += [approval, ""]
        elif approval:
            out += ["The user approved these changes (was to now, each with its reason and anchor):", "", approval, ""]
        else:
            out += ["The roll did not run this time.", ""]
    out += ["## Judgment calls", ""]
    out += [f"- {c}" for c in (calls or [])] or ["- none recorded"]
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--ticker", required=True)
    ap.add_argument("--quarter", required=True)
    ap.add_argument("--day", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--calls")
    ap.add_argument("--tenq", action="store_true")
    a = ap.parse_args(argv)
    calls = json.load(open(a.calls, encoding="utf-8")) if a.calls else None
    os.makedirs(a.out_dir, exist_ok=True)
    path = os.path.join(a.out_dir, f"{a.day} {a.ticker} {a.quarter} update{' (10-Q)' if a.tenq else ''}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(build(a.work, a.ticker, a.quarter, a.day, calls, a.tenq))
    print(json.dumps({"md": path}))


if __name__ == "__main__":
    main()
