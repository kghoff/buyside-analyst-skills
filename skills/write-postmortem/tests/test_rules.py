"""The user reads rules written out, never bare ids (PM-9); the text must be the ledger's own, so a rule changed in
rules.md reads changed in the next note."""
import json
import os
import re
import subprocess
import sys

import rules

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
LEDGER = os.path.join(REPO, "manual", "rules.md")


def test_every_ledger_row_loads_with_its_text_and_section():
    led = rules.load(LEDGER)
    assert led["R-256"]["rule"].startswith("Post-mortem every loss")
    assert led["R-256"]["section"] == "Thesis › The Post-Mortem"
    ids = re.findall(r"^\| (R-\d{3}) \|", open(LEDGER, encoding="utf-8").read(), re.M)
    assert set(ids) == set(led)


def test_expand_writes_out_every_id_in_a_text():
    led = rules.load(LEDGER)
    out = rules.expand_text("See R-256 and R-023.", led)
    assert "R-256 (" + led["R-256"]["rule"] + ")" in out and "R-023 (" + led["R-023"]["rule"] + ")" in out


def test_an_id_already_written_out_is_not_expanded_twice():
    led = rules.load(LEDGER)
    once = rules.expand_text("See R-256.", led)
    assert rules.expand_text(once, led) == once


def test_unknown_id_is_left_and_reported():
    led = rules.load(LEDGER)
    assert rules.unknown(["R-256", "R-999"], led) == ["R-999"]
    assert rules.expand_text("R-999", led) == "R-999"


def test_lessons_cli_writes_the_rules_out_through_this_module(tmp_path):
    """lib/brain/lessons.py's CLI imports this module by the ledger's path: the brain's lessons.md must carry the
    book's words for every rule id, end to end."""
    b = tmp_path / "T" / "Brain"
    b.mkdir(parents=True)
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"lessons": [{"kind": "stop", "decision": "t1", "rules": ["R-023"], "bucket": "x",
                                             "driver": "y", "stage": "validation", "text": "Sold late.",
                                             "anchor": "Press Releases/_md/a.md:1"}]}))
    r = subprocess.run([sys.executable, os.path.join(REPO, "lib", "brain", "lessons.py"), "append", "--brain", str(b),
                        "--plan", str(plan), "--day", "2028-01-25", "--rules", LEDGER],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == {"added": 1}
    led = rules.load(LEDGER)
    assert f"R-023 ({led['R-023']['rule']})" in (b / "lessons.md").read_text()
