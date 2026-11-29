"""Which E: a P/E range is only readable when it says its basis. SUM's range titles take the label Multiples gives the
row (GAAP vs GAAP on the free path, NTM vs NTM on the paid path) and the period (TTM or NTM) from Multiples' basis
line, never a hardcoded "GAAP P/E". And the 3:1 tactical rung sits under the No-brainer box, linked by its label on
Valuation; a Valuation tab without that row leaves the cell empty with a note, never an error."""
import json
import os
import shutil

import openpyxl

import build
import links
import make_fixture
from conftest import no_fetch


def _titles(out, work):
    ws = openpyxl.load_workbook(out)["SUM"]
    return [ws[f"P{r}"].value for r in range(1, 80) if ws[f"P{r}"].value]


def test_free_path_range_titles_carry_multiples_label_and_ttm(built):
    t = _titles(built[0], built[2])
    assert "P/E (TTM): own history" in t
    assert "GAAP P/E − S&P 500 P/E (TTM, turns)" in t and "GAAP P/E − core-peer median (TTM, turns)" in t


def test_paid_path_range_titles_say_ntm_not_gaap(fixture_model, tmp_path):
    m = str(tmp_path / "paid.xlsx")
    shutil.copy(fixture_model, m)
    wb = openpyxl.load_workbook(m)                    # a test copy, never a user's model
    mu = wb["Multiples"]
    mu["A2"] = "NTM consensus multiples from dxcm_export.csv"
    mu["A12"], mu["A13"] = "P/E − S&P 500 P/E", "P/E − core-peer median"
    wb.save(m)
    out = str(tmp_path / "o.xlsx")
    build.build(m, str(tmp_path / "w"), "TEST", out, research_dir=str(tmp_path), fetch=no_fetch)
    t = _titles(out, None)
    assert "P/E − S&P 500 P/E (NTM, turns)" in t and "P/E (NTM): own history" in t
    assert not any("GAAP" in x for x in t)


def test_tactical_rung_links_valuation_by_label(built):
    ws = openpyxl.load_workbook(built[0])["SUM"]
    assert ws["B21"].value == "Tactical no-brainer (3:1 rung)" and ws["C21"].value == "=Valuation!$B$17"
    assert links.collect(built[0])["val"]["tactical"] == "Valuation!$B$17"


def test_no_tactical_row_on_valuation_leaves_an_empty_noted_cell(tmp_path):
    m = make_fixture.build(str(tmp_path / "old.xlsx"), tactical=False)
    out = str(tmp_path / "o.xlsx")
    rep = build.build(m, str(tmp_path / "w"), "TEST", out, research_dir=str(tmp_path), fetch=no_fetch)
    ws = openpyxl.load_workbook(out)["SUM"]
    assert ws["B21"].value == "Tactical no-brainer (3:1 rung)" and ws["C21"].value is None
    assert "Valuation" in ws["C21"].comment.text and "/model-valuation" in ws["C21"].comment.text
    assert rep["tab"] == "SUM"
