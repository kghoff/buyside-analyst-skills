"""SKILL.md is what Claude follows: if build.py prints a fact SKILL.md never names, the user never hears it (a call
the user never hears about is the worst outcome). NOTES.md must list every house extension so the user can audit what
is not the book's. model-short reads the short-side cells: they must be the ones it links to."""
import os
import re

import pytest

import build
import layout
from conftest import fake_node

ROOT = os.path.join(os.path.dirname(__file__), "..")
EXTENSIONS = ("1% revision band", "quadrant mapping", "3+ members", "104 weeks", "Same-weight NTM", "overlay mapping",
              "Equal-weighted baskets", "Survivorship")


def test_skill_md_names_every_report_key(fixture, tmp_path):
    rep = build.build(None, str(tmp_path / "w"), "AAA", None, str(tmp_path / "rd"), run=fake_node(fixture))
    text = open(os.path.join(ROOT, "SKILL.md")).read()
    missing = [k for k in rep if f"`{k}`" not in text]
    assert missing == []


def test_notes_md_lists_the_house_extensions():
    text = open(os.path.join(ROOT, "NOTES.md")).read()
    assert [e for e in EXTENSIONS if e not in text] == []


CONTEXT = os.path.join(ROOT, "..", "model-short", "scripts", "context.py")


@pytest.mark.skipif(not os.path.exists(CONTEXT) or "Momentum" not in open(CONTEXT).read(),
                    reason="stage 3 (model-short reads the Momentum tab) is not built yet")
def test_model_short_reads_the_short_side_cells():
    """Short Check's verdict tests the neighborhood word itself (rolling over / confirmed / mixed), so model-short must
    link the short overlay, B10, by its row label, never B11 (yes / no / mixed)."""
    src = open(CONTEXT).read()
    ref = layout.SHORT_CELLS["short"]
    assert ref == "B10" and re.search(rf"\b{ref}\b", src), f"model-short does not name Momentum!{ref}"
    assert "Overlay, short side (R-056)" in src, "model-short finds B10 by the label in column A"
