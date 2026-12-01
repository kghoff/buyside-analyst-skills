"""The book's rule for a reporting change: keep the old, mark clearly where it ends, layer the new below. The build
must do exactly that and nothing else: every other cell keeps its meaning (formulas follow the shifted rows), and the
forecast columns are not touched (the re-plan is /model-forecast's)."""
import openpyxl
import pytest

import layer
from conftest import BLUE, fixture_model, plan, values


@pytest.fixture
def built(tmp_path):
    model = fixture_model(str(tmp_path / "m.xlsx"))
    vals = values()
    vals["rev_x"]["Q1 25"] = {"period": "Q1 25", "value": 58, "raw": "58", "scale": 1, "file": "r.md", "line": 1,
                              "_quote": "| X | 58 |"}
    out = str(tmp_path / "out.xlsx")
    rep = layer.layer(model, plan(), vals, out)
    return rep, openpyxl.load_workbook(out)


def test_new_block_sits_below_the_old_one(built):
    rep, wb = built
    ws = wb["MOD"]
    assert rep["insert"] == ["MOD", 9, 5]
    assert ws["B9"].value is None
    assert [ws[f"B{r}"].value for r in range(10, 14)] == ["Seg X Revenue", "% yoy", "Seg Y Revenue", "% yoy"]
    assert ws["C10"].value == "$ M" and ws["A15"].value == "INCOME STATEMENT"
    assert rep["rows"] == {"rev_x": 10, "rev_y": 12}


def test_old_rows_are_marked_where_they_end(built):
    _, wb = built
    ws = wb["MOD"]
    assert ws["B5"].value == "Seg A Revenue (old)" and ws["B7"].value == "Seg B Revenue (old)"
    assert "reported through Q4 26" in ws["B5"].comment.text
    assert ws["J5"].value == 50 and ws["P5"].value == "=J5*1.05"       # history and forecast stay


def test_typed_quarters_are_blue_with_their_source(built):
    _, wb = built
    ws = wb["MOD"]
    assert ws["J10"].value == 60 and ws["M12"].value == 33
    assert ws["J10"].font.color.rgb == BLUE
    assert "Segment Recasts/_md/2026-12-01 TEST segment recast.md" in ws["J10"].comment.text


def test_full_year_sums_the_quarters_and_forecast_stays_empty(built):
    _, wb = built
    ws = wb["MOD"]
    assert ws["N10"].value == "=SUM(J10:M10)"
    assert all(ws[f"{c}10"].value is None for c in "PQRST")
    assert ws["H10"].value is None                                       # only Q1 25 printed: no FY 25


def test_growth_only_where_both_periods_exist(built):
    _, wb = built
    ws = wb["MOD"]
    assert ws["J11"].value == '=IFERROR(J10/D10-1,"n.a.")'
    assert ws["K11"].value is None and ws["J13"].value is None


def test_other_formulas_follow_the_shift(built):
    _, wb = built
    assert wb["SUM"]["B1"].value == "=MOD!N16"
    assert wb["MOD"]["P16"].value == "=P5+P7"


def test_rerun_is_refused(tmp_path):
    model = fixture_model(str(tmp_path / "m.xlsx"))
    out = str(tmp_path / "out.xlsx")
    layer.layer(model, plan(), values(), out)
    with pytest.raises(ValueError, match="already"):
        layer.layer(out, plan(), values(), str(tmp_path / "again.xlsx"))
