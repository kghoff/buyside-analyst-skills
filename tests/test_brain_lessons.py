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


def test_a_rerun_on_another_day_or_a_reworded_rule_adds_nothing(tmp_path):
    """A lesson is the same lesson on a later day, and when rules.md is reworded: only a new lesson is new."""
    b = pages.ensure(str(tmp_path / "T"), "T")
    lessons.append(b, [LESSON], "2028-01-25", expand)
    assert lessons.append(b, [LESSON], "2028-02-10", expand) == 0
    assert lessons.append(b, [LESSON], "2028-02-10", lambda rid: "Reworded in a later edition (really)") == 0
    assert lessons.append(b, [LESSON, LESSON, dict(LESSON, kind="keep")], "2028-02-10", expand) == 1
    assert open(os.path.join(b, "lessons.md")).read().count("\n- [") == 2


def test_a_rule_whose_text_has_parentheses_is_written_and_stripped_whole(tmp_path):
    """R-002's real text holds '(r - g)'; the rules segment still ends at its own ' · bucket:'."""
    text = "Multiple ~ 1 / (r - g); a multiple is shorthand for a DCF"
    ln = lessons.line(dict(LESSON, rules=["R-002", "R-023"]), "2028-01-25",
                      lambda rid: text if rid == "R-002" else "Plain")
    assert lessons.key(ln[2:]) == ("stop \u00b7 decision: entry \u00b7 bucket: mispriced catalyst \u00b7 driver: gross "
                                   "margin \u00b7 stage: validation \u00b7 We kept the call through two misses. "
                                   "[Press Releases/_md/x.md:3]")


def test_closed_section_on_a_plate_with_no_other_section_is_idempotent(tmp_path):
    b = pages.ensure(str(tmp_path / "T"), "T")
    p = os.path.join(b, "plate.md")
    open(p, "w").write("# T plate\n")
    lessons.closed_section(b, "2028-01-25", "V.", [])
    once = open(p).read()
    lessons.closed_section(b, "2028-01-25", "V.", [])
    assert open(p).read() == once and once.count("# T plate") == 1


def test_closed_section_leaves_a_deeper_closed_heading_and_other_blank_lines_alone(tmp_path):
    """Only the plate's own '## Closed' is ours; a '### Closed' under another section, and the plate's own spacing,
    are the pitch analyst's."""
    b = pages.ensure(str(tmp_path / "T"), "T")
    p = os.path.join(b, "plate.md")
    body = "# T plate\n\n## Current conclusions\n### Closed\n- x\n\n\n\n- y\n\n## Links\n"
    open(p, "w").write(body)
    lessons.closed_section(b, "2028-01-25", "V.", [])
    t = open(p).read()
    assert "### Closed\n- x\n\n\n\n- y\n" in t and t.count("\n## Closed\n") == 1
    lessons.closed_section(b, "2028-02-01", "V2.", [])
    t2 = open(p).read()
    assert "Closed 2028-02-01" in t2 and "Closed 2028-01-25" not in t2 and t2.endswith("## Links\n")


def test_a_middle_dot_in_a_tag_value_cannot_break_the_rules_segment():
    """' · ' separates the tags; one inside a decision would end the rules segment early and leak the rule text."""
    d = dict(LESSON, decision="entry \u00b7 add", bucket="a \u00b7 b")
    ln = lessons.line(d, "2028-01-25", lambda r: "Cut at 15%")
    assert "15%" not in lessons.RULES_SEG.sub(r"\1", ln[2:])


def test_closed_section_on_a_plate_that_starts_at_a_heading_has_no_double_blank(tmp_path):
    b = pages.ensure(str(tmp_path / "T"), "T")
    p = os.path.join(b, "plate.md")
    open(p, "w").write("## Current conclusions\n- x\n")
    lessons.closed_section(b, "2028-01-25", "V.", [])
    t = open(p).read()
    assert t.startswith("## Closed\n") and "\n\n\n" not in t


def test_closed_verdict_writes_rules_out_when_given_the_ledger(tmp_path):
    """The plate is read by the user, who never reads a bare R-###: the Closed verdict gets the rule's words, as the
    lessons do."""
    import subprocess
    b = pages.ensure(str(tmp_path / "T"), "T")
    rules_md = os.path.join(os.path.dirname(__file__), "..", "manual", "rules.md")
    led = lessons._ledger(rules_md)
    rid = next(r for r in led if r != "R-909")
    r = subprocess.run([sys.executable, lessons.__file__, "closed", "--brain", b, "--day", "2028-01-25", "--verdict",
                        f"Earned (R-909, {rid}).", "--rules", rules_md], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    t = open(os.path.join(b, "plate.md")).read()
    assert f"{rid} ({led[rid]['rule']})" in t
