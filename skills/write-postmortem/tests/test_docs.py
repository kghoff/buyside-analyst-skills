"""SKILL.md is what Claude follows: it must fill every placeholder each prompt uses, never write the model, and gate
every agent round with pm_check, or the post-mortem's honesty rests on the agent alone."""
import os
import re

import state

HERE = os.path.dirname(__file__)
SKILL = open(os.path.join(HERE, "..", "SKILL.md")).read()
NOTES = open(os.path.join(HERE, "..", "NOTES.md")).read()


def test_every_prompt_placeholder_is_filled_by_the_skill():
    """A placeholder the skill never fills reaches the agent as literal text: it reads a path that does not exist."""
    for f in ("analyst_prompt.md", "challenger_prompt.md", "web_prompt.md"):
        for p in set(re.findall(r"\{([A-Z_]+)\}", open(os.path.join(HERE, "..", "references", f)).read())):
            assert f"`{{{p}}}`" in SKILL, f"{f}: {{{p}}} is not in SKILL.md's placeholder tables"


def test_no_workbook_writer_is_called():
    """The post-mortem judges the past from files; it never writes the user's model (house rule)."""
    for bad in ("finish", "safe_save", "openpyxl", "build.py", "move_rows.py"):
        assert bad not in SKILL, bad


def test_every_agent_round_is_checked():
    """The plan is checked after pass 2 and again after the challenge; the brain write is gated by the brain's own
    check for the postmortem writer, or a lesson could land unanchored."""
    assert SKILL.count("pm_check.py") >= 2 and "check.py" in SKILL and "--writer postmortem" in SKILL
    assert '--challenge "$W/challenge.md"' in SKILL


def test_the_steps_are_the_step_logs_steps_in_order():
    """A step SKILL.md names but state.py does not know could never be marked done, so a resume would loop."""
    heads = re.findall(r"^## Step \d+: \*\*(\w+)\*\*", SKILL, re.M)
    assert heads == state.STEPS, heads
    for s in re.findall(r"state\.py\"? (?:done|stop)[^`]*?--step (\w+)", SKILL):
        assert s in state.STEPS, s


def test_the_challenger_is_a_fresh_instance():
    """PM-3: a challenger that is the analyst continued is anchored on its own plan and attacks nothing."""
    ch = SKILL[SKILL.index("## Step 7: **challenge**"):SKILL.index("## Step 8")]
    assert "new" in ch and "postmortem-analyst" in ch and "never SendMessage the analyst" in ch


def test_the_manual_resolves_through_symlinks():
    assert "pwd -P)/../../manual" in SKILL and "`{MANUAL}`" in SKILL and "$MANUAL" in SKILL


def test_render_order_note_then_gated_brain_write():
    """The note is written in the work folder; the brain is snapshotted (reused on a resume) before lessons.py writes;
    the lessons are checked before the plate's ## Closed section is written, which is checked again; only then does the
    note move into the swept Post-mortems/ folder and the run log, dated by the run's DAY so a resumed render on a
    later day still finds its own log line."""
    r = SKILL[SKILL.index("## Step 8: **render**"):SKILL.index("## Report")]
    order = ['--out-dir "$W/note"', '[ -d "$W/snap" ] ||', 'lessons.py" append', "--writer postmortem",
             'lessons.py" closed', "--writer postmortem", 'mv "$W/note/', 'pages.py" log', 'rm -rf "${W:?}/snap"', "open "]
    pos, at = [], 0
    for x in order:
        at = r.index(x, at)
        pos.append(at)
        at += 1
    assert pos == sorted(pos), order
    assert '--kind postmortem --title "$DAY $KIND $START to $END: <verdict.overall>" --day $DAY' in r


def test_a_refused_render_restores_the_brain_and_sends_the_plan_back():
    """A refused lesson is the analyst's to fix: retrying render alone would fail the same way. The brain is put back
    (the plate copied back as a safety net, since restore keeps the plate outside ## Links), nothing lands in the
    swept folder, and the step log returns to plan."""
    r = SKILL[SKILL.index("**Refused**"):SKILL.index("## Report")]
    assert 'pages.py" restore' in r and 'cp -p "$W/snap/plate.md"' in r
    assert "--step render" in r and 'undo --work "$PW" --day $DAY --step plan' in r
    assert "Nothing is deleted in `$PM`" in r and "PLAN REVISED" in r


def test_the_report_writes_rules_out_and_names_the_yardstick():
    """PM-9: the user reads a rule's words, never a bare id; the outcome yardstick is the analyst's call to hear."""
    rep = SKILL[SKILL.index("## Report"):]
    assert "rules.py" in rep and "never a bare" in rep and "yardstick" in rep


def test_the_digest_is_track_reviews_read_only_copy():
    """The model is read from a recalculated copy deleted at once (house rule); no model is said, not hidden."""
    assert "lo.recalc" in SKILL and "digest.py" in SKILL and 'rm -rf "${W:?}/values"' in SKILL
    assert "`none`" in SKILL


def test_notes_say_why():
    for x in ("PM-1", "PM-12", "P-1", "P-7", "hindsight", "fresh", "weekly", "evidence:", "verdict line"):
        assert x in NOTES, x


def test_removals_cannot_expand_to_the_root():
    """Claude Code blocks `rm -rf "$W/snap"` (an empty W would delete /snap): every removal that starts with a
    variable uses the "${VAR:?}/..." form, which stops instead."""
    assert not re.findall(r'rm -rf \$|rm -rf "\$(?!\{\w+:\?)', SKILL)
    assert 'rm -rf "${W:?}/snap"' in SKILL
