"""The thesis-content items code can check (R-249): the six-month catalyst calendar with R/R per catalyst, the ways
to win, and the stress test (pre-mortem, R-245). Before these fields the agent wrote them as prose or skipped them,
and nothing could tell. Each test says why the rule matters to the PM."""
import copy
import datetime as dt
import json
import pathlib
import shutil

import openpyxl
from docx import Document

import anchors
import build_md
import build_sheet
import common
import plan
from conftest import FIX

BASE = json.loads((FIX / "plan_example.json").read_text())
CALL = "Earnings Calls/_md/2026 Q3 XYZ call.md"
REASON = "A guide at the top of the range would show the Street that growth holds into next year."


def cat(p):
    return next(s for s in p["slides"] if s["type"] == "catalysts")


def lines(p, rid):
    return [x for x in plan.check(p, "Buy") if x.startswith(f"[{rid}]")]


def entry(**kw):
    e = {"date": "2027-01-20", "event": "Product launch", "up": 0.05, "down": -0.03, "reason": REASON,
         "source": f"{CALL}:216"}
    e.update(kw)
    return e


# ------------------------------------------------------------------ plan.py: the catalyst calendar [R25]
def test_example_plan_with_the_new_fields_passes():
    assert plan.check(BASE, "Buy") == []


# why: the book's calendar is six months of catalysts; one event, or events a year out, is not a path to getting paid
# this half-year, and a past event is not a catalyst at all
def test_calendar_needs_two_entries_within_six_months_of_as_of():
    p = copy.deepcopy(BASE)
    cat(p)["calendar"] = [entry()]
    assert any("6 months" in x for x in lines(p, "R25"))
    cat(p)["calendar"] = [entry(), entry(date="2027-07-01")]        # as_of 2026-11-19: July is past six months
    assert any("6 months" in x for x in lines(p, "R25"))
    cat(p)["calendar"] = [entry(), entry(date="2027-05-19")]        # exactly six months still counts
    assert lines(p, "R25") == []
    cat(p)["calendar"] = [entry(), entry(date="2027-05-19"), entry(date="2026-10-01")]
    assert any("before as_of" in x for x in lines(p, "R25"))
    del cat(p)["calendar"]
    assert any("calendar" in x for x in lines(p, "R25"))


# why: R/R per catalyst = up / |down| only means something when up is a gain and down a loss; a positive "down"
# hides the downside the PM is asking about
def test_calendar_up_positive_down_negative():
    p = copy.deepcopy(BASE)
    cat(p)["calendar"][0]["up"] = -0.02
    assert any("up" in x and "above 0" in x for x in lines(p, "R25"))
    p = copy.deepcopy(BASE)
    cat(p)["calendar"][1]["down"] = 0.03
    assert any("down" in x and "below 0" in x for x in lines(p, "R25"))
    p = copy.deepcopy(BASE)
    cat(p)["calendar"][1]["down"] = "-4%"
    assert lines(p, "R25")


# why: up and down are our estimates, not reported numbers, so they need no anchor; the reason is what makes them
# judgment rather than a guess (the house floor on a judgment's reason is twelve words)
def test_calendar_reason_needs_twelve_words():
    p = copy.deepcopy(BASE)
    cat(p)["calendar"][0]["reason"] = "Guide should be strong."
    assert any("reason" in x and "12 words" in x for x in lines(p, "R25"))


# why: the date is checkable only if source is an anchor anchors.py can open (a document line or a cell)
def test_calendar_source_is_an_anchor_and_date_is_iso():
    p = copy.deepcopy(BASE)
    cat(p)["calendar"][0]["source"] = "the Q3 call"
    assert any("source" in x for x in lines(p, "R25"))
    p = copy.deepcopy(BASE)
    cat(p)["calendar"][0]["source"] = "calc: price"
    assert any("source" in x for x in lines(p, "R25"))
    p = copy.deepcopy(BASE)
    cat(p)["calendar"][0]["date"] = "Feb 2027"
    assert any("YYYY-MM-DD" in x for x in lines(p, "R25"))


# why: the calendar table on slide 10 holds six rows; the deck builder only draws it on the catalysts slide
def test_calendar_at_most_six_and_only_on_the_catalysts_slide():
    p = copy.deepcopy(BASE)
    cat(p)["calendar"] = [entry()] * 7
    assert any("at most 6" in x for x in lines(p, "R25"))
    p = copy.deepcopy(BASE)
    p["slides"][3]["calendar"] = cat(p)["calendar"]
    assert any("only on the catalysts slide" in x for x in lines(p, "R25"))


# why: the event label prints on the slide face, so a typed number there is as unchecked as anywhere else
def test_calendar_text_scanned_and_budgeted():
    p = copy.deepcopy(BASE)
    cat(p)["calendar"][0]["event"] = "Guide of 15% growth"
    assert lines(p, "R14")
    cat(p)["calendar"][0]["event"] = "x" * (common.BUDGET["row"] + 1)
    assert lines(p, "R16")
    p = copy.deepcopy(BASE)
    cat(p)["calendar"][0]["event"] = "Q4 print {ghost}"
    assert lines(p, "R13")


# why: slide 10 now carries the dated events in the calendar, so its bullets drop to what the calendar can't hold
def test_catalysts_bullets_two_to_four():
    p = copy.deepcopy(BASE)
    cat(p)["bullets"] = cat(p)["bullets"][:2]
    assert lines(p, "R8") == []
    cat(p)["bullets"] = ["One.", "Two.", "Three.", "Four.", "Five."]
    assert any("2 to 4 bullets" in x for x in lines(p, "R8"))


# ------------------------------------------------------------------ plan.py: ways to win [R26]
# why: "multiple ways to win" only helps the PM if each way is named and backed; more than three dilutes it
def test_ways_to_win_one_to_three_each_with_anchored_evidence():
    p = copy.deepcopy(BASE)
    p["ways_to_win"] = []
    assert any("1 to 3" in x for x in lines(p, "R26"))
    p["ways_to_win"] = BASE["ways_to_win"] * 2
    assert any("1 to 3" in x for x in lines(p, "R26"))
    p = copy.deepcopy(BASE)
    p["ways_to_win"][0]["evidence"] = "trust me"
    assert any("evidence" in x for x in lines(p, "R26"))
    p = copy.deepcopy(BASE)
    del p["ways_to_win"][1]["how"]
    assert any("how" in x for x in lines(p, "R26"))
    p = copy.deepcopy(BASE)
    del p["ways_to_win"]
    assert lines(p, "R26")
    p = copy.deepcopy(BASE)
    p["ways_to_win"][0]["how"] = "EPS of {ghost} beats by 12%"
    assert lines(p, "R13") and lines(p, "R14")


# ------------------------------------------------------------------ plan.py: stress test [R27]
# why: the pre-mortem is written before the position (R-245); fewer than three ways it dies is not a pre-mortem, and
# a "probability" outside 0-1 or a missing tell-tale leaves nothing to watch
def test_stress_test_three_to_five_with_probability_and_tell_tale():
    p = copy.deepcopy(BASE)
    p["stress_test"] = p["stress_test"][:2]
    assert any("3 to 5" in x for x in lines(p, "R27"))
    p = copy.deepcopy(BASE)
    p["stress_test"] = BASE["stress_test"] * 2
    assert any("3 to 5" in x for x in lines(p, "R27"))
    p = copy.deepcopy(BASE)
    p["stress_test"][0]["probability"] = 1.2
    assert any("probability" in x for x in lines(p, "R27"))
    p = copy.deepcopy(BASE)
    del p["stress_test"][2]["tell_tale"]
    assert any("tell_tale" in x for x in lines(p, "R27"))
    p = copy.deepcopy(BASE)
    del p["stress_test"]
    assert lines(p, "R27")
    p = copy.deepcopy(BASE)
    p["stress_test"][0]["tell_tale"] = "y" * (common.BUDGET["bullet"] + 1)
    assert lines(p, "R16")


def test_catalyst_rr_is_up_over_abs_down():
    assert common.catalyst_rr(0.08, -0.05) == 0.08 / 0.05


# ------------------------------------------------------------------ anchors.py: the dates and the evidence [A6] [A7]
# why: an event dated wrong (a print in the wrong month) misleads the trading plan; the source line must print the date
def test_calendar_date_must_be_printed_on_its_source(model_values):
    assert anchors.check(BASE, model_values, str(FIX / "research")) == []
    p = copy.deepcopy(BASE)
    cat(p)["calendar"][0]["date"] = "2027-02-13"
    out = anchors.check(p, model_values, str(FIX / "research"))
    assert [(o[2], o[0]) for o in out] == [("A6", None)] and "calendar 1" in out[0][3]


def test_date_forms_on_a_line():
    d = dt.date(2027, 2, 12)
    for text in ("on February 12, 2027.", "Feb. 12th", "12 February 2027", "on 2/12/2027", "2027-02-12", "02/12/27"):
        assert anchors.date_on(text, d), text
    for text in ("February 13, 2027", "12/2/2027 in Europe", "in February", "2027-02-13"):
        assert not anchors.date_on(text, d), text


# why: a date read off a cell (the Earnings tab's next-print date) is as good as a document line
def test_calendar_date_from_a_cell(tmp_path, model_values):
    v = tmp_path / "v.xlsx"
    shutil.copy(model_values, v)
    wb = openpyxl.load_workbook(v)
    ws = wb.create_sheet("Earnings")
    ws["B3"] = dt.datetime(2027, 2, 12)
    ws["B4"] = "n/a"
    wb.save(v)
    p = copy.deepcopy(BASE)
    cat(p)["calendar"][0]["source"] = "Earnings!B3"
    assert anchors.check(p, str(v), str(FIX / "research")) == []
    cat(p)["calendar"][0]["source"] = "Earnings!B4"
    assert [o[2] for o in anchors.check(p, str(v), str(FIX / "research"))] == ["A6"]


# why: evidence that points at nothing (a line past the end of the file, an empty cell) backs nothing
def test_ways_to_win_evidence_must_resolve(model_values):
    p = copy.deepcopy(BASE)
    p["ways_to_win"][0]["evidence"] = f"{CALL}:9999"
    p["ways_to_win"][1]["evidence"] = "SUM!Z99"
    out = anchors.check(p, model_values, str(FIX / "research"))
    assert [o[2] for o in out] == ["A7", "A7"] and "ways_to_win 1" in out[0][3] and "ways_to_win 2" in out[1][3]


def test_anchor_json_names_the_item(tmp_path, model_values):
    p = copy.deepcopy(BASE)
    cat(p)["calendar"][1]["date"] = "2027-03-19"
    f = tmp_path / "p.json"
    f.write_text(json.dumps(p))
    out = tmp_path / "a.json"
    anchors.main(["--plan", str(f), "--values", str(model_values), "--research", str(FIX / "research"),
                  "--json", str(out)])
    assert json.loads(out.read_text())[0]["item"] == "calendar 2"


# ------------------------------------------------------------------ the pitch sheet and the Markdown copy
# why: the user rehearses from the sheet; the calendar's moves are our estimates and must say so wherever shown
def test_sheet_has_calendar_ways_and_pre_mortem(tmp_path):
    doc = Document(build_sheet.build(BASE, str(tmp_path / "s.docx")))
    text = "\n".join(x.text for x in doc.paragraphs)
    cells = [c.text for t in doc.tables for r in t.rows for c in r.cells]
    assert "Catalyst calendar" in text and "our estimate" in " ".join(cells + [text]).lower()
    assert "Q4 26 earnings and the first full-year guide" in cells and "1.6x" in cells and "+8%" in cells
    assert "Ways to win" in text and BASE["ways_to_win"][0]["how"] in text
    assert "What kills it" in text and BASE["stress_test"][0]["tell_tale"] in text


def test_md_has_calendar_ways_and_pre_mortem(tmp_path):
    text = pathlib.Path(build_md.build(BASE, "", str(tmp_path / "p.md"))).read_text()
    assert "| 2027-02-12 | Q4 26 earnings and the first full-year guide | +8% | -5% | 1.6x |" in text
    assert "our estimate" in text.lower() and REASON in text and f"{CALL}:216" in text
    assert "Ways to win" in text and "SUM!J12" in text
    assert "Pre-mortem" in text and BASE["stress_test"][1]["what_kills_it"] in text and "15%" in text
