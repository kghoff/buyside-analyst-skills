"""LibreOffice must agree with Python on every formula and link, no tab may hold an error, every chart must have data,
and nothing else in the workbook may change (spec 8, 9). One slow test builds and verifies once (the suite's only
LibreOffice start); the small rules verify relies on are checked without it."""
import os

import pytest

import build
import verify


def test_close_rules():
    assert verify.close(None, "") and verify.close("", None) and verify.close(None, None)
    assert verify.close("OK", "OK") and not verify.close("CHECK", "OK")
    assert verify.close(16.0000001, 16.0) and not verify.close(16.1, 16.0) and not verify.close("16", 16.0)


@pytest.mark.slow
def test_build_verifies(tmp_path, fake_run, seed_file):
    w = str(tmp_path / "w")
    rep = build.build(w, os.path.join(w, "out.xlsx"), str(tmp_path), run=fake_run, seed=seed_file)
    r = verify.run(rep["workbook"], rep["out"], w)
    assert r["ok"], {k: r[k] for k in ("failed", "errors", "empty_charts", "changed_parts", "tabs_missing")}
    assert r["checked"] > 1000 and r["charts"] == 13 and not r["empty_charts"]
    assert r["png"].endswith("market.png") and os.path.exists(r["png"]), r["png"]
