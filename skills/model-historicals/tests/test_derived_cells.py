"""Numbers no filing prints must not look like printed facts (R-900; the user's decision D-D, 2026-11-28).

Blue in the house model means "a number from the filings". Two kinds of cell hold a number the build worked out
itself: Q4 share counts derived as 4 x FY - (Q1 + Q2 + Q3) when no Q4 release prints them, and small rounding plugs
that make a filing's lines add up to its own printed subtotal. Their values stay (the model needs them), but they get
a distinct colour (orange, as model-update's placeholders: "not a printed number") and a note saying how they were
made, and verify.py treats a blue one as a colour exception."""
import openpyxl
from openpyxl.comments import Comment

from build import BLUE, ORANGE, cell_color, derived_note
from verify import colour_exceptions

PER = {
    "Q1 24": {"IS": {"OTHOPEX": [["Other operating expense", -5.0, "primary"],
                                 ["Rounding to the reported operating income", 1.0, "rounding"]],
                     "RD": [["Research and development", -20.0, "primary"]]},
              "BS": {}, "CF": {"FX_ROUND": [["Cash roll-forward rounding, put in Exchange Rate Effects", -1.0, "rounding"]]}},
}
Q4 = {"Q4 23": {"SB": 100.0, "SD": 104.0, "source": "derived: 4 x FY 23 - (Q1 + Q2 + Q3) (no Q4 release with share counts)",
                 "source_period": "Q4 23", "fallback": True, "derived": True},
      "Q4 22": {"SB": 98.0, "SD": 101.0, "source": "TEST Q4 22 release.md", "source_period": "Q4 22"}}


def test_derived_q4_share_counts_are_marked_and_release_ones_are_not():
    n = derived_note(PER, Q4, "Q4 23", "SD")
    assert n.startswith("derived, not printed:") and "4 x FY" in n
    assert derived_note(PER, Q4, "Q4 22", "SD") is None          # printed in the Q4 release


def test_rounding_plug_cells_are_marked_with_the_amount_and_why():
    n = derived_note(PER, Q4, "Q1 24", "OTHOPEX")
    assert n.startswith("derived, not printed:") and "1" in n and "operating income" in n
    assert derived_note(PER, Q4, "Q1 24", "FX").startswith("derived, not printed:")   # roll-forward rounding sits in FX
    assert derived_note(PER, Q4, "Q1 24", "RD") is None


def test_derived_cells_are_not_blue():
    assert cell_color(104.0, True, "derived, not printed: x") == ORANGE != BLUE
    assert cell_color(104.0, True, None) == BLUE


def _sheet():
    wb = openpyxl.Workbook(); ws = wb.active
    ws.cell(2, 4, "Q4 23"); ws.cell(5, 2, "Shares, diluted"); ws.cell(5, 4, 104.0)
    return ws


def test_verify_flags_a_derived_cell_left_blue_or_without_its_note():
    ws = _sheet(); row = {"SD": 5}; cols = {"Q4 23": 4}
    ws["D5"].font = openpyxl.styles.Font(color=BLUE)
    assert colour_exceptions(ws, cols, row, PER, Q4) == ["D5"]
    ws["D5"].font = openpyxl.styles.Font(color=ORANGE)
    assert colour_exceptions(ws, cols, row, PER, Q4) == ["D5"]        # orange but no note
    ws["D5"].comment = Comment(derived_note(PER, Q4, "Q4 23", "SD"), "model-historicals")
    assert colour_exceptions(ws, cols, row, PER, Q4) == []
