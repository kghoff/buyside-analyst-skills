"""The book's rule for a reporting change: keep the old, mark clearly where it ends, layer the new below. The build
must do exactly that and nothing else: every other cell keeps its meaning (formulas follow the shifted rows), and the
forecast columns are not touched (the re-plan is /model-forecast's)."""
import os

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
    note = ws["B5"].comment.text
    assert "reported through Q4 26" in note and "segment recast.md line 3" in note       # where the change is stated
    assert "/model-forecast" in note                                    # the fixture's old rows carry a forecast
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


def test_values_from_before_the_new_basis_are_refused(tmp_path):
    """model-kpis ranks an undated recast below dated documents, so an old-basis figure from the quarter's own release
    could win a conflict; the build refuses it instead of typing it into a new-basis row."""
    model = fixture_model(str(tmp_path / "m.xlsx"))
    vals = values()
    vals["rev_x"]["Q2 26"].update(file="Press Releases/_md/2026 Q2 TEST release.md", _docper="Q2 26")
    with pytest.raises(ValueError, match="before the new basis"):
        layer.layer(model, plan(), vals, str(tmp_path / "o.xlsx"))
    vals["rev_x"]["Q2 26"]["_docper"] = "Q1 27"                    # the first new-basis release: fine
    layer.layer(model, plan(), vals, str(tmp_path / "o2.xlsx"))


def test_no_old_rows_goes_to_the_named_section_with_percent_growth(tmp_path):
    model = fixture_model(str(tmp_path / "m.xlsx"))
    p = plan()
    p["old_rows"], p["section"] = [], "KEY OPERATING METRICS"
    p["new_metrics"][0]["label"], p["new_metrics"][1]["label"] = "Seg X Revenue", "Seg Y Revenue"
    vals = values()
    vals["rev_x"]["Q1 25"] = dict(vals["rev_x"]["Q1 26"], period="Q1 25", value=50)
    out = str(tmp_path / "o.xlsx")
    rep = layer.layer(model, p, vals, out)
    ws = openpyxl.load_workbook(out)["MOD"]
    r = rep["rows"]["rev_x"]
    assert ws.cell(r, 2).value == "Seg X Revenue" and ws.cell(r + 1, 2).value == "% yoy"
    assert ws.cell(r + 1, 10).number_format == "0.0%"            # J: Q1 26 vs Q1 25
    assert ws.cell(r, 10).number_format != "0.0%"


def test_a_missing_section_is_refused(tmp_path):
    model = fixture_model(str(tmp_path / "m.xlsx"))
    p = plan()
    p["old_rows"], p["section"] = [], "SEGMENTS"
    with pytest.raises(ValueError, match="no section"):
        layer.layer(model, p, values(), str(tmp_path / "o.xlsx"))


def test_growth_shading_reaches_the_new_rows(tmp_path):
    """R-143: a model model-ratios has shaded gets the shading on the new % yoy rows too."""
    import subprocess, sys, zipfile, re
    model = fixture_model(str(tmp_path / "m.xlsx"))
    rs = os.path.join(os.path.dirname(__file__), "..", "..", "model-ratios", "scripts")
    subprocess.run([sys.executable, "-c", "import sys, openpyxl; sys.path.insert(0, sys.argv[1]); import cf; "
                    "cf.fix(sys.argv[2], cf.plan(openpyxl.load_workbook(sys.argv[2])['MOD']))", rs, model], check=True)
    out = str(tmp_path / "o.xlsx")
    rep = layer.layer(model, plan(), values(), out)
    assert rep["shading"] is True
    xml = zipfile.ZipFile(out).read("xl/worksheets/sheet1.xml").decode()
    sq = " ".join(m.group(1) for m in re.finditer(r'<conditionalFormatting sqref="([^"]+)"', xml))
    assert re.search(r"\b[A-Z]+11\b", sq), sq                     # the new Seg X % yoy row


def test_an_unshaded_model_stays_unshaded(built):
    rep, _ = built
    assert rep["shading"] is False


def test_no_forecast_sentence_on_a_row_without_a_forecast(tmp_path):
    model = fixture_model(str(tmp_path / "m.xlsx"))
    wb = openpyxl.load_workbook(model)
    for c in "PQRST":
        wb["MOD"][f"{c}5"] = None
    wb.save(model)
    out = str(tmp_path / "o.xlsx")
    layer.layer(model, plan(), values(), out)
    ws = openpyxl.load_workbook(out)["MOD"]
    assert "/model-forecast" not in ws["B5"].comment.text and "/model-forecast" in ws["B7"].comment.text
