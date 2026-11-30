"""U-12 (2026-11-30): a review reruns the pitch agent every time but rebuilds the decks only when something material
changed, so Pitch/ holds decks that mark real changes in the view."""
import json
import pathlib
import subprocess
import sys

import deck_rule as dr

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib" / "brain"))
import pages  # noqa: E402
import thesis  # noqa: E402

DR = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "deck_rule.py"
V1 = {"call": "Watch", "buy": 62.84}


def test_first_pitch_always_builds():
    assert dr.decide(None, {"call": "Watch", "buy": 62.84}, forced=False) == (True, "no earlier thesis version")


def test_changed_call_builds():
    assert dr.decide(V1, {"call": "Long", "buy": 62.84}, forced=False)[0]


def test_buy_price_moved_more_than_ten_percent_builds():
    assert dr.decide(V1, {"call": "Watch", "buy": 55.0}, forced=False)[0]
    assert not dr.decide(V1, {"call": "Watch", "buy": 60.0}, forced=False)[0]


def test_forced_builds_and_unchanged_does_not():
    assert dr.decide(V1, dict(V1), forced=True) == (True, "asked for (--deck)")
    assert dr.decide(V1, dict(V1), forced=False) == (False, "call and buy price unchanged (buy within 10%)")


def plan(call, buy):
    return {"ticker": "XYZ", "as_of": "2026-11-19", "call": call, "action": "Buy",
            "numbers": {"price": {"value": 72.4, "shown": "$72.40", "anchor": "Valuation!C5"},
                        "buy_price": {"value": buy, "shown": f"${buy:.2f}", "anchor": "calc: target_3y/1.2^3"}}}


def run(tmp, brain, p, *extra):
    f = tmp / "pitch_plan.json"
    f.write_text(json.dumps(p))
    out = subprocess.run([sys.executable, "-I", str(DR), "--brain", brain, "--plan", str(f), *extra],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


# why: the rule compares this run's plan with the last thesis version as code rendered it (its "Call:" line and its
# plain-number buy level), so the two scripts must keep reading and writing the same shape; and the version this run
# adds (Step 10b) comes after the rule, so the rule always sees the previous decision
def test_cli_reads_the_last_thesis_version(tmp_path):
    brain = str(tmp_path / "XYZ" / "Brain")
    assert run(tmp_path, brain, plan("Watch", 62.84)) == {"build": True, "why": "no earlier thesis version"}     # no brain yet
    pages.ensure(str(tmp_path / "XYZ"), "XYZ")
    assert run(tmp_path, brain, plan("Watch", 62.84))["why"] == "no earlier thesis version"                     # no version yet
    thesis.add_from_plan(brain, plan("Watch", 62.84), kind="pitch")
    assert run(tmp_path, brain, plan("Watch", 64.0)) == {"build": False,
                                                         "why": "call and buy price unchanged (buy within 10%)"}
    assert run(tmp_path, brain, plan("Long", 64.0))["build"]
    assert run(tmp_path, brain, plan("Watch", 64.0), "--deck") == {"build": True, "why": "asked for (--deck)"}
