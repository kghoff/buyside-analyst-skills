# skills/model-short/tests/test_note.py
"""The note tells the user the verdict and every judgment call and flag (a call the user never hears about is the
worst outcome), with a table of contents after the cover."""
import json
import os

import build
import note


def test_note_has_cover_sections_and_every_call(model, work, tmp_path):
    build.build(model, work, "TEST", str(tmp_path / "o.xlsx"))
    md = open(note.write_md(work, "TEST", str(tmp_path), "2026-11-18")).read()
    assert '<div class="cover">' in md
    for h in ("## Verdict", "## FEV scorecard", "## Subpar-algorithm IRR wedge", "## Risk, sizing and borrow",
              "## Judgment calls and flags"):
        assert h in md, h
    assert "Filler short" in md and "Subpar algorithm" in md
    assert "check with PB" in md and "CFO change" in md          # unknown borrow and the smoke flag are told
    plan = json.load(open(os.path.join(work, "short_plan.json")))
    for k, x in plan["inputs"].items():
        assert x["reason"][:30] in md, k                          # every judgment's reason is in the note
    assert "| **Wedge** | **3.0%** |" in md                       # numbers read as the tab shows them
    assert "Reward price / reward | $44.00 / 13.7% |" in md


def test_note_lists_each_tick_that_overrides_code(model, work, tmp_path):
    p = os.path.join(work, "short_plan.json")
    plan = json.load(open(p))
    plan["ticks"]["capex"]["tick"] = "no"
    json.dump(plan, open(p, "w"))
    build.build(model, work, "TEST", str(tmp_path / "o.xlsx"))
    md = open(note.write_md(work, "TEST", str(tmp_path), "2026-11-18")).read()
    calls = md.split("## Judgment calls and flags", 1)[1]
    lab = dict((rid, lab) for rid, _, lab, _ in build.sm.ROWS)["capex"]
    assert f"Tick overridden by the agent: {lab}: code says ✓, the tab uses ✗." in calls


def test_note_names_the_wedge_line_rr_line_neighborhood_and_bases(model, work, tmp_path):
    """R-317, R-326, R-056, R-905: the note says what the tab says: the market return as the wedge line, 1.4x as a
    house line, the neighborhood, and which EPS and FCF basis the numbers use."""
    build.build(model, work, "TEST", str(tmp_path / "o.xlsx"))
    md = open(note.write_md(work, "TEST", str(tmp_path), "2026-11-18")).read()
    assert "| Market return (wedge line) | 8.0% |" in md and "hurdle" not in md.lower()
    assert "Alpha-short R/R line (house, not the book's): 1.4x" in md
    assert "Neighborhood: unknown" in md
    assert "EPS basis: GAAP diluted" in md and "FCF after SBC ÷ GAAP net income" in md
    assert "| P/E its revenue growth earns (R-173) | 17.0x |" in md


def test_note_gives_the_momentum_neighborhood_and_its_date(momentum_case, tmp_path):
    """The cell holds a link, not the word: the note must print the group's answer and when it was measured, never
    the formula."""
    model, w = momentum_case("confirmed")
    build.build(model, w, "TEST", str(tmp_path / "o.xlsx"))
    md = open(note.write_md(w, "TEST", str(tmp_path), "2026-11-29")).read()
    assert "Neighborhood: confirmed (from the Momentum tab, as of 2026-11-29)" in md and "'Momentum'!" not in md
