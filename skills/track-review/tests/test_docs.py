"""SKILL.md is what Claude follows: a step it does not name is a step that never runs. The review must resume from its
log, stop on a re-segment, run the reviewer and check it, roll only with approval, refresh the valuation chain and
always end with the pitch agent (U-11), the one caller."""
import os

HERE = os.path.join(os.path.dirname(__file__), "..")


def _read(name):
    return open(os.path.join(HERE, name)).read()


def test_skill_md_names_every_piece_of_the_chain():
    s = _read("SKILL.md")
    for x in ("name: track-review", "pwd -P)/../../manual", "lib/brain/ingest.md", "state.py", "resegment.py",
              "/model-update", "/model-consensus", "/model-price-history", "thesis-reviewer", "review_check.py",
              "roll_review_prompt.md", "/model-momentum", "/model-dcf", "/model-multiples", "/model-valuation",
              "/model-short", "/model-summary", "/write-pitch", "always reruns the pitch agent", "roll.py", "note.py",
              "values.py", "--review-plan", "--review-note", "`{MANUAL}`", "$MANUAL", "lint_prompt.md",
              "--stop-on-resegment", "verify.nonprint", "roll.py\" resumed", "finished.json"):
        assert x in s, x


def test_the_steps_are_the_step_logs_steps_in_order():
    """A step SKILL.md names but state.py does not know (or the reverse) could never be marked done, so a resume loops."""
    import state
    s = _read("SKILL.md")
    pos = [s.index(f"**{x}**") for x in state.STEPS]
    assert pos == sorted(pos)


def test_skill_md_fills_every_assignment_placeholder():
    import re
    s = _read("SKILL.md")
    for f in set(re.findall(r"\{([A-Z_]+)\}", _read("references/assignment.md"))):
        assert f"`{{{f}}}`" in s, f
    for f in set(re.findall(r"\{([A-Z_]+)\}", open(os.path.join(HERE, "..", "model-update", "references",
                                                                 "roll_review_prompt.md")).read())):
        assert f"`{{{f}}}`" in s, f


def test_notes_record_u11_and_its_revisit():
    n = _read("NOTES.md")
    assert "U-11" in n and "revisit" in n


def test_the_thesis_version_links_to_the_final_note_not_a_work_file():
    """write-pitch puts the --review-note path in the thesis version's links; a draft in _work would leave every
    version pointing at a scratch file. The draft is written at the note's final path and the full note overwrites it."""
    s = _read("SKILL.md")
    assert 'NOTE="$TD/Reviews/$DAY $T review.md"' in s
    assert '--draft --plan "$W/review_plan.json" --ticker $T --day $DAY --out "$NOTE"' in s
    assert '/write-pitch $T --review-note "$NOTE"' in s and "review_draft" not in s


def test_a_resumed_review_does_not_rerun_the_pitch_or_the_roll():
    """A session that stops after write-pitch added its version, or after the roll wrote the model, must not run them
    again: a second pitch adds a second version, a second roll writes the model twice."""
    s = _read("SKILL.md")
    pitch = s[s.index("## Step 7: **pitch**"):s.index("## Step 8")]
    assert pitch.index("pages.py\" versions") < pitch.index("/write-pitch $T") and "skip to 3" in pitch
    roll = s[s.index("## Step 5: **roll**"):s.index("## Step 6")]
    assert roll.index("resumed") < roll.index("prepare") and 'cat "$RR/sha"' in roll
    assert "state.py stop --step roll" in roll
