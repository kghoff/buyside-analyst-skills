"""The tab sets the Street's models against ours cell for cell: every 'Ours' is a link to the right MOD cell (never a
copy, so the model stays the source), every vendor number is typed blue with a note naming its file and cell (a reader
can check it), the Δ is a formula on those two cells, the thresholds are yellow (the user owns them), an unmapped line
says so with candidates, and a model with no vendor export still gets the tab (with the Ours column) and a warning."""
import datetime as dt
import os
import zipfile

import openpyxl
from openpyxl.cell.cell import MergedCell

import build
import make_fixture
from conftest import ACT_Q, QUARTERS, Recorder, YEARS


def grid(path):
    wb = openpyxl.load_workbook(path)
    ws = wb[build.TAB]
    return wb, ws


def find(ws, text, col=None, line=False):
    """The cell holding `text` (in column `col`); line=True wants a comparison line (its unit sits in column C), not the
    group label of the same name."""
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c, MergedCell):
                continue
            if (col is None or c.column_letter == col) and isinstance(c.value, str) and c.value.strip() == text:
                if line and not ws.cell(c.row, 3).value:
                    continue
                return c
    raise AssertionError(f"{text!r} not on the tab")


def test_tab_lands_after_consensus_and_nothing_else_moves(built, fixture_model):
    out, rep, work, _ = built
    wb = openpyxl.load_workbook(out)
    names = wb.sheetnames
    assert names.index(build.TAB) == names.index("Consensus") + 1 and rep["after"] == "Consensus"
    assert wb.active.title == "Valuation" and wb["MOD"].print_area.endswith("$A$1:$D$10")
    a, b = zipfile.ZipFile(fixture_model), zipfile.ZipFile(out)
    same = [n for n in a.namelist() if n.startswith("xl/worksheets/") and a.read(n) == b.read(n)]
    assert len(same) == 4                                       # MOD, Multiples, Consensus, Valuation untouched byte for byte


def test_ours_links_mod_and_vendors_are_typed_with_notes(built, fixture_model):
    out, rep, work, _ = built
    wb, ws = grid(out)
    cols = make_fixture.columns(fixture_model)
    r = find(ws, "Revenue", "B", line=True).row
    # columns per period: Ours | Canalyst | Visible Alpha | Δ vs Canalyst | Δ vs Visible Alpha (width 5)
    assert ws.cell(r, 4).value == f"=MOD!${cols['Q1 26E']}$3" and ws.cell(r, 4).font.color.rgb == "FF008000"
    assert ws.cell(r, 9).value == f"=MOD!${cols['Q2 26E']}$3"
    can, va = ws.cell(r, 5), ws.cell(r, 6)
    assert can.value == 300.0 and can.font.color.rgb == "FF0000FF" and va.value == 305.0
    assert "Test Co TEST US.xlsx" in can.comment.text and "Model!D7" in can.comment.text
    assert "consensus mean" in va.comment.text and "high 309" in va.comment.text and "low 301" in va.comment.text
    assert ws.cell(r, 7).value == "=IFERROR(D{0}/E{0}-1,\"n/a\")".format(r) and ws.cell(r, 7).font.color.rgb == "FF000000"
    assert ws.cell(r, 8).value == "=IFERROR(D{0}/F{0}-1,\"n/a\")".format(r)
    # the period header row carries every forecast period, merged over its five columns
    assert ws.cell(r - 3, 4).value == "Q1 26E" or ws.cell(r - 2, 4).value == "Ours"
    assert rep["deltas"] > 0 and rep["lines"] == 4


def test_pct_lines_compare_in_bps_and_levels_only_are_shaded(built):
    out, rep, work, _ = built
    wb, ws = grid(out)
    g = find(ws, "Revenue growth", "B", line=True).row
    assert ws.cell(g, 3).value == "%"
    assert ws.cell(g, 7).value == f"=D{g}-E{g}" and ws.cell(g, 7).number_format.startswith("0.0%")   # points, as a %
    # Visible Alpha has no match for the growth line: n/a in grey, no Δ formula
    assert ws.cell(g, 6).value == "n/a" and ws.cell(g, 8).value is None
    # the shading rules test the unit column, so a % row is never shaded on the forecast block
    rules = [str(r.formula) for rng in ws.conditional_formatting for r in rng.rules]
    assert any('$C' in f and '<>"%"' in f and "$C$3" in f for f in rules)       # band on levels only
    assert any("$C$4" in f for f in rules)                                        # the 20% flag
    assert any("$C$5" in f for f in rules) and any("$C$6" in f for f in rules)    # audit tolerances


def test_thresholds_are_yellow_inputs_with_defaults(built):
    out, rep, work, _ = built
    wb, ws = grid(out)
    for lab, want in ((build.BAND, 0.05), (build.FLAG, 0.20), (build.AUDIT_LVL, 0.005), (build.AUDIT_BPS, 0.001)):
        c = find(ws, lab, "B")
        v = ws.cell(c.row, 3)
        assert v.value == want and v.fill.fgColor.rgb == "FFFFFF99", lab
    assert "R-154" in ws["C3"].comment.text


def test_audit_block_uses_actual_periods_and_mapping_shows_candidates(built):
    out, rep, work, _ = built
    wb, ws = grid(out)
    titles = [c.value for c in ws["A"] if isinstance(c.value, str) and c.value[:2] in ("1.", "2.", "3.", "4.")]
    assert [t[:2] for t in titles] == ["1.", "2.", "3.", "4."]
    t2 = next(c.row for c in ws["A"] if isinstance(c.value, str) and c.value.startswith("2. ACTUALS AUDIT"))
    assert ws.cell(t2 + 1, 4).value == ACT_Q[0]
    # mapping: the unmapped line names its candidates in a note and offers a yellow override per vendor
    t3 = next(c.row for c in ws["A"] if isinstance(c.value, str) and c.value.startswith("3. MAPPING"))
    hdr = {ws.cell(t3 + 1, c).value: c for c in range(1, 12)}
    assert "Override (canalyst)" in hdr and "Override (va)" in hdr
    row = next(r for r in range(t3 + 2, t3 + 8) if ws.cell(r, 2).value == "rev_g")
    va_col = hdr["Visible Alpha: matched line"]
    assert ws.cell(row, va_col).value == "not matched" and "Total revenue - Y/Y growth" in ws.cell(row, va_col).comment.text
    assert ws.cell(row, hdr["Override (va)"]).fill.fgColor.rgb == "FFFFFF99"
    assert any("no line matched for rev_g" in w for w in rep["warnings"])
    # guidance log, newest first, dates as dates
    t4 = next(c.row for c in ws["A"] if isinstance(c.value, str) and c.value.startswith("4. GUIDANCE"))
    assert ws.cell(t4 + 2, 2).value == dt.datetime(2026, 10, 21) and ws.cell(t4 + 2, 6).value == 5.5
    assert ws.cell(t4 + 3, 2).value == dt.datetime(2026, 7, 16)


def test_no_vendor_file_still_builds_the_tab(fixture_model, tmp_path):
    work = str(tmp_path / "w")
    rec = Recorder(with_vendors=False)
    rep = build.build(fixture_model, work, "TEST", str(tmp_path / "o.xlsx"), vendor_files=[], research_dir=str(tmp_path),
                      compare_fn=rec, today=dt.date(2026, 12, 2))
    assert rec.calls[0]["files"] == [] and rep["vendors"] == []
    assert any("No vendor export" in w for w in rep["warnings"])
    wb, ws = grid(str(tmp_path / "o.xlsx"))
    r = find(ws, "Revenue", "B", line=True).row
    assert ws.cell(r, 4).value.startswith("=MOD!") and ws.cell(r, 5).value == "=MOD!$" + make_fixture.columns(fixture_model)["Q2 26E"] + "$3"
    assert "none: no vendor export found" in ws["B8"].value


def test_default_files_come_from_the_street_data_folder(tmp_path):
    d = tmp_path / "TEST" / "Sellside Research" / "_Street Data"
    d.mkdir(parents=True)
    (d / "b.xlsx").write_bytes(b"x"), (d / "a.xlsx").write_bytes(b"x"), (d / "~$a.xlsx").write_bytes(b"x"), (d / "n.pdf").write_bytes(b"x")
    assert [os.path.basename(p) for p in build.default_files(str(tmp_path), "TEST")] == ["a.xlsx", "b.xlsx"]


def test_without_consensus_the_tab_goes_after_multiples(tmp_path):
    m = make_fixture.build(str(tmp_path / "TEST_model.xlsx"), consensus=False)
    rep = build.build(m, str(tmp_path / "w"), "TEST", str(tmp_path / "o.xlsx"), vendor_files=["/x/f.xlsx"],
                      compare_fn=Recorder(), today=dt.date(2026, 12, 2))
    names = openpyxl.load_workbook(str(tmp_path / "o.xlsx")).sheetnames
    assert rep["after"] == "Multiples" and names.index(build.TAB) == names.index("Multiples") + 1
    assert names == ["MOD", "Multiples", build.TAB, "Valuation"]
