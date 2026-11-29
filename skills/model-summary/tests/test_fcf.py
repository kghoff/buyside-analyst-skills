"""SUM's NTM free cash flow and its yield value the company, so they must count stock comp as the cost it is: they
read MOD's "FCF after SBC" row (FCF - SBC). An older model without that row falls back to the plain FCF row (SBC added
back, so the yield runs high), and the user must hear it: a build warning and a cell note. A 10% FCF yield is cheap in
absolute terms, but only on FCF after SBC, so the flag is drawn only then, on a yellow threshold the user owns."""
import json
import os

import openpyxl

import build
import links
import make_fixture
from conftest import no_fetch
from test_cf import _rules


def _lay(work):
    return json.load(open(os.path.join(work, "layout.json")))


def test_ntm_fcf_reads_fcf_after_sbc(built):
    out, rep, work = built
    L = links.collect(out)
    assert L["mod"]["rows"]["fcf"] == 13 and L["mod"]["fcf_after_sbc"] is True      # row 13, not row 12 (SBC added back)
    assert L["mod"]["ntm_fcf"].count("$13") == 8 and "$12" not in L["mod"]["ntm_fcf"]
    ws = openpyxl.load_workbook(out)["SUM"]
    assert ws["B22"].value.startswith("NTM FCF after SBC")
    assert ws["B24"].value == "NTM FCF yield (after SBC)"
    assert not any("FCF after SBC" in w for w in rep["warnings"])


def test_no_fcf_after_sbc_row_falls_back_loudly(tmp_path):
    m = make_fixture.build(str(tmp_path / "old.xlsx"), fcf_sbc=False)
    work = str(tmp_path / "w")
    rep = build.build(m, work, "TEST", str(tmp_path / "o.xlsx"), research_dir=str(tmp_path), fetch=no_fetch)
    assert any("FCF after SBC" in w and "SBC added back" in w for w in rep["warnings"])
    ws = openpyxl.load_workbook(str(tmp_path / "o.xlsx"))["SUM"]
    assert ws["C22"].value.count("$12") == 8                                      # the plain FCF row
    assert "SBC added back" in ws["C22"].comment.text
    assert "FCF after SBC" not in ws["B22"].value                                  # the label never claims it
    assert not [s for s, _ in _rules(str(tmp_path / "o.xlsx")) if s == "C24"]     # no cheap flag on inflated FCF


def test_ten_percent_fcf_yield_flag_on_a_yellow_threshold(built):
    out, _, work = built
    R = _lay(work)["refs"]
    ws = openpyxl.load_workbook(out)["SUM"]
    th = R["fcf_flag"]
    assert ws[th].value == 0.10 and ws[th].fill.fgColor.rgb == "FFFFFF99"
    a = "$" + th[0] + "$" + th[1:]
    assert [f for s, f in _rules(out) if s == "C24"] == [f"AND(ISNUMBER(C24),C24&gt;={a})"]
