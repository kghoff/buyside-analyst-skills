"""ng_verify on a rerun: the model before this run may already hold the NON-GAAP / KPI sections (an earlier build, or
only sbc_cost.py run). The before-and-after comparison must skip the sections in both copies; it assumed the before
copy had none, so on SFM (2026-11-29) a byte-identical file reported 20,791 cells "changed outside sections" and
1,074 "other tabs changed"."""
import os
import sys

import openpyxl

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from ng_verify import compare_before  # noqa: E402

TITLES = ("NON-GAAP METRICS", "KEY OPERATING METRICS")


def _wb(extra_rows=0):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    ws["A2"] = "INCOME STATEMENT"; ws["B3"] = "Revenue"; ws["D3"] = 100
    ws["A5"] = "NON-GAAP METRICS"; ws["B6"] = "Adjusted EBITDA"; ws["D6"] = 20
    for i in range(extra_rows):
        ws.cell(7 + i, 2, f"extra {i}"); ws.cell(7 + i, 4, i)
    b = 8 + extra_rows
    ws.cell(b, 1, "BALANCE SHEET"); ws.cell(b + 1, 2, "Cash"); ws.cell(b + 1, 4, 50)
    s = wb.create_sheet("SUM"); s["A1"] = f"=MOD!D{b + 1}"
    return wb


def test_identical_files_with_the_sections_already_there_compare_clean():
    moved, tabs, _ = compare_before(_wb()["MOD"], _wb(), TITLES)
    assert moved == [] and tabs == []


def test_a_rebuild_that_grows_the_section_still_maps_the_rows_after_it():
    # the rerun added two rows inside the section (e.g. the "(SBC as a cost)" rows): Cash and SUM's link moved down 2
    moved, tabs, _ = compare_before(_wb(extra_rows=2)["MOD"], _wb(), TITLES)
    assert moved == [] and tabs == []


def test_a_real_change_outside_the_sections_is_still_caught():
    after = _wb(); after["MOD"]["D9"] = 51
    moved, _, _ = compare_before(after["MOD"], _wb(), TITLES)
    assert moved == ["D9 -> D9"]


def test_the_forecasts_estimate_cells_are_not_held_to_this_skills_colour_and_note_rules():
    # /model-forecast extends the bridges into the estimate columns with its own black links (SFM: 192 "colour
    # exceptions", 175 "missing notes"). This skill's rules cover what it writes: the reported quarters, and the
    # "(SBC as a cost)" rows' formulas in every column
    from openpyxl.comments import Comment
    from openpyxl.styles import Font
    from ng_verify import section_cell_checks
    from xlmodel import Evaluator, PeriodMap
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    ws["D1"], ws["E1"] = "Q1 24", "Q2 24E"
    ws["A2"] = "INCOME STATEMENT"; ws["B3"] = "Net Income"; ws["D3"] = 10; ws["E3"] = 11
    ws["A5"] = "NON-GAAP METRICS"; ws["B6"] = "GAAP Net Income"
    ws["D6"] = "=D3"; ws["D6"].font = Font(color="FF008000"); ws["D6"].comment = Comment("link", "x")
    ws["E6"] = "=E3"; ws["E6"].font = Font(color="FF000000")          # the forecast's own black link, no note
    ws["B7"] = "Non-GAAP EPS (SBC as a cost)"; ws["E7"] = "=E6/2"; ws["E7"].font = Font(color="FF0000FF")
    ws["A9"] = "BALANCE SHEET"
    errs, col_bad, no_note = section_cell_checks(ws, Evaluator(ws), PeriodMap(ws), [(5, 9)])
    assert "E6" not in col_bad and "E6" not in no_note
    assert col_bad == ["E7"]                      # this skill's own estimate formula must still be black
