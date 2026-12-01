"""The plan's last gates before render (plan_schema.md): code's own figures may be cited as 'evidence:<key>' where a
source line cannot hold them, never as process evidence or a lesson's anchor; every lesson must pass the brain's own
entry check before it is filed (a lesson that fails it would stop the render after the PDF is out); the verdict line,
which also goes on the plate, carries no number."""
import copy

import note
import pm_check
import rules
from test_pm_check import EARLY, LATE, case  # noqa: F401

LEDGER = pm_check.LEDGER


def run(case, mutate):
    td, e, plan = case
    p = copy.deepcopy(plan)
    mutate(p)
    return pm_check.check(p, e, td)


def test_an_evidence_key_anchors_a_realized_figure(case):
    def m(p):
        p["predicted_vs_actual"] = [{"item": "return", "predicted": "15% a year", "predicted_anchor": "thesis v1",
                                     "actual": "{trip.mwr}", "actual_anchor": "evidence:trip.mwr"}]
    assert run(case, m) == []


def test_an_evidence_key_must_be_in_the_pack(case):
    def m(p):
        p["four_outcomes"]["anchor"] = "evidence:trip.nope"
    assert any("evidence:trip.nope" in x for x in run(case, m))


def test_an_evidence_key_is_not_process_evidence(case):
    """The pack is measured after the fact: it cannot show what was known on the decision's day."""
    def m(p):
        p["decisions"][0]["process_evidence"] = [{"text": "x", "anchor": f"{EARLY}; evidence:trip.mwr",
                                                  "date": "2027-01-03"}]
    assert any("evidence:" in x and "t1" in x for x in run(case, m))


def test_an_evidence_key_is_not_a_lesson_anchor(case):
    def m(p):
        p["lessons"][0]["anchor"] = "evidence:trip.mwr"
    assert any("lessons 1" in x and "evidence:" in x for x in run(case, m))


def test_the_note_names_the_pack_in_its_endnotes(case, tmp_path):
    td, e, plan = case
    p = copy.deepcopy(plan)
    p["four_outcomes"]["anchor"] = "evidence:trip.mwr"
    text = open(note.write(p, e, "T", "2028-01-25", str(tmp_path), rules.load(LEDGER))).read()
    assert "evidence pack: trip.mwr" in text.split("## Sources", 1)[1]


def test_a_lesson_with_a_number_not_on_its_line_fails_the_brain_gate(case):
    """The lesson's line is checked as lessons.md will be: a number must be on the cited line (the release says
    'GM 60%.')."""
    def ok(p):
        p["lessons"][0]["text"] = "Gross margin fell to 60% and we held."
    assert run(case, ok) == []

    def bad(p):
        p["lessons"][0]["text"] = "Gross margin fell to 55% and we held."
    assert any("lessons 1" in x and "55" in x for x in run(case, bad))


def test_a_lesson_quote_must_be_verbatim(case):
    def m(p):
        p["lessons"][0]["text"] = 'They said "margins are fine" and we believed it.'
    assert any("lessons 1" in x and "verbatim" in x for x in run(case, m))


def test_a_lesson_has_one_filed_anchor_and_no_placeholder(case):
    for anchor in ("thesis v1", "calc: 1 + 1", f"{EARLY}; {LATE}"):
        def m(p, a=anchor):
            p["lessons"][0]["anchor"] = a
        assert any("lessons 1" in x for x in run(case, m)), anchor

    def holder(p):
        p["lessons"][0]["text"] = "Idio was {attribution.time.idio}."
    assert any("lessons 1" in x and "placeholder" in x for x in run(case, holder))


def test_a_lesson_on_a_model_cell_passes_the_gate(case):
    def m(p):
        p["lessons"][0]["anchor"] = "MOD!B4"
    assert run(case, m) == []


def test_the_verdict_line_carries_no_number_or_placeholder(case):
    """It is also the plate's '## Closed' line, which nothing anchors: numbers belong on the note's page one."""
    for line in ("We lost 3% on it.", "Bad luck: {attribution.time.idio} was ours."):
        def m(p, s=line):
            p["verdict"]["line"] = s
        assert any("verdict.line" in x for x in run(case, m)), line

    def rule(p):
        p["verdict"]["line"] = "Bad luck, and R-023 says sell sooner."
    assert run(case, rule) == []
