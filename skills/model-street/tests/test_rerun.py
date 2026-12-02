"""The user owns the yellow cells: a rerun keeps a typed threshold and a typed mapping override, passes the override
to compare() (so the match it forces is the one built), and still rebuilds every link and vendor number."""
import datetime as dt
import os
import shutil

import openpyxl

import build
from conftest import Recorder


def _mapping_cell(ws, line_id, header):
    t3 = next(c.row for c in ws["A"] if isinstance(c.value, str) and c.value.startswith("3. MAPPING"))
    hdr = {ws.cell(t3 + 1, c).value: c for c in range(1, 14)}
    row = next(r for r in range(t3 + 2, t3 + 10) if ws.cell(r, 2).value == line_id)
    return ws.cell(row, hdr[header])


def test_rerun_keeps_overrides_and_thresholds_and_passes_overrides_on(built, tmp_path):
    out1, _, work1, _ = built
    m = str(tmp_path / "TEST_model.xlsx")
    shutil.copy(out1, m)
    wb = openpyxl.load_workbook(m)                     # a test copy, never a user's model
    ws = wb[build.TAB]
    _mapping_cell(ws, "rev_g", "Override (va)").value = "Total revenue - Y/Y growth"
    ws["C3"].value = 0.04
    wb.save(m)
    work = str(tmp_path / "w")
    shutil.copytree(work1, work)
    os.replace(os.path.join(work, "inputs_written.next.json"), os.path.join(work, "inputs_written.json"))
    rec = Recorder()
    out2 = str(tmp_path / "out2.xlsx")
    rep = build.build(m, work, "TEST", out2, vendor_files=["/x/Test Co TEST US.xlsx", "/x/TEST tear sheet.xlsx"],
                      compare_fn=rec, today=dt.date(2026, 12, 2))
    assert rec.calls[0]["overrides"] == {"rev_g": {"va": "Total revenue - Y/Y growth"}}
    assert rep["overrides"] == {"rev_g": {"va": "Total revenue - Y/Y growth"}}
    assert set(rep["users_kept"]) == {"Override|rev_g|va", build.BAND}
    ws2 = openpyxl.load_workbook(out2)[build.TAB]
    assert _mapping_cell(ws2, "rev_g", "Override (va)").value == "Total revenue - Y/Y growth"
    assert ws2["C3"].value == 0.04 and ws2["C3"].fill.fgColor.rgb == "FFFFFF99"
    rev = next(c.row for c in ws2["B"] if c.value == "Revenue" and ws2.cell(c.row, 3).value)
    assert str(ws2.cell(rev, 4).value).startswith("=MOD!$") and ws2.cell(rev, 5).value == 300.0


def test_untouched_rerun_keeps_nothing_and_leaves_one_tab(built, tmp_path):
    out1, _, work1, _ = built
    m = str(tmp_path / "TEST_model.xlsx")
    shutil.copy(out1, m)
    work = str(tmp_path / "w")
    shutil.copytree(work1, work)
    os.replace(os.path.join(work, "inputs_written.next.json"), os.path.join(work, "inputs_written.json"))
    rep = build.build(m, work, "TEST", str(tmp_path / "o.xlsx"), vendor_files=["/x/a.xlsx"], compare_fn=Recorder(),
                      today=dt.date(2026, 12, 2))
    assert rep["users_kept"] == [] and rep["overrides"] == {}
    wb = openpyxl.load_workbook(str(tmp_path / "o.xlsx"))
    assert wb.sheetnames.count(build.TAB) == 1 and wb.sheetnames.index(build.TAB) == wb.sheetnames.index("Consensus") + 1
    assert wb.active.title == "Valuation"


def test_override_for_a_vanished_line_is_dropped_with_a_warning(built, tmp_path):
    out1, _, work1, _ = built
    m = str(tmp_path / "TEST_model.xlsx")
    shutil.copy(out1, m)
    wb = openpyxl.load_workbook(m)
    _mapping_cell(wb[build.TAB], "gp", "Override (canalyst)").value = "Gross Profit, mm"
    wb.save(m)
    work = str(tmp_path / "w")
    shutil.copytree(work1, work)
    os.replace(os.path.join(work, "inputs_written.next.json"), os.path.join(work, "inputs_written.json"))

    class NoGP(Recorder):
        def __call__(self, model, files, plan, overrides):
            C = super().__call__(model, files, plan, overrides)
            C["lines"] = [ln for ln in C["lines"] if ln["id"] != "gp"]
            return C
    rec = NoGP()
    rep = build.build(m, work, "TEST", str(tmp_path / "o.xlsx"), vendor_files=["/x/a.xlsx"], compare_fn=rec,
                      today=dt.date(2026, 12, 2))
    assert rec.calls[0]["overrides"] == {"gp": {"canalyst": "Gross Profit, mm"}}      # compare still saw it
    assert any("Override|gp|canalyst" in w and "dropped" in w for w in rep["warnings"])
    assert "Override|gp|canalyst" not in rep["users_kept"]
