"""A post-mortem stops at agent rounds and checks; a rerun must resume where it stopped and never file lessons
twice, so steps are done in order only."""
import pytest

import state


def test_steps_resume_in_order(tmp_path):
    s = state.load(str(tmp_path), "2028-01-25")
    assert state.next_step(s) == "preflight"
    state.done(s, "preflight", {"kind": "position"})
    with pytest.raises(ValueError):
        state.done(s, "plan")
    s = state.load(str(tmp_path), "2028-01-25")
    assert state.next_step(s) == "catchup" and s["steps"]["preflight"] == {"kind": "position"}


def test_the_render_step_is_last():
    """Lessons are filed in the render step: it must come after every agent round and check."""
    assert state.STEPS[-1] == "render" and state.STEPS.index("challenge") < state.STEPS.index("render")


def test_undo_sends_a_refused_render_back_to_the_plan(tmp_path):
    """A render the brain check refused means a lesson failed the brain's gate: the fix is the analyst's plan, not a
    bare retry of render, and the challenge must then see the revised plan. undo takes the step and every later one
    off the log, keeps the earlier facts (the analyst's id) and the stop record."""
    w, d = str(tmp_path), "2028-01-25"
    s = state.load(w, d)
    for x in state.STEPS[:-1]:
        state.done(s, x, {"analyst": "a1"} if x == "questions" else {})
    state.stopped(s, "render", "brain check: 1 problem")
    assert state.main(["undo", "--work", w, "--day", d, "--step", "plan"]) == 0
    s = state.load(w, d)
    assert state.next_step(s) == "plan" and "challenge" not in s["steps"]
    assert s["steps"]["questions"] == {"analyst": "a1"} and s["stops"][0]["step"] == "render"
    with pytest.raises(ValueError):
        state.undo(s, "nope")
