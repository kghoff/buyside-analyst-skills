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
from conftest import AS_OF, SECURITY, UNIVERSE_OK, mm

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
    work = os.path.join(rd, "_market", "work", "market-momentum")
    return build.build(work, os.path.join(work, "out.xlsx"), rd, run=node, scheduled=scheduled), work


def names(p):
    return [s[0] for s in Package(p).sheets()]


def test_first_build_creates_the_workbook_and_reads_13_months(tmp_path, node_for):
    # no workbook yet: the build makes it (README only), then writes the four tabs into a copy; every universe
    # member is read with --since (a 10-year read of 1,500 names is about 100 MB of JSON)
    rd, calls = str(tmp_path), []
    rep, work = run_build(rd, node_for(calls))
    P = os.path.join(rd, "_market.xlsx")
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
    exp = json.load(open(os.path.join(work, "layout.json")))["expected"]      # verify's record: the formula cells
    assert set(exp) == set(book.TABS) and exp["Leaders & Laggards"] == {} and exp["Tracker"] == {}
    per_row = 3 + 3 + 3                          # pct x3, rank x3, composite, quadrant, label
    assert len(exp["Screen"]) == per_row * 4 and len(exp["Industry Groups"]) == per_row * 2
    assert sorted(v for k, v in exp["Screen"].items() if k.startswith("P")) == sorted(
        ["confirmed", "early", "peak on peak", "off menu"])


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
    open(os.path.join(rd, "~$_market.xlsx"), "w").close()
    rep, work = run_build(rd, node_for(calls), scheduled=True)
    assert "skipped" in rep and "Excel" in rep["skipped"]
    assert calls == [] and not os.path.exists(os.path.join(rd, "_market.xlsx")) and not os.path.exists(work)
    with pytest.raises(SystemExit, match="Excel"):                     # by hand: stop and say so
        run_build(rd, node_for())


def test_scheduled_cli_skip_exits_0(tmp_path):
    # monthly.sh reads the exit code and the JSON: a skip is not a failure. The real CLI runs here, so a fake node that
    # exits 1 at once sits first on PATH: if the lock name ever drifts and the skip is missed, the build fails fast on
    # it instead of starting a live universe refresh (25 minutes of Yahoo calls).
    (tmp_path / "~$_market.xlsx").write_text("")
    s = tmp_path / "settings.json"
    s.write_text(json.dumps({"research_dir": str(tmp_path)}))
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "node").write_text("#!/bin/sh\necho 'no node in this test' >&2\nexit 1\n")
    (fake / "node").chmod(0o755)
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "build.py"), "--scheduled", "--work", str(tmp_path / "w"),
                        "--out", str(tmp_path / "w" / "out.xlsx")], capture_output=True, text=True, timeout=120,
                       env={**os.environ, "BUYSIDE_SETTINGS": str(s), "PATH": f"{fake}:{os.environ.get('PATH', '')}"})
    assert p.returncode == 0, p.stderr
    assert "skipped" in json.loads(p.stdout) and not (tmp_path / "w").exists()


def test_another_universe_is_refreshed_first(tmp_path, node_for):
    # the old S&P 500 snapshot is young but is not the screen's universe: refresh before screening, with the hour the
    # S&P 1500 refresh needs (about 25 minutes; group.node's default 30 would kill a slow one)
    calls, timeouts = [], {}
    status = {"as_of": AS_OF, "stale": False, "universe": "S&P 500"}
    node = node_for(calls, status=status)

    def timed(script, *args, timeout=None):
        timeouts.setdefault(os.path.basename(script), timeout)
        return node(script, *args, timeout=timeout)
    rep, _ = run_build(str(tmp_path), timed)
    assert ("refresh_universe.mjs",) in calls
    assert rep["snapshot"]["refreshed"] is True
    assert timeouts["refresh_universe.mjs"] == 3600


def test_snapshot_changed_during_the_run_stops(tmp_path, node_for):
    # the status said one snapshot, the read served another (the monthly refresh landed in between): the measures
    # and the Tracker column would carry the wrong date, so stop and rerun (model-momentum's gather does the same)
    status = {**UNIVERSE_OK, "as_of": "2026-10-30"}
    with pytest.raises(SystemExit, match="changed during the run"):
        run_build(str(tmp_path), node_for(status=status))
    assert not os.path.exists(os.path.join(str(tmp_path), "_market.xlsx")), "nothing created before the check"


def _first_build(rd, node):
    rep, _ = run_build(rd, node)
    shutil.copyfile(rep["out"], rep["workbook"])
    return rep["workbook"]


def test_renamed_or_deleted_tab_is_a_warning(tmp_path, node_for):
    # the build finds its tabs by name: a Tracker the user renamed is kept as their own tab and a new, empty one is
    # built, so the history (and the turned flags) would vanish without a word; the user must hear it
    rd = str(tmp_path)
    P = _first_build(rd, node_for())
    wb = openpyxl.load_workbook(P)
    wb["Tracker"].title = "Old tracker"
    del wb["Screen"]
    wb.save(P)
    rep, _ = run_build(rd, node_for())
    w = "\n".join(rep["warnings"])
    assert "Tracker" in w and "history" in w and "turned" in w
    assert "Screen" in w and "Notes" in w and "rename it back" in w
    assert "Industry Groups" not in w and "Leaders" not in w
    first, _ = run_build(str(tmp_path / "new"), node_for())
    assert not any("missing" in x for x in first["warnings"]), "a new workbook has none of the tabs yet: no warning"


def test_leaders_are_sub_industries_only(tmp_path, node_for):
    # the sub-industry is the ranking unit (R-050): leaders and laggards are listed per sub-industry, never per
    # industry group (which would repeat every member a second time)
    rd = str(tmp_path)
    rep, _ = run_build(rd, node_for())
    ws = openpyxl.load_workbook(rep["out"])["Leaders & Laggards"]
    heads = [c.value for c in ws["A"] if isinstance(c.value, str) and " · " in c.value and "(" in c.value]
    assert heads and all("(sub-industry)" in h for h in heads), heads
    tickers = [c.value for c in ws["A"] if c.value in mm_tickers()]
    assert len(tickers) == len(set(tickers)), "each member listed once"


def mm_tickers():
    from conftest import PLAN
    return {t for _, ts, *_ in PLAN.values() for t in ts}


def test_note_survives_its_group_leaving_and_coming_back(tmp_path, universe):
    # a group that drops out of the universe keeps its note on the Tracker; when it returns, the note is back on
    # its Screen row (not lost, not duplicated)
    snap, codes = universe
    gone = {"S4A", "S4B", "S4C"}
    snap2 = {**snap, "rows": {t: r for t, r in snap["rows"].items() if t not in gone}}
    codes2 = {t: c for t, c in codes.items() if t not in gone}
    full = lambda: mm.fake_node((snap, None, None, codes), status=UNIVERSE_OK, security=SECURITY)   # noqa: E731
    less = lambda: mm.fake_node((snap2, None, None, codes2), status=UNIVERSE_OK, security=SECURITY)   # noqa: E731
    rd = str(tmp_path)
    P = _first_build(rd, full())
    wb = openpyxl.load_workbook(P)
    ws = wb["Screen"]
    row = next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 1).value == "20101020")
    ws.cell(row, 20).value = "short ideas here"
    wb.save(P)
    for node, listed in ((less, False), (full, True)):
        rep, _ = run_build(rd, node())
        shutil.copyfile(rep["out"], P)
        assert book.read_state(P)["notes"] == {"20101020": "short ideas here"}
        on_screen = [r for r in openpyxl.load_workbook(P)["Screen"].iter_rows(values_only=True) if r[0] == "20101020"]
        assert bool(on_screen) is listed and (not listed or on_screen[0][19] == "short ideas here")
        tracker = [r for r in openpyxl.load_workbook(P)["Tracker"].iter_rows(values_only=True) if r[0] == "20101020"]
        assert tracker[0][3] == (None if listed else "short ideas here"), "the Tracker carries it only while unlisted"


def test_copyover_refuses_open_or_changed_workbook(tmp_path, node_for):
    # the house rule: never copy over a workbook saved since the build started, or one Excel has open
    rep, _ = run_build(str(tmp_path), node_for())
    P = rep["workbook"]
    lock = os.path.join(str(tmp_path), "~$_market.xlsx")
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
    md = note.write_md(work, str(tmp_path / "_market" / "notes"), "2026-11-29")
    assert os.path.basename(md) == "2026-11-29 market pulse.md", "the shared market note (market-model adds its section)"
    text = open(md).read()
    assert text.index('class="cover"') < text.index("**Contents**") < text.index("## ")
    assert "<h1>Market pulse</h1>" in text
    assert text.index("## The momentum screen") < text.index(f"### {note.SECTIONS[0]}"), "momentum sections nest under it"
    for s in note.SECTIONS:
        assert f"## {s}" in text
    assert "Sub 10101010" in text and "ALPC" in text and "today's members" in text   # names, folds, survivorship


def test_note_warnings_have_their_own_section_before_survivorship(tmp_path, node_for):
    # a warning is a call the user must hear: it gets its own section (in the contents), not a tail on Survivorship
    status = {**UNIVERSE_OK, "stale": True}
    rep, work = run_build(str(tmp_path), node_for(status=status, refresh={"refreshed": False, "reason": "rate limit"}))
    assert rep["warnings"]
    text = open(note.write_md(work, str(tmp_path / "_market" / "notes"), "2026-11-29")).read()
    assert "Warnings" in note.SECTIONS
    w, s = text.index("## Warnings"), text.index("## Survivorship")
    assert w < s and all(x in text[w:s] for x in rep["warnings"])
    assert not any(x in text[s:] for x in rep["warnings"])
    rep, work = run_build(str(tmp_path / "ok"), node_for())
    text = open(note.write_md(work, str(tmp_path / "ok" / "_market" / "notes"), "2026-11-29")).read()
    assert "None." in text[text.index("## Warnings"):text.index("## Survivorship")]


@pytest.mark.slow
def test_verify_recalculates_and_every_other_part_is_identical(tmp_path, node_for):
    # LibreOffice opens and recalculates the build, every composite / percentile / rank / quadrant / label formula
    # equals Python's value (Python sorts the blocks; the formulas are what the user traces), the four tabs hold no
    # error values, nothing else changed, and a PNG of the Screen tab is made (or verify says why not)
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
    assert r["failed"] == [] and r["checked"] == 9 * (4 + 2), r["checked"]
    assert r["png"].endswith("screen.png") and os.path.exists(r["png"]), r["png"]


def test_the_note_is_named_by_the_snapshot_date_not_the_run_date(tmp_path):
    """The first live note was named 2026-11-29 (the Mac's date) for the 2026-11-30 snapshot."""
    import json, note
    work = tmp_path / "w"
    work.mkdir()
    (work / "screen.json").write_text(json.dumps({"snapshot": {"as_of": "2026-11-30"}}))
    assert note.snapshot_date(str(work)) == "2026-11-30"


@pytest.mark.slow
def test_verify_formulas_with_a_missing_measure(tmp_path, universe):
    # a group without estimates has no breadth and no group NTM change: its pct breadth and rank are n/a, the
    # composite averages the two measures left (Python's "mean over the measures present"), the quadrant formula
    # says unknown; LibreOffice must agree with Python on every one, or the user's trace would not match the sort
    snap, codes = universe
    rows = {t: ({**r, "estimates": None} if t in ("S4A", "S4B", "S4C") else r) for t, r in snap["rows"].items()}
    node = mm.fake_node(({**snap, "rows": rows}, None, None, codes), status=UNIVERSE_OK, security=SECURITY)
    import verify
    rep, work = run_build(str(tmp_path), node)
    exp = json.load(open(os.path.join(work, "layout.json")))["expected"]["Screen"]
    assert "unknown" in exp.values() and "n/a" in exp.values()
    r = verify.run(rep["workbook"], rep["out"], work)
    assert r["ok"] and r["failed"] == [], r


MARKET_NOW = {"date": "2026-12-01", "level": 6900.0, "ntm_eps": 310.0, "pe_ntm": 22.26, "percentile": 0.93,
              "tnx": 0.042, "implied_wacc": 0.061, "erp": 0.019, "pe_read": "euphoria", "erp_read": "euphoria",
              "regime": "euphoria", "div_yield": 0.012, "ntm_growth": 0.14, "proxy_return": 0.152, "chg30": 0.01,
              "chg90": 0.03, "breadth": 0.1, "coverage": 0.99, "splice_gap": -0.02}


def market_json(tmp_path, warnings=()):
    p = tmp_path / "market.json"
    p.write_text(json.dumps({"as_of": "2026-12-01", "warnings": list(warnings), "now": MARKET_NOW}))
    return str(p)


def test_note_leads_with_the_market_when_it_landed(tmp_path, node_for):
    # the monthly note is the market pulse: the market's reading first, then the screen; a failed half is said
    rep, work = run_build(str(tmp_path), node_for())
    md = note.write_md(work, str(tmp_path / "notes"), "2026-12-01",
                       market=market_json(tmp_path, ["Coverage under 95%."]),
                       problems=["market-momentum: verify failed"])
    text = open(md).read()
    assert text.index("**Contents**") < text.index("## Problems this month") < text.index("## The market") \
        < text.index("## The momentum screen")
    assert "Regime: euphoria" in text and "22.3x" in text and "verify failed" in text
    assert "Warning: Coverage under 95%." in text and "-2.0%" in text
    contents = text[text.index("**Contents**"):text.index("## ")]
    assert contents.index("The market") < contents.index("The momentum screen")


def test_note_without_the_market_has_no_market_section(tmp_path, node_for):
    rep, work = run_build(str(tmp_path), node_for())
    text = open(note.write_md(work, str(tmp_path / "notes"), "2026-12-01")).read()
    assert "## The market\n" not in text and "Problems this month" not in text and "## The momentum screen" in text


def test_note_with_the_momentum_half_failed_still_says_the_market(tmp_path):
    # no screen.json (the momentum build failed): the note still carries the market and names the problem
    work = tmp_path / "w"
    work.mkdir()
    text = open(note.write_md(str(work), str(tmp_path / "notes"), "2026-12-01", market=market_json(tmp_path),
                              problems=["market-momentum: the build failed (exit 1)"])).read()
    assert "Regime: euphoria" in text and "the build failed" in text
    assert "not built this month" in text[text.index("## The momentum screen"):]


def test_note_cli_takes_the_market_and_problems(tmp_path):
    work = tmp_path / "w"
    work.mkdir()
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "note.py"), "--work", str(work), "--out-dir",
                        str(tmp_path / "notes"), "--market", market_json(tmp_path), "--problem", "a: x failed",
                        "--problem", "b: y failed"], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    md = json.loads(p.stdout)["md"]
    assert os.path.basename(md) == "2026-12-01 market pulse.md", "dated by the market's snapshot without screen.json"
    text = open(md).read()
    assert "x failed" in text and "y failed" in text


def test_no_screen_ignores_an_older_screen_json(tmp_path, node_for):
    # the momentum half failed this month: last month's screen.json is still in the work folder and must not be
    # described as this month's screen
    rep, work = run_build(str(tmp_path), node_for())
    text = open(note.write_md(work, str(tmp_path / "notes"), "2026-12-01", market=market_json(tmp_path),
                              problems=["market-momentum: verify failed (exit 1)"], screen=False)).read()
    assert "not built this month" in text and "Sub 10101010" not in text
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "note.py"), "--work", work, "--out-dir",
                        str(tmp_path / "n2"), "--market", market_json(tmp_path), "--no-screen"],
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    assert os.path.basename(json.loads(p.stdout)["md"]) == "2026-12-01 market pulse.md"


def test_both_halves_failed_dates_the_note_today_not_last_month(tmp_path, node_for):
    # last month's screen.json is still in the work folder: with --no-screen and no --market the note is dated today,
    # so last month's note is not overwritten
    rep, work = run_build(str(tmp_path), node_for())
    out = tmp_path / "notes"
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "note.py"), "--work", work, "--out-dir", str(out),
                        "--no-screen", "--problem", "both failed"], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    md = json.loads(p.stdout)["md"]
    assert os.path.basename(md) == f"{dt.date.today().isoformat()} market pulse.md"
    empty = tmp_path / "empty"
    empty.mkdir()
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "note.py"), "--work", str(empty), "--out-dir",
                        str(out / "2"), "--problem", "both failed"], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr   # no screen.json and no market: no crash, dated today
    assert os.path.basename(json.loads(p.stdout)["md"]) == f"{dt.date.today().isoformat()} market pulse.md"
