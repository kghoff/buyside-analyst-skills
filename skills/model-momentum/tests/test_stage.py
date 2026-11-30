import openpyxl
import pytest

import stage as s

WAIT = {"overlay": {"long": "wait or pair", "short": "rolling over"}}
CONFIRMED = {"overlay": {"long": "full", "short": "confirmed"}}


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
