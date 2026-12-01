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
