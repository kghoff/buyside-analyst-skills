"""SKILL.md is what Claude follows: a fact build.py prints that SKILL.md never names is a call the user never hears
about (the worst outcome). NOTES.md must list every house extension so the user can audit what is not the book's.
The 25-minute refresh must run before the build, in the background (a foreground call times out)."""
import os

import build

ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")
EXTENSIONS = ("composite", "1% revision band", "3+ priced members", "equal-weighted baskets", "3-month sign",
              "Leaders and laggards", "Survivorship")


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
