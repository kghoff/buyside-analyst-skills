"""The build (spec 5, 8): the first run needs the seed and writes the three tabs after the README; a rerun on the same
snapshot replaces its own monthly row (history never doubles) and never rewrites the user's Market DCF unless asked
(--reset-dcf); an older snapshot stops (history never goes backwards); Excel open skips the scheduled run without a
single fetch; a year-end row missing an input stops before any tab is laid out, naming the year, the field and where
it came from. Every path is a temp folder; the fake node answers for Node and Yahoo."""
import copy
import json
import os
import shutil
import zipfile

import pytest

import book
import build
import copyover
import state
from conftest import seed_years, snapshot, write_seed


def first(tmp_path, fake_run, seed_file, name="o1.xlsx"):
    w = str(tmp_path / "w")
    return build.build(w, os.path.join(w, name), str(tmp_path), run=fake_run, seed=seed_file), w


def promote(rep, tmp_path):
    shutil.copy(rep["out"], os.path.join(str(tmp_path), "_market.xlsx"))


def test_first_run_needs_the_seed(tmp_path, fake_run):
    with pytest.raises(SystemExit, match="seed"):
        build.build(str(tmp_path / "w"), str(tmp_path / "w" / "out.xlsx"), str(tmp_path), run=fake_run)
    assert fake_run.calls == [], "nothing is fetched before the run knows it can build"


def test_first_run(tmp_path, fake_run, seed_file):
    rep, w = first(tmp_path, fake_run, seed_file)
    P = os.path.join(str(tmp_path), "_market.xlsx")
    assert rep["created"] and rep["sha"] == copyover.sha256(P) and book.sheet_names(P) == ["README"], \
        "the build never writes the workbook itself; copyover does"
    assert book.sheet_names(rep["out"]) == ["README", "Market", "Market DCF", "Earnings vs Multiple"]
    assert rep["seeded"] and rep["dcf_written"] and rep["years_added"] == [] and rep["monthly_rows"] == 1
    now = json.load(open(os.path.join(w, "market_now.json")))
    assert now["date"] == "2026-11-30" and now["regime"] and now["level"] == 6900.0
    assert now["basis"] == "own, bottom-up (Yahoo)"
    lay = json.load(open(os.path.join(w, "layout.json")))
    assert set(lay["tabs"]) == set(book.TABS) and all(lay["expected"][t] for t in book.TABS)
    m = json.load(open(os.path.join(w, "market.json")))
    assert m["now"]["pe_ntm"] == rep["pe_ntm"] and m["warnings"] == []
    assert rep["coverage"] == 1.0 and rep["members"] == 4, "the S&P 400 member is not in the S&P 500"
    fetch = [a for s, a in fake_run.calls if s == "fetch_market.mjs"]
    assert fetch and fetch[0][0] == "--from" and fetch[0][1] < "1991-12-31", "the seed's first year-end is fetched"


def test_rerun_same_snapshot_keeps_one_row_and_the_sandbox(tmp_path, fake_run, seed_file):
    rep, w = first(tmp_path, fake_run, seed_file)
    promote(rep, tmp_path)
    P = os.path.join(str(tmp_path), "_market.xlsx")
    dcf = {p: zipfile.ZipFile(P).read(p) for p in book.tab_parts(P, ["Market DCF"])}
    assert dcf
    rep2 = build.build(w, os.path.join(w, "o2.xlsx"), str(tmp_path), run=fake_run)
    assert not rep2["seeded"] and not rep2["dcf_written"]
    lay = json.load(open(os.path.join(w, "layout.json")))
    assert "Market DCF" not in lay["tabs"] and "Market DCF" not in lay["expected"], \
        "the user's sandbox is never compared on a rerun: its numbers are theirs"
    out = zipfile.ZipFile(rep2["out"])
    assert all(out.read(p) == b for p, b in dcf.items())
    promote(rep2, tmp_path)
    s = state.read(P)
    assert len(s["monthly"]) == 1
    assert [y["year"] for y in s["years"]] == [y["year"] for y in seed_years()] + ["2026 YTD"], \
        "the year rows are kept as they were and the YTD row replaced, never doubled"


def test_reset_dcf_rewrites_the_sandbox(tmp_path, fake_run, seed_file):
    rep, w = first(tmp_path, fake_run, seed_file)
    promote(rep, tmp_path)
    rep2 = build.build(w, os.path.join(w, "o2.xlsx"), str(tmp_path), run=fake_run, reset_dcf=True)
    assert rep2["dcf_written"] and "Market DCF" in json.load(open(os.path.join(w, "layout.json")))["tabs"]


def test_older_snapshot_stops(tmp_path, fake_run, seed_file):
    rep, w = first(tmp_path, fake_run, seed_file)
    promote(rep, tmp_path)
    fake_run.snap = snapshot("2026-10-30")
    with pytest.raises(SystemExit, match="older than"):
        build.build(w, os.path.join(w, "o2.xlsx"), str(tmp_path), run=fake_run)


def test_excel_open_skips_the_scheduled_run(tmp_path, fake_run, seed_file):
    open(os.path.join(str(tmp_path), "~$_market.xlsx"), "w").close()
    rep = build.build(str(tmp_path / "w"), str(tmp_path / "w" / "o.xlsx"), str(tmp_path), run=fake_run,
                      seed=seed_file, scheduled=True)
    assert "skipped" in rep and fake_run.calls == []
    with pytest.raises(SystemExit, match="Close Excel"):
        build.build(str(tmp_path / "w"), str(tmp_path / "w" / "o.xlsx"), str(tmp_path), run=fake_run, seed=seed_file)


def test_out_must_be_a_copy(tmp_path, fake_run, seed_file):
    with pytest.raises(SystemExit, match="copy"):
        build.build(str(tmp_path / "w"), os.path.join(str(tmp_path), "_market.xlsx"), str(tmp_path), run=fake_run,
                    seed=seed_file)


@pytest.mark.parametrize("field", ["date", "price", "ntm", "trailing"])
def test_a_year_end_missing_an_input_stops_naming_it(tmp_path, fake_run, field):
    # a hole in the history would otherwise surface as a #DIV/0! deep in a tab, or a chart with a gap
    ys = copy.deepcopy(seed_years())
    ys[4][field] = None
    seed = write_seed(tmp_path / "seed.json", ys)
    with pytest.raises(SystemExit) as e:
        build.build(str(tmp_path / "w"), str(tmp_path / "w" / "o.xlsx"), str(tmp_path), run=fake_run, seed=seed)
    msg = str(e.value)
    assert "1995" in msg and build.FIELD_NAMES[field] in msg and "seed.json" in msg and "FE: FactSet" in msg
    assert not os.path.exists(tmp_path / "w" / "o.xlsx")


def test_a_year_end_without_a_tnx_close_stops(tmp_path, fake_run, seed_file):
    # no ^TNX close on or before the first year-end: the ERP of that year cannot be worked out
    orig = fake_run

    def run(script, *args, timeout=900):
        rc, out, err = orig(script, *args, timeout=timeout)
        if os.path.basename(script) == "fetch_market.mjs":
            out["tnx"]["dates"], out["tnx"]["close"] = out["tnx"]["dates"][1:], out["tnx"]["close"][1:]
        return rc, out, err
    with pytest.raises(SystemExit, match="1991"):
        build.build(str(tmp_path / "w"), str(tmp_path / "w" / "o.xlsx"), str(tmp_path), run=run, seed=seed_file)


def test_a_failed_fetch_stops(tmp_path, fake_run, seed_file):
    def run(script, *args, timeout=900):
        if os.path.basename(script) == "fetch_market.mjs":
            return 1, {"error": "Yahoo said no"}, ""
        return fake_run(script, *args, timeout=timeout)
    with pytest.raises(SystemExit, match="Yahoo said no"):
        build.build(str(tmp_path / "w"), str(tmp_path / "w" / "o.xlsx"), str(tmp_path), run=run, seed=seed_file)


def test_copyover_publishes_the_reading(tmp_path, fake_run, seed_file):
    rep, w = first(tmp_path, fake_run, seed_file)
    to = os.path.join(str(tmp_path), "_market", "market_now.json")
    copyover.run(rep["workbook"], rep["out"], rep["sha"], publish=os.path.join(w, "market_now.json"), to=to)
    assert book.sheet_names(rep["workbook"])[1:] == list(book.TABS)
    assert json.load(open(to))["date"] == "2026-11-30"


def test_copyover_refuses_open_or_changed_workbook(tmp_path, fake_run, seed_file):
    rep, w = first(tmp_path, fake_run, seed_file)
    to = os.path.join(str(tmp_path), "_market", "market_now.json")
    lock = os.path.join(str(tmp_path), "~$_market.xlsx")
    open(lock, "w").close()
    with pytest.raises(SystemExit, match="open"):
        copyover.run(rep["workbook"], rep["out"], rep["sha"], publish=os.path.join(w, "market_now.json"), to=to)
    os.remove(lock)
    with pytest.raises(SystemExit, match="changed"):
        copyover.run(rep["workbook"], rep["out"], "0" * 64, publish=os.path.join(w, "market_now.json"), to=to)
    assert book.sheet_names(rep["workbook"]) == ["README"] and not os.path.exists(to), \
        "nothing copied and nothing published when the copy is refused"


def test_a_failed_publish_after_the_copy_says_so_with_its_own_code(tmp_path, fake_run, seed_file):
    # the workbook was copied (its tabs are updated) but the reading was not: the monthly job must say exactly that
    import subprocess
    import sys
    rep, w = first(tmp_path, fake_run, seed_file)
    blocker = tmp_path / "blocker"
    blocker.write_text("a file where the folder should be")
    to = str(blocker / "market_now.json")
    with pytest.raises(copyover.PublishFailed, match="the workbook was copied, but the reading was not published"):
        copyover.run(rep["workbook"], rep["out"], rep["sha"], publish=os.path.join(w, "market_now.json"), to=to)
    assert book.sheet_names(rep["workbook"])[1:] == list(book.TABS)
    rep, w = first(tmp_path / "b", fake_run, write_seed(tmp_path / "s2.json"))
    p = subprocess.run([sys.executable, copyover.__file__, "--workbook", rep["workbook"], "--built", rep["out"],
                        "--sha", rep["sha"], "--publish", os.path.join(w, "market_now.json"), "--to", to],
                       capture_output=True, text=True)
    assert p.returncode == copyover.PUBLISH_FAILED == 3 and "rerun the publish" in p.stderr
