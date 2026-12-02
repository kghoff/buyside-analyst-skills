"""The new rows are only trustworthy if they add up to the revenue the model already reports and every typed cell is a
checked value: a segment table read off the wrong column would still look plausible row by row."""
import json
import subprocess
import sys
import os

import openpyxl
import pytest

import layer
import verify
from conftest import fixture_model, plan, values

HERE = os.path.dirname(os.path.abspath(__file__))


def test_tie_passes_exact_and_within_rounding():
    pv = {"Q1 26": {"terms": [60, 30], "revenue": 90, "tol": 0.15},
          "Q2 26": {"terms": [62.1, 31], "revenue": 93, "tol": 0.15}}
    assert verify.tie(pv) == []


def test_tie_fails_on_a_gap():
    probs = verify.tie({"Q1 26": {"terms": [60, 25], "revenue": 90, "tol": 0.15}})
    assert probs and "Q1 26" in probs[0] and "85" in probs[0]


def test_tie_skips_a_period_with_a_blank_term():
    assert verify.tie({"Q1 25": {"terms": [58, None], "revenue": 75, "tol": 0.15}}) == []


def test_periods_from_a_grid_count_reconciling_rows():
    grid = {(10, 10): 55, (12, 10): 30, (5, 10): 5, (16, 10): 90}       # row, col J
    pv = verify.periods(grid, {"Q1 26": 10}, term_rows=[10, 12], recon_rows=[5], rev_row=16,
                        units={"Q1 26": 1.0})
    assert pv["Q1 26"]["terms"] == [55, 30, 5] and verify.tie(pv) == []


@pytest.fixture
def built(tmp_path):
    model = fixture_model(str(tmp_path / "m.xlsx"))
    out = str(tmp_path / "out.xlsx")
    rep = layer.layer(model, plan(), values(), out)
    return model, out, rep


def test_typed_cells_pass(built):
    _, out, rep = built
    assert verify.typed(out, plan(), values(), rep) == []


def test_typed_cells_catch_a_wrong_value(built, tmp_path):
    _, out, rep = built
    vals = values()
    vals["rev_x"]["Q2 26"]["value"] = 61
    assert any("Q2 26" in p for p in verify.typed(out, plan(), vals, rep))


def test_typed_cells_catch_an_unchecked_number(built):
    _, out, rep = built
    vals = values()
    del vals["rev_y"]["Q3 26"]
    assert any("not an accepted value" in p for p in verify.typed(out, plan(), vals, rep))


@pytest.mark.slow
def test_cli_passes_then_catches_a_moved_value(built, tmp_path):
    import lo   # the scripts' own finder: the Mac bundle, PATH, Windows' Program Files (not on PATH there)
    if not lo.SOFFICE:
        pytest.skip("LibreOffice not installed")
    model, out, rep = built
    w = tmp_path / "w"
    w.mkdir()
    for name, obj in (("plan.json", plan()), ("values.json", values()), ("report.json", rep)):
        json.dump(obj, open(w / name, "w"))
    cmd = [sys.executable, os.path.join(HERE, "..", "scripts", "verify.py"), "--before", model, "--after", out,
           "--plan", str(w / "plan.json"), "--values", str(w / "values.json"), "--report", str(w / "report.json"),
           "--work", str(w)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    wb = openpyxl.load_workbook(out)
    wb["MOD"]["G5"] = 999                                  # an old reported number changed by mistake
    wb.save(out)
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 1 and "G5" in r.stdout


def test_a_full_year_sum_must_be_black(built):
    _, out, rep = built
    wb = openpyxl.load_workbook(out)
    from openpyxl.styles import Font
    wb["MOD"]["N10"].font = Font(color="FF0000FF")
    wb.save(out)
    assert any("N10" in p for p in verify.typed(out, plan(), values(), rep))


def test_tie_is_skipped_and_said_when_revenue_is_unchanged(built):
    _, out, rep = built
    p = plan()
    for m in p["new_metrics"]:
        m["segment_revenue"] = False
    p["revenue_unchanged"] = {"file": "f.md", "line": 3, "quote": "q"}
    probs, checked, skipped = verify.check_tie(out, out, p, values(), rep)
    assert probs == [] and checked == 0 and "f.md line 3" in skipped
