"""The whole build without Node, Yahoo, LibreOffice or the user's files: the right names on the right tabs, the
user's cells kept across a re-sorted rebuild, History replaced for the same day, and a report that names every
judgment call (left out, model paths, problems, failed prices)."""
import json
import os

import openpyxl
import pytest

import build
from conftest import TODAY


def fake(grids):
    return {"values": lambda m: grids, "gics": lambda t: {"industry_group": "IG", "sub_industry": "SI"},
            "locate": lambda t: {"status": "found", "model": f"/m/{t}.xlsx"},
            "prices": lambda ts, frm: {"prices": {t: {"price": 50.0, "date": "2026-12-01", "source": "fake"}
                                                  for t in ts if t != "SHT"}, "failed": {"SHT": "no data"}}}


def test_build_end_to_end(rd, grids, tmp_path):
    w = str(tmp_path / "work")
    rep = build.run(rd, w, os.path.join(w, "out.xlsx"), TODAY, **fake(grids))
    wb = openpyxl.load_workbook(os.path.join(w, "out.xlsx"))
    assert [wb["Book"][f"A{r}"].value for r in (5, 6)] == ["LNG", "SHT"]
    assert wb["Pipeline"]["A5"].value == "WAT"
    assert rep["names"] == ["LNG", "SHT", "WAT"] and rep["failed_prices"] == {"SHT": "no data"}
    assert rep["models"]["WAT"] == {"model": "/m/WAT.xlsx", "how": "locate_model"}
    # P-11: WAT was called at $82.51 and trades at $50 (stale); LNG was called at $50 (SUM's $82.51 is not the call)
    assert rep["stale"] == ["WAT"]
    lay = json.load(open(os.path.join(w, "layout.json")))
    assert set(lay["tabs"]) == {"Book", "Pipeline", "Coverage", "Exposure", "Wedge", "Calendar", "History"}


def test_rebuild_keeps_conviction_and_replaces_todays_history(rd, grids, tmp_path):
    w1, w2 = str(tmp_path / "w1"), str(tmp_path / "w2")
    build.run(rd, w1, os.path.join(w1, "out.xlsx"), TODAY, **fake(grids))
    os.replace(os.path.join(w1, "out.xlsx"), os.path.join(rd, "_book.xlsx"))
    wb = openpyxl.load_workbook(os.path.join(rd, "_book.xlsx"))
    wb["Book"]["Z5"] = "B"                               # the user types a conviction on LNG
    wb.save(os.path.join(rd, "_book.xlsx"))              # a fixture file in tmp_path, never the user's
    build.run(rd, w2, os.path.join(w2, "out.xlsx"), TODAY, **fake(grids))
    out = openpyxl.load_workbook(os.path.join(w2, "out.xlsx"))
    assert out["Book"]["A5"].value == "LNG" and out["Book"]["Z5"].value == "B"
    days = [out["History"][f"A{r}"].value for r in range(5, 20) if out["History"][f"A{r}"].value]
    assert days == ["2026-12-01"] * 3                    # three names, one day, not doubled


def test_no_libreoffice_stops_once_before_gathering(rd, grids, tmp_path, monkeypatch):
    # every name with a model would otherwise go blank with the same line; one clear stop is the honest answer
    import lo
    monkeypatch.setattr(lo, "SOFFICE", None)
    monkeypatch.setattr(build.gather, "name", lambda *a, **k: pytest.fail("gathered before the LibreOffice check"))
    f = fake(grids)
    f.pop("values")
    w = str(tmp_path / "work")
    with pytest.raises(SystemExit, match="LibreOffice not found. Install it once with: brew install --cask libreoffice"):
        build.run(rd, w, os.path.join(w, "out.xlsx"), TODAY, **f)


def test_the_default_gics_is_one_lookup_for_every_name(rd, grids, tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(build.gather, "gics_many", lambda ts: asked.append(list(ts)) or {t: {} for t in ts})
    f = fake(grids)
    f.pop("gics")
    w = str(tmp_path / "work")
    build.run(rd, w, os.path.join(w, "out.xlsx"), TODAY, **f)
    assert asked == [["LNG", "SHT", "WAT"]]
