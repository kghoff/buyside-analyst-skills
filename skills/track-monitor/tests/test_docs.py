"""SKILL.md is what Claude follows; these pin the parts that keep the monitor safe: it never writes the model, it runs
the librarian through lib/brain's procedure, and it reaches market data only through its own fetch script."""
import os
import re

SK = os.path.join(os.path.dirname(__file__), "..")


def _skill():
    return open(os.path.join(SK, "SKILL.md")).read()


def test_skill_never_writes_the_model_and_uses_the_shared_pieces():
    t = _skill()
    assert "name: track-monitor" in t and "never writes the model" in t
    assert "lib/brain/ingest.md" in t and "pwd -P)/../../manual" in t
    for s in ("fetch_week.mjs", "members.py", "numbers_week.py", "tripwires.py", "note.py", "web_prompt.md"):
        assert s in t, s


def test_skill_fills_every_placeholder_of_the_web_prompt():
    """A placeholder the skill never fills reaches the agent as literal text."""
    t = _skill()
    want = set(re.findall(r"\{([A-Z_]+)\}", open(os.path.join(SK, "references", "web_prompt.md")).read()))
    for p in want:
        assert f"`{{{p}}}`" in t, p


def test_skill_names_no_model_writer():
    """U-9: the weekly series lives outside the model; no step may call a script that writes a workbook."""
    t = _skill()
    for writer in ("copyover.py", "safe_save", "openpyxl", ".save("):
        assert writer not in t, writer
