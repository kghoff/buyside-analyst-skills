"""seed.py reads the user's FE file by header text, so a different layout stops instead of seeding wrong numbers."""
import datetime as dt

import openpyxl
import pytest

import seed

HEAD = {"B": "Year", "C": "Year-end", "D": "Price", "E": "EPS", "Z": "EPS source", "AD": "Fwd NTM EPS (FactSet)",
        "AE": "Trailing GAAP EPS (typed)", "AF": "Price (FactSet)"}


def fe(path, head=HEAD):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "S&P DECOMP"
    for c, h in head.items():
        ws[f"{c}33"] = h
    for r, (y, p, e, src, tr) in enumerate([(1991, 417.09, 26.23, "I/B/E/S linked", 15.97),
                                            (1992, 435.71, 28.35, "I/B/E/S linked", 19.09)], 34):
        ws[f"B{r}"], ws[f"C{r}"], ws[f"D{r}"], ws[f"E{r}"], ws[f"Z{r}"], ws[f"AE{r}"] = y, dt.datetime(y, 12, 31), p, e, src, tr
    ws["B36"], ws["C36"], ws["AD36"], ws["AF36"] = "2026 YTD", dt.datetime(2026, 11, 17), 414.0, 7340.53
    wb.save(path)


def test_reads_years_and_the_fe_point(tmp_path):
    p = str(tmp_path / "fe.xlsx")
    fe(p)
    s = seed.read_fe(p)
    assert [y["year"] for y in s["years"]] == [1991, 1992]
    y0 = s["years"][0]
    assert {k: y0[k] for k in ("price", "ntm", "trailing")} == pytest.approx(
        {"price": 417.09, "ntm": 26.23, "trailing": 15.97})
    assert y0["date"] == "1991-12-31"
    assert s["years"][0]["source"] == "FE: I/B/E/S linked" and "S&P DECOMP!E34" in s["years"][0]["notes"]["ntm"]
    assert s["fe_point"]["date"] == "2026-11-17" and s["fe_point"]["ntm"] == 414.0


def test_other_layout_stops(tmp_path):
    p = str(tmp_path / "fe.xlsx")
    fe(p, {**HEAD, "E": "Forward EPS"})
    with pytest.raises(SystemExit, match="row 33 lacks"):
        seed.read_fe(p)
