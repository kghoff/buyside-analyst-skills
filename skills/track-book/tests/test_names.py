"""Only names with a completed pitch (a thesis version) are in the book (BK-5): a model without a pitch has no
targets worth showing. The user's models.json beats the locator (P-8: the locator once picked an example model)."""
import json
import os

import names
import pytest


def test_inclusion_is_a_thesis_version(rd):
    assert names.pitched(rd) == ["LNG", "SHT", "WAT"]          # NOP has a brain but no version; MOD has no brain


def test_models_json_wins_over_the_locator(rd, tmp_path):
    os.makedirs(os.path.join(rd, "_book"))
    json.dump({"WAT": "/x/wat_model.xlsx"}, open(os.path.join(rd, "_book", "models.json"), "w"))
    called = []

    def locate(t):
        called.append(t)
        return {"status": "found", "model": f"/found/{t}.xlsx"}
    got = names.models(rd, ["WAT", "LNG"], locate)
    assert got == {"WAT": {"model": "/x/wat_model.xlsx", "how": "models.json"},
                   "LNG": {"model": "/found/LNG.xlsx", "how": "locate_model"}}
    assert called == ["LNG"]


def test_no_model_found_is_said(rd):
    got = names.models(rd, ["WAT"], lambda t: {"status": "build"})
    assert got == {"WAT": {"model": None, "how": "no model found (run the chain, or add it to _book/models.json)"}}


def test_a_broken_models_json_stops_with_the_file_named(rd):
    # the user's own file: guessing past it would quietly use the locator's pick instead of theirs
    os.makedirs(os.path.join(rd, "_book"))
    open(os.path.join(rd, "_book", "models.json"), "w").write('{"WAT": "/x.xlsx",}')
    with pytest.raises(SystemExit, match=r"track-book: _book/models.json is not valid JSON: "):
        names.models(rd, ["WAT"], lambda t: {"status": "build"})


def test_models_json_keys_match_any_case(rd):
    os.makedirs(os.path.join(rd, "_book"))
    json.dump({"wat": "/x/wat_model.xlsx"}, open(os.path.join(rd, "_book", "models.json"), "w"))
    assert names.models(rd, ["WAT"], lambda t: {"status": "build"})["WAT"]["how"] == "models.json"


def test_the_locator_failing_to_run_means_no_model(monkeypatch):
    def boom(*a, **k):
        raise names.subprocess.TimeoutExpired("python3", 300)
    monkeypatch.setattr(names.subprocess, "run", boom)
    assert names.locate("WAT") == {"status": "build"}
