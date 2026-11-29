import openpyxl
from analyze import run
from verify import check


def test_clean_run_passes(mod_path, tmp_path):
    work = str(tmp_path / "work")
    run(mod_path, work)
    fails, n = check(mod_path, work)
    assert fails == [] and n > 1000


def test_a_wrong_formula_is_caught(mod_path, tmp_path):
    work = str(tmp_path / "work")
    run(mod_path, work)
    wb = openpyxl.load_workbook(mod_path)
    ws = wb["MOD"]
    ws["P5"] = '=IFERROR(P4/D4-1,"n.a.")'          # % yoy pointing two years back instead of one
    wb.save(mod_path)
    fails, _ = check(mod_path, work)
    assert any("P5" in f for f in fails)


def test_mod_change_is_caught(mod_path, tmp_path):
    work = str(tmp_path / "work")
    run(mod_path, work)
    wb = openpyxl.load_workbook(mod_path)
    wb["MOD"]["J4"] = 999.0                          # a revenue cell changed while the rows were being moved
    wb.save(mod_path)
    fails, _ = check(mod_path, work)
    assert any("MOD changed" in f for f in fails)


def test_a_row_that_is_not_ours_is_caught(mod_path, tmp_path):
    work = str(tmp_path / "work")
    run(mod_path, work)
    wb = openpyxl.load_workbook(mod_path); ws = wb["MOD"]
    blank = next(r for r in range(1, ws.max_row) if ws.cell(r, 1).value == "FREE CASH FLOW") - 1   # our spacer row
    ws.cell(blank, 2, "Something else"); ws.cell(blank, 10, 1.0)
    wb.save(mod_path)
    assert any("not one of this skill's rows" in f for f in check(mod_path, work)[0])


def _zero_cogs(mod_path):
    wb = openpyxl.load_workbook(mod_path)
    ws = wb["MOD"]
    for c in range(4, ws.max_column + 1):
        if ws.cell(5, c).value is not None: ws.cell(5, c).value = 0
    wb.save(mod_path)


def test_zero_denominators_become_na_and_verify_passes(mod_path, tmp_path):
    work = str(tmp_path / "work")
    _zero_cogs(mod_path)
    run(mod_path, work)
    ws = openpyxl.load_workbook(mod_path)["MOD"]
    r = next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 2).value and str(ws.cell(r, 2).value).startswith("Days Inventory"))
    assert ws[f"J{r}"].value.startswith('=IFERROR(') and ws[f"J{r}"].value.endswith(',"n.a.")')
    from evaluate import Book, ERR
    b = Book(openpyxl.load_workbook(mod_path))
    assert b.value("MOD", f"J{r}") == "n.a." and b.value("MOD", f"V{r}") == "n.a."
    fails, _ = check(mod_path, work)
    assert fails == []
    assert not any(b.value("MOD", c.coordinate) is ERR for row in ws.iter_rows() for c in row)


def test_plain_links_stay_unwrapped(mod_path, tmp_path):
    run(mod_path, str(tmp_path / "work"))
    ws = openpyxl.load_workbook(mod_path)["MOD"]
    r = next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 2).value == "Invested Capital (asset based)")
    assert ws[f"J{r}"].value.startswith('=IFERROR(')
    r = next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 2).value == "(-) Capital Expenditure")
    assert not ws[f"J{r}"].value.startswith("=IFERROR")


def test_missing_role_gives_na_dependents_and_verify_does_not_crash(mod_path, tmp_path):
    from evaluate import Book
    wb = openpyxl.load_workbook(mod_path)
    wb["MOD"]["B34"] = None                                   # no "Short-term marketable securities" row
    wb.save(mod_path)
    work = str(tmp_path / "work")
    res = run(mod_path, work)
    assert any("STSEC" in str(x) for x in res["log"])
    fails, _ = check(mod_path, work)
    assert fails == []
    wb = openpyxl.load_workbook(mod_path)
    ws, b = wb["MOD"], Book(wb)
    def row(label): return next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 2).value == label)
    # no securities row = no securities: net leverage is debt less cash, a number, not n.a. (SFM holds none)
    assert isinstance(b.value("MOD", f"V{row('Net Leverage / (Cash) Ratio')}"), (int, float))
    # invested capital just leaves the missing line out, and says so
    assert any(t == "Invested capital" and "STSEC" in w for t, w, _ in res["log"])
    assert isinstance(b.value("MOD", f"V{row('Invested Capital (asset based)')}"), (int, float))


def _manifest(tmp_path):
    import json
    src = tmp_path / "src"
    src.mkdir()
    (src / "_manifest.json").write_text(json.dumps({"items": {
        "10-K:2021-12-31": {"label": "TEST 2021 10-K"}, "10-Q:2022-03-31": {"label": "TEST Q1 22 10-Q"}}}))
    return str(src)


def test_days_checked_against_manifest(mod_path, tmp_path):
    src, work = _manifest(tmp_path), str(tmp_path / "work")
    run(mod_path, work, src=src)
    fails, _ = check(mod_path, work, src=src)
    assert fails == []
    wb = openpyxl.load_workbook(mod_path)
    ws = wb["MOD"]
    r = next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 2).value == "Days in Fiscal Period")
    assert ws[f"J{r}"].value == 90
    ws[f"J{r}"] = 89
    wb.save(mod_path)
    fails, _ = check(mod_path, work, src=src)
    assert any(f"J{r}" in f and "Days" in f for f in fails)


def test_assumed_values_carry_comments(mod_path, tmp_path):
    src, work = _manifest(tmp_path), str(tmp_path / "work")
    wb = openpyxl.load_workbook(mod_path)
    wb["MOD"]["B34"] = None
    wb.save(mod_path)
    run(mod_path, work, src=src)
    wb = openpyxl.load_workbook(mod_path)
    ws = wb["MOD"]
    r = next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 2).value == "Days in Fiscal Period")
    assert "manifest" in ws.cell(r, 2).comment.text and "365" in ws.cell(r, 2).comment.text
    assert ws[f"J{r}"].comment is None                                     # 90 from the dates
    assert ws[f"K{r}"].comment.text == "Assumed 91 days: no period-end date for this quarter in the /collect-documents manifest."
    r2 = next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 2).value == "Net Leverage / (Cash) Ratio")
    assert ws[f"J{r2}"].comment is None                                    # computed without securities, not n.a.
    assert check(mod_path, work, src=src)[0] == []
    ws[f"K{r}"].comment = None
    wb.save(mod_path)
    assert any("comment" in f for f in check(mod_path, work, src=src)[0])


def _drop_shading(path, row):
    """Remove the growth-shading blocks of one row straight from the sheet XML (a fixture edit)."""
    import re, shutil, zipfile
    tmp = path + ".tmp"
    with zipfile.ZipFile(path) as zi, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
        for i in zi.infolist():
            d = zi.read(i.filename)
            if i.filename == "xl/worksheets/sheet1.xml":
                d = re.sub(rf'<conditionalFormatting sqref="[A-Z]+{row}[: ][^"]*">.*?</conditionalFormatting>', "",
                           d.decode(), flags=re.S).encode()
            zo.writestr(i, d)
    shutil.move(tmp, path)


def test_missing_growth_shading_is_caught(mod_path, tmp_path):
    # R-143: every % yoy / % 2 year row carries the acceleration shading; a row without it is a failure, named
    work = str(tmp_path / "work")
    run(mod_path, work)
    assert check(mod_path, work)[0] == []
    _drop_shading(mod_path, 5)                       # revenue % yoy
    fails, _ = check(mod_path, work)
    assert any("growth shading" in f and "row 5" in f for f in fails), fails[:5]


def test_array_formulas_on_other_tabs_are_compared_by_their_text(mod_path, tmp_path):
    # Px Data holds array formulas (openpyxl ArrayFormula objects): compared as objects they never match, so every
    # one was reported as changed on the SFM rerun (2026-11-29)
    import openpyxl
    from openpyxl.worksheet.formula import ArrayFormula
    from analyze import run
    from verify import check
    work = str(tmp_path / "work")
    wb = openpyxl.load_workbook(mod_path)
    px = wb.create_sheet("Px Data")
    px["X5"] = ArrayFormula("X5", "=MAX(IF(A1:A3>0,A1:A3))")
    wb.save(mod_path)
    run(mod_path, work)
    assert not [f for f in check(mod_path, work)[0] if "Px Data" in f]


def test_an_error_inherited_from_the_forecast_is_not_this_skills(mod_path, tmp_path):
    # SFM (2026-11-29): the checker's evaluator cannot compute /model-forecast's estimate cells (net income, CFO), so a
    # link to one "errors" too. The error belongs to the forecast cell, not to this skill's link
    import openpyxl
    from analyze import run
    from verify import check
    work = str(tmp_path / "work")
    run(mod_path, work)
    wb = openpyxl.load_workbook(mod_path); ws = wb["MOD"]
    ni = next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 2).value == "Net Income")
    est = next(c for c in range(4, ws.max_column + 1) if str(ws.cell(2, c).value or ws.cell(1, c).value).endswith("24E"))
    ws.cell(ni, est, "=NOTAFUNCTION(1)")                   # a forecast formula the evaluator cannot compute
    wb.save(mod_path)
    run(mod_path, work, replace=True)
    assert not [f for f in check(mod_path, work)[0] if "error in estimate column" in f]


def test_forecast_cells_in_an_fcf_adjustment_row_are_not_held_to_its_blue_rule(mod_path, tmp_path):
    # the forecast fills the adjustment row's estimate columns with its own (black) formulas; only the reported
    # quarters are this skill's typed, noted numbers
    import json
    import openpyxl
    from analyze import run
    from verify import check
    work = tmp_path / "work"; work.mkdir()
    (work / "filings.json").write_text(json.dumps({
        "Q1 22": {"tables": {"CF": [["Capitalized software", [-1.0]]]}},
        "FY 22": {"tables": {"CF": [["Capitalized software", [-10.0]]]}}}))
    dec = {"fcf_adjustments": [{"label": "(-) Capitalized software", "pattern": "capitalized software", "note": "x."}]}
    run(mod_path, str(work), decisions=dec)
    wb = openpyxl.load_workbook(mod_path); ws = wb["MOD"]
    r = next(k for k in range(1, ws.max_row + 1) if ws.cell(k, 2).value == "(-) Capitalized software")
    est = next(c for c in range(4, ws.max_column + 1) if str(ws.cell(2, c).value or ws.cell(1, c).value).endswith("24E")
               and ws.cell(r, c).value is None)
    ws.cell(r, est, "=-2.5")
    wb.save(mod_path)
    run(mod_path, str(work), decisions=dec, replace=True)
    assert not [f for f in check(mod_path, str(work), dec)[0] if "FCF adjustment" in f or "colour" in f]
