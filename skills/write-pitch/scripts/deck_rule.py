"""Build the decks this run? (U-12, 2026-11-30). Compares the plan with the latest thesis version in the brain.
  python3 deck_rule.py --brain BRAIN --plan pitch_plan.json [--deck]  -> {"build": bool, "why": str}
Decks are built on the first pitch, when the call changed, when the buy price moved more than 10%, or when the user
asks (--deck). Run it before Step 10b adds this run's version, so it compares with the previous decision. Read-only."""
import argparse
import json
import os
import re
import sys

MOVE = 0.10


def decide(prev, now, forced):
    if forced:
        return True, "asked for (--deck)"
    if not prev:
        return True, "no earlier thesis version"
    if prev["call"] != now["call"]:
        return True, f"the call changed ({prev['call']} -> {now['call']})"
    if prev.get("buy") and now.get("buy") and abs(now["buy"] / prev["buy"] - 1) > MOVE:
        return True, f"the buy price moved more than 10% ({prev['buy']} -> {now['buy']})"
    return False, "call and buy price unchanged (buy within 10%)"


def previous(brain):
    """{"call", "buy"} of the newest thesis version, or None before the first. lib/brain/thesis.py writes the call as
    the line "Call: <call>" and the buy level as a plain number."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", "lib", "brain"))
    import pages
    if not os.path.isfile(os.path.join(brain, "thesis.md")):
        return None
    v = pages.versions(brain)
    if not v:
        return None
    m = re.search(r"^Call: (\w+)", v[0]["text"], re.M)
    return {"call": m.group(1) if m else None, "buy": pages.latest_levels(brain)["buy"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brain", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--deck", action="store_true")
    a = ap.parse_args()
    with open(a.plan, encoding="utf-8") as f:
        plan = json.load(f)
    now = {"call": plan["call"], "buy": ((plan.get("numbers") or {}).get("buy_price") or {}).get("value")}
    build, why = decide(previous(a.brain), now, a.deck)
    print(json.dumps({"build": build, "why": why}))


if __name__ == "__main__":
    main()
