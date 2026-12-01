"""The reviewer's plan is only worth the pitch analyst's reading if every claim traces to a source (R-900), every thesis
point of the last version is judged (a point left out is a point nobody checked), and the reviewer never makes the call
(the pitch analyst is the one caller). These tests fail when any of those slips through."""
import copy
import json
import os
import sys
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "lib", "brain"))
import pages  # noqa: E402
import review_check  # noqa: E402

VERSION = """## v1 2026-11-19 (pitch)
### Call
Call: Watch
Action: buy below 62.84
Price: $70.10
### Levels
buy: 62.84
no-brainer: 55.00
trim:
### Thesis points
1. Volume runway
2. Margin recovery
3. Estimates too low
### Key drivers
### Risks and tripwires
### Pre-mortem
### Catalysts
### Links
"""


def world(tmp_path):
    td = str(tmp_path / "DXCM")
    b = pages.ensure(td, "DXCM")
    pages.add_version(b, VERSION)
    os.makedirs(os.path.join(td, "Earnings Calls", "_md"))
    with open(os.path.join(td, "Earnings Calls", "_md", "call.md"), "w") as f:
        f.write("intro\nWe now expect volume growth of 18%.\nclose\n")
    model = str(tmp_path / "DXCM_model.xlsx")
    with zipfile.ZipFile(model, "w") as z:
        z.writestr("xl/workbook.xml", '<workbook><sheets><sheet name="MOD" sheetId="1"/><sheet name="SUM" sheetId="2"/>'
                                      '<sheet name="Short Check" sheetId="3"/></sheets></workbook>')
    return td, model


A = "Earnings Calls/_md/call.md:2"


def good():
    ev = [{"text": "volume guide raised", "anchor": A}]
    return {
        "ticker": "DXCM", "as_of": "2027-01-05", "since_version": 1, "since_date": "2026-11-19",
        "what_changed": [{"text": "volume guide raised", "anchor": A}],
        "thesis_points": [{"point": i, "head": h, "status": "intact", "evidence": ev, "would_change_it": "a miss"}
                          for i, h in ((1, "Volume runway"), (2, "Margin recovery"), (3, "Estimates too low"))],
        "key_drivers": [{"name": "volume", "base_view_holds": True, "turning": False,
                         "evidence": [{"text": "gm", "anchor": "MOD!CB344"}]}],
        "sell_signals": {"thesis_invalid": {"fires": False, "why": "points intact", "anchor": A},
                         "views_converged": {"fires": False, "ours_vs_street_now": 0.039, "at_last_version": 0.071,
                                             "why": "gap narrowed", "anchor": "SUM!K15; Short Check!B6"},
                         "story_over": {"fires": False, "why": "no deceleration", "anchor": "calc: 18 - 16"}},
        "premortem": [{"item": "Medicare step", "started": False, "evidence": "nothing yet", "anchor": A}],
        "exit_plan": [{"trigger": "second miss", "hit": False, "why": "no miss"}],
        "roll": [{"assumption": "volume_growth", "was": "16%", "proposed": "18%", "anchor": A, "reason": "guide"}],
        "judgment_calls": [],
    }


def run(tmp_path, plan, with_model=True):
    td, model = world(tmp_path)
    return review_check.check(plan, td, model if with_model else None)


def test_a_valid_plan_passes(tmp_path):
    assert run(tmp_path, good()) == []


def test_a_call_anywhere_fails_because_the_reviewer_does_not_make_the_call(tmp_path):
    for key in ("call", "verdict", "action", "buy"):
        p = good()
        p["sell_signals"]["story_over"][key] = "Sell"
        probs = run(tmp_path / key, p)
        assert any("does not make the call" in x for x in probs), (key, probs)


def test_a_thesis_point_of_the_latest_version_left_out_fails(tmp_path):
    p = good()
    p["thesis_points"] = p["thesis_points"][:2]
    assert any("point 3" in x for x in run(tmp_path, p))


def test_a_head_not_as_the_version_wrote_it_fails_because_write_pitch_keys_statuses_to_it(tmp_path):
    p = good()
    p["thesis_points"][0]["head"] = "Volume runway is long"
    assert any("thesis point 1" in x and "head" in x for x in run(tmp_path, p))


def test_a_version_that_carries_statuses_still_reads_its_heads(tmp_path):
    td, model = world(tmp_path)
    b = os.path.join(td, "Brain")
    v2 = VERSION.replace("## v1 2026-11-19 (pitch)", "## v2 2026-12-01 (review)").replace(
        "1. Volume runway", "1. Volume runway \u2014 weakened (reviewer: broken): a reason")
    pages.add_version(b, v2)
    p = good()
    p["since_version"] = 2
    assert review_check.check(p, td, model) == []


def test_a_head_with_its_own_dash_is_read_whole(tmp_path):
    td, model = world(tmp_path)
    v2 = VERSION.replace("## v1 2026-11-19 (pitch)", "## v2 2026-12-01 (review)").replace(
        "1. Volume runway", "1. Volume \u2014 the runway")
    pages.add_version(os.path.join(td, "Brain"), v2)
    p = good()
    p["since_version"] = 2
    p["thesis_points"][0]["head"] = "Volume \u2014 the runway"
    assert review_check.check(p, td, model) == []


def test_a_head_saying_intact_despite_is_read_whole(tmp_path):
    td, model = world(tmp_path)
    v2 = VERSION.replace("## v1 2026-11-19 (pitch)", "## v2 2026-12-01 (review)").replace(
        "1. Volume runway", "1. Volume \u2014 intact despite X")
    pages.add_version(os.path.join(td, "Brain"), v2)
    p = good()
    p["since_version"] = 2
    p["thesis_points"][0]["head"] = "Volume \u2014 intact despite X"
    assert review_check.check(p, td, model) == []


def test_an_anchor_to_a_missing_line_fails(tmp_path):
    p = good()
    p["what_changed"][0]["anchor"] = "Earnings Calls/_md/call.md:40"
    assert any("call.md:40" in x for x in run(tmp_path, p))
    p["what_changed"][0]["anchor"] = "Earnings Calls/_md/nope.md:1"
    assert any("nope.md:1" in x for x in run(tmp_path / "b", p))


def test_an_anchor_into_the_brain_fails_because_the_brain_cites_and_is_not_the_source(tmp_path):
    p = good()
    p["what_changed"][0]["anchor"] = "Brain/plate.md:1"
    assert any("Brain/plate.md:1" in x for x in run(tmp_path, p))


def test_a_cell_on_a_sheet_not_in_the_model_fails(tmp_path):
    p = good()
    p["key_drivers"][0]["evidence"][0]["anchor"] = "Valuation!B3"
    assert any("Valuation" in x for x in run(tmp_path, p))


def test_a_status_outside_the_three_fails(tmp_path):
    p = good()
    p["thesis_points"][1]["status"] = "fine"
    assert any("status" in x and "fine" in x for x in run(tmp_path, p))


def test_a_roll_proposal_without_an_anchor_fails(tmp_path):
    p = good()
    del p["roll"][0]["anchor"]
    assert any("roll 1" in x and "anchor" in x for x in run(tmp_path, p))


def test_since_version_must_be_the_latest_version(tmp_path):
    p = good()
    p["since_version"] = 2
    assert any("since_version" in x for x in run(tmp_path, p))


def test_cli_prints_review_ok_and_exits_zero(tmp_path, capsys):
    td, model = world(tmp_path)
    f = tmp_path / "review_plan.json"
    f.write_text(json.dumps(good()))
    assert review_check.main(["--plan", str(f), "--ticker-dir", td, "--model", model]) == 0
    assert capsys.readouterr().out.strip() == "review OK"
    bad = copy.deepcopy(good())
    bad["call"] = "Buy"
    f.write_text(json.dumps(bad))
    assert review_check.main(["--plan", str(f), "--ticker-dir", td, "--model", model]) == 1


def test_every_recorded_key_driver_is_judged(tmp_path):
    """A key driver nobody checked is how the Endo loss happened: the driver was turning and nobody looked (R-300)."""
    td, model = world(tmp_path)
    os.makedirs(os.path.join(td, "Filings Research", "_work"))
    with open(os.path.join(td, "Filings Research", "_work", "drivers.md"), "w") as f:
        f.write("### Driver 1: Volume\n...\n### Driver 2: Gross margin\n")
    probs = review_check.check(good(), td, model)
    assert any("Gross margin" in x for x in probs) and not any("'Volume'" in x for x in probs)


def test_an_empty_exit_plan_fails(tmp_path):
    p = good()
    p["exit_plan"] = []
    assert any("exit_plan" in x for x in run(tmp_path, p))


def test_an_empty_premortem_fails_when_the_version_lists_one(tmp_path):
    td, model = world(tmp_path)
    v2 = VERSION.replace("## v1 2026-11-19 (pitch)", "## v2 2026-12-01 (review)").replace(
        "### Pre-mortem\n", "### Pre-mortem\n- Medicare step (our probability 20%)\n")
    pages.add_version(os.path.join(td, "Brain"), v2)
    p = good()
    p["since_version"] = 2
    assert review_check.check(p, td, model) == []
    p["premortem"] = []
    assert any("premortem" in x for x in review_check.check(p, td, model))
    assert run(tmp_path / "b", dict(good(), premortem=[])) == []
