"""After LibreOffice recalculates the built workbook, every formula equals bookmath's value (a formula typo would
otherwise show a wrong IRR or size to the user), with no error values and every other part untouched. The build is
run twice so the recalculation also covers a conviction the user typed loosely ("b ", sized by TRIM and a
case-blind match as bookmath does), a conviction written as a formula (no error, its size not compared), a long whose
risk price is below today's price (a real max size), WAT's price failed (a long-formula row with a blank price must
come out blank, never an error value), and two names with no sub-industry in different industry groups (Exposure must
count each in its own row)."""
import json
import os

import openpyxl
import pytest

import build
import verify
from conftest import TODAY, short_grid, sum_grid
from test_build import fake


@pytest.mark.slow
def test_recalculated_formulas_match_python(rd, tmp_path):
    grids = {"SUM": sum_grid(risk=40.0), "Short Check": short_grid()}
    f = fake(grids)
    f["gics"] = lambda t: {"industry_group": {"LNG": "G1", "SHT": "G2"}.get(t, "G3")}        # no sub-industry
    f["prices"] = lambda ts, frm: {"prices": {"LNG": {"price": 50.0, "date": "2026-12-01", "source": "fake"}},
                                   "failed": {"SHT": "no data", "WAT": "no data"}}
    w1, w = str(tmp_path / "w1"), str(tmp_path / "work")
    build.run(rd, w1, os.path.join(w1, "out.xlsx"), TODAY, **f)
    os.replace(os.path.join(w1, "out.xlsx"), os.path.join(rd, "_book.xlsx"))
    wb = openpyxl.load_workbook(os.path.join(rd, "_book.xlsx"))
    wb["Book"]["Z5"] = "b "                              # LNG's conviction, typed loosely
    wb["Book"]["Z6"] = '=IF(1,"B","C")'                  # SHT's, as a formula
    wb.save(os.path.join(rd, "_book.xlsx"))              # a fixture file in tmp_path, never the user's
    out = os.path.join(w, "out.xlsx")
    build.run(rd, w, out, TODAY, **f)
    r = verify.run(os.path.join(rd, "_book.xlsx"), out, w)
    assert r["ok"], r
    assert r["checked"] > 50
    want = json.load(open(os.path.join(w, "layout.json")))["expected"]["Book"]
    assert want["AA5"] == pytest.approx(0.02 / 0.2 * 0.5)       # half of max size at 20% risk, checked by verify
    assert "AA6" not in want and want["H5"] == pytest.approx((122.29 / 50) ** (1 / 3) - 1)
    pipe = json.load(open(os.path.join(w, "layout.json")))["expected"]["Pipeline"]
    assert pipe["H5"] == "" and pipe["K5"] == ""                # WAT: no price, blank formulas
    exp = json.load(open(os.path.join(w, "layout.json")))["expected"]["Exposure"]
    assert (exp["C5"], exp["D5"], exp["C6"], exp["D6"]) == (1, 0, 0, 1)
