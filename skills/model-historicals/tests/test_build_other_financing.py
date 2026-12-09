"""The template has two rows labelled "(+/-) Other": one in investing, one in financing. Only their place tells them
apart. A company with other financing lines but no other investing line (and no debt row) has the investing row
deleted, and the financing row must still be found as the financing one. If it is taken for the investing row, its
numbers are never written: a cash flow line silently dropped from the model is the worst kind of error, because every
later number is wrong and only the cash check shows it."""
import os
import openpyxl
import pytest
from build import find_rows, prune, unplaced, OPTIONAL

T = os.path.join(os.path.dirname(__file__), "..", "assets", "core_template.xlsx")


def _pruned(used):
    ws = openpyxl.load_workbook(T).worksheets[0]
    prune(ws, find_rows(ws), set(used), [])
    return ws, find_rows(ws)


def test_other_financing_row_is_still_financing_when_the_investing_one_is_dropped():
    ws, row = _pruned({"STOCK", "DIV", "OTHFIN"})              # no OTHINV, no DEBT: the financing Other is the only one left
    assert "OTHINV" not in row
    assert row["CFI"] < row["OTHFIN"] < row["CFF"]             # it sits in the financing block ...
    assert f"D{row['OTHFIN']}" in ws.cell(row["CFF"], 4).value  # ... and the financing total adds it
    assert f"D{row['OTHFIN']}" not in ws.cell(row["CFI"], 4).value


def test_other_investing_row_is_still_investing_when_the_financing_one_is_dropped():
    ws, row = _pruned({"OTHINV", "STOCK"})
    assert "OTHFIN" not in row
    assert row["CFO"] < row["OTHINV"] < row["CFI"]
    assert f"D{row['OTHINV']}" in ws.cell(row["CFI"], 4).value


@pytest.mark.parametrize("used", [{"OTHFIN"}, {"OTHINV"}, {"OTHINV", "OTHFIN"}, {"OTHFIN", "DEBT"}, set(OPTIONAL)])
def test_every_reported_role_keeps_its_own_row_after_pruning(used):
    ws, row = _pruned(used)
    assert unplaced(used, row) == [] and not (set(OPTIONAL) - used) & set(row)
    if {"OTHINV", "OTHFIN"} <= used: assert row["OTHINV"] < row["CFI"] < row["OTHFIN"]


def test_a_reported_role_without_a_row_is_named():
    # build stops on this list rather than skip the role's numbers
    assert unplaced({"OTHFIN", "STOCK", "REV"}, {"STOCK": 5, "REV": 3, "OTHINV": 9}) == ["OTHFIN"]
