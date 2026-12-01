"""Lessons are the post-mortem's memory for the later portfolio-level review (PM-8): one tagged line each, the rules
written out (PM-9), only ever appended; the plate's Closed section tells anyone opening the brain the position is
over, and never touches the pitch analyst's conclusions."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "brain"))
import lessons  # noqa: E402
import pages  # noqa: E402

LESSON = {"kind": "stop", "decision": "entry", "rules": ["R-023"], "bucket": "mispriced catalyst",
          "driver": "gross margin", "stage": "validation", "text": "We kept the call through two misses.",
          "anchor": "Press Releases/_md/x.md:3"}


def expand(rid):
    return {"R-023": "Don't compound mistakes; thesis creep is a killer"}[rid]


def test_lesson_line_carries_every_tag_and_the_rule_written_out():
    line = lessons.line(LESSON, "2028-01-25", expand)
    assert line == ("- [2028-01-25] stop · decision: entry · rules: R-023 (Don't compound mistakes; thesis creep is a "
                    "killer) · bucket: mispriced catalyst · driver: gross margin · stage: validation · We kept the "
                    "call through two misses. [Press Releases/_md/x.md:3]")


def test_append_keeps_earlier_entries(tmp_path):
    b = pages.ensure(str(tmp_path / "T"), "T")
    lessons.append(b, [LESSON], "2028-01-25", expand)
    lessons.append(b, [dict(LESSON, kind="keep")], "2029-03-01", expand)
    t = open(os.path.join(b, "lessons.md")).read()
    assert t.startswith("# T Lessons\n\n## Timeline\n")
    assert t.index("[2028-01-25] stop") < t.index("[2029-03-01] keep")


def test_append_twice_with_the_same_day_adds_nothing(tmp_path):
    """A resumed run must not file the lessons twice."""
    b = pages.ensure(str(tmp_path / "T"), "T")
    lessons.append(b, [LESSON], "2028-01-25", expand)
    lessons.append(b, [LESSON], "2028-01-25", expand)
    assert open(os.path.join(b, "lessons.md")).read().count("[2028-01-25]") == 1


def test_closed_section_sits_on_top_and_leaves_conclusions_alone(tmp_path):
    b = pages.ensure(str(tmp_path / "T"), "T")
    p = os.path.join(b, "plate.md")
    open(p, "w").write("# T plate\n\n## Current conclusions\n- Call: LONG.\n\n## Links\n- x\n")
    lessons.closed_section(b, "2028-01-25", "**Verdict:** moral victory; process good.", ["[note](<../x.md>)"])
    lessons.closed_section(b, "2028-01-25", "**Verdict:** moral victory; process good.", ["[note](<../x.md>)"])
    t = open(p).read()
    assert t.count("## Closed") == 1
    assert t.index("## Closed") < t.index("## Current conclusions")
    assert "- Call: LONG.\n" in t and t.endswith("## Links\n- x\n")
