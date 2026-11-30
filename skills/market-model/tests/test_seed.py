"""seed.py reads the user's FE file by header text, so a different layout stops instead of seeding wrong numbers, and
a cell that is not a number (or a date) stops by name instead of seeding a blank. The values here are round made-up
numbers: no FE / FactSet figure belongs in the repo."""
import datetime as dt

import openpyxl
import pytest

import seed

HEAD = {"B": "Year", "C": "Year-end", "D": "Price", "E": "EPS", "Z": "EPS source", "AD": "Fwd NTM EPS (FactSet)",
        "AE": "Trailing GAAP EPS (typed)", "AF": "Price (FactSet)"}


def fe(path, head=HEAD, poke=None):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "S&P DECOMP"
    for c, h in head.items():
        ws[f"{c}33"] = h
    for r, (y, p, e, src, tr) in enumerate([(1991, 400.0, 25.0, "I/B/E/S linked", 15.0),
                                            (1992, 440.0, 27.5, "I/B/E/S linked", 16.0)], 34):
        ws[f"B{r}"], ws[f"C{r}"], ws[f"D{r}"], ws[f"E{r}"], ws[f"Z{r}"], ws[f"AE{r}"] = y, dt.datetime(y, 12, 31), p, e, src, tr
    ws["B36"], ws["C36"], ws["AD36"], ws["AF36"] = "2026 YTD", dt.datetime(2026, 11, 15), 300.0, 7000.0
    for cell, v in (poke or {}).items():
        ws[cell] = v
    wb.save(path)


def test_reads_years_and_the_fe_point(tmp_path):
    p = str(tmp_path / "fe.xlsx")
    fe(p)
    s = seed.read_fe(p)
    assert [y["year"] for y in s["years"]] == [1991, 1992]
    y0 = s["years"][0]
    assert {k: y0[k] for k in ("price", "ntm", "trailing")} == pytest.approx(
        {"price": 400.0, "ntm": 25.0, "trailing": 15.0})
    assert y0["date"] == "1991-12-31"
    assert s["years"][0]["source"] == "FE: I/B/E/S linked" and "S&P DECOMP!E34" in s["years"][0]["notes"]["ntm"]
    assert s["fe_point"]["date"] == "2026-11-15" and s["fe_point"]["ntm"] == 300.0


def test_other_layout_stops(tmp_path):
    p = str(tmp_path / "fe.xlsx")
    fe(p, {**HEAD, "E": "Forward EPS"})
    with pytest.raises(SystemExit, match="row 33 lacks"):
        seed.read_fe(p)


@pytest.mark.parametrize("cell,value", [("D35", None), ("E34", "=D34/16"), ("AE35", "n.a.")])
def test_a_year_cell_that_is_not_a_number_stops_by_name(tmp_path, cell, value):
    p = str(tmp_path / "fe.xlsx")
    fe(p, poke={cell: value})                          # e.g. a file saved without cached values reads None
    with pytest.raises(SystemExit, match=f"S&P DECOMP!{cell}.*not a number"):
        seed.read_fe(p)


def test_a_year_end_that_is_not_a_date_stops_by_name(tmp_path):
    p = str(tmp_path / "fe.xlsx")
    fe(p, poke={"C35": "Dec 1992"})
    with pytest.raises(SystemExit, match=r"S&P DECOMP!C35.*not a date"):
        seed.read_fe(p)
