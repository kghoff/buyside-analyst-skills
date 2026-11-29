"""The agent's driver sets go through model-dcf's own math (so the scenario table matches the DCF tab exactly); the
compact forms expand like model-dcf's fades; a name model-dcf doesn't know is refused, not ignored."""
import json
import os
import subprocess
import sys

import pytest

import scenarios
from conftest import SCRIPTS

EVAL = os.path.join(SCRIPTS, "scenario_eval.py")
YEARS = ["2031E", "2032E", "2033E"]
BASE = {"Revenue": {y: 0.10 for y in YEARS}, "dgm": {y: 0.0 for y in YEARS}, "wacc": 0.08, "tv_mult": 10.0}


def test_expand_forms():
    names = ["Revenue", "dgm", "wacc", "tv_mult"]
    out = scenarios.expand({"Revenue": {"from": 0.2, "to": 0.05, "over": 2}, "dgm": 25}, BASE, YEARS, names)
    assert out["Revenue"] == pytest.approx({"2031E": 0.125, "2032E": 0.05, "2033E": 0.05})
    assert out["dgm"] == {y: 25 for y in YEARS} and out["wacc"] == 0.08 and out["tv_mult"] == 10.0   # the user's
    part = scenarios.expand({"Revenue": {"years": {"2032E": 0.3}}}, BASE, YEARS, names)
    assert part["Revenue"] == {"2031E": 0.10, "2032E": 0.3, "2033E": 0.10}
    assert BASE["Revenue"]["2032E"] == 0.10                 # the user's inputs are never mutated


@pytest.mark.parametrize("name, v", [("wacc", 0.09), ("tv_mult", 12.0)])
def test_cases_cannot_move_wacc_or_the_terminal_multiple(name, v):
    """R-191 (decided D-A, 2026-11-28): a case is built on the drivers, never on WACC or the exit multiple. Choosing a
    WACC is choosing a multiple, so a bull case that lifts the multiple (or a bear that raises WACC) proves nothing
    about the business. Both stay the user's DCF inputs in all three cases."""
    with pytest.raises(ValueError, match="cases move the drivers; WACC and the terminal multiple are the user's DCF "
                                         "inputs"):
        scenarios.expand({name: v}, BASE, YEARS, ["Revenue", "dgm", "wacc", "tv_mult"])


def test_unknown_name_refused():
    with pytest.raises(ValueError, match="allowed"):
        scenarios.expand({"Units": 0.1}, BASE, YEARS, ["Revenue", "dgm", "wacc", "tv_mult"])


def test_bad_year_refused():
    """A year outside the input years would be silently ignored by model-dcf's math, so it is refused here."""
    with pytest.raises(ValueError, match="2030E"):
        scenarios.expand({"Revenue": {"years": {"2030E": 0.3}}}, BASE, YEARS, ["Revenue", "dgm", "wacc", "tv_mult"])


@pytest.mark.parametrize("fade, err", [
    ({"from": 0.2, "to": 0.05, "over": 0}, "over"), ({"from": 0.2, "to": 0.05, "over": 2.5}, "over"),
    ({"from": 0.2, "to": 0.05, "over": "3"}, "over"), ({"from": "0.2", "to": 0.05, "over": 2}, "from"),
    ({"from": 0.2, "to": None, "over": 2}, "to")])
def test_bad_fade_refused(fade, err):
    """A bad fade is the skill's ValueError naming the input (the agent reads it and fixes its try), not a crash."""
    with pytest.raises(ValueError, match=f"Revenue.*{err}"):
        scenarios.expand({"Revenue": fade}, BASE, YEARS, ["Revenue", "dgm", "wacc", "tv_mult"])


def _run(*args, check=True):
    return subprocess.run([sys.executable, "-I", EVAL, *args], capture_output=True, text=True, check=check)


@pytest.fixture(scope="module")
def dcf(fixture_model, tmp_path_factory):
    d = str(tmp_path_factory.mktemp("dcf") / "dcf.json")
    w = tmp_path_factory.mktemp("work")
    _run("context", "--model", fixture_model, "--out", d, "--work", str(w))
    assert not (w / "dcf_stale").exists()           # a stale check's recalc is cleaned out of the work dir
    return d, json.load(open(d))


@pytest.mark.slow
def test_context_matches_dcf_tab(dcf):
    """The bridge reads the same inputs and value the DCF tab shows; the tab's cells are found by layout, not hardcoded."""
    _, c = dcf
    # G0.4 (2026-11-28): the value model-valuation sets against prices is the DCF value at the price date, the year-0-end
    # value ($72.72 on this fixture since G4.5: capex on sales-to-capital; $67.92 before) rolled back from 2026-12-31 to the last close (2026-11-04) at the 8% WACC
    assert c["valuation_date"] == "2026-12-31" and c["tau"] == pytest.approx(57 / 365.25)
    assert c["value_year_end"] == pytest.approx(72.72, abs=0.05)
    assert c["value_per_share"] == pytest.approx(c["value_year_end"] / (1 + c["inputs"]["wacc"]) ** c["tau"])
    assert c["value_per_share"] == pytest.approx(71.85, abs=0.05)
    assert "stale" not in c
    assert c["refs"]["vps"].startswith("DCF!$C$") and c["refs"]["price"].startswith("DCF!$C$")
    assert c["names"][-2:] == ["wacc", "tv_mult"] and "dgm" in c["names"]
    assert "stc" in c["names"] and "capex_pct" not in c["names"]      # G4.5: capital grows with revenue
    assert c["input_years"][-1].startswith(str(int(c["ctx"]["year0"][:4]) + 30))
    assert c["fade_years"] == 10                    # model-dcf's own fade length, passed on (not hardcoded here)


@pytest.mark.slow
def test_eval_matches_dcf_tab_for_unchanged_base(dcf, tmp_path):
    d, c = dcf
    t = tmp_path / "try_1.json"
    t.write_text(json.dumps({"round": 1, "final": False, "why": "x", "cases": {
        "base": {"inputs": {}, "story": "s"}, "bull": {"inputs": {"dgm": 50}, "story": "s"},
        "bear": {"inputs": {"dgm": -50}, "story": "s"}}}))
    out = str(tmp_path / "r.json")
    _run("eval", "--dcf", d, "--try", str(t), "--ntm-eps", "2.5", "--ntm1-eps", "3.0", "--out", out)
    r = json.load(open(out))
    assert r["base"]["value_per_share"] == pytest.approx(c["value_per_share"], abs=1e-9)
    assert r["bull"]["value_per_share"] > r["base"]["value_per_share"] > r["bear"]["value_per_share"]
    assert r["base"]["implied_pe_ntm"] == pytest.approx(r["base"]["value_per_share"] / 2.5)
    assert r["base"]["pct_vs_price"] == pytest.approx(c["value_per_share"] / c["price"]["last"]["value"] - 1)
    # the reverse DCF on the base case: at the user's own inputs the base case's value at the price date is not today's
    # price, so drivers move; solving it on the year-end value would ask too little of them
    assert r["implied"]["price"] == c["price"]["last"]["value"]
    assert set(r["implied"]) >= {"price"}


@pytest.mark.slow
def test_eval_requires_all_three_cases(dcf, tmp_path):
    d, _ = dcf
    t = tmp_path / "try_1.json"
    t.write_text(json.dumps({"round": 1, "cases": {"base": {"inputs": {}}}}))
    p = _run("eval", "--dcf", d, "--try", str(t), "--ntm-eps", "2.5", "--ntm1-eps", "3.0",
             "--out", str(tmp_path / "r.json"), check=False)
    assert p.returncode != 0 and "bull" in p.stderr


@pytest.mark.slow
def test_typecheck_types_every_input(fixture_model, dcf, tmp_path):
    """Each case changes a revenue driver, the gross-margin change and capital (sales-to-capital; cases never move WACC
    or the terminal multiple, R-191), with the value eval gives for exactly those inputs: the tab only matches if typecheck really
    typed all three rows, so a typecheck that skips one is caught."""
    d, c = dcf
    drv = c["names"][0]
    y0 = c["input_years"][0]
    stc = c["inputs"]["stc"][y0]           # higher = less capital per growth dollar
    cases = {"base": {"inputs": {}},
             "bull": {"inputs": {"dgm": 30, "stc": stc * 1.5,
                                 drv: {"years": {y0: c["inputs"][drv][y0] + 0.05}}}},
             "bear": {"inputs": {"dgm": -30, "stc": stc * 0.5,
                                 drv: {"from": c["inputs"][drv][y0] - 0.03, "to": 0.0, "over": 5}}}}
    t = tmp_path / "try.json"
    t.write_text(json.dumps({"cases": cases}))
    r = str(tmp_path / "r.json")
    _run("eval", "--dcf", d, "--try", str(t), "--ntm-eps", "2.5", "--ntm1-eps", "3.0", "--out", r)
    got = json.load(open(r))
    for n in ("bull", "bear"):          # each change moves the value: the check below means something
        assert abs(got[n]["value_per_share"] - c["value_per_share"]) > 1
    plan = {"scenarios": {"final": {n: {"value_per_share": got[n]["value_per_share"], "inputs": cases[n]["inputs"]}
                                    for n in scenarios.CASES}}}
    pp = tmp_path / "plan.json"
    pp.write_text(json.dumps(plan))
    p = _run("typecheck", "--after", fixture_model, "--dcf", d, "--plan", str(pp), "--work", str(tmp_path / "w"),
             check=False)
    rep = json.loads(p.stdout)
    assert rep == {"checked": 3, "problems": []} and p.returncode == 0


@pytest.mark.slow
def test_typecheck_catches_wrong_value(fixture_model, dcf, tmp_path):
    """A plan value the tab doesn't reproduce is flagged."""
    d, c = dcf
    plan = {"scenarios": {"final": {
        "base": {"value_per_share": c["value_per_share"], "inputs": {}},
        "bull": {"value_per_share": c["value_per_share"] + 5, "inputs": {}},   # wrong on purpose: the tab gives base's value
        # (WACC and the terminal multiple are locked in cases since 2026-11-28, so the value is what is wrong here)
        "bear": {"value_per_share": c["value_per_share"], "inputs": {}}}}}
    pp = tmp_path / "plan.json"
    pp.write_text(json.dumps(plan))
    p = _run("typecheck", "--after", fixture_model, "--dcf", d, "--plan", str(pp), "--work", str(tmp_path / "w"),
             check=False)
    rep = json.loads(p.stdout)
    assert rep["checked"] == 3 and p.returncode == 1
    assert len(rep["problems"]) == 1 and "bull" in rep["problems"][0]


@pytest.mark.slow
def test_a_dcf_tab_with_the_old_capex_row_stops_the_bridge(tmp_path):
    """G4.5 replaced 'Capex % of revenue' with sales-to-capital. A tab still carrying the old row would have the
    scenarios typed into the wrong cells, so the bridge calls it stale and names the row (rerun /model-dcf)."""
    import shutil
    from conftest import REFERENCE, put_manifest
    m = str(tmp_path / "TEST_model.xlsx")
    shutil.copy(REFERENCE, m)
    put_manifest(tmp_path)
    d = str(tmp_path / "dcf.json")
    _run("context", "--model", m, "--out", d, "--work", str(tmp_path / "w"))
    assert "Capex % of revenue" in json.load(open(d))["stale"]
