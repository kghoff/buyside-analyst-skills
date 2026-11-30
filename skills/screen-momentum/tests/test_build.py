"""The build, copy-over and note on the fixture universe (model-momentum's fake node: no Node, no network). The
dedicated workbook is the user's once it exists: a rerun keeps their own tab byte-identical and their Notes, Excel
open means the monthly job writes nothing, and a workbook saved since the build is never copied over. Every path is a
temp folder; never the user's research folder."""
import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile

import openpyxl
import pytest
from conftest import AS_OF

import book
import build
import copyover
import note
from xlsx import Package

SCRIPTS = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "scripts")
KEYS = {"workbook", "out", "created", "sha", "snapshot", "groups", "turned", "top", "folds", "left_out", "notes_kept",
        "tracker_columns", "warnings"}


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def run_build(rd, node, scheduled=False):
    work = os.path.join(rd, "_model_work", "screen-momentum")
    return build.build(work, os.path.join(work, "out.xlsx"), rd, run=node, scheduled=scheduled), work


def names(p):
    return [s[0] for s in Package(p).sheets()]


def test_first_build_creates_the_workbook_and_reads_13_months(tmp_path, node_for):
    # no workbook yet: the build makes it (README only), then writes the four tabs into a copy; every universe
    # member is read with --since (a 10-year read of 1,500 names is about 100 MB of JSON)
    rd, calls = str(tmp_path), []
    rep, work = run_build(rd, node_for(calls))
    P = os.path.join(rd, "_momentum.xlsx")
    assert rep["created"] is True and rep["workbook"] == P and rep["sha"] == sha(P)
    assert names(P) == ["README"], "the build never writes the workbook itself; copyover does"
    assert names(rep["out"]) == ["README", *book.TABS]
    since = (dt.date.fromisoformat(AS_OF) - dt.timedelta(days=build.RANK_DAYS)).isoformat()
    reads = [c for c in calls if c[:2] == ("universe-cli.mjs", "read")]
    assert reads == [("universe-cli.mjs", "read", "--since", since)]
    assert sum(c[:2] == ("gics-cli.mjs", "lookup") for c in calls) == 1, "one GICS lookup of the whole universe"
    assert not any(c[0] == "refresh_universe.mjs" for c in calls), "a young S&P 1500 snapshot is not refreshed"
    assert KEYS <= set(rep)
    assert rep["groups"]["sub_industry"] == {"ranked": 4, "thin": 1}
    assert rep["groups"]["industry_group"] == {"ranked": 2, "thin": 0}
    assert [x["code"] for x in rep["top"]["sub_industry"]["confirmed"]] == ["10101010"]
    assert rep["folds"] and rep["tracker_columns"] == [AS_OF] and rep["turned"] == []
    assert json.load(open(os.path.join(work, "screen.json")))["snapshot"]["as_of"] == AS_OF


def test_rerun_keeps_the_users_tab_and_notes(tmp_path, node_for):
    # the user's tab (added in Excel) comes out byte-identical and a note typed on Screen survives the rerun
    rd = str(tmp_path)
    rep, _ = run_build(rd, node_for())
    P = rep["workbook"]
    shutil.copyfile(rep["out"], P)
    wb = openpyxl.load_workbook(P)
    wb.create_sheet("My ideas")["A1"] = "mine"
    ws = wb["Screen"]
    row = next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 1).value == "20101020")
    ws.cell(row, 20).value = "short ideas here"
    wb.save(P)
    mine = {s[0]: s[3] for s in Package(P).sheets()}["My ideas"]
    rep2, _ = run_build(rd, node_for())
    assert rep2["created"] is False and rep2["sha"] == sha(P)
    assert rep2["notes_kept"] == ["20101020"]
    assert names(rep2["out"]) == names(P)
    after = {s[0]: s[3] for s in Package(rep2["out"]).sheets()}["My ideas"]
    assert zipfile.ZipFile(P).read(mine) == zipfile.ZipFile(rep2["out"]).read(after)
    assert book.read_state(rep2["out"])["notes"] == {"20101020": "short ideas here"}


def test_scheduled_with_excel_open_writes_nothing(tmp_path, node_for):
    # the monthly job runs unattended: Excel has the workbook open, so it says why and writes nothing at all
    rd, calls = str(tmp_path), []
    open(os.path.join(rd, "~$_momentum.xlsx"), "w").close()
    rep, work = run_build(rd, node_for(calls), scheduled=True)
    assert "skipped" in rep and "Excel" in rep["skipped"]
    assert calls == [] and not os.path.exists(os.path.join(rd, "_momentum.xlsx")) and not os.path.exists(work)
    with pytest.raises(SystemExit, match="Excel"):                     # by hand: stop and say so
        run_build(rd, node_for())


def test_scheduled_cli_skip_exits_0(tmp_path):
    # monthly.sh reads the exit code and the JSON: a skip is not a failure
    (tmp_path / "~$_momentum.xlsx").write_text("")
    s = tmp_path / "settings.json"
    s.write_text(json.dumps({"research_dir": str(tmp_path)}))
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "build.py"), "--scheduled", "--work", str(tmp_path / "w"),
                        "--out", str(tmp_path / "w" / "out.xlsx")], capture_output=True, text=True,
                       env={**os.environ, "BUYSIDE_SETTINGS": str(s)})
    assert p.returncode == 0, p.stderr
    assert "skipped" in json.loads(p.stdout) and not (tmp_path / "w").exists()


def test_another_universe_is_refreshed_first(tmp_path, node_for):
    # the old S&P 500 snapshot is young but is not the screen's universe: refresh before screening
    calls = []
    status = {"as_of": AS_OF, "stale": False, "universe": "S&P 500"}
    rep, _ = run_build(str(tmp_path), node_for(calls, status=status))
    assert ("refresh_universe.mjs",) in calls
    assert rep["snapshot"]["refreshed"] is True


def test_copyover_refuses_open_or_changed_workbook(tmp_path, node_for):
    # the house rule: never copy over a workbook saved since the build started, or one Excel has open
    rep, _ = run_build(str(tmp_path), node_for())
    P = rep["workbook"]
    lock = os.path.join(str(tmp_path), "~$_momentum.xlsx")
    open(lock, "w").close()
    with pytest.raises(SystemExit, match="Excel"):
        copyover.run(P, rep["out"], rep["sha"])
    os.remove(lock)
    with pytest.raises(SystemExit, match="changed"):
        copyover.run(P, rep["out"], "0" * 64)
    assert names(P) == ["README"]
    copyover.run(P, rep["out"], rep["sha"])
    assert names(P) == ["README", *book.TABS]


def test_note_has_contents_after_cover_and_every_section(tmp_path, node_for):
    # house rule: every report has a contents table after the cover; the note names what the user must hear
    rep, work = run_build(str(tmp_path), node_for())
    md = note.write_md(work, str(tmp_path / "_momentum"), "2026-11-29")
    assert os.path.basename(md) == "2026-11-29 momentum screen.md"
    text = open(md).read()
    assert text.index('class="cover"') < text.index("**Contents**") < text.index("## ")
    for s in note.SECTIONS:
        assert f"## {s}" in text
    assert "Sub 10101010" in text and "ALPC" in text and "today's members" in text   # names, folds, survivorship


@pytest.mark.slow
def test_verify_recalculates_and_every_other_part_is_identical(tmp_path, node_for):
    # LibreOffice opens and recalculates the build, the four tabs hold no error values, nothing else changed, and a
    # PNG of the Screen tab is made (or verify says why not)
    import verify
    rd = str(tmp_path)
    rep, work = run_build(rd, node_for())
    shutil.copyfile(rep["out"], rep["workbook"])
    wb = openpyxl.load_workbook(rep["workbook"])
    wb.create_sheet("My ideas")["A1"] = "mine"
    wb.save(rep["workbook"])
    rep2, work = run_build(rd, node_for())
    r = verify.run(rep2["workbook"], rep2["out"], work)
    assert r["ok"], r
    assert r["changed_parts"] == [] and r["errors"] == [] and r["tabs_missing"] == []
    assert r["png"].endswith("screen.png") and os.path.exists(r["png"]), r["png"]
