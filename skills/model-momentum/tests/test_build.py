"""The Momentum tab on a fixture model (openpyxl-made, never a user's): the user's workbook changes only by the new
tab (house rule: every other part byte-identical), the short-side cells model-short links to hold the verdict, the
user's decoupling answer survives a rerun, and no model means no workbook at all. Fast tests read the XML; one slow
test recalculates in LibreOffice and checks every formula lands on the value compute.py worked out."""
import json
import os
import re
import shutil
import sys
import zipfile

import openpyxl
import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "fixtures"))
import make_fixture  # noqa: E402

import build  # noqa: E402
import layout  # noqa: E402
import momentum  # noqa: E402
from conftest import fake_node  # noqa: E402
import verify  # noqa: E402
from tabkit import changed_parts  # noqa: E402
from xlsx import Package  # noqa: E402


@pytest.fixture(scope="session")
def fixture_model(tmp_path_factory):
    return make_fixture.build(str(tmp_path_factory.mktemp("fx") / "AAA_model.xlsx"))


@pytest.fixture(scope="session")
def built(fixture, fixture_model, tmp_path_factory):
    """One build of the fixture: (model, out, report, work, node calls)."""
    work = str(tmp_path_factory.mktemp("work"))
    out = os.path.join(work, "out.xlsx")
    calls = []
    rep = build.build(fixture_model, work, "AAA", out, str(tmp_path_factory.mktemp("rd")), run=fake_node(fixture, calls))
    return fixture_model, out, rep, work, calls


def sheet_xml(path, tab="Momentum"):
    pkg = Package(path)
    part = {s[0]: s for s in pkg.sheets()}[tab][3]
    return pkg.text(part)


def test_the_tab_is_added_last_and_nothing_else_in_the_workbook_changes(built):
    model, out, rep, _, _ = built
    names = [s[0] for s in Package(out).sheets()]
    assert names == ["MOD", "Short Check", "Momentum"]
    assert changed_parts(model, out, verify.tab_parts(out)) == []
    a, b = zipfile.ZipFile(model), zipfile.ZipFile(out)
    for n in a.namelist():
        if n.startswith("xl/worksheets/") or n.startswith("docProps/"):
            assert a.read(n) == b.read(n), f"{n} changed: only the Momentum tab's own parts may"


def test_the_short_side_cells_hold_the_verdict_model_short_reads(built):
    _, out, rep, work, _ = built
    lay = json.load(open(os.path.join(work, "layout.json")))
    E, K = lay["expected"], lay["kinds"]
    C = layout.SHORT_CELLS
    assert rep["quadrant"] == "confirmed", "the conftest group is built to be in favor with estimates rising"
    assert E[C["quadrant"]] == "confirmed" and K[C["quadrant"]] == "formula", "the quadrant is a formula: the rule shows"
    assert E[C["short"]] == "confirmed" and K[C["short"]] == "formula"
    assert E[C["rolling_over"]] == "no"
    ws = openpyxl.load_workbook(out, read_only=True)["Momentum"]
    assert ws[C["level"]].value == "sub industry"
    assert ws[C["as_of"]].value == "2026-11-27"
    assert ws["A6"].value == "Quadrant" and ws["A10"].value.startswith("Overlay, short side")


def test_the_short_check_flag_is_on_the_tab(built):
    """Short Check calls it a filler short in a confirmed neighborhood: the tab must say so (R-056) and name the rerun."""
    _, out, rep, _, _ = built
    assert any("Rerun /model-short" in f for f in rep["flags"])
    ws = openpyxl.load_workbook(out, read_only=True)["Momentum"]
    texts = [c for row in ws.iter_rows(values_only=True) for c in row if isinstance(c, str)]
    assert any("Rerun /model-short" in t for t in texts)


def test_every_number_on_the_visible_bands_is_a_formula(built):
    """Spec 4.3: a reader sees where each number came from. Typed numbers live only in the hidden block (Z onward)
    and in History (earlier runs' records)."""
    _, _, _, work, _ = built
    lay = json.load(open(os.path.join(work, "layout.json")))
    hist = int(re.sub(r"\D", "", lay["refs"]["history_end"])) - len(json.load(open(os.path.join(work, "history.json.next"))))
    typed_numbers = [ref for ref, k in lay["kinds"].items() if k == "typed" and ref in lay["expected"]
                     and re.match(r"[A-H]\d+$", ref) and int(re.sub(r"\D", "", ref)) <= hist]
    assert typed_numbers == []


def test_the_data_block_and_chart_series_are_hidden_and_three_charts_drawn(built):
    _, out, _, _, _ = built
    x = sheet_xml(out)
    for c in (26, 27, 39, 44):
        assert f'<col min="{c}" max="{c}" width="0" customWidth="1" hidden="1"/>' in x
    z = zipfile.ZipFile(out)
    assert len([n for n in z.namelist() if n.startswith("xl/charts/chart")]) == 3


def test_the_universe_is_read_through_the_layer_and_ranked_from_one_lookup(built):
    *_, calls = built
    lookups = [c for c in calls if c[:2] == ("gics-cli.mjs", "lookup")]
    assert len(lookups) == 2, "one lookup for the stock, one for every universe member"
    assert "G4" not in lookups[1], "an earlier extra is not a universe member"
    assert ("universe-cli.mjs", "read", "--no-prices") in calls


def test_a_rerun_keeps_the_typed_box_and_appends_one_history_row(built, fixture, tmp_path):
    _, out, _, work, _ = built
    model = str(tmp_path / "AAA_model.xlsx")
    wb = openpyxl.load_workbook(out)                    # a scratch copy, never a user's file
    ws = wb["Momentum"]
    row = next(r for r in range(1, ws.max_row + 1) if ws[f"A{r}"].value == layout.DECOUPLE[0])
    ws[f"B{row}"] = "FDA decision on the new sensor"
    wb.save(model)
    w2 = str(tmp_path / "work")
    shutil.copytree(work, w2)
    hist = json.load(open(os.path.join(w2, "history.json.next")))
    hist[0]["as_of"] = "2026-10-30"                    # the last run was a month ago
    json.dump(hist, open(os.path.join(w2, "history.json"), "w"))
    out2 = os.path.join(w2, "out2.xlsx")
    rep = build.build(model, w2, "AAA", out2, str(tmp_path / "rd"), run=fake_node(fixture))
    assert rep["users_kept"] == [layout.DECOUPLE[0]]
    ws2 = openpyxl.load_workbook(out2)["Momentum"]       # found by label: the flags above it may differ by a row
    row2 = next(r for r in range(1, ws2.max_row + 1) if ws2[f"A{r}"].value == layout.DECOUPLE[0])
    assert ws2[f"B{row2}"].value == "FDA decision on the new sensor"
    assert rep["history_rows"] == 2
    assert [s[0] for s in Package(out2).sheets()].count("Momentum") == 1


def test_no_model_writes_the_result_and_no_workbook(fixture, tmp_path):
    work = str(tmp_path / "w")
    rep = build.build(None, work, "AAA", None, str(tmp_path / "rd"), run=fake_node(fixture))
    assert rep["tab"] is None and rep["stage"] == "no model"
    assert sorted(os.listdir(work)) == ["history.json", "momentum.json"]
    m = json.load(open(os.path.join(work, "momentum.json")))
    assert m["quadrant"]["quadrant"] == "confirmed" and "per" not in m["group"]["revisions"]


def test_build_reads_no_snapshot_folder_and_no_wikipedia():
    src = open(os.path.join(HERE, "..", "scripts", "build.py")).read()
    assert not re.search(r"(?<!\w)_universe", src), "the snapshot folder is lib/marketdata's to read"
    assert "wikipedia" not in src.lower()


@pytest.fixture(scope="session")
def recalculated(built):
    import verify
    model, out, _, work, _ = built
    return verify.run(model, out, work)


@pytest.mark.slow
def test_recalculated_tab_matches_compute_and_has_no_errors(recalculated):
    r = recalculated
    assert r["failed"] == [] and r["errors"] == [] and r["changed_parts"] == [], r
    assert r["checked"] > 50
    assert not str(r["png"]).startswith("not rendered"), r["png"]


def variant(fixture, **rows):
    snap, cls, grp, codes = fixture
    return {**snap, "rows": {**snap["rows"], **rows}}, cls, grp, codes


def no_model(fx, tmp_path, **kw):
    return build.build(None, str(tmp_path / "w"), "AAA", None, str(tmp_path / "rd"), run=fake_node(fx, **kw))


def test_the_charts_draw_series_from_hidden_columns(built):
    """I5: the chart series sit in hidden columns; with plotVisOnly 1 Excel draws every chart blank."""
    _, out, _, _, _ = built
    z = zipfile.ZipFile(out)
    xs = [z.read(n).decode() for n in z.namelist() if n.startswith("xl/charts/chart")]
    assert xs and all('<c:plotVisOnly val="0"/>' in x for x in xs)


def test_momentum_json_waits_for_the_copy_over(built, tmp_path):
    """M1: model-short and write-pitch read momentum.json; a build that fails verify must not change what they read,
    so the build writes .next and copyover promotes it with the history."""
    import copyover
    model, out, rep, work, _ = built
    assert os.path.exists(os.path.join(work, "momentum.json.next"))
    assert not os.path.exists(os.path.join(work, "momentum.json"))
    assert rep["momentum_json"] == os.path.join(work, "momentum.json")
    w2, m2 = str(tmp_path / "w"), str(tmp_path / "AAA_model.xlsx")
    shutil.copytree(work, w2)
    shutil.copyfile(model, m2)
    copyover.run(m2, out, copyover.sha256(m2), w2)
    assert sorted(f for f in os.listdir(w2) if f.endswith("json") or f.endswith(".next")) == [
        "history.json", "layout.json", "momentum.json"]


def test_every_data_block_value_has_its_source_note_even_n_a(fixture, tmp_path):
    """M8: an n/a is the snapshot's answer too; no number-or-n/a cell may lack a source note."""
    fx = variant(fixture, G1={**fixture[0]["rows"]["G1"], "prices": None})
    model = make_fixture.build(str(tmp_path / "AAA_model.xlsx"))
    work = str(tmp_path / "w")
    build.build(model, work, "AAA", os.path.join(work, "out.xlsx"), str(tmp_path / "rd"), run=fake_node(fx))
    lay = json.load(open(os.path.join(work, "layout.json")))
    ws = openpyxl.load_workbook(os.path.join(work, "out.xlsx"), read_only=True)["Momentum"]
    vals = {f"AA{r}": row[0] for r, row in enumerate(ws.iter_rows(min_col=27, max_col=27, values_only=True), 1)
            if r > 1 and row[0] is not None}
    assert "n/a" in vals.values(), "the fixture needs an n/a (G1 has no prices)"
    assert [ref for ref in vals if ref not in lay["notes"]] == []


def test_members_without_prices_are_counted_and_a_thin_priced_group_steps_up(fixture, tmp_path):
    """I2: three of the four priced sub-industry members lost their prices: two priced neighbours is noise, so the
    group is chosen again one level up and says why; the no-price members are counted, never silently dropped."""
    rows = {t: {**fixture[0]["rows"][t], "prices": None} for t in ("G0", "G1", "G2")}
    rep = no_model(variant(fixture, **rows), tmp_path, extras={"G4": {"problems": ["G4: no EPS trend (none)"]}})
    assert rep["level"] == "industry"
    assert any("without prices" in w for w in rep["why"])
    assert rep["left_out"]["prices"] == 3
    assert any("no prices" in w and "G0, G1, G2" in w for w in rep["warnings"])
    assert rep["extras_problems"] == {"G4": ["G4: no EPS trend (none)"]}
    assert any(w.startswith("Extra G4:") for w in rep["warnings"])


def test_a_rejected_refresh_and_the_stale_reason_are_said(fixture, tmp_path):
    """I3: a rejected refresh exits 0 with refreshed false and keeps the older snapshot; a newer rejected run sets
    stale_reason even on a young snapshot. Both reach the user."""
    snap = {**fixture[0], "stale_reason": "the 2026-11-28 snapshot was rejected (gate), so the 2026-11-27 one is "
                                          "served", "rejected": [{"day": "2026-11-28", "reasons": ["gate"]}]}
    rep = no_model((snap, *fixture[1:]), tmp_path, status={"as_of": "2026-11-27", "stale": True},
                   refresh={"refreshed": False, "as_of": "2026-11-27", "rejected": ["84% with an EPS trend"]})
    assert rep["snapshot"]["refreshed"] is False
    assert rep["snapshot"]["stale_reason"].startswith("the 2026-11-28 snapshot was rejected")
    assert any("2026-11-28 snapshot was rejected" in w for w in rep["warnings"])
    assert any("did not replace" in w and "84% with an EPS trend" in w for w in rep["warnings"])


def test_one_year_estimates_and_other_currencies_are_warned_with_their_tickers(fixture, tmp_path):
    """M5 / M6: a one-year NTM and a non-USD row change what the group numbers mean; the user hears which names."""
    g0, g1 = fixture[0]["rows"]["G0"], fixture[0]["rows"]["G1"]
    rows = {"G0": {**g0, "estimates": {"fy1": g0["estimates"]["fy1"], "fy2": None}},
            "G1": {**g1, "valuation": {**g1["valuation"], "currency": "CAD"}}}
    rep = no_model(variant(fixture, **rows), tmp_path)
    assert any("one fiscal year" in w and w.endswith("G0.") for w in rep["warnings"])
    assert any("not in USD" in w and "G1" in w for w in rep["warnings"])


def test_share_classes_fold_into_one_company_and_the_stocks_twin_leaves_its_basket(fixture, tmp_path):
    """C1: G3 is the stock's other class (its own basket would explain it perfectly); G0 / G1 are one company."""
    sec = {"AAA": "Ay Corp (Class A)", "G3": "Ay Corp (Class B)", "G0": "Gee Inc. (Class A)",
           "G1": "Gee Inc. (Class C)"}
    rep = no_model(fixture, tmp_path, security=sec)
    m = json.load(open(os.path.join(str(tmp_path / "w"), "momentum.json")))
    tickers = [n["ticker"] for n in m["neighbors"]]
    assert "G3" not in tickers and "G1" not in tickers and "G0" in tickers
    assert "G3 dropped: AAA's own other share class, not a neighbour" in rep["folds"]
    assert "G1 folded into G0: one company, counted once" in rep["folds"]
    assert not any("G3" in f and "ranks" in f for f in rep["folds"]), "the stock's own company is not a rank fold"
    assert any(w.startswith("Share classes:") for w in rep["warnings"])


def test_the_ranks_read_13_months_and_only_the_stock_its_group_and_the_trade_wind_read_ten_years(fixture, tmp_path):
    """A 10-year read of all 1,500 members is about 100 MB of JSON; the ranks need only 13 months (the 12-1 window
    plus slack). So every member is read with --since (the snapshot date minus 400 days), and only the stock, its
    group, the trade wind and their folded twins in full (beta / R² over 104 weeks, rolling R² over 5 years, the
    10-year charts, the group's P/E 90 days ago). G2 (O0-O2) sits in another industry group here, so it is ranked
    but in no 10-year view. The trimmed read must change no number: the result equals a build where every read is
    full."""
    snap, cls, grp, codes = fixture
    codes = {**codes, **{t: {**codes[t], "industry": "I2", "industry_group": "IG2"} for t in ("O0", "O1", "O2")}}
    fx = (snap, cls, grp, codes)
    calls = []
    R, facts, _ = build.gather("AAA", fake_node(fx, calls), str(tmp_path / "rd"), None, [])
    reads = [c[2:] for c in calls if c[:2] == ("universe-cli.mjs", "read")]
    assert ("--since", "2025-10-23") in reads, "every member, 13 months: as_of 2026-11-27 minus 400 days"
    full = [r for r in reads if "--since" not in r and "--no-prices" not in r]
    assert full, "the stock and its group still need their 10-year series"
    ten_year = {t for r in full for t in r}
    assert ten_year <= {"AAA", "G0", "G1", "G2", "G3", "G4", "O3", "O4"}, ten_year
    assert {"AAA", "G0", "O3"} <= ten_year, "the stock, its group and its trade wind (O3 / O4 share IG1)"

    def full_reads(script, *args, timeout=None):              # the same build with every read in full
        if os.path.basename(script) == "universe-cli.mjs" and args[:2] == ("read", "--since"):
            args = ("read", *args[3:])
        return fake_node(fx)(script, *args, timeout=timeout)
    R2, facts2, _ = build.gather("AAA", full_reads, str(tmp_path / "rd"), None, [])
    assert R["ranks"]["of"] == 2, "G1 and G2 ranked (G3 has 2 members, too few)"
    for k in ("ranks", "group", "trade_wind", "stock", "quadrant", "fall15", "rolling_r2", "neighbors"):
        assert R[k] == R2[k], k
    assert len(R["rolling_r2"]["weeks"]) == 5 * 52, "five years of rolling R², not 13 months"
    assert facts["series"] == facts2["series"], "the 10-year charts"


def test_the_universe_snapshot_changing_between_the_member_list_and_the_ranks_read_stops_the_run(fixture, tmp_path):
    """The member set comes from the first read and the ranks from the second: a monthly refresh landing between
    them would pair one snapshot's members with another's prices, so the run stops and says to rerun."""
    inner = fake_node(fixture)

    def run(script, *args, timeout=None):
        rc, out, err = inner(script, *args, timeout=timeout)
        if os.path.basename(script) == "universe-cli.mjs" and "--no-prices" in args:
            out = {**out, "as_of": "2026-11-20"}   # the member list read; the ranks and full reads agree with each other
        return rc, out, err
    with pytest.raises(SystemExit, match="snapshot changed during the run"):
        build.gather("AAA", run, str(tmp_path / "rd"), None, [])


@pytest.mark.parametrize("holidays", [False, True])
def test_every_ranked_members_trimmed_series_reaches_back_to_the_12_1_window_start(fixture, tmp_path, holidays):
    """RANK_DAYS is calendar days but the 12-1 window is trading days: if the ranks' read is too short, a member's
    series starts after the window's first day and its 12-1 return silently goes missing. Checked directly on what
    the --since read returns, on a calendar with market holidays (about ten weekdays a year closed, as in life)."""
    snap, cls, grp, codes = fixture
    if holidays:
        dates = snap["benchmark_prices"]["dates"]
        shut = {d for d in dates if (int(d[5:7]), int(d[8:])) in {(1, 1), (1, 19), (2, 16), (4, 3), (5, 25), (7, 3),
                                                                  (9, 7), (11, 26), (12, 25)}}
        keep = [i for i, d in enumerate(dates) if d not in shut]
        assert shut

        def drop(s):
            return s and {k: [v[i] for i in keep] for k, v in s.items()}
        snap = {**snap, "benchmark_prices": drop(snap["benchmark_prices"]),
                "rows": {t: {**r, "prices": drop(r["prices"])} for t, r in snap["rows"].items()}}
    fx = (snap, cls, grp, codes)
    inner, seen = fake_node(fx), []

    def run(script, *args, timeout=None):
        rc, out, err = inner(script, *args, timeout=timeout)
        if os.path.basename(script) == "universe-cli.mjs" and "--since" in args:
            seen.append(out)
        return rc, out, err
    build.gather("AAA", run, str(tmp_path / "rd"), None, [])
    start = momentum.windows(snap["benchmark_prices"]["dates"])["m12_1"][0]
    assert len(seen) == 1
    ranked = [t for t, r in seen[0]["rows"].items() if r and r.get("prices")]
    assert len(ranked) >= 8
    for t in ranked:
        assert seen[0]["rows"][t]["prices"]["dates"][0] <= start, (t, start)
