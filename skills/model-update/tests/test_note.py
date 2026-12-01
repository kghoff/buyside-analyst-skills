"""R-909: every judgment agent's output reaches the brain. A print-night roll is a judgment (forecast-planner revises
the assumptions the print contradicts, the user approves the was-to-now table), but its files live in the model's work
folder, which the brain never reads. note.py writes the update note into <research>/<T>/Model Updates/, where the
librarian files it: the quarter against the frozen forecast, every forecast change with its reason, and the calls."""
import json
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
NOTE = os.path.join(HERE, "..", "scripts", "note.py")


def run(*args):
    return subprocess.run([sys.executable, NOTE, *args], capture_output=True, text=True)


@pytest.fixture
def qw(tmp_path):
    w = tmp_path / "update" / "Q3 26"
    w.mkdir(parents=True)
    (w / "actual_vs_frozen.md").write_text("| Line | Frozen | Actual |\n|---|---|---|\n| Revenue | 1,200 | 1,210 |\n")
    (w / "approval.md").write_text("# Forecast roll\n\n| Assumption | Was | Now | Why |\n|---|---|---|---|\n"
                                   "| Gross margin 2027 | 64.0% | 63.5% | Ireland drag [call:178] |\n")
    (w / "changes.json").write_text(json.dumps([{"key": "gm_2027"}]))
    (tmp_path / "calls.json").write_text(json.dumps(["The call was not read: no transcript yet."]))
    return w, tmp_path


def test_the_note_carries_the_quarter_the_roll_and_the_calls_into_the_research_folder(qw):
    w, tmp = qw
    out = tmp / "R" / "XYZ" / "Model Updates"
    r = run("--work", str(w), "--ticker", "XYZ", "--quarter", "Q3 26", "--day", "2026-10-30",
            "--out-dir", str(out), "--calls", str(tmp / "calls.json"))
    assert r.returncode == 0, r.stderr
    path = json.loads(r.stdout)["md"]
    assert path == str(out / "2026-10-30 XYZ Q3 26 update.md")
    text = open(path).read()
    assert text.startswith("# XYZ Q3 26 update, 2026-10-30")
    assert "| Revenue | 1,200 | 1,210 |" in text                       # the quarter vs the frozen forecast
    assert "| Gross margin 2027 | 64.0% | 63.5% | Ireland drag [call:178] |" in text   # each change and its reason
    assert "The call was not read" in text


def test_a_roll_with_no_change_says_so_rather_than_leaving_the_section_out(qw):
    """A held forecast is a decision too: the brain must see that the print left every assumption standing."""
    w, tmp = qw
    (w / "changes.json").write_text("[]")
    os.remove(w / "approval.md")
    r = run("--work", str(w), "--ticker", "XYZ", "--quarter", "Q3 26", "--day", "2026-10-30", "--out-dir", str(tmp))
    text = open(json.loads(r.stdout)["md"]).read()
    assert "no forecast assumption changed" in text.lower()


def test_the_10q_rerun_has_its_own_note(qw):
    w, tmp = qw
    r = run("--work", str(w), "--ticker", "XYZ", "--quarter", "Q3 26", "--day", "2026-11-05", "--out-dir", str(tmp),
            "--tenq")
    path = json.loads(r.stdout)["md"]
    assert path.endswith("2026-11-05 XYZ Q3 26 update (10-Q).md")
