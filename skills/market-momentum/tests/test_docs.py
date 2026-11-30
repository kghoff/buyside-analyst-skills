"""SKILL.md is what Claude follows: a fact build.py prints that SKILL.md never names is a call the user never hears
about (the worst outcome). NOTES.md must list every house extension so the user can audit what is not the book's.
The 25-minute refresh must run before the build, in the background (a foreground call times out)."""
import os

import build

ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")
EXTENSIONS = ("composite", "1% revision band", "3+ priced members", "equal-weighted baskets", "3-month sign",
              "Leaders and laggards", "Survivorship", "Revision breadth over the names with a usable revision")


def test_skill_md_names_every_report_key(tmp_path, node_for):
    rep = build.build(str(tmp_path / "w"), str(tmp_path / "w" / "out.xlsx"), str(tmp_path), run=node_for())
    open(tmp_path / "~$_momentum.xlsx", "w").close()
    skipped = build.build(str(tmp_path / "w"), str(tmp_path / "w" / "out.xlsx"), str(tmp_path), run=node_for(),
                          scheduled=True)
    text = open(os.path.join(ROOT, "SKILL.md")).read()
    missing = [k for k in {**rep, **skipped} if f"`{k}`" not in text]
    assert missing == []
    for k in ("left_out", "snapshot"):
        missing = [s for s in rep[k] if f"`{s}`" not in text]
        assert missing == [], f"{k}: {missing}"


def test_skill_md_refreshes_in_the_background_before_the_build():
    text = open(os.path.join(ROOT, "SKILL.md")).read()
    assert "run_in_background" in text and "25 minutes" in text
    assert text.index("refresh_universe.mjs") < text.index("build.py")


def test_notes_md_lists_the_house_extensions():
    text = open(os.path.join(ROOT, "NOTES.md")).read()
    assert [e for e in EXTENSIONS if e not in text] == []


def test_no_claim_that_the_screens_quadrant_is_the_momentum_tabs():
    # same math, not the same answer: the Momentum tab measures the stock's group without the stock (plus extras,
    # a level up when thin), so a small group's quadrant can differ; claiming otherwise misleads the user
    for f in ("SKILL.md", "NOTES.md", os.path.join("scripts", "screen.py"), os.path.join("tests", "test_screen.py")):
        text = " ".join(open(os.path.join(ROOT, f)).read().split())
        assert "is the one a stock's Momentum tab shows" not in text, f
        assert "can differ" in text, f


def test_skill_md_tells_the_user_what_is_kept_and_what_is_rebuilt():
    text = " ".join(open(os.path.join(ROOT, "SKILL.md")).read().split())
    assert "type only in the yellow Notes cells" in text and "rebuilt every run" in text
    assert "put your own work in your own tabs" in text
    assert "renamed or deleted" in text                    # the missing-tab warning, a call the user must hear


def test_the_note_lists_breadths_denominator_as_a_house_extension():
    # the book's breadth reads over every constituent; ours is over names with a usable revision: the user must hear it
    import note
    assert "breadth over the names with a usable revision" in note.EXTENSIONS
