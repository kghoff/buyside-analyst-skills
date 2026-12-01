"""The final review's findings, kept as tests: each one is a way the post-mortem could mislead the user or the brain
without any other check noticing."""
import copy
import os
import subprocess
import sys

import evidence as ev
import note
import pm_check
import rules
from test_evidence import ROUND_TRIP, ROWS, _ticker
from test_pm_check import case  # noqa: F401  (the fixture)

HERE = os.path.dirname(__file__)
LIBB = os.path.abspath(os.path.join(HERE, "..", "..", "..", "lib", "brain"))
LEDGER = os.path.abspath(os.path.join(HERE, "..", "..", "..", "manual", "rules.md"))
sys.path.append(LIBB)
import pages  # noqa: E402
import sweep  # noqa: E402

SKILL = open(os.path.join(HERE, "..", "SKILL.md")).read()


def test_three_rs_null_is_said(tmp_path):
    """Fail loud: with no consensus EPS on the monitor rows the three R's are null, and the pack's caveats (which the
    note prints) must say they were not measured, never describe a start point for numbers that do not exist."""
    rows = [dict(r, eps_fy1="", eps_fy2="") for r in ROWS]
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed", rows=rows)
    e = ev.build(td, "2028-01-25", events_path="")
    assert e["three_rs"] is None
    said = [c for c in e["caveats"] if "three r" in c.lower()]
    assert any("not measured" in c for c in said), said
    assert not any(c.startswith("The three R's start at") for c in said)


def _release_quote(case):
    td, e, plan = case
    s = f"{abs(e['attribution']['time']['market']):.1%}"
    rel = "Press Releases/_md/2027 Q4 T release 2027-01-03.md"
    with open(os.path.join(td, rel), "a") as f:
        f.write(f"Revenue grew {s} in the quarter.\n")
    return td, e, copy.deepcopy(plan), s, rel


def test_a_release_number_equal_to_a_pack_figure_is_the_sources(case):
    """A number printed on the item's own cited line is the source's, not a retyped pack figure. Refusing it would tell
    the analyst to write {attribution...} in place of the release's own number, or stop the plan after two rounds."""
    td, e, p, s, rel = _release_quote(case)
    p["key_drivers"] = [{"name": "Revenue", "base_view": "grows", "what_happened": f"grew {s}",
                         "evidence": [{"text": f"Revenue grew {s}", "anchor": f"{rel}:2"}]}]
    assert not any("typed in the plan" in x for x in pm_check.check(p, e, td))


def test_the_same_number_without_its_own_file_anchor_is_still_refused(case):
    """The pass is per item: a pack figure typed where no cited line prints it (a judgment call, or an item anchored
    only to evidence: or a calc) is still a retyped figure, which could drift from what the note prints."""
    td, e, p, s, rel = _release_quote(case)
    p["judgment_calls"] = list(p.get("judgment_calls") or []) + [f"the market gave us {s}"]
    assert any("typed in the plan" in x for x in pm_check.check(p, e, td))
    p = copy.deepcopy(case[2])
    p["key_drivers"] = [{"name": "Revenue", "base_view": "grows", "what_happened": f"grew {s}",
                         "evidence": [{"text": "the pack", "anchor": "evidence:attribution.time.market"}]}]
    assert any("typed in the plan" in x for x in pm_check.check(p, e, td))


def test_a_note_the_brain_refused_is_never_swept(tmp_path):
    """Post-mortems/ is swept into the brain. The note is written in the run's work folder and moved into
    Post-mortems/ only after the brain check passes, so a refused note cannot be filed by the next ingest."""
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed")
    e = ev.build(td, "2028-01-25", events_path="")
    plan = {"verdict": {"line": "x", "overall": "bad luck", "top_lessons": []},
            "four_outcomes": {"business": "right", "stock": "wrong"}}
    out = os.path.join(td, "Post-mortems", "_work", "2028-01-25", "note")   # SKILL.md's --out-dir "$W/note"
    md = note.write(plan, e, "T", "2028-01-25", out, rules.load(LEDGER))
    assert os.path.relpath(md, td) not in [s["path"] for s in sweep.new_sources(td)]
    assert '--out-dir "$W/note"' in SKILL


def test_the_log_line_carries_the_run_day_so_a_resume_finds_it(tmp_path):
    """A render resumed on a later day checks last-log against its DAY before logging; a line dated today instead
    would not match, and the post-mortem would be logged twice."""
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed")
    b = os.path.join(td, "Brain")
    day = "2027-06-01"
    subprocess.run([sys.executable, os.path.join(LIBB, "pages.py"), "log", "--brain", b, "--kind", "postmortem",
                    "--title", f"{day} position x", "--day", day], check=True, capture_output=True)
    assert pages.last_log(b, ("postmortem",)) == day
    assert "--kind postmortem" in SKILL and "--day $DAY" in SKILL
