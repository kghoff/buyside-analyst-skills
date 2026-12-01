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


# --- review fixes: every judgment call reaches the report, and nothing the user typed is lost ---

from conftest import V_WATCH, thesis, write_name  # noqa: E402


def _run(rd, grids, tmp_path, name="w", **over):
    w = str(tmp_path / name)
    f = {**fake(grids), **over}
    rep = build.run(rd, w, os.path.join(w, "out.xlsx"), TODAY, **f)
    return w, rep


def _publish(rd, w):
    os.replace(os.path.join(w, "out.xlsx"), os.path.join(rd, "_book.xlsx"))


def _row(ws, t):
    return next(r for r in range(5, 40) if ws[f"A{r}"].value == t)


def test_the_first_run_creates_the_workbook_with_a_readme(rd, grids, tmp_path):
    assert not os.path.exists(os.path.join(rd, "_book.xlsx"))
    w, _ = _run(rd, grids, tmp_path)
    assert os.path.exists(os.path.join(rd, "_book.xlsx"))
    assert openpyxl.load_workbook(os.path.join(w, "out.xlsx")).sheetnames[0] == "README"


def test_an_open_workbook_stops_the_build(rd, grids, tmp_path):
    open(os.path.join(rd, "~$_book.xlsx"), "w").write("lock")
    with pytest.raises(SystemExit, match="Excel has _book.xlsx open"):
        _run(rd, grids, tmp_path)


def test_conviction_survives_watch_to_long(rd, grids, tmp_path):
    # a watch name the user sized on Pipeline that becomes a long moves to Book with its conviction
    w, _ = _run(rd, grids, tmp_path, "w1")
    _publish(rd, w)
    wb = openpyxl.load_workbook(os.path.join(rd, "_book.xlsx"))
    wb["Pipeline"]["Z5"] = "A"
    wb.save(os.path.join(rd, "_book.xlsx"))              # a fixture file in tmp_path, never the user's
    write_name(rd, "WAT", thesis("WAT", "long", versions=[V_WATCH]))
    w, _ = _run(rd, grids, tmp_path, "w2")
    out = openpyxl.load_workbook(os.path.join(w, "out.xlsx"))["Book"]
    assert out[f"Z{_row(out, 'WAT')}"].value == "A"


def test_the_build_never_writes_the_archive_it_leaves_it_pending(rd, grids, tmp_path):
    w, _ = _run(rd, grids, tmp_path, "w1")
    _publish(rd, w)
    wb = openpyxl.load_workbook(os.path.join(rd, "_book.xlsx"))
    wb["Book"]["Z5"] = "B"                               # LNG
    wb.save(os.path.join(rd, "_book.xlsx"))
    write_name(rd, "LNG", open(os.path.join(rd, "LNG", "Brain", "thesis.md")).read().replace("status: long",
                                                                                            "status: closed"))
    w, rep = _run(rd, grids, tmp_path, "w2")
    assert not os.path.exists(os.path.join(rd, "_book", "archive.json"))
    pend = json.load(open(os.path.join(w, "archive_pending.json")))
    assert pend == {"leaving": {"LNG": {"conviction": "B", "notes": "", "left": "2026-12-01"}}, "restored": []}
    assert rep["archived"] == ["LNG"] and rep["restored"] == []


def test_a_returning_name_gets_its_archived_cells_back(rd, grids, tmp_path):
    os.makedirs(os.path.join(rd, "_book"))
    json.dump({"WAT": {"conviction": "C", "notes": "back again", "left": "2026-10-01"}},
              open(os.path.join(rd, "_book", "archive.json"), "w"))
    w, rep = _run(rd, grids, tmp_path)
    ws = openpyxl.load_workbook(os.path.join(w, "out.xlsx"))["Pipeline"]
    assert (ws["Z5"].value, ws["AP5"].value) == ("C", "back again") and rep["restored"] == ["WAT"]
    assert json.load(open(os.path.join(w, "archive_pending.json")))["restored"] == ["WAT"]


def test_a_corrupt_archive_stops_the_build(rd, grids, tmp_path):
    os.makedirs(os.path.join(rd, "_book"))
    open(os.path.join(rd, "_book", "archive.json"), "w").write("{")
    with pytest.raises(SystemExit, match="archive.json is not valid JSON"):
        _run(rd, grids, tmp_path)


def test_a_renamed_book_tab_is_reported(rd, grids, tmp_path):
    w, _ = _run(rd, grids, tmp_path, "w1")
    _publish(rd, w)
    wb = openpyxl.load_workbook(os.path.join(rd, "_book.xlsx"))
    wb["Book"].title = "Book (mine)"
    wb.save(os.path.join(rd, "_book.xlsx"))
    _, rep = _run(rd, grids, tmp_path, "w2")
    assert rep["renamed_tabs"] == ["Book (mine)"]


def test_a_name_that_cannot_be_gathered_is_a_skeleton_row_not_a_crash(rd, grids, tmp_path, monkeypatch):
    real = build.gather.name

    def flaky(rd_, t, *a, **k):
        if t == "WAT":
            raise KeyError("boom")
        return real(rd_, t, *a, **k)
    monkeypatch.setattr(build.gather, "name", flaky)
    w, rep = _run(rd, grids, tmp_path)
    assert rep["problems"]["WAT"] == ["could not gather (KeyError: 'boom')"]
    ws = openpyxl.load_workbook(os.path.join(w, "out.xlsx"))["Pipeline"]
    assert ws["A5"].value == "WAT" and rep["book"] == ["LNG", "SHT"]


def test_the_calendar_leaves_out_closed_names(rd, grids, tmp_path):
    write_name(rd, "CLS", thesis("CLS", "closed", versions=[V_WATCH]))
    w, _ = _run(rd, grids, tmp_path)
    ws = openpyxl.load_workbook(os.path.join(w, "out.xlsx"))["Calendar"]
    assert "CLS" not in {ws[f"B{r}"].value for r in range(5, 30)}
    assert "WAT" in {ws[f"B{r}"].value for r in range(5, 30)}


def test_a_stale_price_date_is_reported(rd, grids, tmp_path):
    # Yahoo can hand back an old last bar for a halted or delisted ticker: a 4-day-old price must not pass as today's
    def prices(ts, frm):
        return {"prices": {t: {"price": 50.0, "date": "2026-11-27" if t == "LNG" else "2026-11-28", "source": "fake"}
                           for t in ts}, "failed": {}}
    _, rep = _run(rd, grids, tmp_path, prices=prices)
    assert rep["stale_prices"] == {"LNG": "2026-11-27"}
    assert "price is from 2026-11-27, more than 3 days ago" in " ".join(rep["problems"]["LNG"])
