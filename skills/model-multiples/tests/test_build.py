"""End to end on a COPY of the reference model: build the Multiples tab, recalculate it in LibreOffice and check it
against engine.py. Never writes any file but the copies in tmp_path."""
import datetime as dt
import json
import math
import os
import shutil
import zipfile

import openpyxl
import pytest

import build
import verify
from conftest import FIX, REFERENCE


def comp_snap(t, eps1):
    return {"ticker": t, "asof": "2026-11-17", "price": 100.0, "currency": "USD", "marketCap": 4e10, "adv3m": 3e6,
            "financial": {"totalDebt": 2e9, "totalCash": 3e9, "ebitda": 1.2e9, "financialCurrency": "USD"},
            "trend": [{"period": "0y", "endDate": "2026-12-31T00:00:00.000Z", "earningsEstimate": {"avg": 2.7},
                       "revenueEstimate": {"avg": 5.2e9}},
                      {"period": "+1y", "endDate": "2027-12-31T00:00:00.000Z", "earningsEstimate": {"avg": eps1},
                       "revenueEstimate": {"avg": 5.8e9}}]}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    w = tmp_path_factory.mktemp("work")
    model = w / "model.xlsx"
    shutil.copy(REFERENCE, model)                      # a copy: never the live file
    os.makedirs(w / "comps")
    for t, e in (("DXCM", 3.1), ("PODD", 4.0), ("TNDM", -1.0)):
        json.dump(comp_snap(t, e), open(w / "comps" / f"{t}.json", "w"))
    shutil.copy(os.path.join(FIX, "abt_xbrl.json"), w / "ABT_xbrl.json")
    with open(w / "abt_us_d.csv", "w") as f:           # synthetic closes: one a week, 2016 on
        f.write("Date,Open,High,Low,Close,Volume\n")
        d = dt.date(2016, 1, 4)
        while d < dt.date(2026, 11, 14):
            f.write(f"{d.isoformat()},1,1,1,{100 + (d.toordinal() % 50)},1\n")
            d += dt.timedelta(days=7)
    from sp500 import parse, save
    save(str(w / "sp500.json"), parse(open(os.path.join(FIX, "multpl.html"), encoding="utf-8").read()),
         dt.date.today().isoformat())
    # C12 + G4.4: a GICS sub-industry with one pruned member, SEC data for DXCM and PODD (the round-number fixture),
    # none for TNDM (its cells must be n/a with the reason, never estimated).
    xb = os.path.join(FIX, "xbrl_small.json")
    json.dump({"subject": "DXCM", "core": ["ABT"],
               "gics": {"code": "35101010", "name": "Health Care Equipment", "as_of": "2026-11-29"},
               "comps": [{"ticker": "PODD", "group": "Sub-industry: Health Care Equipment"},
                         {"ticker": "TNDM", "group": "Look-alike: diabetes devices", "why": "same users"}],
               "pruned": [{"ticker": "SYK", "why": "orthopaedic capital equipment, hospital buyers"}],
               "files": {"ABT": {"xbrl": str(w / "ABT_xbrl.json"), "prices": str(w / "abt_us_d.csv")},
                         "DXCM": {"xbrl": xb}, "PODD": {"xbrl": xb},
                         "TNDM": {"xbrl_error": "no SEC filings found for TNDM"}}},
              open(w / "comps.json", "w"))
    json.dump({"subject": {"ticker": "DXCM", "status": "official"},
               "members": [{"ticker": "PODD", "security": "Insulet"}, {"ticker": "SYK", "security": "Stryker"}]},
              open(w / "candidates.json", "w"))
    json.dump({"mode": "free"}, open(w / "mode.json", "w"))
    out = w / "out.xlsx"
    summary = build.build(str(model), str(w), "DXCM", str(out))
    return model, out, w, summary


def write_export(path, header, rows):
    with open(path, "w") as f:
        f.write(",".join(header) + "\n")
        for r in rows:
            f.write(",".join(str(x) for x in r) + "\n")


@pytest.fixture(scope="module")
def built_paid(tmp_path_factory):
    """Paid path: synthetic vendor exports (subject + one core peer), weekly for three years, smooth values."""
    w = tmp_path_factory.mktemp("paid")
    model = w / "model.xlsx"
    shutil.copy(REFERENCE, model)                      # a copy: never the live file
    os.makedirs(w / "comps")
    for t, e in (("DXCM", 3.1), ("PODD", 4.0), ("TNDM", -1.0)):
        json.dump(comp_snap(t, e), open(w / "comps" / f"{t}.json", "w"))
    days = [dt.date(2023, 11, 17) + dt.timedelta(days=7 * i) for i in range(156)]
    write_export(w / "dxcm_export.csv",
                 ["Date", "Price", "EPS", "EV", "MCAP", "EBITDA", "GP", "SALES", "LTM FCF", "NTM FCF", "S&P 500 NTM P/E"],
                 [(d.isoformat(), round(80 + 20 * math.sin(i / 9), 4), round(2 + 0.01 * i, 4),
                   round(30000 + 50 * i + 3000 * math.sin(i / 9), 2), round(31000 + 50 * i + 3000 * math.sin(i / 9), 2),
                   round(1200 + 4 * i, 2), round(2400 + 6 * i, 2), round(4000 + 10 * i, 2), round(600 + 2 * i, 2),
                   round(700 + 2 * i, 2), round(20 + math.cos(i / 13), 4)) for i, d in enumerate(days)])
    write_export(w / "abt_export.csv", ["Date", "Price", "EPS"],
                 [(d.isoformat(), round(110 + 5 * math.cos(i / 7), 4), round(5 + 0.005 * i, 4))
                  for i, d in enumerate(days)])
    json.dump({"subject": "DXCM", "core": ["ABT"],
               "comps": [{"ticker": "PODD", "group": "Diabetes devices"}, {"ticker": "TNDM", "group": "Diabetes devices"}],
               "files": {"DXCM": {"export": str(w / "dxcm_export.csv")}, "ABT": {"export": str(w / "abt_export.csv")}}},
              open(w / "comps.json", "w"))
    json.dump({"mode": "paid"}, open(w / "mode.json", "w"))
    out = w / "out.xlsx"
    summary = build.build(str(model), str(w), "DXCM", str(out))
    return model, out, w, summary


@pytest.fixture(scope="module")
def built_ng(built, tmp_path_factory):
    """The free path with Px Data on the non-GAAP basis (the reference model has a non-GAAP EPS row)."""
    model, _, w0, _ = built
    w = tmp_path_factory.mktemp("ng")
    shutil.copytree(w0, w, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("values", "verify", "out.xlsx", "*.png", "layout.json"))
    out = w / "out.xlsx"
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(build.S, "eps_basis", lambda m: "ng")
        summary = build.build(str(model), str(w), "DXCM", str(out))
    return model, out, w, summary


@pytest.fixture(scope="module")
def verified(built):
    model, out, w, _ = built
    return verify.run(str(model), str(out), str(w))


def test_tab_added_and_every_other_part_byte_identical(built):
    model, out, w, _ = built
    assert "Multiples" in openpyxl.load_workbook(out, read_only=True).sheetnames
    a, b = zipfile.ZipFile(model), zipfile.ZipFile(out)
    same = [n for n in a.namelist() if n not in verify.ALLOWED]
    assert all(a.read(n) == b.read(n) for n in same)


@pytest.mark.slow
def test_recalculated_tab_matches_engine(verified):
    # Every checked cell recalculates in LibreOffice to engine.py's number: the live formulas and the Python agree.
    r = verified
    assert r["failed"] == [] and r["errors"] == [] and r["changed_parts"] == [] and r["checked"] > 500, r


def test_colours_follow_house_rules(built):
    model, out, w, _ = built
    lay = json.load(open(w / "layout.json"))
    ws = openpyxl.load_workbook(out)["Multiples"]
    for ref in lay["typed"][:50]:
        assert ws[ref].font.color.rgb == "FF0000FF", ref         # typed numbers blue
    for ref in lay["links"][:50]:
        assert ws[ref].font.color.rgb == "FF008000", ref         # links to other tabs green
    for ref in lay["formulas"][:50]:
        assert ws[ref].font.color.rgb == "FF000000", ref         # formulas black
    for ref in lay["typed"][:20]:
        assert ws[ref].comment is None or ws[ref].comment.text   # source notes live on the column headers


@pytest.mark.slow
def test_comp_sheet_ranked_and_nm_peer_shown(built, verified):
    # Ranked most expensive first on next year's P/E; a loss-maker (TNDM, EPS FY1 < 0) is NM and sorts last, shown as
    # #N/A rather than a negative multiple; the subject's row stands out in bold.
    _, out, w, s = built
    assert [c["ticker"] for c in s["comps"]] == ["DXCM", "PODD", "TNDM"]
    assert all(isinstance(x, str) for x in s["warnings"])
    rec = openpyxl.load_workbook(verified["recalculated"], data_only=True)["Multiples"]
    rows = {}                                    # the comp sheet is the first block naming each ticker in column A
    for r in range(1, rec.max_row + 1):
        if rec.cell(r, 1).value in ("DXCM", "PODD", "TNDM"):
            rows.setdefault(rec.cell(r, 1).value, r)
    assert rows["DXCM"] < rows["PODD"] < rows["TNDM"]
    assert rec.cell(rows["PODD"], 17).value == pytest.approx(25.0)                       # P/E FY1 = 100 / 4.0
    assert rec.cell(rows["TNDM"], 17).value == "#N/A"                                    # P/E FY1 on a loss: NM
    built_ws = openpyxl.load_workbook(out)["Multiples"]
    assert built_ws.cell(rows["DXCM"], 1).font.b and not built_ws.cell(rows["PODD"], 1).font.b


@pytest.mark.slow
def test_paid_path_recalculates_and_carries_ntm_fcf_yield(built_paid):
    # The paid path's sixth multiple, NTM FCF yield, has its own weekly column and range row, and the whole tab
    # recalculates to engine.py's numbers just as the free path does.
    model, out, w, s = built_paid
    r = verify.run(str(model), str(out), str(w))
    assert r["failed"] == [] and r["errors"] == [] and r["changed_parts"] == [] and r["ok"], r
    ws = openpyxl.load_workbook(r["recalculated"], data_only=True)["Multiples"]
    labels = [ws.cell(i, 1).value for i in range(5, 20)]
    assert "FCF yield (NTM)" in labels
    lay = json.load(open(w / "layout.json"))
    hdr = {c.value: c.column_letter for c in ws[lay["W0"] - 1] if c.value}
    col = hdr["NTM FCF yield"]
    assert isinstance(ws[f"{col}{lay['WN']}"].value, float) and f"{col}{lay['WN']}" in lay["expected"]


def reachable(path):
    """Every part reachable from the workbook's sheets through their rels (drawings, charts, comments, VML...)."""
    from xlsx import Package, relpath_of, resolve
    pkg = Package(path)
    todo, seen = [p for *_, p in pkg.sheets()], set()
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        todo += [resolve(p, t) for _, (_, t) in pkg.rels(relpath_of(p)).items() if "TargetMode" not in t]
    return seen


@pytest.mark.slow
def test_rebuild_replaces_the_tab_cleanly(built, verified, tmp_path):
    # A rerun (each print) builds over a model that already has the tab: one tab, no orphan parts left behind,
    # every other part byte-identical, and the same numbers as the first build.
    _, out1, w, _ = built
    w2 = tmp_path / "work2"
    shutil.copytree(w, w2, ignore=shutil.ignore_patterns("values", "verify", "*.xlsx", "*.png", "layout.json"))
    out2 = w2 / "out2.xlsx"
    build.build(str(out1), str(w2), "DXCM", str(out2))
    assert openpyxl.load_workbook(out2, read_only=True).sheetnames.count("Multiples") == 1
    names = zipfile.ZipFile(out2).namelist()
    owned = [n for n in names if n.startswith(("xl/charts/", "xl/drawings/", "xl/comments")) and "/_rels/" not in n]
    assert set(owned) <= reachable(str(out2)), set(owned) - reachable(str(out2))
    r = verify.run(str(out1), str(out2), str(w2))
    assert r["ok"] and r["failed"] == [] and r["errors"] == [] and r["changed_parts"] == [], r
    a = openpyxl.load_workbook(verified["recalculated"], data_only=True)["Multiples"]
    b = openpyxl.load_workbook(r["recalculated"], data_only=True)["Multiples"]
    assert a["B7"].value == pytest.approx(b["B7"].value) and isinstance(a["B7"].value, float)


def weekly_header(path, w):
    lay = json.load(open(w / "layout.json"))
    ws = openpyxl.load_workbook(path)["Multiples"]
    return ws, lay, {c.value: c.column_letter for c in ws[lay["W0"] - 1] if c.value}


@pytest.mark.slow
def test_relative_rows_use_gaap_pe_on_a_non_gaap_basis(built_ng):
    # multpl's S&P P/E and the peers' XBRL EPS are GAAP, so with non-GAAP history the relative columns subtract from a
    # GAAP P/E column of their own, and the tab still recalculates to engine.py's numbers.
    model, out, w, _ = built_ng
    r = verify.run(str(model), str(out), str(w))
    assert r["ok"] and r["failed"] == [] and r["errors"] == [], r
    ws, lay, hdr = weekly_header(out, w)
    n = lay["WN"]
    assert ws[f"{hdr['GAAP P/E − S&P 500 P/E']}{n}"].value == f"=IFERROR({hdr['P/E (GAAP)']}{n}-{hdr['S&P 500 P/E']}{n},NA())"
    assert ws[f"{hdr['GAAP P/E − core-peer median']}{n}"].value.startswith(f"=IFERROR({hdr['P/E (GAAP)']}{n}-")
    rec = openpyxl.load_workbook(r["recalculated"], data_only=True)["Multiples"]
    assert rec[f"{hdr['P/E']}{n}"].value != pytest.approx(rec[f"{hdr['P/E (GAAP)']}{n}"].value)


def test_gaap_basis_has_one_pe_column_and_gaap_labels(built):
    # On the GAAP basis the P/E column already is the GAAP P/E: no duplicate column, and the relative rows use it.
    _, out, w, _ = built
    ws, lay, hdr = weekly_header(out, w)
    n = lay["WN"]
    assert "P/E (GAAP)" not in hdr and "EPS (GAAP)" not in hdr
    assert ws[f"{hdr['GAAP P/E − S&P 500 P/E']}{n}"].value == f"=IFERROR({hdr['P/E']}{n}-{hdr['S&P 500 P/E']}{n},NA())"
    labels = [ws.cell(i, 1).value for i in range(1, lay["W0"])]
    assert "GAAP P/E − S&P 500 P/E" in labels and "GAAP P/E − core-peer median" in labels
    assert "Street EPS (Yahoo consensus, analysts' basis)" in labels


def test_paid_peer_pe_is_a_formula_on_typed_ntm_eps(built_paid):
    # A peer's P/E is price ÷ its NTM EPS, live (black), from a typed (blue) EPS column, not a typed ratio.
    _, out, w, _ = built_paid
    ws, lay, hdr = weekly_header(out, w)
    n = lay["WN"]
    pe, eps, px = hdr["ABT P/E"], hdr["ABT NTM EPS"], hdr["ABT close"]
    assert ws[f"{pe}{n}"].value == f"=IFERROR(IF({eps}{n}>0,{px}{n}/{eps}{n},NA()),NA())"
    assert f"{pe}{n}" in lay["formulas"] and f"{pe}{n}" in lay["expected"] and f"{eps}{n}" in lay["typed"]
    assert "FCF yield (LTM)" in hdr
    assert "FCF yield (LTM)" in [ws.cell(i, 1).value for i in range(5, 20)]
    assert "GAAP P/E − S&P 500 P/E" not in hdr                  # paid: NTM vs NTM, not GAAP


def test_paid_export_in_dollars_stops(built_paid, tmp_path):
    # A vendor export in dollars against a model in millions would make every EV multiple a million times off.
    model, _, w, _ = built_paid
    import importer
    rows = importer.load(str(w / "dxcm_export.csv"))
    dollars = importer.Rows(dict(r, sales_ntm=r["sales_ntm"] * 1e6) for r in rows)
    with pytest.raises(SystemExit, match=r"dxcm_export.csv: the export's sales .* differ by about [\d,]+x\. The export "
                                         r"looks like it's in dollars while MOD is in millions"):
        build.paid_unit_check(str(w / "dxcm_export.csv"), dollars, str(model), str(model))
    assert build.paid_unit_check(str(w / "dxcm_export.csv"), rows, str(model), str(model)) == []
    bare = importer.Rows({"date": r["date"], "price": r["price"], "eps_ntm": r["eps_ntm"]} for r in rows)
    assert "not checked" in build.paid_unit_check("x.csv", bare, str(model), str(model))[0]


def test_missing_typed_value_is_a_black_na_formula_not_a_typed_number():
    # NA() is not a number from a source: it must not be blue or listed as typed (which would claim a source note).
    from xlsx import Package, Styles
    w = build.W(Styles(Package(REFERENCE).text("xl/styles.xml")))
    w.typed_("A1", None, build.X)
    w.typed_("A2", 1.5, build.X)
    assert w.typed == ["A2"] and w.formulas == ["A1"]
    assert w.sh.cells[(1, 1)] == ("f", "NA()", w.style(build.BLACK, build.X))
    assert w.sh.cells[(2, 1)][2] == w.style(build.BLUE, build.X)


def test_price_date_warning_and_as_of_headers(built):
    # Px Data in the fixture ends weeks before the comp snapshot's asof: the two "today" prices must be called out.
    _, out, _, summary = built
    w = [x for x in summary["warnings"] if x.startswith("Px Data ends ")]
    assert len(w) == 1 and "comp prices are 2026-11-17" in w[0] and "/model-price-history" in w[0]
    ws = openpyxl.load_workbook(out)["Multiples"]
    heads = [c.value for r in ws.iter_rows(max_col=1) for c in r if isinstance(c.value, str)]
    assert any(h.startswith("RANGES (as of 20") for h in heads) and any(h.startswith("FORWARD (price and EV as of 20") for h in heads)


def test_chart_titles_use_plain_hyphen(built):
    import zipfile
    _, out, _, _ = built
    z = zipfile.ZipFile(out)
    xml = "".join(z.read(n).decode() for n in z.namelist() if n.startswith("xl/charts/chart"))
    import re
    titles = [re.sub("<[^>]+>", "", t) for x in re.findall(r"<c:title>.*?</c:title>", xml) for t in [x]]
    assert any("P/E - S&P 500 P/E" in t.replace("&amp;", "&") for t in titles) and not any("\u2212" in t for t in titles)


@pytest.mark.slow
def test_include_toggle_is_yellow_kept_on_rerun_and_moves_the_averages(built, verified, tmp_path):
    # The user's ask (2026-11-18): flip an outlier off and see the averages, the line and the core-peer median move.
    # Each comp gets a yellow Include? cell (1 by default); a 0 the user typed survives the rebuild, and the averages,
    # the line and the weekly peer median then recalculate without that peer, still matching engine.py.
    _, out1, w, s = built
    ws = openpyxl.load_workbook(out1)["Multiples"]
    rows = {}                                    # the comp sheet is the first block naming each ticker in column A
    for r in range(1, ws.max_row + 1):
        if ws.cell(r, 1).value in ("DXCM", "PODD", "TNDM"):
            rows.setdefault(ws.cell(r, 1).value, r)
    assert ws.cell(min(rows.values()) - 1, 20).value == build.INC_HEAD            # header right above the comps
    for t, r in rows.items():
        c = ws.cell(r, 20)
        assert c.value == 1 and c.fill.fgColor.rgb == build.YELLOW and c.font.color.rgb == "FF0000FF", t
    assert s["line"]["n"] == 1 and s["line"]["reading"] == build.C.SAYS_NOTHING   # one peer with numbers: no reading
    edited = tmp_path / "edited.xlsx"                     # the user's edit, on a test copy (never a live model)
    wb = openpyxl.load_workbook(out1)
    wb["Multiples"].cell(rows["PODD"], 20).value = 0
    wb.save(edited)
    w2 = tmp_path / "work2"
    shutil.copytree(w, w2, ignore=shutil.ignore_patterns("values", "verify", "*.xlsx", "*.png", "layout.json"))
    out2 = w2 / "out2.xlsx"
    s2 = build.build(str(edited), str(w2), "DXCM", str(out2))
    assert s2["left_out"] == ["PODD"]
    assert openpyxl.load_workbook(out2)["Multiples"].cell(rows["PODD"], 20).value == 0
    r = verify.run(str(edited), str(out2), str(w2))
    assert r["failed"] == [] and r["errors"] == [], r
    rec = openpyxl.load_workbook(r["recalculated"], data_only=True)["Multiples"]
    avg = next(i for i in range(1, rec.max_row + 1) if str(rec.cell(i, 1).value).startswith("Average"))
    assert rec.cell(avg, 17).value == pytest.approx(100 / 3.1)       # P/E FY1 average: DXCM alone once PODD is out


def test_peer_median_chart_and_fitted_scatter_are_drawn(built):
    # The two new charts: the subject's P/E beside the core-peer median, and the scatter with its fitted line.
    _, out, _, _ = built
    z = zipfile.ZipFile(out)
    xml = "".join(z.read(n).decode() for n in z.namelist() if n.startswith("xl/charts/chart"))
    assert "P/E vs core-peer median P/E (TTM, GAAP)" in xml
    assert '<c:trendlineType val="linear"/>' in xml


# ---------------------------------------------------------------- phase 2 (2026-11-28): FCF after SBC, which E, 10% flag
SBC_LABEL = "FCF after SBC"


@pytest.fixture(scope="module")
def built_sbc(built, tmp_path_factory):
    """The free path on a model that has MOD's "FCF after SBC" row (model-ratios adds it: FCF - SBC). The reference
    model predates the row, so a test copy gets one (FCF row 373 minus cash-flow SBC row 316), saved by openpyxl:
    a test copy, never a user's model."""
    _, _, w0, _ = built
    w = tmp_path_factory.mktemp("sbc")
    shutil.copytree(w0, w, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("values", "verify", "out.xlsx", "*.png", "layout.json"))
    model = w / "model_sbc.xlsx"
    wb = openpyxl.load_workbook(REFERENCE)
    ws = wb["MOD"]
    ws["B382"] = SBC_LABEL
    for c in range(4, ws.max_column + 1):
        if ws.cell(373, c).value is not None:
            L = openpyxl.utils.get_column_letter(c)
            ws.cell(382, c, f"={L}373-{L}316")
    wb.save(model)
    out = w / "out.xlsx"
    return model, out, w, build.build(str(model), str(w), "DXCM", str(out))


def _cf(out):
    import re
    z = zipfile.ZipFile(out)
    wbx = z.read("xl/workbook.xml").decode()
    rid = re.search(r'<sheet name="Multiples"[^>]*r:id="([^"]+)"', wbx).group(1)
    tgt = re.search(rf'Id="{rid}"[^>]*Target="([^"]+)"', z.read("xl/_rels/workbook.xml.rels").decode()).group(1)
    x = z.read("xl/" + tgt.lstrip("/").replace("xl/", "")).decode()
    return [(m.group(1), m.group(2)) for m in
            re.finditer(r'<conditionalFormatting sqref="([^"]+)">.*?<formula>(.*?)</formula>', x)]


def _col_a(ws, top=80):
    return {ws.cell(i, 1).value: i for i in range(1, top) if ws.cell(i, 1).value}


def test_fcf_yield_reads_fcf_after_sbc_and_flags_10pct(built_sbc):
    # Valuing FCF that adds stock comp back flatters the yield: with the row present, the TTM FCF behind the yield is
    # FCF after SBC, labelled so, and a yield of 10% or more is flagged (cheap, or the market expects FCF to fall).
    _, out, w, summary = built_sbc
    ws, lay, hdr = weekly_header(out, w)
    assert SBC_LABEL in hdr and "FCF" not in hdr
    qh = {c.value: c.column_letter for c in ws[lay["W0"] - 1] if c.value}
    assert "TTM FCF after SBC" in qh and "$382" in ws[f"{qh['TTM FCF after SBC']}{lay['W0']}"].value
    assert not any(SBC_LABEL in x for x in summary["warnings"])
    a = _col_a(ws)
    fy = a["FCF yield"]
    rules = _cf(out)
    assert (f"B{fy}", f"AND(ISNUMBER(B{fy}),B{fy}&gt;=0.1)") in rules
    ffy = a["FCF yield (after SBC)"]                       # the forward table's yield row
    assert any(s.startswith(f"B{ffy}:") and "&gt;=0.1" in f for s, f in rules)
    assert ws[f"A{a['FCF after SBC']}"].value == SBC_LABEL   # forward FCF row says what it is


def test_no_fcf_after_sbc_row_falls_back_with_a_warning_and_no_flag(built):
    _, out, w, summary = built
    assert any(SBC_LABEL in x and "SBC added back" in x for x in summary["warnings"])
    ws, lay, hdr = weekly_header(out, w)
    assert "FCF (SBC added back)" in hdr
    assert "SBC added back" in ws[f"{hdr['FCF (SBC added back)']}{lay['W0'] - 1}"].comment.text
    # a 10% yield on FCF with SBC added back is not cheap: no flag on the weekly yield. (The SEC table's FCF yield is
    # after SBC, so its flag stays.)
    q = _find(openpyxl.load_workbook(out)["Multiples"], "ONE SBC BASIS AND QUALITY")
    sec_yield = f"D{q + 3}:D{q + 5}"                     # the SEC table's FCF yield (after SBC) for the 3 comps
    assert not [s for s, f in _cf(out) if "0.1)" in f and s != sec_yield]


def test_ranges_and_forward_say_which_e(built):
    # A multiple is unreadable without its E: the ranges table has a Basis column (TTM, GAAP here; the reference model's
    # Px Data is GAAP), the forward EPS and P/E rows name the basis, the comp sheet says Street basis. Column A labels
    # other skills match exactly ("P/E", "FCF yield") stay as they were.
    _, out, w, _ = built
    ws = openpyxl.load_workbook(out)["Multiples"]
    a = _col_a(ws)
    hr = a["Metric"]
    heads = {c.value: c.column_letter for c in ws[hr] if c.value}
    assert "Basis" in heads and "P/E" in a and "FCF yield" in a
    basis = {lab: ws[f"{heads['Basis']}{a[lab]}"].value for lab in ("P/E", "GAAP P/E − S&P 500 P/E", "FCF yield")}
    assert basis["P/E"] == "TTM EPS (GAAP)"
    assert basis["GAAP P/E − S&P 500 P/E"].startswith("TTM, GAAP vs GAAP")
    assert "SBC added back" in basis["FCF yield"]
    assert "EPS (GAAP)" in a and "P/E (GAAP)" in a
    comp = [c.value for c in ws[a[next(k for k in a if str(k).startswith("COMPS"))] + 1]]
    assert "EPS FY1 (Street basis)" in comp and "P/E FY1 (Street basis)" in comp


def test_paid_path_basis_is_ntm_and_fcf_fields_stay_as_exported(built_paid):
    _, out, w, _ = built_paid
    ws, lay, hdr = weekly_header(out, w)
    assert "FCF (LTM, as exported)" in hdr and "NTM FCF (as exported)" in hdr
    a = _col_a(ws)
    heads = {c.value: c.column_letter for c in ws[a["Metric"]] if c.value}
    assert ws[f"{heads['Basis']}{a['P/E']}"].value.startswith("NTM")
    assert not [s for s, f in _cf(out) if s.startswith(f"B{a['FCF yield (LTM)']}")]   # an export's FCF is not judged


# ---------------------------------------------------------------- C12 + G4.4: the second table under the comp sheet
def _find(ws, text, col=1):
    return next(r for r in range(1, ws.max_row + 1) if str(ws.cell(r, col).value or "").startswith(text))


def test_quality_table_sits_under_the_line_block_and_left_of_the_charts(built):
    """The charts start at column V beside the comp sheet; the new blocks must not reach them or move the comp sheet."""
    _, out, _, _ = built
    ws = openpyxl.load_workbook(out)["Multiples"]
    line, q, data = _find(ws, "LINE THROUGH THE PEERS"), _find(ws, "ONE SBC BASIS AND QUALITY"), _find(ws, "WEEKLY DATA")
    assert line + 8 < q < data
    assert all(ws.cell(r, c).value is None for r in range(q, data) for c in range(19, 40)), "a cell at column S or right"
    assert "Health Care Equipment (GICS 35101010, as of 2026-11-29)" in ws.cell(q + 1, 1).value


def test_quality_cells_are_formulas_on_typed_sec_inputs_with_source_notes(built):
    _, out, w, _ = built
    lay = json.load(open(w / "layout.json"))
    ws = openpyxl.load_workbook(out)["Multiples"]
    q, i0 = _find(ws, "ONE SBC BASIS AND QUALITY") + 3, _find(ws, "SEC INPUTS") + 2
    rows = {ws.cell(i0 + k, 1).value: i0 + k for k in range(3)}
    assert set(rows) == {"DXCM", "PODD", "TNDM"}
    rev = f"C{rows['PODD']}"
    assert rev in lay["derived"] and ws[rev].value == 1000                  # TTM: the SEC tool's sum, orange
    assert ws[rev].comment and "revenues" in ws[rev].comment.text
    ic = f"O{rows['PODD']}"
    assert str(ws[ic].value).startswith("=") and ic in lay["typed"]       # a sum of printed facts, typed blue
    for c in "BCDEFGHIJK":
        assert f"{c}{q}" in lay["formulas"]


def test_a_comp_without_sec_data_is_na_with_the_reason_and_warned(built):
    _, _, _, summary = built
    tndm = summary["quality"]["na"]["TNDM"]
    assert set(tndm) == {"ev_gp", "pe_gaap", "fcf_yield", "sbc_pct", "gm", "om", "fcf_margin", "fcf_conv", "roic",
                         "roic_tan"}
    assert "no SEC filings found for TNDM" in tndm["roic"]
    assert any(x.startswith("TNDM: no SEC XBRL data") for x in summary["warnings"])


def test_pruned_members_are_listed_with_their_reason(built):
    _, out, _, summary = built
    ws = openpyxl.load_workbook(out)["Multiples"]
    p = _find(ws, "PRUNED FROM THE SUB-INDUSTRY")
    assert [ws.cell(p + 2, c).value for c in (1, 2, 3)] == ["SYK", "Stryker", "orthopaedic capital equipment, hospital buyers"]
    assert summary["gics"]["code"] == "35101010" and summary["pruned"][0]["ticker"] == "SYK"


@pytest.mark.slow
def test_quality_table_recalculates_to_quality_py(built, verified):
    """verify.py checks every expected cell; this names the new ones so a regression points here."""
    _, out, w, summary = built
    assert verified["ok"], verified["failed"][:5]
    lay = json.load(open(w / "layout.json"))
    ws = openpyxl.load_workbook(verified["recalculated"], data_only=True)["Multiples"]
    q = _find(ws, "ONE SBC BASIS AND QUALITY") + 3
    podd = next(q + k for k in range(3) if ws.cell(q + k, 1).value == "PODD")
    assert ws[f"F{podd}"].value == pytest.approx(0.6)               # gross margin 600 / 1000
    assert ws[f"C{podd}"].value == pytest.approx(100.0 / 2.5)       # P/E TTM (GAAP): comp price 100 / EPS 2.5
    rank = ws.cell(_find(ws, "DXCM's rank"), 6).value
    assert rank == summary["quality"]["ranks"]["gm"] == "1 of 2"     # DXCM and PODD tie on 60%: TNDM has no number


def test_a_core_peer_without_sec_data_stops_the_build_with_the_reason(built, tmp_path):
    """fetch_xbrl.py records a failed SEC pull as files.<T>.xbrl_error and drops files.<T>.xbrl. A core peer's weekly
    P/E history needs that file, so the build must stop naming the peer, the reason and the fix (not a bare KeyError,
    and not a peer quietly dropped from the core-peer median)."""
    model, _, w, _ = built
    cfg = json.load(open(w / "comps.json"))
    cfg["files"]["ABT"] = {"prices": cfg["files"]["ABT"]["prices"], "xbrl_error": "the SEC tool timed out"}
    with pytest.raises(SystemExit) as e:
        build.load_rows(str(model), str(w), cfg, "free", "DXCM", str(w / "values" / "model.xlsx"))
    msg = str(e.value)
    assert "ABT" in msg and "the SEC tool timed out" in msg and "core" in msg


def test_sec_files_are_found_whatever_the_ticker_spelling_in_comps_json():
    """fetch_xbrl.py keys files.<T> by the comps.json spelling; the comp sheet's rows carry Yahoo's upper-case ticker.
    A lower-case comps.json entry must still find its SEC file, not show n/a for a company whose data is on disk."""
    import qualsheet as QS
    xb = os.path.join(FIX, "xbrl_small.json")
    q = QS.rows_for({"files": {"podd": {"xbrl": xb}}}, [{"ticker": "PODD", "price": 100.0, "mcap": 4e10, "ev": 3.9e10}])
    assert q["PODD"]["inp"]["revenue"] == 1000


def test_pruned_names_match_across_ticker_spellings(tmp_path):
    """The GICS member list spells share classes with a dot (BRK.B); comps.json may use Yahoo's dash (BRK-B)."""
    import qualsheet as QS
    from xlsx import Package, Styles
    w = build.W(Styles(Package(REFERENCE).text("xl/styles.xml")))
    rows = [{"ticker": "DXCM", "price": None}]
    cfg = {"files": {}, "pruned": [{"ticker": "BRK-B", "why": "a conglomerate"}]}
    lay = QS.layout(40, 1, 1)
    QS.write(w, {}, lay, rows, QS.rows_for(cfg, rows), cfg,
             {"members": [{"ticker": "BRK.B", "security": "Berkshire Hathaway"}]}, "DXCM", 38, 38, {},
             {"x": build.X, "pct": build.PCT, "money": build.MONEY, "rawm": build.RAWM, "blue": build.BLUE,
              "orange": build.ORANGE},
             lambda *a: None)
    assert w.sh.cells[(lay["p0"], 2)][1] == "Berkshire Hathaway"


def test_mod_roic_reads_the_model_ratios_label(tmp_path):
    """/model-ratios writes "ROIC asset (Invested Cap Avg) TTM"; only the hand-built reference model says
    "ROICasset TTM". The subject's ROIC cross-check must find either (model-price-history's patterns)."""
    import qualsheet as QS
    from modmap import ModMap
    mm = ModMap(REFERENCE)
    row, col = mm.keys["ROIC, ROE, ROA | ROICasset TTM"], mm.labels["2024"]
    wb = openpyxl.load_workbook(REFERENCE)                 # a test copy, saved by openpyxl: never a user's model
    wb["MOD"][f"B{row}"] = "ROIC asset (Invested Cap Avg) TTM"
    wb["MOD"][f"{col}{row}"] = 0.123
    p = tmp_path / "ratios_label.xlsx"
    wb.save(p)
    assert QS.mod_roic(str(p), 2024) == (0.123, None)


def test_mod_roic_warns_when_the_fiscal_year_column_is_missing():
    """A fiscal year MOD has no column for (a non-December year labelled differently, say) must be said, not dropped."""
    import qualsheet as QS
    v, warn = QS.mod_roic(REFERENCE, 1990)
    assert v is None and "FY1990" in warn and "MOD" in warn


def test_quality_blocks_leave_the_comp_sheet_and_charts_unchanged(built, tmp_path):
    """Spec §8: the new blocks sit under the line block; everything above them in columns A-U (the comp sheet, the
    ranges and forward tables, the line block) and every chart is the same as a build without them."""
    import qualsheet as QS
    _, out1, w0, _ = built
    w = tmp_path / "w"
    shutil.copytree(w0, w, ignore=shutil.ignore_patterns("verify", "out.xlsx", "*.png", "layout.json"))
    model, out2 = w / "model.xlsx", w / "out_no_quality.xlsx"
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(build.lo, "recalc", lambda m, v: str(w0 / "values" / "model.xlsx"))     # no LibreOffice run
        mp.setattr(QS, "write", lambda *a, **k: {"na": {}, "medians": {}, "ranks": {}})
        build.build(str(model), str(w), "DXCM", str(out2))
    a, b = openpyxl.load_workbook(out1)["Multiples"], openpyxl.load_workbook(out2)["Multiples"]
    top = _find(a, "ONE SBC BASIS AND QUALITY")
    val = lambda c: c.value.text if isinstance(c.value, openpyxl.worksheet.formula.ArrayFormula) else c.value
    for r in range(1, top):
        for c in range(1, 22):
            assert val(a.cell(r, c)) == val(b.cell(r, c)), a.cell(r, c).coordinate
    za, zb = zipfile.ZipFile(out1), zipfile.ZipFile(out2)
    charts = sorted(n for n in za.namelist() if n.startswith("xl/charts/chart"))
    assert charts and charts == sorted(n for n in zb.namelist() if n.startswith("xl/charts/chart"))
    assert all(za.read(n) == zb.read(n) for n in charts)


def test_ttm_end_is_a_blue_typed_fact_with_its_source(built):
    _, out, w, _ = built
    lay = json.load(open(w / "layout.json"))
    ws = openpyxl.load_workbook(out)["Multiples"]
    i0 = _find(ws, "SEC INPUTS") + 2
    podd = next(i0 + k for k in range(3) if ws.cell(i0 + k, 1).value == "PODD")
    ref = f"B{podd}"
    assert ref in lay["typed"] and ws[ref].font.color.rgb == "FF0000FF"
    assert "endDate" in ws[ref].comment.text


def test_paid_path_tolerates_sec_only_files_entries(built_paid, tmp_path):
    """fetch_xbrl.py runs on both paths and adds files.<T> = {xbrl} or {xbrl_error} for the subject and every comp.
    The paid path reads exports only for the subject and the core peers; a comp's SEC-only entry must not break it,
    and the basis line names only the exports."""
    _, _, w0, _ = built_paid
    w = tmp_path / "w"
    shutil.copytree(w0, w, ignore=shutil.ignore_patterns("verify", "out.xlsx", "*.png", "layout.json"))
    cfg = json.load(open(w / "comps.json"))
    xb = os.path.join(FIX, "xbrl_small.json")
    cfg["files"]["DXCM"]["xbrl"] = xb
    cfg["files"]["PODD"] = {"xbrl": xb}
    cfg["files"]["TNDM"] = {"xbrl_error": "no SEC filings found for TNDM"}
    json.dump(cfg, open(w / "comps.json", "w"))
    out = w / "out.xlsx"
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(build.lo, "recalc", lambda m, v: str(w0 / "values" / "model.xlsx"))     # no LibreOffice run
        build.build(str(w / "model.xlsx"), str(w), "DXCM", str(out))
    a2 = openpyxl.load_workbook(out)["Multiples"]["A2"].value
    assert a2 == "NTM consensus multiples from abt_export.csv, dxcm_export.csv"


def test_a_paid_core_peer_without_an_export_stops_with_its_name(built_paid, tmp_path):
    model, _, w, _ = built_paid
    cfg = json.load(open(w / "comps.json"))
    cfg["files"]["ABT"] = {"xbrl": os.path.join(FIX, "xbrl_small.json")}          # SEC data, no export
    with pytest.raises(SystemExit) as e:
        build.load_rows(str(model), str(w), cfg, "paid", "DXCM", str(w / "values" / "model.xlsx"))
    assert "ABT" in str(e.value) and "export" in str(e.value)


def test_a_free_core_peer_without_prices_stops_with_its_name(built):
    """fetch_xbrl.py can leave a core peer with SEC data but no price file (Step 3's fetch failed or was skipped)."""
    model, _, w, _ = built
    cfg = json.load(open(w / "comps.json"))
    cfg["files"]["ABT"] = {"xbrl": cfg["files"]["ABT"]["xbrl"]}
    with pytest.raises(SystemExit) as e:
        build.load_rows(str(model), str(w), cfg, "free", "DXCM", str(w / "values" / "model.xlsx"))
    assert "ABT" in str(e.value) and "price" in str(e.value)


def test_summary_carries_street_pe_fy0_gaap_pe_ttm_and_sbc_pct_per_comp(built):
    """Step 8 reports, per peer, the Street-basis P/E FY0 beside P/E TTM (GAAP) and SBC % of revenue (R-110: where
    the Street basis flatters). The summary must carry all three; n/a is None, never a guess."""
    _, _, _, s = built
    podd = next(c for c in s["comps"] if c["ticker"] == "PODD")
    assert podd["pe0"] == pytest.approx(100.0 / 2.7)                     # comp sheet: price 100 / Street EPS FY0 2.7
    peers = s["quality"]["peers"]
    assert set(peers) == {"DXCM", "PODD", "TNDM"}
    assert peers["PODD"]["pe_gaap"] == pytest.approx(100.0 / 2.5)       # SEC TTM diluted EPS 2.5
    assert peers["PODD"]["sbc_pct"] == pytest.approx(40 / 1000)          # SEC TTM SBC 40 / revenue 1000
    assert peers["TNDM"] == {"pe_gaap": None, "sbc_pct": None}           # no SEC data


def test_sec_ttm_inputs_are_orange_derived_and_fy_inputs_blue(built):
    """House rule: orange = not a reported number, its note starting "derived, not printed:". The SEC tool's TTM
    figures (and its TTM EPS) are its own arithmetic; the fiscal-year figures are printed in the 10-K."""
    _, out, w, _ = built
    lay = json.load(open(w / "layout.json"))
    ws = openpyxl.load_workbook(out)["Multiples"]
    i0 = _find(ws, "SEC INPUTS") + 2
    podd = next(i0 + k for k in range(3) if ws.cell(i0 + k, 1).value == "PODD")
    for c in "CDEFGHIJ":                               # revenue .. SBC, TTM
        ref = f"{c}{podd}"
        assert ws[ref].font.color.rgb == build.ORANGE and ref in lay["derived"] and ref not in lay["typed"], ref
        assert ws[ref].comment.text.startswith("derived, not printed:"), ref
    assert "net income ÷ diluted average shares" in ws[f"G{podd}"].comment.text      # EPS
    for c in "LMNOPQR":                                # FY operating income .. tangible IC prior FY end
        ref = f"{c}{podd}"
        assert ws[ref].font.color.rgb == "FF0000FF" and ref in lay["typed"], ref


def test_mod_avg_ic_reads_the_model_ratios_row(tmp_path):
    """The ROIC cross-check must say whether a gap is in invested capital or NOPAT (2026-11-29: SFM's 10.9% vs 16.8%
    took a hand dig to place in invested capital). MOD's row is /model-ratios' "Invested Cap Avg (asset based)"."""
    import qualsheet as QS
    from modmap import ModMap
    mm = ModMap(REFERENCE)
    row, col = mm.keys["ROIC, ROE, ROA | ROICasset TTM"], mm.labels["2024"]
    wb = openpyxl.load_workbook(REFERENCE)                 # a test copy, saved by openpyxl: never a user's model
    wb["MOD"][f"B{row + 1}"] = "Invested Cap Avg (asset based)"
    wb["MOD"][f"{col}{row + 1}"] = 3109.017
    p = tmp_path / "ic.xlsx"
    wb.save(p)
    assert QS.mod_avg_ic(str(p), 2024) == 3109.017
    assert QS.mod_avg_ic(REFERENCE, 1990) is None


def test_a_roic_gap_with_mod_says_whether_invested_capital_or_nopat_is_behind_it():
    import qualsheet as QS
    from xlsx import Package, Styles
    xb = os.path.join(FIX, "xbrl_small.json")
    rows = [{"ticker": "DXCM", "price": 100.0, "mcap": 4e10, "ev": 3.9e10}]
    cfg = {"files": {"DXCM": {"xbrl": xb}}}
    qual = QS.rows_for(cfg, rows)
    sec_ic = (qual["DXCM"]["inp"]["ic_end"] + qual["DXCM"]["inp"]["ic_start"]) / 2      # 830 raw dollars
    fmt = {"x": build.X, "pct": build.PCT, "money": build.MONEY, "rawm": build.RAWM, "blue": build.BLUE,
           "orange": build.ORANGE}

    def note(mod_ic_m):
        w, notes = build.W(Styles(Package(REFERENCE).text("xl/styles.xml"))), {}
        lay = QS.layout(40, 1, 0)
        QS.write(w, notes, lay, rows, qual, cfg, None, "DXCM", 38, 38, {}, fmt, lambda *a: None, 0.5, mod_ic_m)
        return notes[f"{QS.QCOL['roic']}{lay['q0']}"]
    assert "MOD: 50.0%" in note(sec_ic * 2 / 1e6) and "the gap is in invested capital" in note(sec_ic * 2 / 1e6)
    assert "the gap is in NOPAT" in note(sec_ic / 1e6)
