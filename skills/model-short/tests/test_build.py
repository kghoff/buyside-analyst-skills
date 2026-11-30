# skills/model-short/tests/test_build.py
"""The tab is written without touching anything else in the workbook, in the house colours, and a rerun keeps the
user's own values. No LibreOffice here: test_recalc does the one recalculation."""
import json
import os
import shutil
import zipfile

import openpyxl
import pytest

import build


@pytest.fixture
def built(model, work, tmp_path):
    out = str(tmp_path / "out.xlsx")
    res = build.build(model, work, "TEST", out)
    return model, work, out, res


def test_only_the_new_tab_and_workbook_parts_change(built):
    model, work, out, res = built
    assert res["changed_parts"] == []
    assert "Short Check" in openpyxl.load_workbook(out, read_only=True).sheetnames
    a, b = zipfile.ZipFile(model), zipfile.ZipFile(out)
    for n in a.namelist():
        if n.startswith("xl/worksheets/sheet") and n in b.namelist() and "Short" not in n:
            assert a.read(n) == b.read(n) or n == build.tab_part(out)


def test_title_names_no_chapter(built):
    # the user asked that the tab's title not cite the course chapter; it should say what the tab answers
    _, _, out, _ = built
    a1 = openpyxl.load_workbook(out)["Short Check"]["A1"].value
    assert "Chapter" not in a1 and "FEV" not in a1 and a1.startswith("TEST short check")


def test_colours_follow_the_house_rules(built):
    _, work, out, _ = built
    lay = json.load(open(os.path.join(work, "layout.json")))
    ws = openpyxl.load_workbook(out)["Short Check"]
    want = {"typed": "FF0000FF", "link": "FF008000", "formula": "FF000000", "input": "FF0000FF"}
    for ref, kind in lay["kinds"].items():
        if kind in want:
            assert ws[ref].font.color.rgb == want[kind], (ref, kind)
        if kind == "input":
            # the same soft yellow as the Valuation tab, so the user's input cells look alike across tabs
            assert ws[ref].fill.fgColor.rgb == "FFFFFF99" and ws[ref].comment is not None, ref
        if kind == "typed":
            assert ws[ref].comment is not None, ref           # every typed number names its source


def test_expected_values_come_from_shortmath(built):
    _, work, _, _ = built
    lay = json.load(open(os.path.join(work, "layout.json")))
    r = lay["refs"]
    assert lay["expected"][r["verdict_rule"]] == "Filler short"
    assert lay["expected"][r["max_pos"].replace("$", "")] == pytest.approx(5.0 / lay["expected"][r["risk"].replace("$", "")])


def test_unknown_borrow_says_check_with_pb_and_a_rate_is_used(model, work, tmp_path):
    out = str(tmp_path / "o.xlsx")
    build.build(model, work, "TEST", out)
    ws = openpyxl.load_workbook(out)["Short Check"]
    lay = json.load(open(os.path.join(work, "layout.json")))
    assert ws[lay["refs"]["borrow"].replace("$", "")].value == "check with PB"
    build.build(model, work, "TEST", out, borrow=0.03)
    ws = openpyxl.load_workbook(out)["Short Check"]
    assert ws[lay["refs"]["borrow"].replace("$", "")].value == 0.03


def test_rerun_keeps_the_users_change(model, work, tmp_path):
    out = str(tmp_path / "o.xlsx")
    build.build(model, work, "TEST", out)
    os.replace(os.path.join(work, "inputs_written.next.json"), os.path.join(work, "inputs_written.json"))
    lay = json.load(open(os.path.join(work, "layout.json")))
    wb = openpyxl.load_workbook(out)                      # a test copy, never a user's model
    wb["Short Check"][lay["refs"]["hurdle"].replace("$", "")] = 0.10
    wb.save(out)
    shutil.copy(out, model)
    out2 = str(tmp_path / "o2.xlsx")
    res = build.build(model, work, "TEST", out2)
    assert "Market return (wedge line)" in res["users_kept"]
    assert openpyxl.load_workbook(out2)["Short Check"][lay["refs"]["hurdle"].replace("$", "")].value == 0.10


def test_unverified_inputs_are_marked(model, work, tmp_path):
    json.dump(["reward_eps"], open(os.path.join(work, "unverified.json"), "w"))
    out = str(tmp_path / "o.xlsx")
    build.build(model, work, "TEST", out)
    ws = openpyxl.load_workbook(out)["Short Check"]
    lay = json.load(open(os.path.join(work, "layout.json")))
    row = lay["refs"]["reward_eps"].split("$")[-1]
    assert ws[f"G{row}"].value.startswith("UNVERIFIED")


def test_a_tick_typed_over_a_code_formula_survives_a_rerun(model, work, tmp_path):
    """The user's ✗ over code's ✓ is their call: a rerun keeps it, and the verdict math counts it. The other code
    tick formulas must read back as code's (not as the user's), or every rerun would freeze them."""
    out = str(tmp_path / "o.xlsx")
    build.build(model, work, "TEST", out)
    os.replace(os.path.join(work, "inputs_written.next.json"), os.path.join(work, "inputs_written.json"))
    lay = json.load(open(os.path.join(work, "layout.json")))
    ref = lay["refs"]["tick_decel"].replace("$", "")
    assert lay["kinds"][ref] == "formula" and lay["expected"][ref] == "✓"
    wb = openpyxl.load_workbook(out)                      # a test copy, never a user's model
    wb["Short Check"][ref] = "✗"
    wb.save(out)
    shutil.copy(out, model)
    res = build.build(model, work, "TEST", str(tmp_path / "o2.xlsx"))
    lab = dict((rid, lab) for rid, _, lab, _ in build.sm.ROWS)["decel"]
    assert res["users_kept"] == [lab]
    ws = openpyxl.load_workbook(str(tmp_path / "o2.xlsx"))["Short Check"]
    assert ws[ref].value == "✗"
    lay2 = json.load(open(os.path.join(work, "layout.json")))
    assert lay2["summary"]["ticks"]["decel"] == "no"
    assert lay2["expected"][lay2["refs"]["count_F"].replace("$", "")] == lay["expected"][lay["refs"]["count_F"].replace("$", "")] - 1


def test_build_stops_and_deletes_out_if_another_part_changed(model, work, tmp_path, monkeypatch):
    """Every part but the workbook-level ones and this tab's own must stay byte-identical; if not, no file is left."""
    real = build.write_tab

    def meddle(pkg, w):
        other = next(s[3] for s in pkg.sheets() if s[0] == "MOD")
        pkg.put(other, pkg.parts[other] + b" ")
        return real(pkg, w)
    monkeypatch.setattr(build, "write_tab", meddle)
    out = str(tmp_path / "o.xlsx")
    with pytest.raises(SystemExit, match="must not touch"):
        build.build(model, work, "TEST", out)
    assert not os.path.exists(out)


def test_tick_formulas_take_their_lines_from_shortmath(monkeypatch):
    """The tab's ticks and shortmath.code_ticks must use one set of thresholds: change THRESH and the formulas follow."""
    import importlib
    new = {"decel": -0.02, "peak_ratio": 0.9, "capex_da": 2.0, "acq_cfo": 0.3, "fcf_conv": 0.6, "revision": -0.03,
           "pct": 0.8}
    for k, v in new.items():
        monkeypatch.setitem(build.sm.THRESH, k, v)
    try:
        b = importlib.reload(build)
        f = b.TICKF
        assert "C{r}<=-0.02" in f["decel"] and "E{r}>=0.9," in f["incr_margin"] and "C{r}>=2.0" in f["capex"]
        assert "C{r}>=0.3" in f["leaky"] and "C{r}<0.6" in f["fcf"] and "C{r}<=-0.03" in f["revisions"]
        assert "D{r}>=0.8" in f["vs_peers"] and "D{r}>=0.8" in f["vs_history"]
    finally:
        monkeypatch.undo()
        importlib.reload(build)


def test_build_lists_every_tick_that_is_not_codes(model, work, tmp_path):
    """A call the user never hears about is the worst outcome: each computed row whose tick is not code's formula
    (the agent's override, or one the user typed) is listed with code's tick, the tick used and who made it."""
    p = os.path.join(work, "short_plan.json")
    plan = json.load(open(p))
    plan["ticks"]["capex"]["tick"] = "no"                         # code says ✓
    json.dump(plan, open(p, "w"))
    lab = dict((rid, lab) for rid, _, lab, _ in build.sm.ROWS)
    out = str(tmp_path / "o.xlsx")
    res = build.build(model, work, "TEST", out)
    agent = {"row": lab["capex"], "code": "✓", "used": "✗", "who": "agent"}
    assert res["overrides"] == [agent]
    assert json.load(open(os.path.join(work, "layout.json")))["overrides"] == [agent]
    os.replace(os.path.join(work, "inputs_written.next.json"), os.path.join(work, "inputs_written.json"))
    ref = json.load(open(os.path.join(work, "layout.json")))["refs"]["tick_decel"].replace("$", "")
    wb = openpyxl.load_workbook(out)                              # a test copy, never a user's model
    wb["Short Check"][ref] = "?"
    wb.save(out)
    shutil.copy(out, model)
    res = build.build(model, work, "TEST", str(tmp_path / "o2.xlsx"))
    assert res["overrides"] == [{"row": lab["decel"], "code": "✓", "used": "?", "who": "user"}, agent]


def _cell_of(ws, label):
    return next(r[1] for r in ws.iter_rows(max_col=2) if r[0].value == label)


def _rerun(model, work, out, tmp_path, edit, written_edit=None):
    """Build, record what was written, let edit(ws, lay) change the test copy (never a user's model), rerun."""
    build.build(model, work, "TEST", out)
    wp = os.path.join(work, "inputs_written.json")
    os.replace(os.path.join(work, "inputs_written.next.json"), wp)
    lay = json.load(open(os.path.join(work, "layout.json")))
    wb = openpyxl.load_workbook(out)
    edit(wb["Short Check"], lay)
    wb.save(out)
    if written_edit:
        json.dump(written_edit(json.load(open(wp))), open(wp, "w"))
    shutil.copy(out, model)
    out2 = str(tmp_path / "o2.xlsx")
    return build.build(model, work, "TEST", out2), openpyxl.load_workbook(out2)["Short Check"], lay


def test_an_old_tabs_code_formulas_are_still_codes_on_a_rerun(model, work, tmp_path):
    """B6 / R-173 rerun trap: a tab built before the 75% FCF line (0.7 in its formula) or before the multiple joined
    the growth-algorithm row holds code's OLD formula. Read as the user's, it would freeze the 70% line and the
    multiple-blind tick forever. It must read as code's and be replaced by today's formula."""
    lab = dict((rid, lab) for rid, _, lab, _ in build.sm.ROWS)
    old = {"fcf": '=IF(ISNUMBER(C{r}),IF(C{r}<0.7,"✓","✗"),"?")', "vs_algo": '=IF(ISNUMBER(C{r}),IF(C{r}>0,"✓","✗"),"?")'}

    def edit(ws, lay):
        for rid, f in old.items():
            ref = lay["refs"][f"tick_{rid}"].replace("$", "")
            ws[ref] = f.format(r=ref[1:])
    res, ws, lay = _rerun(model, work, str(tmp_path / "o.xlsx"), tmp_path, edit)
    assert lab["fcf"] not in res["users_kept"] and lab["vs_algo"] not in res["users_kept"]
    assert "<0.75" in ws[lay["refs"]["tick_fcf"].replace("$", "")].value
    assert "D" in ws[lay["refs"]["tick_vs_algo"].replace("$", "")].value      # the P/E column now in the test


def test_a_hurdle_typed_under_the_old_label_is_kept(model, work, tmp_path):
    """B5 rerun trap: an old tab calls the wedge line "IRR hurdle". The user's 10% typed there must survive the
    rename to "Market return (wedge line)", not be silently replaced by the agent's 8%."""
    def edit(ws, lay):
        ref = lay["refs"]["hurdle"].replace("$", "")
        ws["A" + ref[1:]] = "IRR hurdle"
        ws[ref] = 0.10

    def old_record(w):
        w["IRR hurdle"] = w.pop("Market return (wedge line)")
        return w
    res, ws, _ = _rerun(model, work, str(tmp_path / "o.xlsx"), tmp_path, edit, old_record)
    assert "Market return (wedge line)" in res["users_kept"]
    assert _cell_of(ws, "Market return (wedge line)").value == 0.10
    assert not any(r[0].value == "IRR hurdle" for r in ws.iter_rows(max_col=1))


def test_wedge_line_rr_line_and_bases_are_labelled(built):
    """R-317: the wedge line is the market return, not the long hurdle. R-326: 1.4x is a house line, shown. R-905:
    the tab says which EPS (and which FCF) it uses."""
    _, work, out, _ = built
    ws = openpyxl.load_workbook(out)["Short Check"]
    a = [str(r[0].value) for r in ws.iter_rows(max_col=1) if r[0].value]
    assert "Market return (wedge line)" in a and not any("hurdle" in x.lower() for x in a)
    assert any(x.startswith("Wedge: market return (wedge line) − IRR") for x in a)
    assert _cell_of(ws, "Alpha-short R/R line (house, not the book's)").value == 1.4
    assert any("NTM EPS (GAAP diluted" in x for x in a) and any("NTM P/E (on GAAP diluted EPS" in x for x in a)
    lay = json.load(open(os.path.join(work, "layout.json")))
    r = lay["refs"]["tick_fcf"].split("$")[-1]
    assert "75%" in ws[f"F{r}"].value and "FCF after SBC ÷ GAAP net income" in ws[f"F{r}"].value
    assert "$" + lay["refs"]["rr_line"].replace("$", "") in ws["B5"].value or lay["refs"]["rr_line"] in ws["B5"].value


def test_growth_algorithm_row_shows_wedge_pe_and_the_line(built):
    """R-173: the row shows the wedge (C), the NTM P/E (D) and the P/E the revenue growth earns (E)."""
    _, work, _, _ = built
    lay = json.load(open(os.path.join(work, "layout.json")))
    r = lay["refs"]["tick_vs_algo"].split("$")[-1]
    E, s = lay["expected"], lay["summary"]
    assert E[f"C{r}"] == s["wedge"] and E[f"D{r}"] == s["ntm_pe"] and E[f"E{r}"] == build.sm.pe_line(s["rev_cagr3"])
    assert E[f"E{r}"] == pytest.approx(17.0)                    # the fixture's 4% grower earns 14-17x
    assert s["code"]["vs_algo"] == "no"                         # 14.9x is not above 17x, though the wedge is > 0


def test_neighborhood_is_shown_and_a_confirmed_group_blocks_a_filler_short(model, work, tmp_path):
    """R-056: the neighborhood is a yellow cell (default unknown); typed "confirmed" with no dated catalyst, the rule's
    Filler short becomes Watchlist, on the tab's formula and in shortmath alike."""
    out = str(tmp_path / "o.xlsx")
    build.build(model, work, "TEST", out)
    ws = openpyxl.load_workbook(out)["Short Check"]
    assert _cell_of(ws, "Neighborhood (group rolling over?)").value == "unknown"
    assert '"confirmed"' in ws["B5"].value
    p = os.path.join(work, "short_plan.json")
    plan = json.load(open(p))
    plan["neighborhood"] = {"value": "confirmed", "reason": "The group's revisions and price momentum are both rising."}
    plan["verdict"] = {"value": "Watchlist", "reason": "The rule's call."}
    json.dump(plan, open(p, "w"))
    res = build.build(model, work, "TEST", out)
    assert res["verdict_rule"] == "Watchlist"


def test_context_warnings_reach_the_build_report(model, work, tmp_path):
    """The FCF-basis fallback warning from context.py is a flag the user must hear: build passes it on."""
    p = os.path.join(work, "context.json")
    c = json.load(open(p))
    c["warnings"] = ["MOD has no 'FCF after SBC' row"]
    json.dump(c, open(p, "w"))
    res = build.build(model, work, "TEST", str(tmp_path / "o.xlsx"))
    assert "MOD has no 'FCF after SBC' row" in res["warnings"]


# ---- R-056 from the Momentum tab
NB = "Neighborhood (group rolling over?)"


def test_a_confirmed_momentum_tab_links_the_cell_and_blocks_the_filler_short(momentum_case, tmp_path):
    """R-056 with data: the cell is a green link to the Momentum tab's short-side cell (still a yellow input the user
    can type over), its note dates the group data, and a confirmed group with no dated catalyst turns the rule's
    Filler short into Watchlist, on the tab's formula and in shortmath alike."""
    model, w = momentum_case("confirmed")
    out = str(tmp_path / "o.xlsx")
    res = build.build(model, w, "TEST", out)
    c = _cell_of(openpyxl.load_workbook(out)["Short Check"], NB)
    assert c.value == "='Momentum'!$B$10"
    assert c.font.color.rgb == "FF008000" and c.fill.fgColor.rgb == "FFFFFF99"
    assert "From the Momentum tab (as of 2026-11-29)" in c.comment.text
    assert res["verdict_rule"] == "Watchlist"
    assert res["neighborhood"] == {"value": "confirmed", "source": "Momentum tab", "as_of": "2026-11-29"}
    lay = json.load(open(os.path.join(w, "layout.json")))
    assert lay["expected"]["B5"] == "Watchlist"


def test_a_rolling_over_group_leaves_the_filler_short(momentum_case, tmp_path):
    """The group rolling over is exactly when the book allows the short: the verdict stays Filler short."""
    model, w = momentum_case("rolling over")
    res = build.build(model, w, "TEST", str(tmp_path / "o.xlsx"))
    assert res["verdict_rule"] == "Filler short" and res["neighborhood"]["value"] == "rolling over"


def test_no_momentum_tab_keeps_unknown(built):
    _, _, out, res = built
    assert _cell_of(openpyxl.load_workbook(out)["Short Check"], NB).value == "unknown"
    assert res["neighborhood"]["source"] == "unknown"


def test_the_link_survives_a_rerun_and_a_value_the_user_typed_wins(momentum_case, tmp_path):
    """A rerun must not mistake its own link for the user's (or it would freeze it); a word the user typed over the
    link is the user's call and is kept, and the verdict counts it."""
    model, w = momentum_case("confirmed")
    res, ws, _ = _rerun(model, w, str(tmp_path / "o.xlsx"), tmp_path, lambda ws, lay: None)
    assert NB not in res["users_kept"] and _cell_of(ws, NB).value == "='Momentum'!$B$10"
    res, ws, _ = _rerun(model, w, str(tmp_path / "o3.xlsx"), tmp_path,
                        lambda ws, lay: setattr(_cell_of(ws, NB), "value", "rolling over"))
    assert NB in res["users_kept"] and _cell_of(ws, NB).value == "rolling over"
    assert res["verdict_rule"] == "Filler short" and res["neighborhood"]["source"] == "you"
