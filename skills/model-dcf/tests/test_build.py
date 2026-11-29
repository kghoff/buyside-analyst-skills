"""build.py writes the v2 DCF tab: placed after DCF Cheat Sheet; every input is a yellow cell with a blue font (and
nothing else is yellow); WACC and the multiple are typed, never CAPM links; nothing outside the tab moves; the
recalculated tab equals dcfmath and ties to MOD; a rerun keeps what the user typed; a v1 tab gives only its Base
customer growth; an unrecognised tab stops the run."""
import json
import os
import re

import openpyxl
import pytest

import build
import context
import dcfmath
import lo
import solve
import xlverify
from test_context import model  # noqa: F401  (the synthetic MOD / Px Data / CAPM workbook)
from xledit import set_cells
from xlsx import Package

YELLOW, BLUE = "FFFFFF99", "FF0000FF"


def _build(model, out, written=None):
    """written: the inputs_written.json of the build that made `model`'s tab (None = none). Writes out + '.json'."""
    ctx = context.build(model)
    kept, formulas, kind, _ = build.read_inputs(model, ctx, written)
    solved = solve.solve(ctx, kept, kind, as_of="2026-11-10", formulas=formulas)
    build.build(model, ctx, solved, out, out + ".json")
    return ctx, solved


@pytest.fixture
def built(model, tmp_path):  # noqa: F811
    wb = openpyxl.load_workbook(model)
    wb.create_sheet("DCF Cheat Sheet")["A1"] = "cheat"
    wb.create_sheet("After")["A1"] = "after"
    from openpyxl.workbook.defined_name import DefinedName
    wb["After"].defined_names["LocalAfter"] = DefinedName("LocalAfter", attr_text="After!$A$1")
    wb.save(model)
    out = str(tmp_path / "out.xlsx")
    ctx, solved = _build(model, out)
    return {"model": model, "out": out, "ctx": ctx, "solved": solved, "tmp": tmp_path}


def _ws(path, data_only=False):
    return openpyxl.load_workbook(path, data_only=data_only)["DCF"]


def _input_refs(ctx):
    L = build.layout(ctx)
    R, cols = L["rows"], {dcfmath.label(ctx, t): build.tcol(t) for t in range(0, 31)}
    for name, years in build.input_cells(ctx).items():
        row = R[name] if name in R else build.driver_row(ctx, R, name) if name not in build.SINGLE else None
        for y in years:
            yield name, y, (f"C{R[build.SINGLE[name]]}" if y is None else f"{cols[y]}{row}")


def test_tab_placed_after_cheat_sheet_and_xml_clean(built):
    pkg = Package(built["out"])
    names = [s[0] for s in pkg.sheets()]
    assert names[names.index("DCF Cheat Sheet") + 1] == "DCF" and names[-1] == "After"
    assert xlverify.bad_parts(built["out"]) == []
    m = re.search(r'<definedName\b[^>]*name="LocalAfter"[^>]*>', pkg.text("xl/workbook.xml"))
    assert m and f'localSheetId="{names.index("After")}"' in m.group(0)


def test_every_input_cell_is_yellow_with_blue_font_and_nothing_else_is_yellow(built):
    """The user's rule: they change only yellow cells, so every input must be yellow and no formula may look like one."""
    ws = _ws(built["out"])
    refs = {ref for _, _, ref in _input_refs(built["ctx"])}
    # 3 drivers, dgm, 5 cost rows for 2029E-2056E (MOD years are links); WACC, multiple and the 3 market cells
    assert len(refs) == 3 * 28 + 28 + 5 * 28 + 2 + 3
    R = build.layout(built["ctx"])["rows"]
    blank = {f"C{R['mkt_size']}", f"C{R['mkt_growth']}"}           # blank by default: no market, no ceiling check
    for ref in refs:
        c = ws[ref]
        assert (c.value is None) if ref in blank else isinstance(c.value, float), (ref, c.value)
        assert c.fill.fgColor.rgb == YELLOW and c.font.color.rgb == BLUE, ref
    for row in ws.iter_rows():
        for c in row:
            if c.coordinate not in refs and c.fill and c.fill.fgColor.rgb == YELLOW:
                pytest.fail(f"{c.coordinate} is yellow but not an input")


def test_no_capm_link_no_switch_no_scenarios(built):
    ws = _ws(built["out"])
    formulas = [c.value for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("=")]
    assert formulas and not any("CAPM" in f or "CHOOSE" in f for f in formulas)
    texts = " ".join(str(c.value) for row in ws.iter_rows() for c in row if isinstance(c.value, str))
    for gone in ("Bear", "Bull", "Disaster", "Price-implied", "PROBABILITY", "TERMINAL MULTIPLE:"):
        assert gone not in texts
    assert "<dataValidations" not in Package(built["out"]).text(
        {s[0]: s[3] for s in Package(built["out"]).sheets()}["DCF"])
    R = build.layout(built["ctx"])["rows"]
    assert ws[f"C{R['wacc']}"].value == 0.08 and ws[f"C{R['mult']}"].value == 10


def test_nothing_else_changed_and_tab_equals_dcfmath(built):
    work = built["tmp"]
    before = xlverify._grid(lo.recalc(built["model"], str(work / "rb")))
    ra = lo.recalc(built["out"], str(work / "ra"))
    after = xlverify._grid(ra)
    assert xlverify.compare(before, after, new_tabs=("DCF",)) == []
    ws = _ws(ra, data_only=True)
    R = build.layout(built["ctx"])["rows"]
    inp = built["solved"]["inputs"]
    c = dcfmath.prepare(built["ctx"], inp)
    o = dcfmath.run(dcfmath.to_scn(inp, c), c)
    assert abs(ws[f"C{R['vps']}"].value - o["value_per_share"]) < 0.01
    for t in range(1, 31):
        for n in ("rev", "oi"):
            assert ws[f"{build.tcol(t)}{R[n]}"].value == pytest.approx(o[n][t - 1], rel=1e-6)
    for t in range(1, c["k"] + 1):
        assert ws[f"{build.tcol(t)}{R['rev']}"].value == pytest.approx(c["mod"]["rev"][t - 1], rel=1e-9)
    assert ws[f"C{R['price']}"].value == built["ctx"]["price"]["last"]["value"]
    # G0.4: the value set against the price is the year-end value rolled back to the price date, in the tab as in dcfmath
    assert ws[f"C{R['tau']}"].value == pytest.approx(built["ctx"]["tau"], abs=1e-12)
    assert abs(ws[f"C{R['vps_px']}"].value - o["value_at_price_date"]) < 0.01
    assert ws[f"C{R['ret']}"].value == pytest.approx(o["value_at_price_date"] / ws[f"C{R['price']}"].value - 1)


def test_price_is_the_last_close_whatever_px_data_grows_to(built):
    ws = _ws(built["out"])
    R = build.layout(built["ctx"])["rows"]
    assert ws[f"C{R['price']}"].value == "=INDEX('Px Data'!$B:$B,MATCH(9.99E+307,'Px Data'!$B:$B))"
    assert ws[f"D{R['price']}"].value == "=INDEX('Px Data'!$A:$A,MATCH(9.99E+307,'Px Data'!$B:$B))"


def test_reverse_table_is_grey_italic_snapshot_with_run_date(built):
    ws = _ws(built["out"])
    L = build.layout(built["ctx"])
    assert "2026-11-10" in ws[f"B{L['rows']['rev_hdr']}"].value
    for row, pk, d in L["reverse_rows"]:
        c = ws[f"C{row}"]
        assert c.value == built["ctx"]["price"][pk]["value"] and c.font.i and c.font.color.rgb == "FF808080"


def _edit_dcf(path, out, cells):
    pkg = Package(path)
    part = {s[0]: s[3] for s in pkg.sheets()}["DCF"]
    pkg.put(part, set_cells(pkg.text(part), cells, replace=True)[0])
    pkg.save(out)


def test_mod_year_opex_and_working_capital_ratios_are_formulas_not_inputs(built):
    """They can't move anything (revenue = MOD there), so a yellow cell would mislead the user."""
    ws = _ws(built["out"])
    R = build.layout(built["ctx"])["rows"]
    for n in ("opex_inc", "wc_inc"):
        for t in (1, 2):
            c = ws[f"{build.tcol(t)}{R[n]}"]
            assert isinstance(c.value, str) and c.value.startswith("=") and c.fill.fgColor.rgb != YELLOW, (n, t)
        assert isinstance(ws[f"{build.tcol(3)}{R[n]}"].value, float)


def test_mod_years_link_every_driver_to_mod_so_nothing_is_split_only(built):
    """The forecast plan's identity names MOD rows, so 2027-2028 driver levels are links (green), their growth is a
    formula, and revenue there is the identity on those links (equal to MOD revenue)."""
    ws = _ws(built["out"])
    R = build.layout(built["ctx"])["rows"]
    for t in (1, 2):
        for j in range(3):
            lv, g = ws[f"{build.tcol(t)}{R[f'lv{j}']}"], ws[f"{build.tcol(t)}{R[f'g{j}']}"]
            assert lv.value.startswith("=MOD!") and lv.font.color.rgb == "FF008000"
            assert g.value.startswith("=IFERROR(") and g.fill.fgColor.rgb != YELLOW
    assert ws[f"{build.tcol(3)}{R['g0']}"].fill.fgColor.rgb == YELLOW
    assert "long-run 3.0%" in ws[f"{build.tcol(3)}{R['g0']}"].comment.text


def test_wacc_and_terminal_multiple_say_they_are_house_defaults_the_user_owns(built):
    """R-900: a number nobody printed must say where it came from. WACC 8% and the 10x exit are house defaults (R-907),
    not facts from a filing, and the user owns them (model-valuation's cases never move them, R-191)."""
    ws = _ws(built["out"])
    R = build.layout(built["ctx"])["rows"]
    for key, default in (("wacc", "8.0%"), ("mult", "10.0x")):
        c = ws[f"C{R[key]}"]
        assert c.fill.fgColor.rgb == YELLOW
        assert c.comment is not None and "house default (R-907); the user's input" in c.comment.text
        assert default in c.comment.text


def test_reverse_table_says_one_driver_shift_on_first_five_input_years(built):
    ws = _ws(built["out"])
    R = build.layout(built["ctx"])["rows"]
    assert "one driver at a time, shift on 2029e-2033e" in ws[f"B{R['rev_hdr']}"].comment.text.lower()


def test_layout_and_formatting_follow_the_users_edit(built):
    """The user reformatted the DXCM tab by hand (2026-11-10); every rerun must come out the way they left it, or they redo
    it each time."""
    ws = _ws(built["out"])
    R = build.layout(built["ctx"])["rows"]
    usd = '"$"#,##0.0_);\\("$"#,##0.0\\);"-"_)'
    assert ws["B1"].value.endswith("30 yr DCF") and ws["B1"].font.b and ws.row_dimensions[1].height == 24
    assert ws.column_dimensions["B"].width == 39.5 and ws.sheet_view.zoomScale == 115
    assert ws.row_dimensions[R["rev_hdr"]].height == 68
    # terminal value sits in the valuation block and PV of TV discounts it 30 years at the WACC
    assert ws[f"B{R['tv']}"].value == "Terminal Value"
    assert ws[f"C{R['tv']}"].value == f"=AL{R['ufcf']}*C{R['mult']}"
    assert ws[f"C{R['pv_tv']}"].value == f"=C{R['tv']}/(1+C{R['wacc']})^AL{R['period']}"
    assert ws[f"B{R['equity']}"].value == "Equity value (MCAP)" and ws[f"C{R['equity']}"].font.b
    # PV of FCF discounts directly (no discount-factor row), bold, boxed from year 0 to year 30
    assert ws[f"I{R['pv']}"].value == f"=I{R['ufcf']}/(1+$C${R['wacc']})^I{R['period']}"
    assert ws[f"I{R['pv']}"].font.b and ws[f"I{R['pv']}"].border.top.style == "thin"
    assert ws[f"H{R['pv']}"].border.left.style == "thin" and ws[f"AL{R['pv']}"].border.right.style == "thin"
    assert ws[f"AM{R['pv']}"].value is None
    # spacer rows between line groups
    for a, b in (("g0", "lv1"), ("g1", "lv2"), ("g2", "rev"), ("rev_yoy", "gm"), ("dgm", "gross"), ("opex_inc", "oi"),
                 ("tax", "nopat"), ("wc_inc", "ufcf"), ("ufcf_margin", "pv")):
        assert R[b] == R[a] + 2 and ws[f"B{R[a] + 1}"].value is None, (a, b)
    # $ on money lines; customers one decimal without $ (house default)
    for n in ("rev", "gross", "opex", "oi", "nopat", "da", "capex", "wc", "ufcf", "pv"):
        assert ws[f"J{R[n]}"].number_format == usd, n
    assert "$" not in ws[f"J{R['lv0']}"].number_format and ".0" in ws[f"J{R['lv0']}"].number_format  # no unit, no $
    for n in ("lv0", "lv1", "gm", "nopat"):
        assert ws[f"B{R[n]}"].font.b, n
    for n in ("g0", "g1", "da_pct", "stc", "wc_inc", "ufcf_margin"):
        assert ws[f"B{R[n]}"].font.i and ws[f"J{R[n]}"].font.i, n
    for n in ("g0", "da", "capex", "stc", "wc"):
        assert ws[f"B{R[n]}"].alignment.indent == 1, n
    assert ws[f"B{R['ufcf']}"].value == "UNLEVERED FCF"
    assert ws[f"B{R['lv0']}"].value == "Units" and ws[f"B{R['g0']}"].value == "Units growth, % yoy"


def test_build_records_only_the_defaults_it_wrote(built, tmp_path):
    """Cells holding the user's values are left out, so the next rerun still sees them as theirs."""
    R = build.layout(built["ctx"])["rows"]
    edited = str(tmp_path / "e.xlsx")
    _edit_dcf(built["out"], edited, {f"{build.tcol(3)}{R['g0']}": ("n", 0.077, 0)})
    out2 = str(tmp_path / "e2.xlsx")
    _build(edited, out2, built["out"] + ".json")
    w2 = json.load(open(out2 + ".json"))
    assert "2029E" not in w2["Units"] and "2030E" in w2["Units"]
    kept, _, _, _ = build.read_inputs(out2, built["ctx"], out2 + ".json")
    assert kept == {"Units": {"2029E": 0.077}}


def test_build_saves_what_it_wrote_in_every_input_cell(built):
    w = json.load(open(built["out"] + ".json"))
    refs = list(_input_refs(built["ctx"]))
    assert sum(1 if y is None else 0 for _, y, _ in refs) == 5          # WACC, multiple, 3 market cells
    for name, y, _ in refs:
        if name in ("mkt_size", "mkt_growth"):                         # blank: nothing written, nothing to record
            assert name not in w and built["solved"]["inputs"][name] is None
            continue
        assert (w[name] if y is None else w[name][y]) == (built["solved"]["inputs"][name] if y is None
                                                         else built["solved"]["inputs"][name][y])


def test_rerun_keeps_what_the_user_typed_and_refreshes_the_rest(built):
    """The user owns the inputs: a cell that differs from what the last build wrote is theirs; a cell still equal to what the
    build wrote takes a fresh default (so MOD changes flow through)."""
    R = build.layout(built["ctx"])["rows"]
    edited = str(built["tmp"] / "edited.xlsx")
    cells = {f"{build.tcol(3)}{R['g0']}": ("n", 0.077, 0), f"{build.tcol(10)}{R['dgm']}": ("n", 15.0, 0),
             f"C{R['wacc']}": ("n", 0.095, 0), f"{build.tcol(20)}{R['tax']}": ("n", 0.5, 0)}
    _edit_dcf(built["out"], edited, cells)
    w = json.load(open(built["out"] + ".json"))
    w["tax"]["2046E"] = 0.5                     # as if the last build had written 0.5 (an old default)
    wpath = str(built["tmp"] / "w.json")
    json.dump(w, open(wpath, "w"))
    out2 = str(built["tmp"] / "out2.xlsx")
    ctx, solved = _build(edited, out2, wpath)
    inp, first = solved["inputs"], built["solved"]["inputs"]
    assert solved["kept_from"] == "existing"
    assert inp["Units"]["2029E"] == 0.077 and inp["dgm"]["2036E"] == 15.0 and inp["wacc"] == 0.095
    assert inp["tax"]["2046E"] == pytest.approx(first["tax"]["2045E"])   # equal to what was written: fresh default
    assert solved["kept"] == {"Units": ["2029E"], "dgm": ["2036E"], "wacc": ["value"]}
    ws = _ws(out2)
    assert ws[f"{build.tcol(3)}{R['g0']}"].value == 0.077 and ws[f"C{R['wacc']}"].value == 0.095
    assert [s[0] for s in Package(out2).sheets()].count("DCF") == 1 and xlverify.bad_parts(out2) == []


def test_rerun_keeps_a_formula_the_user_typed_as_a_formula(built, monkeypatch):
    import tempfile
    scratch = built["tmp"] / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))    # the formula's value needs a recalculated copy
    R = build.layout(built["ctx"])["rows"]
    c40, c39 = f"{build.tcol(14)}{R['g0']}", f"{build.tcol(13)}{R['g0']}"
    edited = str(built["tmp"] / "f.xlsx")
    _edit_dcf(built["out"], edited, {c40: ("f", f"{c39}/2", 0)})
    out2 = str(built["tmp"] / "f2.xlsx")
    ctx, solved = _build(edited, out2, built["out"] + ".json")
    assert solved["formulas"] == {"Units": {"2040E": f"{c39}/2"}}
    assert solved["inputs"]["Units"]["2040E"] == pytest.approx(built["solved"]["inputs"]["Units"]["2039E"] / 2)
    assert "Units" in solved["kept"] and "2040E" in solved["kept"]["Units"]
    c = _ws(out2)[c40]
    assert c.value == f"={c39}/2" and c.fill.fgColor.rgb == YELLOW
    assert "2040E" not in json.load(open(out2 + ".json"))["Units"]       # a formula is always the user's
    assert list(scratch.iterdir()) == []      # that recalculated copy of the user's model is not kept


def test_rerun_defaults_a_cleared_cell(built):
    R = build.layout(built["ctx"])["rows"]
    edited = str(built["tmp"] / "cleared.xlsx")
    _edit_dcf(built["out"], edited, {f"{build.tcol(20)}{R['tax']}": ("s", "", 0)})
    ctx = context.build(edited)
    kept, formulas, kind, _ = build.read_inputs(edited, ctx)          # no written file: every number counts as the user's
    s = solve.solve(ctx, kept, kind, formulas=formulas)
    # (the blank market cells are defaults too: blank until the user types a market)
    assert s["defaulted"] == {"tax": ["2046E"], "mkt_size": ["value"], "mkt_growth": ["value"]}


def test_a_tab_without_a_year_header_stops_with_a_plain_message(built):
    R = build.layout(built["ctx"])["rows"]
    edited = str(built["tmp"] / "odd.xlsx")
    _edit_dcf(built["out"], edited, {f"B{R['years']}": ("s", "my own row", 0)})
    with pytest.raises(SystemExit, match="does not recognise"):
        build.read_inputs(edited, built["ctx"], built["out"] + ".json")


def test_when_the_drivers_change_shared_inputs_carry_and_old_driver_rows_are_reported(built):
    """A tab built for other drivers (e.g. before the forecast's identity changed) still gives up the inputs it shares
    (gross margin, costs, WACC); a growth row with no home is reported with the years the user typed, never dropped
    silently."""
    R = build.layout(built["ctx"])["rows"]
    edited = str(built["tmp"] / "old.xlsx")
    _edit_dcf(built["out"], edited, {f"B{R['g0']}": ("s", "Customers growth, % yoy", 0),
                                      f"{build.tcol(5)}{R['g0']}": ("n", 0.2, 0),
                                      f"{build.tcol(5)}{R['dgm']}": ("n", 12.0, 0)})
    w = json.load(open(built["out"] + ".json"))
    w["Customers"] = w.pop("Units")              # the old build recorded that row's defaults under its own name
    wpath = str(built["tmp"] / "old_w.json")
    json.dump(w, open(wpath, "w"))
    kept, _, _, orphans = build.read_inputs(edited, built["ctx"], wpath)
    assert kept == {"dgm": {"2031E": 12.0}}
    assert orphans == [{"row_label": "Customers growth, % yoy", "typed_years": ["2031E"]}]


def test_no_existing_tab_means_all_defaults(built):
    assert build.read_inputs(built["model"], built["ctx"]) == ({}, {}, None, [])
    assert built["solved"]["kept"] == {}


def test_reverse_table_names_each_driver_in_the_wide_label_column(built):
    """Driver names come from the company's identity and can be long; the narrow columns would cut them off."""
    ws = _ws(built["out"])
    L = build.layout(built["ctx"])
    R = L["rows"]
    assert ws[f"B{R['price_last']}"].value.startswith("Last close (") and ws[f"B{R['price_last']}"].font.b
    names = [ws[f"B{row}"].value for row, pk, _ in L["reverse_rows"] if pk == "last"]
    assert names == ["Units", "Price", "Other revenue", "Gross margin"]
    assert {ws[f"D{row}"].value for row, _, _ in L["reverse_rows"]} == {"% pts / yr", "bps / yr"}


def test_a_snapshot_number_with_no_value_is_left_blank_not_written_as_nan(built):
    """A reverse-DCF figure with no meaning (e.g. the CAGR of a driver that is 0) must not reach the sheet as 'nan':
    that is not a number to Excel and the file no longer opens cleanly."""
    solved = json.loads(json.dumps(built["solved"]))
    row, pk, d = next(r for r in build.layout(built["ctx"])["reverse_rows"] if r[2] != "dgm"
                      and solved["reverse"][r[1]][r[2]].get("status") == "ok")
    solved["reverse"][pk][d]["driver_cagr5"] = float("nan")
    out = str(built["tmp"] / "nan.xlsx")
    build.build(built["model"], built["ctx"], solved, out, out + ".json")
    assert _ws(out)[f"F{row}"].value is None


def test_year_columns_widen_only_when_a_number_would_print_as_hashes():
    """ABT 2026-11: 2043E-2056E revenue passed $100,000M and the terminal value ~$480,000M; at the user's width 11
    they printed '###'. The user's width (11) stays whenever the tab's largest number fits (DXCM), and the year
    columns widen just enough when it doesn't."""
    assert build.year_col_width([5_000.0, 61_234.5, 98_765.4]) == 11              # DXCM-sized: the user's layout
    w = build.year_col_width([107_242.2, 480_380.4, -2_000.0])
    assert w > 11 and w >= len("$480,380.4 ") + 1                                  # "$480,380.4" plus its ")" pad
    assert build.year_col_width([-480_380.4]) >= len("($480,380.4)") + 1


def _dcf_charts(path):
    """[(chart part, anchor-from (col, row) 0-based)] hanging off the DCF tab's drawing."""
    pkg = Package(path)
    sheet = next(p for n, _, _, p in pkg.sheets() if n == "DCF")
    srels = pkg.rels(sheet.replace("worksheets/", "worksheets/_rels/") + ".rels")
    drw = [t for typ, t in srels.values() if typ.endswith("/drawing")]
    if not drw:
        return []
    dpart = "xl/drawings/" + drw[0].rsplit("/", 1)[1]
    drels = pkg.rels(dpart.replace("drawings/", "drawings/_rels/") + ".rels")
    frm = [tuple(map(int, m)) for m in re.findall(r"<xdr:from><xdr:col>(\d+)</xdr:col>.*?<xdr:row>(\d+)</xdr:row>",
                                                   pkg.text(dpart))]
    parts = ["xl/charts/" + t.rsplit("/", 1)[1] for typ, t in drels.values() if typ.endswith("/chart")]
    return [(pkg.text(p), f) for p, f in zip(parts, frm)]


def test_ev_share_chart_plots_cumulative_pv_of_ev_for_the_30_years(built):
    """The course's '% of EV covered by discounted FCF' chart: how much of EV the 30 years of FCF earn, year by year
    (the rest is the terminal value). It must plot the tab's own Cumulative PV % of EV row, years 1-30, so it moves
    when the user changes an input, and sit below every line so it never covers a cell they type in."""
    R = build.layout(built["ctx"])["rows"]
    charts = _dcf_charts(built["out"])
    assert len(charts) == 1
    xml, (col, row) = charts[0]
    assert "<c:barChart>" in xml
    assert f"<c:f>DCF!${build.tcol(1)}${R['cum_pv']}:${build.tcol(30)}${R['cum_pv']}</c:f>" in xml
    assert f"<c:f>DCF!${build.tcol(1)}${R['years']}:${build.tcol(30)}${R['years']}</c:f>" in xml
    assert f"<c:f>DCF!$B${R['chart']}</c:f>" in xml                 # live title: the P/E moves with the inputs
    assert row >= R["chart"] > R["mrev"] and col >= 2               # below everything; right of the frozen labels
    c = dcfmath.prepare(built["ctx"], built["solved"]["inputs"])
    o = dcfmath.run(dcfmath.to_scn(built["solved"]["inputs"], c), c)
    cached = [float(v) for v in re.findall(r"<c:v>([^<]+)</c:v>", xml.split("<c:val>")[1])]
    assert cached == pytest.approx(o["cum_pv_share"], rel=1e-9) and cached[-1] == pytest.approx(1 - o["tv_share"])
    title = _ws(built["out"])[f"B{R['chart']}"].value
    pe_value_cells = {f"E{R['eps_hdr'] + i}" for i in range(1, 7)}        # the 'P/E at value' column of the EPS block
    assert title.startswith("=") and "% of EV covered by discounted FCF" in title
    assert set(re.findall(r"E\d+", title)) & pe_value_cells


def test_rerun_replaces_the_chart_instead_of_adding_another(built):
    """The tab is rebuilt whole each run; its old chart must go with it, or charts pile up in the user's file."""
    out2 = str(built["tmp"] / "again.xlsx")
    _build(built["out"], out2, built["out"] + ".json")
    assert len(_dcf_charts(out2)) == 1
    n = lambda p: sum(1 for k in Package(p).parts if k.startswith("xl/charts/chart"))
    assert n(out2) == n(built["out"]) == n(built["model"]) + 1
    assert xlverify.bad_parts(out2) == []


def test_the_value_set_against_todays_price_is_rolled_back_to_the_price_date(built):
    """G0.4 (2026-11-28): the DCF values the company at the end of year 0 (its fiscal year end, from the 10-K record),
    but the price is today's. The tab shows the valuation date beside the price date, the years between, and the value
    at the price date (live formulas, so a new Px Data close moves it), and every comparison with a price uses that."""
    ws = _ws(built["out"])
    R = build.layout(built["ctx"])["rows"]
    import datetime as dt
    assert ws[f"B{R['val_date']}"].value.startswith("Valuation date")
    assert ws[f"C{R['val_date']}"].value == dt.datetime(2026, 12, 31)
    assert ws[f"C{R['val_date']}"].font.color.rgb == BLUE and "TEST 2025 10-K" in ws[f"C{R['val_date']}"].comment.text
    assert ws[f"C{R['tau']}"].value == f"=(C{R['val_date']}-D{R['price']})/365.25"
    assert ws[f"B{R['vps_px']}"].value == "Value per share at the price date" and ws[f"C{R['vps_px']}"].font.b
    assert ws[f"C{R['vps_px']}"].value == f"=C{R['vps']}/(1+C{R['wacc']})^C{R['tau']}"
    assert ws[f"C{R['ret']}"].value == f"=C{R['vps_px']}/C{R['price']}-1"
    for i in range(1, 7):                                 # the P/E at value sits beside the P/E at today's price
        v = ws[f"E{R['eps_hdr'] + i}"].value
        assert v is None or f"$C${R['vps_px']}" in v
    s = built["solved"]
    kv = R["rev_user"]
    assert ws[f"C{kv}"].value == pytest.approx(s["value_at_price_date"])
    row, pk, d = next(r for r in build.layout(built["ctx"])["reverse_rows"] if s["reverse"][r[1]][r[2]]["status"] == "ok")
    assert ws[f"J{row}"].value == pytest.approx(s["value_at_price_date"] / s["reverse"][pk]["price"] - 1)


def test_a_tab_built_before_the_price_date_rows_still_gives_up_the_users_inputs(tmp_path):
    """Rerun-safe: the example model's DCF tab was built before the valuation-date rows moved everything below row 18
    down. Inputs are read by row label and year, so the old tab still reads back (its WACC, multiple and cost rows)."""
    import shutil
    here = os.path.dirname(__file__)
    m = str(tmp_path / "DXCM_model.xlsx")
    shutil.copy(os.path.join(here, "..", "..", "..", "examples", "DXCM", "DXCM_model.xlsx"), m)
    (tmp_path / "_manifest.json").write_text(json.dumps({"items": {"10-K:2025-12-31": {"label": "DXCM 2025 10-K"}}}))
    ctx = context.build(m)
    old = openpyxl.load_workbook(m)["DCF"]
    rows = {old[f"B{r}"].value: r for r in range(1, 60) if isinstance(old[f"B{r}"].value, str)}
    assert "Value per share at the price date" not in rows            # really a tab from before the change
    kept, _, kind, _ = build.read_inputs(m, ctx, None)
    assert kind == "existing"
    assert kept["wacc"] == old[f"C{rows[build.WACC_LABEL]}"].value
    assert kept["tv_mult"] == old[f"C{rows[build.MULT_LABEL]}"].value
    assert len(kept["tax"]) == 26 and len(kept["da_pct"]) == 26


# ---------------------------------------------------------------- G4.5: grow invested capital with revenue (R-168)
def test_capex_after_mod_follows_new_revenue_through_sales_to_capital(built):
    """R-168: reinvestment follows growth. The tab's capex after MOD is D&A + new revenue / the user's sales-to-capital,
    floored at 0, the same formula dcfmath uses; the yellow stc cells say where their default came from."""
    ws = _ws(built["out"])
    R = build.layout(built["ctx"])["rows"]
    c, p = build.tcol(3), build.tcol(2)
    assert ws[f"{c}{R['capex']}"].value == f"=MAX(0,{c}{R['da']}+({c}{R['rev']}-{p}{R['rev']})/{c}{R['stc']})"
    assert ws[f"{c}{R['stc']}"].fill.fgColor.rgb == YELLOW
    assert ws[f"{c}{R['stc']}"].value == pytest.approx((6400 - 3000) / 500)      # Δrev 2023->2028E / Σ(capex - D&A)
    note = ws[f"{c}{R['stc']}"].comment.text
    assert note.startswith("Default sales-to-capital 6.80") and "2023" in note and "2028E" in note
    assert ws[f"B{R['stc']}"].value.strip().startswith("Sales-to-capital")
    assert isinstance(ws[f"{p}{R['stc']}"].value, str) and ws[f"{p}{R['stc']}"].fill.fgColor.rgb != YELLOW


def _with_rows(model, rows, tmp_path, name="ic.xlsx"):
    from test_context import _add_rows
    import shutil
    m = str(tmp_path / name)
    shutil.copy(model, m)
    _add_rows(m, rows)
    return m                                   # beside the model's _manifest.json and forecast plan (same folder)


def test_invested_capital_rolls_forward_and_terminal_roic_below_wacc_is_flagged(built):
    """IC starts at MOD's model-ratios row (green link), rolls forward on capex - D&A + the working-capital increase,
    and ROIC is NOPAT over average IC. Terminal ROIC under the WACC means growth destroys value: flagged in red."""
    m = _with_rows(built["model"], {400: ("ROIC, ROE, ROA", "Invested Capital (minus cash)", {"I": 4200.0})},
                   built["tmp"])
    out = str(built["tmp"] / "ic_out.xlsx")
    ctx, solved = _build(m, out)
    ws = _ws(out)
    R = build.layout(ctx)["rows"]
    y0, c, p = build.tcol(0), build.tcol(5), build.tcol(4)
    assert ws[f"{y0}{R['ic']}"].value == "=MOD!I400" and ws[f"{y0}{R['ic']}"].font.color.rgb == "FF008000"
    assert ws[f"{c}{R['ic']}"].value == f"={p}{R['ic']}+{c}{R['capex']}-{c}{R['da']}-{c}{R['wc']}"
    assert ws[f"{c}{R['roic']}"].value == f"={c}{R['nopat']}/(({c}{R['ic']}+{p}{R['ic']})/2)"
    flag = ws[f"{build.colname(build.TVC)}{R['roic']}"].value
    assert flag == f'=IF({build.tcol(30)}{R["roic"]}<$C${R["wacc"]},"below WACC: growth destroys value","ok")'
    cf = Package(out).text({s[0]: s[3] for s in Package(out).sheets()}["DCF"])
    assert f"${build.tcol(30)}${R['roic']}&lt;$C${R['wacc']}" in cf
    o = dcfmath.run(dcfmath.to_scn(solved["inputs"], dcfmath.prepare(ctx, solved["inputs"])),
                    dcfmath.prepare(ctx, solved["inputs"]))
    assert len(o["ic"]) == 30 and o["ic"][0] == pytest.approx(4200 + o["capex"][0] - o["da"][0] - o["wc"][0])


def test_without_a_starting_invested_capital_the_rows_say_so_instead_of_inventing_one(built):
    ws = _ws(built["out"])
    R = build.layout(built["ctx"])["rows"]
    assert ws[f"{build.tcol(3)}{R['ic']}"].value is None
    assert "no invested capital" in ws[f"B{R['ic']}"].comment.text.lower()


def test_ceiling_rows_and_the_optional_market_check(built):
    """R-138: dollars added and years to double on every year; implied share only when the user types a market size,
    flagged above the yellow ceiling (50% default, a house extension the note admits). Blank = no check, no flag."""
    ws = _ws(built["out"])
    R = build.layout(built["ctx"])["rows"]
    c, p = build.tcol(7), build.tcol(6)
    assert ws[f"{c}{R['rev_add']}"].value == f"={c}{R['rev']}-{p}{R['rev']}"
    assert ws[f"{c}{R['dbl']}"].value == f'=IF({c}{R["rev"]}>{p}{R["rev"]},LN(2)/LN({c}{R["rev"]}/{p}{R["rev"]}),"")'
    for k in ("mkt_size", "mkt_growth", "share_cap"):
        assert ws[f"C{R[k]}"].fill.fgColor.rgb == YELLOW, k
    assert ws[f"C{R['mkt_size']}"].value is None and ws[f"C{R['share_cap']}"].value == 0.5
    assert "house extension" in ws[f"C{R['share_cap']}"].comment.text
    share = ws[f"{c}{R['share']}"].value
    assert share == (f'=IF($C${R["mkt_size"]}="","",{c}{R["rev"]}/($C${R["mkt_size"]}*(1+N($C${R["mkt_growth"]}))'
                     f'^{c}{R["period"]}))')
    flag = ws[f"{build.colname(build.TVC)}{R['share']}"].value
    assert flag.startswith(f'=IF($C${R["mkt_size"]}="","",IF(MAX(')


def test_a_market_size_the_user_typed_survives_a_rerun(built):
    R = build.layout(built["ctx"])["rows"]
    edited = str(built["tmp"] / "mkt.xlsx")
    _edit_dcf(built["out"], edited, {f"C{R['mkt_size']}": ("n", 25000.0, 0), f"C{R['share_cap']}": ("n", 0.3, 0)})
    out2 = str(built["tmp"] / "mkt2.xlsx")
    _, solved = _build(edited, out2, built["out"] + ".json")
    assert solved["inputs"]["mkt_size"] == 25000.0 and solved["inputs"]["share_cap"] == 0.3
    assert solved["inputs"]["mkt_growth"] is None
    assert _ws(out2)[f"C{R['mkt_size']}"].value == 25000.0


def test_an_old_tab_with_capex_pct_is_replaced_by_sales_to_capital_and_its_values_are_listed(tmp_path):
    """Rerun safety (G4.5): the example model's tab still has 'Capex % of revenue'. The row is gone from the new tab,
    sales-to-capital takes its default, and the user hears which capex % values were replaced (never silently)."""
    import shutil
    here = os.path.dirname(__file__)
    m = str(tmp_path / "DXCM_model.xlsx")
    shutil.copy(os.path.join(here, "..", "..", "..", "examples", "DXCM", "DXCM_model.xlsx"), m)
    (tmp_path / "_manifest.json").write_text(json.dumps({"items": {"10-K:2025-12-31": {"label": "DXCM 2025 10-K"}}}))
    ctx = context.build(m)
    kept, formulas, kind, orphans = build.read_inputs(m, ctx, None)
    rep = [o for o in orphans if o.get("replaced_by")]
    assert len(rep) == 1 and rep[0]["row_label"] == "Capex % of revenue" and rep[0]["replaced_by"] == "stc"
    assert len(rep[0]["values"]) == 26 and all(isinstance(v, float) for v in rep[0]["values"].values())
    assert "stc" not in kept and "capex_pct" not in kept
    solved = solve.solve(ctx, kept, kind, formulas=formulas)
    v, _ = dcfmath.stc_default(ctx)
    assert all(x == pytest.approx(v) for x in solved["inputs"]["stc"].values())
    msg = build.summary(ctx, dict(solved, orphans=orphans))
    assert any("Capex % of revenue" in w and "replaced" in w for w in msg)


def test_net_debt_says_when_the_balance_sheet_needs_the_full_ev_bridge(built):
    """G4.3: EV stays market cap + net debt, but a company with NCI is flagged on the net debt cell and in the summary."""
    m = _with_rows(built["model"], {280: (None, "Noncontrolling interests", {"H": 456.0})}, built["tmp"], "nci.xlsx")
    out = str(built["tmp"] / "nci_out.xlsx")
    ctx, solved = _build(m, out)
    R = build.layout(ctx)["rows"]
    note = _ws(out)[f"C{R['net_debt']}"].comment.text
    assert "Noncontrolling interests of $456.0M" in note and "R-342" in note
    assert any("Noncontrolling interests" in w for w in build.summary(ctx, solved))
    assert _ws(built["out"])[f"C{R['net_debt']}"].comment is None          # none without such rows
    assert build.summary(built["ctx"], built["solved"]) == []


@pytest.mark.slow
def test_capital_and_ceiling_rows_recalculate_to_dcfmath(built):
    """The tab and dcfmath must be one model (dcfmath's docstring): capex on sales-to-capital, invested capital, ROIC,
    years to double and the implied market share, recalculated in LibreOffice, equal the Python math."""
    m = _with_rows(built["model"], {400: ("ROIC, ROE, ROA", "Invested Capital (minus cash)", {"I": 4200.0})},
                   built["tmp"], "slow_ic.xlsx")
    out = str(built["tmp"] / "slow_ic_out.xlsx")
    ctx, _ = _build(m, out)
    R = build.layout(ctx)["rows"]
    edited = str(built["tmp"] / "slow_mkt.xlsx")
    _edit_dcf(out, edited, {f"C{R['mkt_size']}": ("n", 30000.0, 0), f"C{R['mkt_growth']}": ("n", 0.03, 0)})
    ws = _ws(lo.recalc(edited, str(built["tmp"] / "slow_r")), data_only=True)
    _, solved = _build(m, str(built["tmp"] / "unused.xlsx"))
    inp = dict(solved["inputs"], mkt_size=30000.0, mkt_growth=0.03)
    c = dcfmath.prepare(ctx, inp)
    o = dcfmath.run(dcfmath.to_scn(inp, c), c)
    for t in range(1, 31):
        col = build.tcol(t)
        for n, key in (("capex", "capex"), ("ic", "ic"), ("roic", "roic"), ("share", "share"), ("rev_add", "rev_add")):
            assert ws[f"{col}{R[n]}"].value == pytest.approx(o[key][t - 1], rel=1e-6), (n, t)
        d = o["years_to_double"][t - 1]
        assert ws[f"{col}{R['dbl']}"].value == (pytest.approx(d, rel=1e-6) if d is not None else None), t
