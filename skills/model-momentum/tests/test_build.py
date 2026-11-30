"""The Momentum tab on a fixture model (openpyxl-made, never a user's): the user's workbook changes only by the new
tab (house rule: every other part byte-identical), the short-side cells model-short links to hold the verdict, the
user's decoupling answer survives a rerun, and no model means no workbook at all. Fast tests read the XML; one slow
test recalculates in LibreOffice and checks every formula lands on the value compute.py worked out."""
import json
import os
import re
import shutil
import sys
import zipfile

import openpyxl
import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "fixtures"))
import make_fixture  # noqa: E402

import build  # noqa: E402
import layout  # noqa: E402
from conftest import fake_node  # noqa: E402
import verify  # noqa: E402
from tabkit import changed_parts  # noqa: E402
from xlsx import Package  # noqa: E402


@pytest.fixture(scope="session")
def fixture_model(tmp_path_factory):
    return make_fixture.build(str(tmp_path_factory.mktemp("fx") / "AAA_model.xlsx"))


@pytest.fixture(scope="session")
def built(fixture, fixture_model, tmp_path_factory):
    """One build of the fixture: (model, out, report, work, node calls)."""
    work = str(tmp_path_factory.mktemp("work"))
    out = os.path.join(work, "out.xlsx")
    calls = []
    rep = build.build(fixture_model, work, "AAA", out, str(tmp_path_factory.mktemp("rd")), run=fake_node(fixture, calls))
    return fixture_model, out, rep, work, calls


def sheet_xml(path, tab="Momentum"):
    pkg = Package(path)
    part = {s[0]: s for s in pkg.sheets()}[tab][3]
    return pkg.text(part)


def test_the_tab_is_added_last_and_nothing_else_in_the_workbook_changes(built):
    model, out, rep, _, _ = built
    names = [s[0] for s in Package(out).sheets()]
    assert names == ["MOD", "Short Check", "Momentum"]
    assert changed_parts(model, out, verify.tab_parts(out)) == []
    a, b = zipfile.ZipFile(model), zipfile.ZipFile(out)
    for n in a.namelist():
        if n.startswith("xl/worksheets/") or n.startswith("docProps/"):
            assert a.read(n) == b.read(n), f"{n} changed: only the Momentum tab's own parts may"


def test_the_short_side_cells_hold_the_verdict_model_short_reads(built):
    _, out, rep, work, _ = built
    lay = json.load(open(os.path.join(work, "layout.json")))
    E, K = lay["expected"], lay["kinds"]
    C = layout.SHORT_CELLS
    assert rep["quadrant"] == "confirmed", "the conftest group is built to be in favor with estimates rising"
    assert E[C["quadrant"]] == "confirmed" and K[C["quadrant"]] == "formula", "the quadrant is a formula: the rule shows"
    assert E[C["short"]] == "confirmed" and K[C["short"]] == "formula"
    assert E[C["rolling_over"]] == "no"
    ws = openpyxl.load_workbook(out, read_only=True)["Momentum"]
    assert ws[C["level"]].value == "sub industry"
    assert ws[C["as_of"]].value == "2026-11-27"
    assert ws["A6"].value == "Quadrant" and ws["A10"].value.startswith("Overlay, short side")


def test_the_short_check_flag_is_on_the_tab(built):
    """Short Check calls it a filler short in a confirmed neighborhood: the tab must say so (R-056) and name the rerun."""
    _, out, rep, _, _ = built
    assert any("Rerun /model-short" in f for f in rep["flags"])
    ws = openpyxl.load_workbook(out, read_only=True)["Momentum"]
    texts = [c for row in ws.iter_rows(values_only=True) for c in row if isinstance(c, str)]
    assert any("Rerun /model-short" in t for t in texts)


def test_every_number_on_the_visible_bands_is_a_formula(built):
    """Spec 4.3: a reader sees where each number came from. Typed numbers live only in the hidden block (Z onward)
    and in History (earlier runs' records)."""
    _, _, _, work, _ = built
    lay = json.load(open(os.path.join(work, "layout.json")))
    hist = int(re.sub(r"\D", "", lay["refs"]["history_end"])) - len(json.load(open(os.path.join(work, "history.json.next"))))
    typed_numbers = [ref for ref, k in lay["kinds"].items() if k == "typed" and ref in lay["expected"]
                     and re.match(r"[A-H]\d+$", ref) and int(re.sub(r"\D", "", ref)) <= hist]
    assert typed_numbers == []


def test_the_data_block_and_chart_series_are_hidden_and_three_charts_drawn(built):
    _, out, _, _, _ = built
    x = sheet_xml(out)
    for c in (26, 27, 39, 44):
        assert f'<col min="{c}" max="{c}" width="0" customWidth="1" hidden="1"/>' in x
    z = zipfile.ZipFile(out)
    assert len([n for n in z.namelist() if n.startswith("xl/charts/chart")]) == 3


def test_the_universe_is_read_through_the_layer_and_ranked_from_one_lookup(built):
    *_, calls = built
    lookups = [c for c in calls if c[:2] == ("gics-cli.mjs", "lookup")]
    assert len(lookups) == 2, "one lookup for the stock, one for every universe member"
    assert "G4" not in lookups[1], "an earlier extra is not a universe member"
    assert ("universe-cli.mjs", "read", "--no-prices") in calls


def test_a_rerun_keeps_the_typed_box_and_appends_one_history_row(built, fixture, tmp_path):
    _, out, _, work, _ = built
    model = str(tmp_path / "AAA_model.xlsx")
    wb = openpyxl.load_workbook(out)                    # a scratch copy, never a user's file
    ws = wb["Momentum"]
    row = next(r for r in range(1, ws.max_row + 1) if ws[f"A{r}"].value == layout.DECOUPLE[0])
    ws[f"B{row}"] = "FDA decision on the new sensor"
    wb.save(model)
    w2 = str(tmp_path / "work")
    shutil.copytree(work, w2)
    hist = json.load(open(os.path.join(w2, "history.json.next")))
    hist[0]["as_of"] = "2026-10-30"                    # the last run was a month ago
    json.dump(hist, open(os.path.join(w2, "history.json"), "w"))
    out2 = os.path.join(w2, "out2.xlsx")
    rep = build.build(model, w2, "AAA", out2, str(tmp_path / "rd"), run=fake_node(fixture))
    assert rep["users_kept"] == [layout.DECOUPLE[0]]
    ws2 = openpyxl.load_workbook(out2, read_only=True)["Momentum"]
    assert ws2[f"B{row}"].value == "FDA decision on the new sensor"
    assert rep["history_rows"] == 2
    assert [s[0] for s in Package(out2).sheets()].count("Momentum") == 1


def test_no_model_writes_the_result_and_no_workbook(fixture, tmp_path):
    work = str(tmp_path / "w")
    rep = build.build(None, work, "AAA", None, str(tmp_path / "rd"), run=fake_node(fixture))
    assert rep["tab"] is None and rep["stage"] == "no model"
    assert sorted(os.listdir(work)) == ["history.json", "momentum.json"]
    m = json.load(open(os.path.join(work, "momentum.json")))
    assert m["quadrant"]["quadrant"] == "confirmed" and "per" not in m["group"]["revisions"]


def test_build_reads_no_snapshot_folder_and_no_wikipedia():
    src = open(os.path.join(HERE, "..", "scripts", "build.py")).read()
    assert not re.search(r"(?<!\w)_universe", src), "the snapshot folder is lib/marketdata's to read"
    assert "wikipedia" not in src.lower()


@pytest.fixture(scope="session")
def recalculated(built):
    import verify
    model, out, _, work, _ = built
    return verify.run(model, out, work)


@pytest.mark.slow
def test_recalculated_tab_matches_compute_and_has_no_errors(recalculated):
    r = recalculated
    assert r["failed"] == [] and r["errors"] == [] and r["changed_parts"] == [], r
    assert r["checked"] > 50
    assert not str(r["png"]).startswith("not rendered"), r["png"]
