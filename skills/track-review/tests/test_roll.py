"""The non-print roll (U-10) changes the user's model only after their approval, once, and never over a file they
saved meanwhile (house rule: shasum before and before copying over; never write while Excel holds it)."""
import hashlib
import os

import pytest

import roll


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def setup(tmp_path, plan=True):
    md = tmp_path / "Models"
    mwf = md / "_model_work" / "forecast"
    mwf.mkdir(parents=True)
    m = md / "DXCM_model.xlsx"
    m.write_bytes(b"model v1")
    if plan:
        (mwf / "forecast_plan.json").write_text('{"rows": []}')
        (mwf / "forecast_headlines.md").write_text("| headline |\n")
    return m, mwf, tmp_path / "work"


def test_prepare_copies_the_plan_twice_and_the_headlines(tmp_path):
    m, mwf, w = setup(tmp_path)
    assert roll.main(["prepare", "--model", str(m), "--mw", str(mwf), "--work", str(w)]) == 0
    assert (w / "forecast_plan.json").read_text() == '{"rows": []}'
    assert (w / "forecast_plan.before.json").read_text() == '{"rows": []}'
    assert (w / "headlines.before.md").read_text() == "| headline |\n"


def test_prepare_without_headlines_says_so(tmp_path):
    m, mwf, w = setup(tmp_path)
    os.remove(mwf / "forecast_headlines.md")
    assert roll.main(["prepare", "--model", str(m), "--mw", str(mwf), "--work", str(w)]) == 0
    assert "No headline table" in (w / "headlines.before.md").read_text()


def test_prepare_refuses_without_a_forecast_plan(tmp_path, capsys):
    m, mwf, w = setup(tmp_path, plan=False)
    assert roll.main(["prepare", "--model", str(m), "--mw", str(mwf), "--work", str(w)]) == 1
    assert "/model-forecast" in capsys.readouterr().out


def finish(m, mwf, w, built, s):
    return roll.main(["finish", "--model", str(m), "--built", str(built), "--sha", s, "--mw", str(mwf),
                      "--work", str(w)])


def test_finish_copies_the_built_model_and_the_plan(tmp_path):
    m, mwf, w = setup(tmp_path)
    s = sha(m)
    roll.main(["prepare", "--model", str(m), "--mw", str(mwf), "--work", str(w)])
    (w / "forecast_plan.json").write_text('{"rows": [1]}')
    (w / "headlines.after.md").write_text("| new |\n")
    built = tmp_path / "laid.xlsx"
    built.write_bytes(b"model v2")
    assert finish(m, mwf, w, built, s) == 0
    assert m.read_bytes() == b"model v2"
    assert (mwf / "forecast_plan.json").read_text() == '{"rows": [1]}'
    assert (mwf / "forecast_headlines.md").read_text() == "| new |\n"


def test_finish_refuses_when_the_user_saved_the_model_meanwhile(tmp_path, capsys):
    m, mwf, w = setup(tmp_path)
    s = sha(m)
    roll.main(["prepare", "--model", str(m), "--mw", str(mwf), "--work", str(w)])
    m.write_bytes(b"model v1, edited by the user")
    built = tmp_path / "laid.xlsx"
    built.write_bytes(b"model v2")
    assert finish(m, mwf, w, built, s) == 1
    assert m.read_bytes() == b"model v1, edited by the user"
    assert (mwf / "forecast_plan.json").read_text() == '{"rows": []}'
    assert "changed" in capsys.readouterr().out


def test_finish_refuses_while_excel_holds_the_file(tmp_path, capsys):
    m, mwf, w = setup(tmp_path)
    s = sha(m)
    roll.main(["prepare", "--model", str(m), "--mw", str(mwf), "--work", str(w)])
    (m.parent / ("~$" + m.name)).write_bytes(b"")
    built = tmp_path / "laid.xlsx"
    built.write_bytes(b"model v2")
    assert finish(m, mwf, w, built, s) == 1
    assert m.read_bytes() == b"model v1"
    assert "Excel" in capsys.readouterr().out


def test_finish_leaves_a_marker_so_a_resume_does_not_redo_the_write(tmp_path, capsys):
    """A stop between the write and the step log (a crash, a closed session) must not run the roll again on a model
    that already has it: the resume reads the marker and the model's sha."""
    import json
    m, mwf, w = setup(tmp_path)
    s = sha(m)
    roll.main(["prepare", "--model", str(m), "--mw", str(mwf), "--work", str(w)])
    (w / "changes.json").write_text('[{"key": "a"}, {"key": "b"}]')
    built = tmp_path / "laid.xlsx"
    built.write_bytes(b"model v2")
    assert roll.main(["resumed", "--model", str(m), "--mw", str(mwf), "--work", str(w)]) == 1
    finish(m, mwf, w, built, s)
    mark = json.loads((w / "finished.json").read_text())
    assert mark["sha"] == sha(m) and mark["changes"] == 2
    capsys.readouterr()
    assert roll.main(["resumed", "--model", str(m), "--mw", str(mwf), "--work", str(w)]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "done"
    m.write_bytes(b"model v2, then edited by the user")
    assert roll.main(["resumed", "--model", str(m), "--mw", str(mwf), "--work", str(w)]) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "changed since"
