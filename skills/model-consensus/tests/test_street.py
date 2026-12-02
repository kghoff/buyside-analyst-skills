"""The Consensus tab's three "(key driver)" rows were always empty: nothing free knew the Street's number for a
segment. The Street Models tab (/model-street) does, so these tests protect the link: the rows become the first three
revenue-identity lines, Consensus linking that tab and Internal linking MOD; a row the user typed stays theirs; and
the filed consensus exports leave a dated snapshot so revisions show line by line."""
import json
import os
import shutil

import re

import openpyxl
import pytest

import build
import street as ST
import vendor_snap as VS
from conftest import REFERENCE, snap_path


def street_models_sheet(wb, lines):
    """A Street Models tab in the shape model-street writes: band, period row, header row, groups, lines."""
    ws = wb.create_sheet("Street Models")
    ws["A11"] = "1. FORECAST VS THE STREET BY DRIVER"
    for col, p in (("D", "Q4 26E"), ("I", "2026E"), ("N", "2027E")):
        ws[f"{col}12"] = p
    ws["B13"], ws["C13"] = "Line", "Unit"
    for start in ("D", "I", "N"):
        c = openpyxl.utils.column_index_from_string(start)
        for k, h in enumerate(["Ours", "Visible Alpha consensus", "Δ vs Visible Alpha consensus"]):
            ws.cell(row=13, column=c + k, value=h)
    ws["B14"] = "Income statement"
    ws["B15"], ws["C15"], ws["D15"], ws["E15"] = "Revenue", "$M", 1000, 1010
    ws["B16"] = "Revenue build"
    for i, (lab, v) in enumerate(lines, start=17):
        ws[f"B{i}"], ws[f"C{i}"] = lab, "$M"
        for start in ("D", "I", "N"):
            c = openpyxl.utils.column_index_from_string(start)
            ws.cell(row=i, column=c, value=v)
            ws.cell(row=i, column=c + 1, value=v * 1.02)
    ws["B30"] = "Cash flow"                                   # a line the standard rows read (FCF consensus)
    ws["B31"], ws["C31"] = "Free cash flow", "$M"
    for start in ("D", "I", "N"):
        c = openpyxl.utils.column_index_from_string(start)
        ws.cell(row=31, column=c, value=50)
        ws.cell(row=31, column=c + 1, value=55)
    ws["A40"] = "2. ACTUALS AUDIT"
    return ws


def model_with_tab(tmp_path, lines=("Device Sales", "Service Sales", "Other Sales"), compare=True):
    d = tmp_path / "TST"
    d.mkdir()
    m = d / "DXCM_model.xlsx"
    shutil.copy(REFERENCE, m)
    wb = openpyxl.load_workbook(m)
    street_models_sheet(wb, [(l, 100 + 10 * i) for i, l in enumerate(lines)])
    wb.save(m)
    if compare:
        cj = {"ticker": "DXCM", "vendors": [{"id": "va", "name": "Visible Alpha consensus", "kind": "consensus", "asof": "2026-11-19"}],
              "periods": {"quarters": ["Q4 26E", "Q1 27E"], "years": ["2026E", "2027E"]},
              "lines": [{"id": "rev", "label": "Revenue", "unit": "level", "group": "Income statement",
                         "mod": {"row": 9, "key": "INCOME STATEMENT | Revenue", "col_of": {"Q4 26E": "AX", "2026E": "AY", "2027E": "BD"}},
                         "vendors": {"va": {"label": "Total revenue", "match": "synonym", "values": {}}}}]
              + [{"id": f"f-{i}", "label": l, "unit": "level", "group": "Revenue build",
                  "mod": {"row": 20 + i, "key": f"REVENUE BUILD | {l}", "col_of": {"Q4 26E": "AX", "2026E": "AY", "2027E": "BD"}},
                  "vendors": {"va": {"label": l.lower(), "match": "tokens 0.8", "values": {}}}} for i, l in enumerate(lines)]}
        os.makedirs(d / "_model_work" / "model-street")
        json.dump(cj, open(d / "_model_work" / "model-street" / "compare.json", "w"))
    return str(m)


def run_build(tmp_path, model, name="w"):
    w = tmp_path / name
    os.makedirs(w / "snapshots")
    shutil.copy(snap_path("DXCM"), w / "snapshots")
    out = str(w / "built.xlsx")
    return out, build.build(model, str(w), "DXCM", out), str(w)


def variance_rows(out):
    ws = openpyxl.load_workbook(out)["Consensus"]
    band = next(r for r in range(1, ws.max_row + 1) if str(ws.cell(r, 1).value or "").startswith("2. VARIANCE"))
    return ws, band


def test_key_driver_rows_link_the_street_models_tab_and_mod(tmp_path):
    m = model_with_tab(tmp_path)
    out, summary, _ = run_build(tmp_path, m)
    ws, band = variance_rows(out)
    kd = [band + 2 + 6 + i for i in range(3)]                     # after the six fixed rows
    assert [ws.cell(r, 2).value for r in kd] == ["Device Sales", "Service Sales", "Other Sales"]
    assert ws.cell(kd[0], 3).value == "='Street Models'!$E$17"      # Consensus Q4 26 -> the tab's consensus column
    assert ws.cell(kd[0], 4).value == "='Street Models'!$J$17"      # FY 26
    assert ws.cell(kd[0], 6).value == "=MOD!$AX$20"                 # Internal -> MOD, from compare.json
    assert "IFERROR(F" in ws.cell(kd[0], 9).value                 # the variance formula is still the skill's
    assert summary["key_drivers"]["filled"] == ["Device Sales", "Service Sales", "Other Sales"]
    assert summary["key_drivers"]["kind"] == "consensus" and summary["key_drivers"]["source"] == "compare.json"
    assert ws.cell(kd[0], 2).comment is not None and "Street Models" in ws.cell(kd[0], 2).comment.text


def test_without_compare_json_the_tab_itself_is_enough(tmp_path):
    m = model_with_tab(tmp_path, compare=False)
    out, summary, _ = run_build(tmp_path, m)
    ws, band = variance_rows(out)
    r = band + 2 + 6
    assert ws.cell(r, 2).value == "Device Sales"
    assert ws.cell(r, 3).value == "='Street Models'!$E$17"
    assert ws.cell(r, 6).value == "='Street Models'!$D$17"          # Internal falls back to the tab's Ours cell
    assert summary["key_drivers"]["source"] == "tab"


def test_a_key_driver_row_the_user_typed_stays_theirs(tmp_path):
    m = model_with_tab(tmp_path)
    out, _, _ = run_build(tmp_path, m)
    ws, band = variance_rows(out)
    r = band + 2 + 6
    wb = openpyxl.load_workbook(out)
    c = wb["Consensus"]
    c.cell(r, 2).value, c.cell(r, 3).value, c.cell(r, 6).value = "My own driver", 12.5, 13.0
    typed = tmp_path / "TST" / "typed.xlsx"
    wb.save(typed)
    out2, summary, _ = run_build(tmp_path, str(typed), "w2")
    ws2, band2 = variance_rows(out2)
    labels = [ws2.cell(band2 + 2 + 6 + i, 2).value for i in range(3)]
    assert labels == ["My own driver", "Device Sales", "Service Sales"]   # theirs kept; the two free rows refilled
    assert ws2.cell(band2 + 2 + 6, 3).value == 12.5
    assert summary["key_drivers"]["filled"] == ["Device Sales", "Service Sales"]


def test_no_street_models_tab_leaves_the_skeleton_as_before(tmp_path):
    d = tmp_path / "plain"
    d.mkdir()
    m = d / "DXCM_model.xlsx"
    shutil.copy(REFERENCE, m)
    out, summary, _ = run_build(tmp_path, str(m))
    ws, band = variance_rows(out)
    assert ws.cell(band + 2 + 6, 2).value == "(key driver)"
    assert summary["key_drivers"]["filled"] == [] and summary["vendor_consensus"] == {"snapshots": 0}


def tear_sheet(path, asof, rev_q4):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Pre-Earning Consensus"
    periods = ["3Q-26", "4Q-26E", "4Q-26", "Diff (%)", "FY-26E", "FY-27E"]
    kinds = ["VA Actuals", "Consensus", "Consensus", None, "Consensus", "Consensus"]
    subs = [None, "Current", "New", None, "Current", "Current"]
    for j, (p, k, s) in enumerate(zip(periods, kinds, subs), start=5):
        ws.cell(row=4, column=j, value=p)
        ws.cell(row=5, column=j, value=k)
        ws.cell(row=6, column=j, value=s)
    ws["D6"] = "Units"
    rows = [("Total revenue", "$M", [160, rev_q4, 999, 0.1, 625, 690]),
            ("Total medical device sales", "$M", [80, 86, 999, None, 312, 345]),
            ("EPS - Diluted - Operating", "$Abs", [0.85, 0.91, 9, None, 3.31, 3.7])]
    for i, (lab, unit, vals) in enumerate(rows, start=8):
        ws.cell(row=i, column=3, value=lab)
        ws.cell(row=i, column=4, value=unit)
        for j, v in enumerate(vals, start=5):
            if v is not None:
                ws.cell(row=i, column=j, value=v)
    k = wb.create_sheet("Key")
    k["C8"], k["D8"] = "Consensus Calculated", asof
    wb.save(path)


def test_vendor_snapshots_build_a_line_by_line_revision_history(tmp_path):
    ss = tmp_path / "Sellside Research" / "_Street Data"
    ss.mkdir(parents=True)
    w = tmp_path / "w"
    w.mkdir()
    tear_sheet(ss / "2026-11-19 Visible Alpha preview - tear.xlsx", "19-Nov-2026", 171.5)
    saved = VS.save(str(w), str(tmp_path / "Sellside Research"))
    assert len(saved) == 1 and saved[0]["lines"] == 3
    one = VS.table(VS.load(str(w)))
    assert one["dates"][0] is None and all(r["chg"] is None for r in one["rows"])     # history starts here
    tear_sheet(ss / "2026-12-19 Visible Alpha preview - tear.xlsx", "19-Dec-2026", 175.0)
    VS.save(str(w), str(tmp_path / "Sellside Research"))
    t = VS.table(VS.load(str(w)), lines=["Total revenue", "EPS - Diluted - Operating"], periods=["Q4 26", "2026"])
    assert t["dates"] == ["2026-11-19", "2026-12-19"]
    rev = next(r for r in t["rows"] if r["label"] == "Total revenue" and r["period"] == "Q4 26")
    assert rev["old"] == 171.5 and rev["new"] == 175.0 and abs(rev["chg"] - (175.0 / 171.5 - 1)) < 1e-9
    assert {r["label"] for r in t["rows"]} == {"Total revenue", "EPS - Diluted - Operating"}


def test_the_tab_shows_the_vendor_table_when_snapshots_exist(tmp_path):
    m = model_with_tab(tmp_path)
    w = tmp_path / "w"
    os.makedirs(w / "snapshots")
    shutil.copy(snap_path("DXCM"), w / "snapshots")
    ss = tmp_path / "Sellside Research" / "_Street Data"
    ss.mkdir(parents=True)
    tear_sheet(ss / "a.xlsx", "19-Nov-2026", 171.5)
    tear_sheet(ss / "b.xlsx", "19-Dec-2026", 175.0)
    VS.save(str(w), str(tmp_path / "Sellside Research"))
    out = str(w / "built.xlsx")
    summary = build.build(m, str(w), "DXCM", out)
    vc = summary["vendor_consensus"]
    assert vc["snapshots"] == 2 and vc["rows"] > 0 and vc["dates"] == ["2026-11-19", "2026-12-19"]
    ws = openpyxl.load_workbook(out)["Consensus"]
    r = vc["band_row"]
    assert str(ws.cell(r, 1).value).startswith("Vendor consensus by line: Visible Alpha consensus")
    assert ws.cell(r + 1, 3).value == "2026-11-19" and ws.cell(r + 1, 4).value == "2026-12-19"
    assert ws.cell(r + 2, 5).value.startswith("=IF(")
    L = json.load(open(w / "layout.json"))
    assert any(rng.startswith(f"C{r + 2}:D") for rng in L["header_noted"])      # typed vendor numbers are covered by the header note



def test_standard_rows_take_margins_and_fcf_from_the_street_models_tab(tmp_path):
    # Why: Yahoo has no consensus for margins or FCF; the Street Models tab does (2026-12-02). FCF's consensus cells
    # link that tab's consensus column; a margin whose line the tab lacks stays empty rather than guessed; the
    # Internal side always links MOD.
    out, rep, _ = run_build(tmp_path, model_with_tab(tmp_path))
    ws, band = variance_rows(out)
    rows = {ws.cell(r, 2).value: r for r in range(band + 2, band + 11)}
    fcf, gm = rows["FCF"], rows["Gross margin"]
    assert ws.cell(fcf, 3).value == "='Street Models'!$E$31" and ws.cell(fcf, 6).value.startswith("=MOD!$")
    assert all(ws.cell(gm, c).value is None for c in (3, 4, 5)) and ws.cell(gm, 6).value.startswith("=IFERROR(MOD!$")
    assert rep["standard_rows"]["street"] == "Visible Alpha consensus"
    assert "FCF" in rep["standard_rows"]["filled"] and "Gross margin" in rep["standard_rows"]["filled"]


def test_a_typed_standard_cell_survives_a_rerun_and_the_rest_relinks(tmp_path):
    # Why: the table is the user's to override cell by cell; a typed number is theirs, a link is the skill's.
    out, _, w = run_build(tmp_path, model_with_tab(tmp_path))
    wb = openpyxl.load_workbook(out)
    ws = wb["Consensus"]
    band = next(r for r in range(1, ws.max_row + 1) if str(ws.cell(r, 1).value or "").startswith("2. VARIANCE"))
    rows = {ws.cell(r, 2).value: r for r in range(band + 2, band + 11)}
    ws.cell(rows["Revenue"], 4).value = 1234.5                   # typed over the FY consensus revenue link
    wb.save(out)
    out2, rep2, _ = run_build(tmp_path, out, name="w2")
    ws2, band2 = variance_rows(out2)
    rows2 = {ws2.cell(r, 2).value: r for r in range(band2 + 2, band2 + 11)}
    assert ws2.cell(rows2["Revenue"], 4).value == 1234.5
    assert re.fullmatch(r"=[J-O]\d+", ws2.cell(rows2["Revenue"], 3).value)
    assert any("D: Revenue" in k for k in rep2["standard_rows"]["kept_yours"])
