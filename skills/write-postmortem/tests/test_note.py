"""The PDF is what the user reads (PM-10): page one is the answer; every rule is written out (PM-9); every number
comes from the evidence pack or the checked plan; sources are numbered endnotes, not inline clutter."""
import json
import os

import note
import rules
from test_pm_check import EARLY, case  # noqa: F401  (the fixture)

LEDGER = os.path.join(os.path.dirname(__file__), "..", "..", "..", "manual", "rules.md")


def _write(case, tmp_path, **kw):
    td, e, plan = case
    plan = dict(plan, **kw)
    return open(note.write(plan, e, "T", "2028-01-25", str(tmp_path), rules.load(LEDGER), chart=None)).read()


def test_page_one_is_the_answer(case, tmp_path):
    text = _write(case, tmp_path)
    head = text.split("\n## ")[0]
    assert head.startswith("# T post-mortem") and "**Verdict:**" in head and "Lessons that matter" in head
    assert "Market" in head and "Group" in head and "Idiosyncratic" in head
    assert "Money-weighted" in head or "money-weighted" in head


def test_predictions_sit_on_page_one_against_what_happened(case, tmp_path):
    """Spec 7: page one sets the realized return against the entry version's predictions (anchored by the analyst)."""
    pva = [{"item": "12-month reward price", "predicted": "$130", "predicted_anchor": "thesis v1",
            "actual": "high $105", "actual_anchor": EARLY}]
    head = _write(case, tmp_path, predicted_vs_actual=pva).split("\n## ")[0]
    assert "12-month reward price" in head and "$130" in head


def test_rules_are_written_out_and_listed(case, tmp_path):
    led = rules.load(LEDGER)
    text = _write(case, tmp_path)
    assert f"R-256 ({led['R-256']['rule']})" in text
    assert "## Rules cited" in text and led["R-256"]["section"] in text


def test_anchors_become_numbered_endnotes(case, tmp_path):
    text = _write(case, tmp_path)
    body, notes = text.split("## Sources", 1)
    assert "Press Releases/_md/" not in body and "[1]" in body
    assert "1. Press Releases/_md/" in notes


def test_placeholders_are_filled_from_the_evidence(case, tmp_path):
    td, e, plan = case
    text = _write(case, tmp_path, verdict=dict(plan["verdict"], line="Idio was {attribution.time.idio}; we made "
                                                                    "{attribution.exposure.idio}."))
    assert f"Idio was {e['attribution']['time']['idio']:+.1%}" in text
    assert f"we made {note._money(e['attribution']['exposure']['idio'])}." in text


def test_every_section_is_there_in_order(case, tmp_path):
    text = _write(case, tmp_path)
    heads = ["## Where the return came from", "## Thesis scorecard", "## Decisions: luck or process",
             "## The pre-mortem against what happened", "## Discipline and execution", "## All lessons",
             "## The challenger and the replies", "## Judgment calls and caveats", "## Rules cited", "## Sources"]
    pos = [text.index(h) for h in heads]
    assert pos == sorted(pos)


def test_the_pdf_cover_is_page_one(case, tmp_path):
    """House rule: the contents page follows the cover; the cover here is the whole answer page."""
    md = note.write(case[2], case[1], "T", "2028-01-25", str(tmp_path), rules.load(LEDGER), chart=None)
    src = note._with_cover(md)
    t = open(src).read()
    cover = t.split("</div>", 1)[0]
    assert t.startswith('<div class="cover"') and "**Verdict:**" in cover and "Lessons that matter" in cover
    assert "## " not in cover


def test_main_writes_the_note_and_says_why_a_pdf_is_missing(case, tmp_path, monkeypatch):
    """The PDF needs WeasyPrint; without it the Markdown is still written and the reason is said, never a crash."""
    td, e, plan = case
    for name, obj in (("plan.json", plan), ("ev.json", e)):
        (tmp_path / name).write_text(json.dumps(obj))
    png = tmp_path / "c.png"
    png.write_bytes(b"\x89PNG fake")
    monkeypatch.setattr(note, "render", lambda md, pdf, footer: (None, "no WeasyPrint"))
    out_dir = tmp_path / "Post-mortems"
    assert note.main(["--plan", str(tmp_path / "plan.json"), "--evidence", str(tmp_path / "ev.json"), "--ticker", "t",
                      "--day", "2028-01-25", "--out-dir", str(out_dir), "--chart", str(png)]) == 0
    md = out_dir / "2028-01-25 T post-mortem.md"
    assert md.exists() and (out_dir / "c.png").exists()
    assert "![T over the period](c.png)" in md.read_text()


def test_discipline_shows_each_fire_with_what_followed_and_the_execution(case, tmp_path):
    """Spec 7: the reader sees each fired tripwire, the next call, the shares still held, and each fill against
    the levels, from the pack, beside the analyst's judgment."""
    td, e, plan = case
    fire = {"id": "long_trim", "date": "2027-01-15", "fired_id": "long_trim@2027-01-15", "source": "x",
            "says": "at trim", "rule": "R-301", "next_call": {"n": 2, "date": "2027-01-17", "call": "Watch",
                                                              "action": "Sell"},
            "held_after": {"7d": 100.0, "30d": 0.0}}
    e = dict(e, discipline=dict(e["discipline"], fired=[fire]))
    plan = dict(plan, discipline=[{"fired_id": "long_trim@2027-01-15", "what": "sold late", "date": "2027-01-15",
                                   "followed": False, "anchor": EARLY}])
    text = open(note.write(plan, e, "T", "2028-01-25", str(tmp_path), rules.load(LEDGER), chart=None)).read()
    sec = text.split("## Discipline and execution", 1)[1].split("\n## ", 1)[0]
    assert "at trim" in sec and "v2 2027-01-17 Watch" in sec and "100 / 0" in sec and "sold late" in sec
    assert "| t1 |" in sec and "Ladder" in sec


def test_a_lesson_text_that_starts_with_its_kind_prints_the_kind_once(case, tmp_path):
    """'start: start: ...' reads as a typo on page one: the note prints the kind, so the text's own copy is dropped."""
    td, e, plan = case
    les = [dict(x, text="Start: " + x["text"]) for x in plan["lessons"]]
    text = _write(case, tmp_path, lessons=les)
    assert "keep: Keep:" not in text.lower().replace("**keep**", "keep") and "keep: keep:" not in text.lower()
    assert "**keep** (" in text
