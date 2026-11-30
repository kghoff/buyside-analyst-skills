import json
import os
import time

import openpyxl
import pytest

import stage as s

WAIT = {"quadrant": {"quadrant": "off menu"}, "overlay": {"long": "wait or pair", "short": "rolling over"}}
OFF_HALF = {"quadrant": {"quadrant": "off menu"}, "overlay": {"long": "half", "short": "rolling over"}}
CONFIRMED = {"quadrant": {"quadrant": "confirmed"}, "overlay": {"long": "full", "short": "confirmed"}}


def model(tmp_path, valuation=None, short=None):
    wb = openpyxl.Workbook()
    wb.active.title = "MOD"
    if valuation is not None:
        ws = wb.create_sheet("Valuation")
        ws["A3"], ws["B3"] = "Overall verdict (the agent's call: Buy / Hold / Sell)", valuation
    if short is not None:
        ws = wb.create_sheet("Short Check")
        ws["A5"], ws["B5"] = "Verdict (the rule)", short
    p = tmp_path / "XYZ_model.xlsx"
    wb.save(p)
    return str(p)


def pitch(tmp_path, call):
    d = tmp_path / "XYZ" / "Pitch"
    d.mkdir(parents=True)
    (d / "2026-11-20 XYZ Pitch.md").write_text(f"**Call: {call}. Action: Buy under $50.**\n\nbody\n")


def test_stage_line_is_the_furthest_stage_present(tmp_path):
    assert s.detect(None, "XYZ", str(tmp_path), WAIT)["line"] == "no model"
    assert s.detect(model(tmp_path), "XYZ", str(tmp_path), WAIT)["line"] == "model only"
    rd = tmp_path / "XYZ" / "Filings Research"
    rd.mkdir(parents=True)
    (rd / "2026-11-01 XYZ Filings Research Report.pdf").write_bytes(b"%PDF")
    assert s.detect(model(tmp_path), "XYZ", str(tmp_path), WAIT)["line"] == "research done"
    assert s.detect(model(tmp_path, valuation="Hold"), "XYZ", str(tmp_path), WAIT)["line"] == "valued"
    assert s.detect(model(tmp_path, "Hold", "No short"), "XYZ", str(tmp_path), WAIT)["line"] == "short-checked"
    pitch(tmp_path, "Watch")
    assert s.detect(model(tmp_path, "Hold", "No short"), "XYZ", str(tmp_path), WAIT)["line"] == "pitched"


def test_buy_against_a_wait_overlay_flags_valuation(tmp_path):
    f = s.detect(model(tmp_path, valuation="Buy"), "XYZ", str(tmp_path), WAIT)["flags"]
    assert len(f) == 1 and "/model-valuation" in f[0] and "R-055" in f[0]


@pytest.mark.parametrize("verdict", ["Alpha short", "Filler short"])
def test_a_short_in_a_confirmed_neighborhood_flags_short_check(tmp_path, verdict):
    f = s.detect(model(tmp_path, short=verdict), "XYZ", str(tmp_path), CONFIRMED)["flags"]
    assert len(f) == 1 and "/model-short" in f[0] and "R-056" in f[0]


def test_a_long_pitch_against_a_wait_overlay_flags_write_pitch(tmp_path):
    pitch(tmp_path, "Long")
    f = s.detect(model(tmp_path), "XYZ", str(tmp_path), WAIT)["flags"]
    assert len(f) == 1 and "/write-pitch" in f[0]


def test_no_flags_when_the_work_agrees_with_the_overlay(tmp_path):
    pitch(tmp_path, "Long")
    assert s.detect(model(tmp_path, "Buy", "No short"), "XYZ", str(tmp_path), CONFIRMED)["flags"] == []
    (tmp_path / "XYZ" / "Pitch" / "2026-11-20 XYZ Pitch.md").write_text("**Call: Watch. Action: none.**\n")
    assert s.detect(model(tmp_path, "Hold", "Alpha short"), "XYZ", str(tmp_path), WAIT)["flags"] == []


def test_a_buy_in_an_off_menu_group_flags_valuation_even_when_the_overlay_is_half(tmp_path):
    """I6 (spec 4.4): any Valuation Buy in an off-menu group is flagged; the wording follows the long overlay."""
    f = s.detect(model(tmp_path, valuation="Buy"), "XYZ", str(tmp_path), OFF_HALF)["flags"]
    assert len(f) == 1 and "/model-valuation" in f[0] and "half size at most" in f[0]
    f = s.detect(model(tmp_path, valuation="Buy"), "XYZ", str(tmp_path), WAIT)["flags"]
    assert "wait or pair" in f[0]


def test_an_unrecalculated_short_check_verdict_is_read_from_model_shorts_record(tmp_path):
    """I4: model-short writes its verdict as a formula; a model never opened in Excel has no stored value, so the
    R-056 flag would silently miss. model-short's layout.json records what B5 recalculates to."""
    p = model(tmp_path, short='=IF(1=1,"Filler short","No short")')
    r = s.detect(p, "XYZ", str(tmp_path), CONFIRMED)
    assert r["flags"] == [] and any("recalculated in Excel" in w for w in r["warnings"]), "no record: say so"
    lay = tmp_path / "_model_work" / "model-short"
    lay.mkdir(parents=True)
    (lay / "layout.json").write_text(json.dumps({"expected": {"B5": "Filler short"}}))
    r = s.detect(p, "XYZ", str(tmp_path), CONFIRMED)
    assert len(r["flags"]) == 1 and "/model-short" in r["flags"][0] and r["warnings"] == []


def test_the_newest_pitch_is_by_modified_time_not_by_name(tmp_path):
    """M7: a rerun's file can sort before an older one by name (a different date format, a copy)."""
    pitch(tmp_path, "Watch")
    d = tmp_path / "XYZ" / "Pitch"
    newer = d / "0 XYZ Pitch.md"
    newer.write_text("**Call: Long. Action: Buy.**\n")
    old = time.time() - 3600
    os.utime(d / "2026-11-20 XYZ Pitch.md", (old, old))
    f = s.detect(model(tmp_path), "XYZ", str(tmp_path), WAIT)["flags"]
    assert any("/write-pitch" in x for x in f)
