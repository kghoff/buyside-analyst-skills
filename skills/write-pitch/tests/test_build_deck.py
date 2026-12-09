"""build_deck.py: the long and core decks from the plan, the template and the recalculated values copy.
Fast (no LibreOffice): the decks are read back with python-pptx."""
import copy
import json
import pathlib
import subprocess
import sys

import openpyxl
import pytest
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from conftest import FIX

SK = pathlib.Path(__file__).resolve().parents[1]
BASE = json.loads((FIX / "plan_example.json").read_text())


def run(tmp, values, plan=BASE, *extra):
    f = tmp / "p.json"
    f.write_text(json.dumps(plan))
    r = subprocess.run([sys.executable, str(SK / "scripts" / "build_deck.py"), "--plan", str(f),
                        "--template", str(SK / "assets" / "pitch_template.pptx"), "--values", str(values),
                        "--research", str(FIX / "research"), "--tabs", str(FIX / "tabs"),
                        "--out-long", str(tmp / "long.pptx"), "--out-core", str(tmp / "core.pptx"), *extra],
                       check=True, capture_output=True, text=True)
    return Presentation(tmp / "long.pptx"), Presentation(tmp / "core.pptx"), r.stdout


def build(tmp, model_values, plan=BASE, *extra):
    long, core, _ = run(tmp, model_values, plan, *extra)
    return long, core


def of_type(prs, plan, t):
    return list(prs.slides)[[s["type"] for s in plan["slides"]].index(t)]


def tables(slide):
    return [sh.table for sh in slide.shapes if sh.has_table]


def cells(slide):
    return [c.text for t in tables(slide) for row in t.rows for c in row.cells]


def charts(slide):
    return [sh.chart for sh in slide.shapes if sh.has_chart]


def face_text(slide):
    out = [sh.text_frame.text for sh in slide.shapes if sh.has_text_frame]
    return "\n".join(out + cells(slide))


def with_pictures():
    """The example plan with a tab picture on every text_chart slide (the base plan has none: those fall back)."""
    p = copy.deepcopy(BASE)
    for s in p["slides"]:
        if s["type"] == "text_chart":
            s["image"] = {"png": "Filings_Charts_p1_r1c1.png"}
    return p


@pytest.fixture(scope="module")
def decks(tmp_path_factory, model_values):
    """One build of the example plan (with pictures and an UNVERIFIED list), shared by the read-only tests."""
    tmp = tmp_path_factory.mktemp("deck")
    unv = tmp / "unverified.json"
    unv.write_text(json.dumps([{"key": "eps_27_street", "rule": "A1", "problem": "eps_27_street 3.05 is not SUM!K12"},
                               {"quote": "q1", "rule": "A4", "problem": "q1 is not on line 214"},
                               {"key": "buy_price", "rule": "A3", "problem": "buy_price calc is off"}]))
    long, core, out = run(tmp, model_values, with_pictures(), "--unverified", str(unv))
    return long, core, out


def test_counts_and_core_subset(tmp_path, model_values):
    long, core = build(tmp_path, model_values)
    # the long deck adds one code-built slide at the end (the pre-mortem from stress_test); the core stays at ten
    assert len(long.slides) == len(BASE["slides"]) + 1 and len(core.slides) == 10
    t = lambda s: s.shapes.title.text if s.shapes.title else ""  # noqa: E731
    assert [t(s) for s in core.slides] == [t(s) for s in list(long.slides)[:10]]


def test_notes_on_every_slide_and_no_raw_placeholders(tmp_path, model_values):
    long, _ = build(tmp_path, model_values)
    for s in long.slides:
        assert s.has_notes_slide and s.notes_slide.notes_text_frame.text.strip()
        for sh in s.shapes:
            if sh.has_text_frame:
                assert "{" not in sh.text_frame.text


def test_each_slide_uses_the_layout_named_after_its_type(decks):
    # the user may restyle the template; the builder finds layouts by name, so the name must carry the type
    long, _, _ = decks
    assert [s.slide_layout.name for s in long.slides] == [s["type"] for s in BASE["slides"]] + ["table"]


def test_no_empty_leftover_placeholders(decks):
    # an empty placeholder shows "Click to add text" in PowerPoint: in front of a PM that looks unfinished
    long, core, _ = decks
    for prs in (long, core):
        for i, s in enumerate(prs.slides, 1):
            for ph in s.placeholders:
                assert ph.has_text_frame and ph.text_frame.text.strip(), f"slide {i}: empty placeholder idx " \
                                                                         f"{ph.placeholder_format.idx}"


def test_core_slides_draw_native_charts_and_tables(decks):
    # native objects stay editable in PowerPoint; a picture of a chart would not
    long, _, _ = decks
    assert charts(of_type(long, BASE, "setup")) and charts(of_type(long, BASE, "valuation"))
    rr = of_type(long, BASE, "risk_reward")
    assert len(tables(rr)) == 2 and charts(rr)          # cases table and ladder table, ladder chart
    names = [s.name for s in charts(of_type(long, BASE, "valuation"))[0].plots[0].series]
    assert any("median" in n for n in names) and "S&P 500 P/E" in names


def test_summary_table_holds_sum_values(decks):
    long, _, _ = decks
    got = cells(of_type(long, BASE, "summary"))
    assert "$72.40" in got                               # SUM's price (cap table)
    assert "3.30" in got and "3.05" in got and "+8.2%" in got   # our EPS, Street EPS, Expected Delta (grid)


def test_unverified_only_in_notes_of_slides_using_it(decks):
    # an unproved number must reach the presenter, but never the slide face
    long, _, _ = decks
    for s, plan_s in zip(long.slides, BASE["slides"]):
        notes = s.notes_slide.notes_text_frame.text
        uses_key = "{eps_27_street}" in json.dumps(plan_s)
        assert ("UNVERIFIED: eps_27_street" in notes) == uses_key
        assert ("UNVERIFIED: q1" in notes) == ("q1" in plan_s.get("quotes", []))
        assert "UNVERIFIED" not in face_text(s)
    assert any("UNVERIFIED" in s.notes_slide.notes_text_frame.text for s in long.slides)


def test_summary_notes_flag_plan_numbers_shown_in_place_of_sum(decks):
    # SUM's buy price is empty in the fixture, so the cap table shows the plan's buy_price: its UNVERIFIED line
    # belongs on the summary slide even though the summary's own text never names {buy_price}
    long, _, _ = decks
    s = of_type(long, BASE, "summary")
    assert "{buy_price}" not in json.dumps(BASE["slides"][1])
    assert "UNVERIFIED: buy_price" in s.notes_slide.notes_text_frame.text
    assert "$75.23" in cells(s)


# why: SUM's price boxes are written after the deck (Step 10 after Step 8), so on a rerun they hold last run's prices;
# the slide must show this run's, and a number the user typed into the box must reach the presenter
def test_summary_prices_are_this_runs_and_a_typed_one_is_named(tmp_path, model_values):
    wb = openpyxl.load_workbook(model_values)
    wb["SUM"]["C19"] = 50.0                              # Buy price box
    rerun = tmp_path / "rerun.xlsx"
    wb.save(rerun)
    long, _ = build(tmp_path, rerun)
    s = of_type(long, BASE, "summary")
    assert "$75.23" in cells(s) and "$50.00" not in cells(s)
    assert "SUM's Buy price box holds $50.00 (typed by you); the pitch uses $75.23" in s.notes_slide.notes_text_frame.text
    rec = tmp_path / "sum_written.json"
    rec.write_text(json.dumps({"Buy price": {"cell": "C19", "value": 50.0}}))   # last run wrote 50: not the user's
    long, _ = build(tmp_path, rerun, BASE, "--sum-record", str(rec))
    s = of_type(long, BASE, "summary")
    assert "$75.23" in cells(s) and "typed by you" not in s.notes_slide.notes_text_frame.text


def test_valuation_chart_names_its_basis(decks):
    long, _, _ = decks
    ch = charts(of_type(long, BASE, "valuation"))[0]
    assert ch.has_title and "P/E history (TTM)" in ch.chart_title.text_frame.text


def test_pictures_fit_inside_their_frame(decks):
    long, _, _ = decks
    for t in ("title", "text_chart"):
        s = of_type(long, BASE, t)
        pics = [sh for sh in s.shapes if sh.shape_type == MSO_SHAPE_TYPE.PICTURE]
        assert len(pics) == 1, t
        ph = {p.placeholder_format.idx: p for p in s.slide_layout.placeholders}[13 if t == "text_chart" else 12]
        p = pics[0]
        assert ph.left <= p.left and p.left + p.width <= ph.left + ph.width + 2
        assert ph.top <= p.top and p.top + p.height <= ph.top + ph.height + 2


def test_missing_tabs_and_pictures_fall_back_without_crashing(tmp_path, model_values):
    # a model without Multiples or Px Data must still give a deck; the note shows where the gap is
    wb = openpyxl.load_workbook(model_values)
    for name in ("Multiples", "Px Data"):
        del wb[name]
    thin = tmp_path / "thin.xlsx"
    wb.save(thin)
    long, _, out = run(tmp_path, thin)                   # BASE has text_chart slides with no picture
    val, setup = of_type(long, BASE, "valuation"), of_type(long, BASE, "setup")
    assert not charts(val) and "Multiples P/E history not found" in face_text(val)
    assert not charts(setup) and "Px Data price history not found" in face_text(setup)
    assert "WARNING: Multiples P/E history not found" in out and "WARNING: Px Data price history" in out
    assert "Picture missing" in face_text(of_type(long, BASE, "text_chart"))


def test_tables_and_charts_follow_the_values_copy(tmp_path, model_values):
    # the deck shows what the model says now: change the model, the deck changes
    wb = openpyxl.load_workbook(model_values)
    wb["SUM"]["C7"] = 81.25                              # cap table price
    px = wb["Px Data"]
    px.cell(row=px.max_row, column=2, value=99.99)       # last close
    wb["Valuation"]["E54"] = 9.9                         # R/R at today's entry on the ladder
    moved = tmp_path / "moved.xlsx"
    wb.save(moved)
    long, _ = build(tmp_path, moved)
    assert "$81.25" in cells(of_type(long, BASE, "summary"))
    assert list(charts(of_type(long, BASE, "setup"))[0].plots[0].series[0].values)[-1] == pytest.approx(99.99)
    assert "9.9x" in cells(of_type(long, BASE, "risk_reward"))


def test_same_out_path_for_both_decks_is_refused(tmp_path, model_values):
    f = tmp_path / "p.json"
    f.write_text(json.dumps(BASE))
    r = subprocess.run([sys.executable, str(SK / "scripts" / "build_deck.py"), "--plan", str(f),
                        "--template", str(SK / "assets" / "pitch_template.pptx"), "--values", str(model_values),
                        "--research", str(FIX / "research"), "--tabs", str(FIX / "tabs"),
                        "--out-long", str(tmp_path / "x.pptx"), "--out-core", str(tmp_path / "x.pptx")],
                       capture_output=True, text=True)
    assert r.returncode != 0 and not (tmp_path / "x.pptx").exists()


# why: the book sizes a long as risk budget / risk case (never lose more than 2% of the book on one idea); it is code
# math on the anchored risk_ret, so the deck computes it rather than the agent typing it, and caps it at the whole book
def test_slide_9_shows_max_position_from_the_risk_case(decks):
    import build_deck
    assert build_deck.max_position(-0.15) == pytest.approx(0.02 / 0.15)
    assert build_deck.max_position(-0.01) == 1.0 and build_deck.max_position(0) is None
    assert build_deck.max_position(None) is None
    long, _, _ = decks
    text = face_text(of_type(long, BASE, "risk_reward"))     # risk_ret -15%: 2% / 15% = 13.3% of the book
    assert "Max position at 2% risk budget (the book's sizing rule, 2% ÷ risk case): 13.3% of the book" in text


# why: the six-month catalyst calendar with R/R per catalyst is a thesis-content item (R-249) and belongs on slide 10,
# the path to getting paid; it must fit the core deck without growing it past ten slides (decision D-B). Up and down
# are our estimates, not reported numbers, so the table says so; R/R is code's up / |down|, never typed by the agent
def test_slide_10_holds_the_calendar_in_both_decks(decks):
    long, core, _ = decks
    for prs in (long, core):
        s = list(prs.slides)[9]
        assert s.slide_layout.name == "catalysts"
        got = cells(s)
        assert any("our estimate" in c.lower() for c in got)
        assert ["2027-02-12", "Q4 26 earnings and the first full-year guide", "+8%", "-5%", "1.6x"] == \
            [c for c in got if c in ("2027-02-12", "Q4 26 earnings and the first full-year guide", "+8%", "-5%", "1.6x")]
        assert "1.5x" in got                                  # investor day: 6% / 4%
        notes = s.notes_slide.notes_text_frame.text
        assert BASE["slides"][9]["calendar"][0]["reason"] in notes and "216" in notes


# why: "only one or two of several ways need to hit" is part of the thesis; it sits under the three points on slide 4
def test_slide_4_shows_the_ways_to_win(decks):
    long, core, _ = decks
    for prs in (long, core):
        s = list(prs.slides)[3]
        text = face_text(s)
        assert "Way to win 1" in text and all(w["how"] in text for w in BASE["ways_to_win"])
        assert "SUM!J12" in s.notes_slide.notes_text_frame.text          # the evidence, for the presenter


# why: the pre-mortem is written before the position and becomes the post-mortem's start; it is an appendix slide in
# the long deck only, with each probability labelled our estimate and the tell-tale sign we would watch
def test_long_deck_ends_with_the_pre_mortem(decks):
    long, core, _ = decks
    s = list(long.slides)[-1]
    assert "Pre-mortem" in s.shapes.title.text
    got = cells(s)
    assert any("our estimate" in c.lower() for c in got) and "20%" in got
    assert all(x["what_kills_it"] in got and x["tell_tale"] in got for x in BASE["stress_test"])
    assert s.notes_slide.notes_text_frame.text.strip()
    assert all("Pre-mortem" not in (x.shapes.title.text if x.shapes.title else "") for x in core.slides)


# why: a calendar date the source line does not print is unproved; the presenter must hear it, on slide 10 only
def test_calendar_unverified_goes_to_slide_10_notes(tmp_path, model_values):
    unv = tmp_path / "u.json"
    unv.write_text(json.dumps([{"item": "calendar 1", "rule": "A6", "problem": "calendar 1: date not on the line"},
                               {"item": "ways_to_win 2", "rule": "A7", "problem": "ways_to_win 2: empty cell"}]))
    long, _, _ = run(tmp_path, model_values, BASE, "--unverified", str(unv))
    for i, s in enumerate(long.slides):
        notes = s.notes_slide.notes_text_frame.text
        assert ("UNVERIFIED: calendar 1" in notes) == (i == 9)
        assert ("UNVERIFIED: ways_to_win 2" in notes) == (i == 3)
        assert "UNVERIFIED" not in face_text(s)


def _bd():
    sys.path.insert(0, str(SK / "scripts"))
    import build_deck
    return build_deck


def test_pe_axis_cap_tames_near_zero_earnings_spikes():
    # why: ServiceNow's 2019 weeks of near-zero earnings put the P/E at over 20,000x, flattening every other line
    pe = [40.0 + (i % 30) for i in range(200)] + [20000.0, 18000.0, 9000.0] + [None]
    cap = _bd().pe_axis_cap(pe)
    assert cap is not None and 60 <= cap <= 120 and cap % 10 == 0


def test_pe_axis_cap_leaves_an_ordinary_history_alone():
    assert _bd().pe_axis_cap([20.0 + (i % 15) for i in range(200)]) is None
    assert _bd().pe_axis_cap([30.0, 40.0]) is None            # too short to judge
