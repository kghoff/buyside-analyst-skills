"""After a real recalculation every link on the tab equals the MOD cell it points at, nothing shows an error, and
every Δ is ours / vendor - 1 (or bps). The check must be able to fail: a link repointed at another MOD cell is named.
One LibreOffice run for the suite."""
import json
import os

import openpyxl
import pytest

import build
import verify


@pytest.fixture(scope="session")
def recalculated(built):
    out, _, work, _ = built
    return out, work, verify.run(out, work)


@pytest.mark.slow
def test_recalculated_tab_ties_out(recalculated):
    r = recalculated[2]
    assert r["problems"] == [], r["problems"]
    assert r["checked_links"] >= 4 * 13                 # 4 lines x (5 forecast + 11 actual periods) minus none


@pytest.mark.slow
def test_a_wrong_link_target_is_caught(recalculated, tmp_path):
    out, work, r = recalculated
    lay = json.load(open(os.path.join(work, "layout.json")))
    ref, tgt = next(iter(lay["links"].items()))
    wb = openpyxl.load_workbook(out)
    c = wb[build.TAB][ref]
    assert c.value == "=" + tgt
    c.value = "=MOD!$D$6"                                # operating income, not the line's own row
    bad = str(tmp_path / "bad.xlsx")
    wb.save(bad)                                         # scratch copy only, never a user file
    problems, _ = verify.compare(bad, r["recalculated"], lay)
    assert any(p.startswith(f"{build.TAB}!{ref} ") for p in problems), problems


def test_compare_flags_a_delta_that_does_not_tie(built, tmp_path):
    """Without LibreOffice: a Δ cell whose cached value is wrong is reported against the two cells it is built from."""
    out, _, work, _ = built
    lay = json.load(open(os.path.join(work, "layout.json")))
    d = next(x for x in lay["deltas"] if x["unit"] == "level")
    wb = openpyxl.load_workbook(out)
    ws = wb[build.TAB]
    ws[d["ours"]].value, ws[d["ref"]].value = 330.0, 0.5         # "recalculated" values: 330 / 300 - 1 is 0.1, not 0.5
    vals = str(tmp_path / "vals.xlsx")
    wb.save(vals)
    problems, _ = verify.compare(out, vals, {"links": {}, "deltas": [d]})
    assert len(problems) == 1 and d["ref"] in problems[0] and "expected" in problems[0]
