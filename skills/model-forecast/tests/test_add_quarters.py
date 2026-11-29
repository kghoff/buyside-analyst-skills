"""add_quarters: a fresh model ends MOD with annual-only estimate years (2027E | spacer | 2028E), and /model-forecast
only forecasts years that have quarter columns, so on SFM (2026-11-22) it forecast one quarter. add_quarters turns each
annual-only year into a Q1..Q4 | FY | spacer block copied from the last year with quarters."""
import os
import shutil
import subprocess
import sys
import zipfile

import openpyxl
import pytest
from openpyxl.styles import PatternFill

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import add_quarters as A  # noqa: E402
import safe_save  # noqa: E402
from modmap import ModMap  # noqa: E402

SCRIPT = os.path.join(HERE, "..", "scripts", "add_quarters.py")
GREY = PatternFill("solid", fgColor="FFD9D9D9")
BLUE = PatternFill("solid", fgColor="FFDDEBF7")
# D..I 2024 | J..O 2025 | P..U 2026 (Q4 26E, 2026E) | V 2027E | W spacer | X 2028E
HDR = ["Q1 24", "Q2 24", "Q3 24", "Q4 24", 2024, None, "Q1 25", "Q2 25", "Q3 25", "Q4 25", 2025, None,
       "Q1 26", "Q2 26", "Q3 26", "Q4 26E", "2026E", None, "2027E", None, "2028E"]
L = openpyxl.utils.get_column_letter


def fixture(path, other_ref="=MOD!H4", stray=None):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "MOD"
    ws["A1"], ws["C2"] = "TEST - Model", "Units"
    for k, v in enumerate(HDR):
        ws.cell(2, 4 + k, v)
    ws["A3"], ws["B4"], ws["B5"], ws["B6"], ws["B7"] = "INCOME STATEMENT", "Revenue", "% yoy", "% qoq", "Days in Fiscal Period"
    quarters = [c for c in range(4, 25) if isinstance(ws.cell(2, c).value, str) and ws.cell(2, c).value.startswith("Q")]
    years = [8, 14, 20]
    rev = iter(range(100, 200, 7))
    for c in quarters:
        ws.cell(7, c, 91)                                             # typed in every quarter, the estimate one too
        if c != 19:
            ws.cell(4, c, next(rev))                                  # actuals typed
        if c >= 10:
            ws.cell(5, c, f'=IFERROR({L(c)}4/{L(c - 6)}4-1,"")')      # same quarter last year: 6 columns back
        if c > 4:
            prior = c - 3 if ws.cell(2, c).value.startswith("Q1") else c - 1
            ws.cell(6, c, f'=IFERROR({L(c)}4/{L(prior)}4-1,"")')      # Q1's prior quarter is last year's Q4
    ws["S4"] = "=R4*1.02"                                             # the estimate quarter
    for c in years:
        ws.cell(4, c, f"=SUM({L(c - 4)}4:{L(c - 1)}4)")
        ws.cell(7, c, f"=SUM({L(c - 4)}7:{L(c - 1)}7)")
        if c > 8:
            ws.cell(5, c, f'=IFERROR({L(c)}4/{L(c - 6)}4-1,"")')
    ws["V4"], ws["X4"] = "=T4*1.05", "=V4*1.05"                       # the annual-only years
    ws["V5"], ws["X5"] = '=IFERROR(V4/T4-1,"")', '=IFERROR(X4/V4-1,"")'
    ws["V7"], ws["X7"] = 365, 365
    if stray:
        ws[stray] = 42
    for c in range(4, 25):
        h = ws.cell(2, c).value
        if h is None:
            continue
        ws.cell(3, c).fill = BLUE
        if not str(h).startswith("Q"):
            for r in (4, 5, 6, 7):
                ws.cell(r, c).fill = GREY
        q = str(h).startswith("Q")
        d = ws.column_dimensions[L(c)]
        d.width, d.hidden, d.outlineLevel = 11, q and c < 22, 1 if q else 0
        if ws.cell(2, c + 1).value is None and c < 24:
            ws.column_dimensions[L(c + 1)].width = 2
    other = wb.create_sheet("Other")
    other["A1"], other["A2"] = other_ref, "=SUM(MOD!D4:G4)"
    wb.save(path)
    return str(path)


def built(tmp_path, **kw):
    src = fixture(tmp_path / "m.xlsx", **kw)
    out = str(tmp_path / "out.xlsx")
    rep = A.build(src, out)
    return src, out, rep


def test_estimate_years_get_quarters_with_formulas_landing_on_the_right_periods(tmp_path):
    src, out, rep = built(tmp_path)
    ws = openpyxl.load_workbook(out)["MOD"]
    hdr = [ws.cell(2, c).value for c in range(22, 34)]
    assert hdr == ["Q1 27E", "Q2 27E", "Q3 27E", "Q4 27E", "2027E", None, "Q1 28E", "Q2 28E", "Q3 28E", "Q4 28E", "2028E", None]
    assert ws["V6"].value == '=IFERROR(V4/S4-1,"")'          # Q1 27E's prior quarter: the previous block's Q4 26E
    assert ws["AB6"].value == '=IFERROR(AB4/Y4-1,"")'        # Q1 28E: Q4 27E
    assert ws["W5"].value == '=IFERROR(W4/Q4-1,"")'          # Q2 27E vs Q2 26
    assert ws["Z4"].value == "=SUM(V4:Y4)" and ws["AF4"].value == "=SUM(AB4:AE4)"   # FY sums its own quarters
    assert ws["Y4"].value == "=X4*1.02"                      # the estimate quarter's formula follows
    m = ModMap(out)
    assert m.forecast_quarters()[-8:] == ["Q1 27E", "Q2 27E", "Q3 27E", "Q4 27E", "Q1 28E", "Q2 28E", "Q3 28E", "Q4 28E"]
    assert m.forecast_years() == ["2026E", "2027E", "2028E"]


def test_typed_numbers_are_copied_only_from_estimate_columns(tmp_path):
    # Q1-Q3 26 revenue is typed from a filing: copying it into 2027 would invent numbers. Q4 26E's typed days (an
    # estimate quarter) go into EVERY new quarter: with Q1-Q3 blank the year summed to 91 days, and model-ratios'
    # DSO / DIO / DPO divide by this row, so annual ratios came out 4x off (SFM row 216, 2026-11-22).
    src, out, rep = built(tmp_path)
    ws = openpyxl.load_workbook(out)["MOD"]
    assert [ws.cell(4, c).value for c in (22, 23, 24)] == [None, None, None]
    assert [ws.cell(7, c).value for c in range(22, 26)] == [91, 91, 91, 91]
    assert [ws.cell(7, c).value for c in range(28, 32)] == [91, 91, 91, 91]
    assert ws["Z7"].value == "=SUM(V7:Y7)" and ws["AF7"].value == "=SUM(AB7:AE7)"   # FY keeps the template's SUM
    assert any(x["row"] == 7 for x in rep["region_constants_replaced"])   # the 365s it replaced are reported


def test_everything_outside_the_new_columns_is_unchanged(tmp_path):
    src, out, rep = built(tmp_path)
    a, b = openpyxl.load_workbook(src), openpyxl.load_workbook(out)
    for name in a.sheetnames:
        for row in a[name].iter_rows():
            for c in row:
                if name == "MOD" and c.column >= 22:
                    continue
                d = b[name].cell(c.row, c.column)
                assert (c.value, safe_save.style_key(c)) == (d.value, safe_save.style_key(d)), f"{name}!{c.coordinate}"
    assert b["Other"]["A1"].value == "=MOD!H4"


def test_new_columns_take_the_template_widths_outline_and_hidden_flags(tmp_path):
    # written through safe_save into the raw <cols>: quarters grouped and collapsed like the user's, FY and spacer visible
    src, out, rep = built(tmp_path)
    got = safe_save._col_dims(openpyxl.load_workbook(out)["MOD"])
    for k in (1, 2):
        for j in range(6):
            assert got[16 + j + 6 * k] == got[16 + j], (k, j)
    assert got[22] == (11.0, True, 1, False) and got[26] == (11.0, False, 0, False) and got[27] == (2.0, False, 0, False)
    x = zipfile.ZipFile(out).read("xl/worksheets/sheet1.xml").decode()
    assert '<col min="22" max="25"' in x and 'outlineLevel="1"' in x


def test_a_model_whose_estimate_years_all_have_quarters_is_left_alone(tmp_path):
    src, out, rep = built(tmp_path)
    again = str(tmp_path / "again.xlsx")
    assert A.build(out, again) == {"status": "nothing to do"}
    assert not os.path.exists(again)


def test_stops_when_another_tab_links_into_an_annual_only_year(tmp_path):
    src = fixture(tmp_path / "m.xlsx", other_ref="=MOD!V4*2")
    with pytest.raises(A.Stop) as e:
        A.build(src, str(tmp_path / "o.xlsx"))
    assert "Other!A1" in str(e.value)
    r = subprocess.run([sys.executable, SCRIPT, "--model", src, "--out", str(tmp_path / "o.xlsx")], capture_output=True, text=True)
    assert r.returncode == 3 and not os.path.exists(tmp_path / "o.xlsx")


def test_stops_on_a_typed_number_the_template_does_not_type(tmp_path):
    # a number the user typed into 2028E revenue would be wiped by the rebuild: never discard user data
    src = fixture(tmp_path / "m.xlsx", stray="X6")
    with pytest.raises(A.Stop) as e:
        A.build(src, str(tmp_path / "o.xlsx"))
    assert "MOD!X6" in str(e.value)


def test_stops_when_a_2050E_terminal_column_sits_after_the_annual_years(tmp_path):
    # the rebuilt columns would land on top of it; moving a terminal column is not this script's job
    src = fixture(tmp_path / "m.xlsx")
    wb = openpyxl.load_workbook(src)
    wb["MOD"]["Z2"] = "2050E"
    wb.save(src)
    with pytest.raises(A.Stop) as e:
        A.build(src, str(tmp_path / "o.xlsx"))
    assert "MOD!Z2 '2050E'" in str(e.value)


def test_out_of_region_comparison_catches_a_moved_value():
    before = {"MOD": {(4, 4): 1.0, (4, 22): 5.0}, "Other": {(1, 1): 3.0}}
    after = {"MOD": {(4, 4): 1.0, (4, 22): 9.0}, "Other": {(1, 1): 4.0}}
    bad = A.outside_changes(before, after, start=22)
    assert bad == ["Other!A1: 3.0 became 4.0"]                 # the rebuilt MOD columns may change; nothing else may


def test_a_broken_reference_fails_but_an_empty_input_is_only_listed():
    # an actual quarter's EPS = net income / shares is #DIV/0! in a new quarter until the forecast fills it (SFM rows 90,
    # 100); a #REF! means a formula was copied wrong
    g = {(9, 16): 1.0, (9, 22): "#DIV/0!", (9, 23): "#DIV/0!", (10, 16): 2.0, (10, 22): "#REF!", (11, 16): "#DIV/0!",
         (11, 22): "#DIV/0!"}
    problems, pending = A.region_errors(g, start=22, tq1=16)
    assert problems == ["MOD!V10 is #REF! (the template cell P10 isn't)"]
    assert pending == {9: ["V9", "W9"]}                         # row 11's template is an error too: not listed


@pytest.fixture(scope="session")
def cli_run(tmp_path_factory):
    d = tmp_path_factory.mktemp("aq")
    src = fixture(d / "m.xlsx")
    out = str(d / "out.xlsx")
    r = subprocess.run([sys.executable, SCRIPT, "--model", src, "--out", out, "--work", str(d / "w")],
                       capture_output=True, text=True, timeout=900)
    return src, out, r


@pytest.mark.slow
def test_the_cli_proves_the_result_after_a_libreoffice_recalculation(cli_run):
    src, out, r = cli_run
    assert r.returncode == 0, r.stdout + r.stderr
    assert '"status": "written"' in r.stdout
    names = lambda p: sorted(zipfile.ZipFile(p).namelist())
    assert names(out) == names(src)
    import lo
    from xlverify import _grid
    g = _grid(lo.recalc(out, os.path.join(os.path.dirname(out), "rc")))["MOD"]
    assert g[(7, 26)] == 364 and g[(7, 32)] == 364               # 2027E and 2028E: four quarters of 91 days
    for n in names(src):                                        # every part but MOD and styles byte for byte
        if n not in ("xl/worksheets/sheet1.xml", "xl/styles.xml", "xl/workbook.xml"):
            assert zipfile.ZipFile(out).read(n) == zipfile.ZipFile(src).read(n), n


@pytest.mark.slow
def test_the_cli_is_idempotent(cli_run, tmp_path):
    src, out, r = cli_run
    again = str(tmp_path / "again.xlsx")
    r2 = subprocess.run([sys.executable, SCRIPT, "--model", out, "--out", again], capture_output=True, text=True)
    assert r2.returncode == 0 and "nothing to do" in r2.stdout
    assert open(again, "rb").read() == open(out, "rb").read()   # copied unchanged


# ---------------------------------------------------------------- conditional formats (R-143 growth shading)
MARK = 'N(&quot;model-ratios growth shading&quot;)=0'                 # model-ratios' cf.MARK, as it sits in the XML


def _ratios_rule(off):
    x, p = "INDEX($1:$1048576,ROW(),COLUMN())", f"INDEX($1:$1048576,ROW(),COLUMN()-{off})"
    return f'<cfRule type="expression" dxfId="0" priority="{off}"><formula>AND({MARK},COUNT({x},{p})=2,{x}&gt;{p})</formula></cfRule>'


def with_cf(path, blocks):
    """Put conditional formats (sqref, rule xml) into the fixture's MOD sheet XML (a fixture edit)."""
    tmp = str(path) + ".tmp"
    with zipfile.ZipFile(path) as zi, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
        for i in zi.infolist():
            d = zi.read(i.filename)
            if i.filename == "xl/worksheets/sheet1.xml":
                cf = "".join(f'<conditionalFormatting sqref="{s}">{r}</conditionalFormatting>' for s, r in blocks)
                d = d.decode().replace("<pageMargins", cf + "<pageMargins", 1).encode()
            if i.filename == "xl/styles.xml":
                d = re.sub(r"<dxfs[^>]*/>|<dxfs.*?</dxfs>", "", d.decode(), flags=re.S)
                d = d.replace("</cellStyles>", '</cellStyles><dxfs count="1"><dxf><fill><patternFill><bgColor rgb="FFC6EFCE"/>'
                              "</patternFill></fill></dxf></dxfs>", 1).encode()
            zo.writestr(i, d)
    shutil.move(tmp, path)
    return str(path)


def sqrefs(path):
    x = zipfile.ZipFile(path).read("xl/worksheets/sheet1.xml").decode()
    return re.findall(r'<conditionalFormatting sqref="([^"]+)"', x)


import re  # noqa: E402

BAND = '<cfRule type="expression" dxfId="0" priority="9"><formula>D4&gt;0</formula></cfRule>'


def test_model_ratios_growth_shading_follows_the_new_quarters(tmp_path):
    # model-ratios shades % yoy up to the last year with quarters (Q2-Q4 against the quarter before, Q1 against last
    # year's Q4, FY against last FY); once 2027E / 2028E get quarters the forecast's acceleration must be shaded too
    src = with_cf(fixture(tmp_path / "m.xlsx"), [("K5:M5 Q5:S5", _ratios_rule(1)), ("J5 P5", _ratios_rule(3)),
                                                 ("N5 T5", _ratios_rule(6))])
    out = str(tmp_path / "out.xlsx")
    assert A.build(src, out)["status"] == "built"
    assert sqrefs(out) == ["K5:M5 Q5:S5 W5:Y5 AC5:AE5", "J5 P5 V5 AB5", "N5 T5 Z5 AF5"]
    assert zipfile.ZipFile(out).read("xl/worksheets/sheet1.xml").decode().count(MARK) == 3   # formulas untouched


def test_a_whole_row_band_is_stretched_to_the_new_last_column(tmp_path):
    # a user's rule over a whole row (to the right edge, or to the last year with quarters) keeps covering the row
    src = with_cf(fixture(tmp_path / "m.xlsx"), [("D4:X4", BAND), ("D6:T6", BAND), ("D7:G7", BAND)])
    out = str(tmp_path / "out.xlsx")
    assert A.build(src, out)["status"] == "built"
    assert sqrefs(out) == ["D4:AF4", "D6:AF6", "D7:G7"]


def test_still_stops_on_a_format_it_does_not_recognise(tmp_path):
    # a format on part of an annual-only year: no safe way to guess what it should cover after the rebuild
    src = with_cf(fixture(tmp_path / "m.xlsx"), [("V4", BAND)])
    with pytest.raises(A.Stop) as e:
        A.build(src, str(tmp_path / "o.xlsx"))
    assert "a conditional format on MOD covers V4" in str(e.value)
