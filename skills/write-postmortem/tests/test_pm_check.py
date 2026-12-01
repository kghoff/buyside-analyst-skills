"""pm_check is what makes the post-mortem honest: every claim anchored, nothing left out, no attribution number
retyped, and above all the hindsight rule: a decision's process is judged only on what was known that day."""
import copy
import os

import pytest

import evidence as ev
import pm_check
from test_evidence import ROUND_TRIP, _ticker   # the fixture ticker (Task 7)

EARLY = "Press Releases/_md/2027 Q4 T release 2027-01-03.md:1"
LATE = "Press Releases/_md/2027 Q1 T release 2027-01-20.md:1"


@pytest.fixture
def case(tmp_path):
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed")
    os.makedirs(os.path.join(td, "Press Releases", "_md"))
    open(os.path.join(td, "Press Releases", "_md", "2027 Q4 T release 2027-01-03.md"), "w").write("GM 64%.\n")
    open(os.path.join(td, "Press Releases", "_md", "2027 Q1 T release 2027-01-20.md"), "w").write("GM 60%.\n")
    e = ev.build(td, "2028-01-25", events_path="")
    a = lambda t: [{"text": t, "anchor": EARLY}]   # noqa: E731
    plan = {"ticker": "T", "as_of": "2028-01-25", "web_questions_answered": True,
            "thesis_scorecard": [{"version": 1, "point": p, "head": h, "outcome": "partly", "evidence": a("x")}
                                 for p, h in ((1, "Runway."), (2, "Margin."))],
            "key_drivers": [], "four_outcomes": {"business": "right", "stock": "wrong", "why": "x", "anchor": LATE},
            "where_wrong": [{"area": "estimates", "text": "x", "anchor": LATE}],
            "idio_days": [], "predicted_vs_actual": [],
            "premortem": [{"version": 1, "item": "Margin misses. (our probability 25%); tell-tale: Q4 GM.",
                           "happened": True, "probability": "25%", "first_tell": "2027-01-20",
                           "what_we_did": "sold", "anchor": LATE}],
            "discipline": [],
            "decisions": [{"id": d, "process": "good", "outcome": "bad", "cell": "bad luck", "why": "x",
                           "process_evidence": [{"text": "x", "anchor": EARLY, "date": "2027-01-03"}]}
                          for d in ("t1", "t2")],
            "lessons": [{"kind": "keep", "decision": "t1", "rules": ["R-256"], "bucket": "none", "driver": "none",
                         "stage": "unknown", "text": "x", "anchor": LATE}],
            "process_changes": [], "verdict": {"line": "x", "overall": "bad luck", "top_lessons": [1]},
            "challenge_replies": [], "judgment_calls": []}
    return td, e, plan


def problems(case, mutate=None, challenge=None):
    td, e, plan = case
    p = copy.deepcopy(plan)
    if mutate:
        mutate(p)
    return pm_check.check(p, e, td, challenge=challenge)


def test_a_clean_plan_passes(case):
    assert problems(case) == []


def test_process_evidence_dated_after_the_decision_is_refused(case):
    def m(p):
        p["decisions"][0]["process_evidence"] = [{"text": "x", "anchor": LATE, "date": "2027-01-20"}]
    assert any("hindsight" in x and "t1" in x for x in problems(case, m))


def test_backdating_a_source_is_refused(case):
    """The stated date may not precede the source's own date (sweep's dating): no sneaking later evidence in."""
    def m(p):
        p["decisions"][0]["process_evidence"] = [{"text": "x", "anchor": LATE, "date": "2027-01-05"}]
    assert any("dated" in x and "t1" in x for x in problems(case, m))


def test_a_web_excerpt_is_dated_by_its_published_line(case):
    """Spec 6: a web excerpt's date is its 'Published:' line, so an article from after the decision cannot be passed
    off as known that day, and one from before it can be used."""
    td, e, plan = case
    d = os.path.join(td, "Post-mortems", "_web", "2028-01-25")
    os.makedirs(d)
    open(os.path.join(d, "bear.md"), "w").write("# Bear\nURL: x\nAuthor: y\nPublished: 2027-01-19\n\nMargins fall.\n")
    open(os.path.join(d, "old.md"), "w").write("# Old\nURL: x\nAuthor: y\nPublished: 2027-01-02\n\nMargins.\n")

    def late(p):
        p["decisions"][0]["process_evidence"] = [{"text": "x", "anchor": "Post-mortems/_web/2028-01-25/bear.md:6",
                                                  "date": "2027-01-05"}]

    def early(p):
        p["decisions"][0]["process_evidence"] = [{"text": "x", "anchor": "Post-mortems/_web/2028-01-25/old.md:6",
                                                  "date": "2027-01-02"}]
    assert any("2027-01-19" in x for x in problems(case, late))
    assert problems(case, early) == []


def test_a_model_cell_is_never_process_evidence(case):
    def m(p):
        p["decisions"][0]["process_evidence"] = [{"text": "x", "anchor": "MOD!B4", "date": "2027-01-05"}]
    assert any("model cell" in x for x in problems(case, m))


def test_thesis_version_anchor_is_dated_by_its_version(case):
    def m(p):
        p["decisions"][0]["process_evidence"] = [{"text": "x", "anchor": "thesis v1", "date": "2027-01-05"}]
    assert problems(case, m) == []


def test_a_brain_anchor_is_refused(case):
    def m(p):
        p["where_wrong"][0]["anchor"] = "Brain/debate.md:1"
    assert any("raw source" in x for x in problems(case, m))


def test_an_anchor_that_does_not_resolve_is_refused(case):
    def m(p):
        p["four_outcomes"]["anchor"] = "Press Releases/_md/2027 Q4 T release 2027-01-03.md:9"
    assert any("does not resolve" in x for x in problems(case, m))


@pytest.mark.parametrize("cut,needle", [
    (lambda p: p["thesis_scorecard"].pop(), "point 2"),
    (lambda p: p["decisions"].pop(), "t2"),
    (lambda p: p["premortem"].clear(), "pre-mortem"),
])
def test_coverage_gaps_are_named(case, cut, needle):
    assert any(needle in x for x in problems(case, cut))


def test_a_point_added_in_a_later_version_must_be_judged(tmp_path):
    """Spec 6: the entry version's points and any added later; a point repeated word for word is judged once."""
    td = _ticker(tmp_path, trades=ROUND_TRIP, status="closed", versions=(("2027-01-05", "Long"),))
    ev.pages.add_version(os.path.join(td, "Brain"), "## v2 2027-01-12 (review)\n### Call\nCall: Long\n### Thesis points\n"
                                         "1. Runway.\n2. Margin.\n3. Pricing.\n")
    e = ev.build(td, "2028-01-25", events_path="")
    plan = {"thesis_scorecard": [{"version": 1, "point": p, "head": h, "outcome": "partly",
                                  "evidence": [{"text": "x", "anchor": "thesis v1"}]}
                                 for p, h in ((1, "Runway."), (2, "Margin."))]}
    out = pm_check.check(plan, e, td)
    assert any("v2 point 3" in x for x in out) and not any("v2 point 1" in x for x in out)


def test_every_idio_day_is_labelled(case):
    td, e, plan = case
    e = dict(e, idio_days=[{"date": "2027-01-19", "sigmas": -2.8}])
    assert any("2027-01-19" in x for x in pm_check.check(plan, e, td))


def test_unknown_rule_and_call_fields_are_refused(case):
    def m(p):
        p["lessons"][0]["rules"] = ["R-999"]
        p["call"] = "Long"
    out = problems(case, m)
    assert any("R-999" in x for x in out) and any("call" in x for x in out)


def test_every_challenge_attack_is_answered(case):
    out = problems(case, challenge="## Attack 1\nx\n\n## Attack 2\ny\n")
    assert any("attack 1" in x.lower() for x in out)


def test_a_defence_needs_an_anchor(case):
    def m(p):
        p["challenge_replies"] = [{"attack": 1, "reply": "defended", "text": "no"}]
    assert any("challenge_replies 1" in x for x in problems(case, m, challenge="## Attack 1\nx\n"))


def test_cells_must_be_consistent(case):
    def m(p):
        p["decisions"][0]["cell"] = "earned"      # process good + outcome bad is bad luck, not earned
    assert any("cell" in x for x in problems(case, m))


def test_a_retyped_attribution_figure_is_refused(case):
    """Spec 6 'Numbers': the attribution is code's; the plan refers to it by key and the note fills it in."""
    td, e, plan = case
    typed = f"{e['attribution']['time']['idio']:.1%}"

    def m(p):
        p["four_outcomes"]["why"] = f"Idio was {typed}."
    assert any("attribution" in x and "idio" in x for x in problems(case, m))

    def ok(p):
        p["four_outcomes"]["why"] = "Idio was {attribution.time.idio}."
    assert problems(case, ok) == []

    def bad(p):
        p["four_outcomes"]["why"] = "Idio was {attribution.time.nope}."
    assert any("attribution.time.nope" in x for x in problems(case, bad))


def test_top_lessons_point_at_real_lessons(case):
    def m(p):
        p["verdict"]["top_lessons"] = [1, 4]
    assert any("top_lessons" in x for x in problems(case, m))


FIRE = {"id": "long_trim", "date": "2027-01-15", "fired_id": "long_trim@2027-01-15", "source": "x", "says": "at trim",
        "rule": "R-301", "next_call": None, "held_after": {"7d": 0.0, "30d": 0.0}}


def test_every_fired_tripwire_is_judged(case):
    """Spec 6 coverage: each fire in the period (discipline.fired) needs a discipline entry naming it by fired_id;
    a fired_id that is not in the pack is refused (no inventing a fire)."""
    td, e, plan = case
    e = dict(e, discipline=dict(e["discipline"], fired=[FIRE]))
    assert any("long_trim@2027-01-15" in x for x in pm_check.check(plan, e, td))
    p = copy.deepcopy(plan)
    p["discipline"] = [{"fired_id": "long_trim@2027-01-15", "what": "trim hit", "date": "2027-01-15",
                        "followed": True, "anchor": EARLY}]
    assert pm_check.check(p, e, td) == []
    p["discipline"].append({"fired_id": "nope@2027-01-01", "what": "x", "date": "2027-01-01", "followed": True,
                            "anchor": EARLY})
    assert any("nope@2027-01-01" in x for x in pm_check.check(p, e, td))
