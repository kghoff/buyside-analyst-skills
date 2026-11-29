"""Street variance on SUM follows the house rule: a level (EPS, revenue, EBITDA, FCF) at least 5% from the Street is
worth a look and shaded in its sign's colour; beyond 20% it is flagged apart, because a gap that wide needs the most
backup. Margins are shown in bps and never shaded (no margin band). Tabs built before this rule carry the old 3% band
and a yellow 50 bps margin-band cell: a rerun drops the margin cell, says so, and treats an unrecorded 3% as possibly
the old default (kept, with a warning)."""
import json
import os
import shutil

import openpyxl

import build
import layout
from conftest import no_fetch
from test_cf import _rules


def test_level_deltas_shade_at_5pct_and_flag_beyond_20pct(built):
    out, _, work = built
    R = json.load(open(os.path.join(work, "layout.json")))["refs"]
    ws = openpyxl.load_workbook(out)["SUM"]
    assert (ws[R["band"]].value, ws[R["flag"]].value) == (0.05, 0.20)
    b, f = (f"$C${R[k][1:]}" for k in ("band", "flag"))
    for n in ("d_eps", "d_rev"):
        r = R["rows"][n]
        got = [x for s, x in _rules(out) if s == f"F{r}:M{r}"]
        assert got == [f"AND(ISNUMBER(F{r}),F{r}&gt;{f})", f"AND(ISNUMBER(F{r}),F{r}&lt;-{f})",
                       f"AND(ISNUMBER(F{r}),F{r}&gt;={b})", f"AND(ISNUMBER(F{r}),F{r}&lt;=-{b})"], n


def test_margin_deltas_are_unshaded_and_the_margin_band_is_gone(built):
    out, _, work = built
    R = json.load(open(os.path.join(work, "layout.json")))["refs"]
    d = R["rows"]["d_ebitda_m"]
    assert not [x for s, x in _rules(out) if s == f"F{d}:M{d}"]
    ws = openpyxl.load_workbook(out)["SUM"]
    assert not any("margin band" in str(c.value) for row in ws.iter_rows() for c in row if c.value)
    assert "margin_band" not in R


def _old_tab(built, tmp_path, band, mband):
    """A copy of the built model made to look like an old SUM: the old 3% band and the 50 bps margin-band cell."""
    m = str(tmp_path / "TEST_model.xlsx")
    shutil.copy(built[0], m)
    wb = openpyxl.load_workbook(m)                    # a test copy, never a user's model
    ws = wb["SUM"]
    ws["C51"] = band
    ws["B53"], ws["C53"] = "Street margin band (bps)", mband
    wb.save(m)
    return m


def test_rerun_without_a_record_keeps_3pct_but_warns_and_drops_the_margin_band(built, tmp_path):
    m = _old_tab(built, tmp_path, 0.03, 75)
    rep = build.build(m, str(tmp_path / "w"), "TEST", str(tmp_path / "o.xlsx"), research_dir=str(tmp_path),
                      fetch=no_fetch)
    s = openpyxl.load_workbook(str(tmp_path / "o.xlsx"))["SUM"]
    assert s["C51"].value == 0.03 and layout.BAND in rep["users_kept"]
    assert any("3%" in w and "5%" in w for w in rep["warnings"])
    assert any("Street margin band" in w and "75" in w for w in rep["warnings"])
    assert s["B53"].value != "Street margin band (bps)"


def test_rerun_with_a_record_moves_the_old_default_to_5pct(built, tmp_path):
    m = _old_tab(built, tmp_path, 0.03, 50)
    work = tmp_path / "w"
    work.mkdir()
    json.dump({layout.BAND: {"value": 0.03, "user": False}, "Street margin band (bps)": {"value": 50, "user": False}},
              open(work / "inputs_written.json", "w"))
    rep = build.build(m, str(work), "TEST", str(tmp_path / "o.xlsx"), research_dir=str(tmp_path), fetch=no_fetch)
    assert openpyxl.load_workbook(str(tmp_path / "o.xlsx"))["SUM"]["C51"].value == 0.05
    assert layout.BAND not in rep["users_kept"] and not any("3%" in w for w in rep["warnings"])
