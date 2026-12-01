"""A review is long; a stop must resume where it left off, never redo a model write or skip a gate (spec 5)."""
import json

import state

STEPS = state.STEPS


def test_new_run_starts_at_the_first_step(tmp_path):
    s = state.load(str(tmp_path), "2027-01-05")
    assert state.next_step(s) == STEPS[0]


def test_done_steps_are_skipped_on_resume(tmp_path):
    s = state.load(str(tmp_path), "2027-01-05")
    state.done(s, "monitor", {"since_version": 1})
    state.done(s, "lint", {"flags": 2})
    state.done(s, "prints", {"quarters": ["Q4 26"]})
    s2 = state.load(str(tmp_path), "2027-01-05")
    assert state.next_step(s2) == "street"
    assert s2["steps"]["prints"]["quarters"] == ["Q4 26"]


def test_a_stop_is_recorded_and_the_step_is_retried(tmp_path):
    s = state.load(str(tmp_path), "2027-01-05")
    state.done(s, "monitor", {})
    state.stopped(s, "lint", "check failed twice")
    s2 = state.load(str(tmp_path), "2027-01-05")
    assert state.next_step(s2) == "lint"       # a lint stop does not rerun the monitor pass
    assert s2["stops"][0]["step"] == "lint" and "twice" in s2["stops"][0]["why"]


def test_a_later_step_is_not_done_before_an_earlier_one(tmp_path):
    """Marking the roll done while the review is not would let a resume skip the reviewer's gate."""
    s = state.load(str(tmp_path), "2027-01-05")
    try:
        state.done(s, "roll", {})
    except ValueError as e:
        assert "monitor" in str(e)
    else:
        raise AssertionError("done out of order was accepted")


def test_all_done_says_finished(tmp_path):
    s = state.load(str(tmp_path), "2027-01-05")
    for st in STEPS:
        state.done(s, st, {})
    assert state.next_step(s) is None


def test_cli_next_and_done(tmp_path, capsys):
    w = str(tmp_path)
    assert state.main(["next", "--work", w, "--day", "2027-01-05"]) == 0
    assert json.loads(capsys.readouterr().out)["next"] == "monitor"
    state.main(["done", "--work", w, "--day", "2027-01-05", "--step", "monitor", "--facts", '{"sources": 3}'])
    capsys.readouterr()
    state.main(["next", "--work", w, "--day", "2027-01-05"])
    out = json.loads(capsys.readouterr().out)
    assert out["next"] == "lint" and out["done"]["monitor"]["sources"] == 3


def test_an_old_log_with_a_brain_step_resumes_after_the_lint(tmp_path):
    """A review stopped before the brain step was split (monitor + lint) must not redo the catch-up or lose VN."""
    d = tmp_path / "2027-01-05"
    d.mkdir()
    (d / "state.json").write_text(json.dumps({"day": "2027-01-05", "stops": [],
                                              "steps": {"brain": {"since_version": 1, "since_date": "2026-11-19"}}}))
    s = state.load(str(tmp_path), "2027-01-05")
    assert state.next_step(s) == "prints"
    assert s["steps"]["monitor"]["since_version"] == 1 and "brain" not in s["steps"]
