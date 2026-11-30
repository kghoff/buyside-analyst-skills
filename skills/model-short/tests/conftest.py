# skills/model-short/tests/conftest.py
import json
import os
import shutil
import sys

import pytest

HERE = os.path.dirname(__file__)
SCRIPTS = os.path.join(HERE, "..", "scripts")
FIX = os.path.join(HERE, "fixtures")
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, FIX)
import make_fixture  # noqa: E402

RESEARCH = os.path.join(FIX, "research", "TEST")


@pytest.fixture(scope="session")
def fixture_model(tmp_path_factory):
    """TEST_model.xlsx built once per session (constants only: it is its own recalculated copy)."""
    return make_fixture.build(str(tmp_path_factory.mktemp("fx") / "TEST_model.xlsx"))


@pytest.fixture(scope="session")
def work_base(fixture_model, tmp_path_factory):
    """W as the skill leaves it before the build: short.json, context.json/.md, rowmap.md, the example plan."""
    import context
    w = tmp_path_factory.mktemp("work") / "w"
    w.mkdir()
    (w / "short.json").write_text(json.dumps(make_fixture.SHORT))
    context.run(fixture_model, str(w), "TEST", values=fixture_model)
    shutil.copy(os.path.join(FIX, "plan_example.json"), w / "short_plan.json")
    return str(w)


@pytest.fixture
def work(work_base, tmp_path):
    dest = str(tmp_path / "w")
    shutil.copytree(work_base, dest)
    return dest


@pytest.fixture
def model(fixture_model, tmp_path):
    p = str(tmp_path / "TEST_model.xlsx")
    shutil.copy(fixture_model, p)
    return p


@pytest.fixture
def momentum_case(tmp_path):
    """make(short, cached, json_short, json_as_of) -> (model, work): a fixture model with a Momentum stub (short =
    None: no tab) laid out as the skills lay out a model folder: momentum.json (if json_short) in
    _model_work/model-momentum/, model-short's work in _model_work/model-short/ with context.json built from it."""
    import context

    def make(short="confirmed", cached=True, json_short=None, json_as_of=None):
        d = tmp_path / f"case_{len(list(tmp_path.iterdir()))}"
        d.mkdir()
        model = make_fixture.build(str(d / "TEST_model.xlsx"), momentum=short, cached=cached)
        if json_short:
            mj = make_fixture.momentum_json(json_short)
            if json_as_of:
                mj["snapshot"]["as_of"] = json_as_of
            (d / "_model_work" / "model-momentum").mkdir(parents=True)
            (d / "_model_work" / "model-momentum" / "momentum.json").write_text(json.dumps(mj))
        w = d / "_model_work" / "model-short"
        w.mkdir(parents=True)
        (w / "short.json").write_text(json.dumps(make_fixture.SHORT))
        context.run(model, str(w), "TEST", values=model)
        shutil.copy(os.path.join(FIX, "plan_example.json"), w / "short_plan.json")
        return model, str(w)
    return make
