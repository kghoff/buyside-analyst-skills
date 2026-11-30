"""A thesis version is the record a post-mortem starts from, so it must carry what the pitch actually said: the call,
the levels, the thesis points with the reviewer's status, the tripwires and the pre-mortem (P-3)."""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "brain"))
import pages  # noqa: E402
import thesis  # noqa: E402

THESIS = os.path.join(os.path.dirname(__file__), "..", "lib", "brain", "thesis.py")

PLAN = {"ticker": "DXCM", "as_of": "2026-11-19", "call": "Watch", "action": "Wait for {buy_price}",
        "numbers": {"price": {"value": 80.19, "shown": "$80.19", "anchor": "Valuation!B5"},
                    "buy_price": {"value": 62.84, "shown": "$62.84", "anchor": "calc"},
                    "nobrainer_price": {"value": 49.43, "shown": "$49.43", "anchor": "calc"}},
        "slides": [{"type": "thesis", "points": [{"head": "Volume runway", "body": "b1"}, {"head": "Set-up", "body": "b2"},
                                                  {"head": "Estimates", "body": "b3"}]},
                   {"type": "risks", "risks": [{"head": "GM misses", "prob": 0.15, "if_hits": "x", "mitigant": "y"}],
                    "tripwires": ["GM below 62%"]},
                   {"type": "catalysts", "calendar": [{"date": "2027-02-11", "event": "Q4 print", "up": 0.08,
                                                       "down": -0.05}]}],
        "stress_test": [{"what_kills_it": "Medicare step", "probability": 0.2, "tell_tale": "ASP"}]}


def test_render_v1_from_a_plan_without_trim():
    md = thesis.render(PLAN, n=1, kind="pitch")
    assert md.startswith("## v1 2026-11-19 (pitch)")
    assert "buy: 62.84" in md and "no-brainer: 49.43" in md and "\ntrim:\n" in md
    assert "Action: Wait for $62.84" in md
    assert "1. Volume runway" in md and "GM below 62%" in md and "Medicare step" in md


def test_review_statuses_are_carried_with_the_pitch_view():
    plan = {**PLAN, "numbers": {**PLAN["numbers"], "trim_price": {"value": 112.0, "shown": "$112.00", "anchor": "Valuation!B80"}},
            "thesis_status": [{"point": 1, "status": "intact", "review_status": "intact", "reason": "r"},
                              {"point": 2, "status": "weakened", "review_status": "broken", "reason": "PM view differs"}]}
    md = thesis.render(plan, n=2, kind="review", review_note="Reviews/2027-01-05 DXCM review.md")
    assert "trim: 112.0" in md
    assert "2. Set-up — weakened (reviewer: broken): PM view differs" in md
    assert "1. Volume runway — intact\n" in md          # the two agree: no reason repeated
    assert "Reviews/2027-01-05 DXCM review.md" in md


def test_from_plan_appends_the_next_version(tmp_path):
    b = pages.ensure(str(tmp_path / "DXCM"), "DXCM")
    assert thesis.add_from_plan(b, PLAN, kind="pitch") == 1
    assert pages.latest_levels(b)["buy"] == 62.84


# why: deck_rule.py reads the last call from the version's "Call:" line, and the levels must stay plain numbers, so a
# version renders exactly the section shape manual/brain.md section 6 gives; and nothing in it may look like a version
# header, or pages.versions would split one version in two
def test_shape_follows_brain_md():
    md = thesis.render({**PLAN, "slides": [{"type": "thesis", "points": [{"head": "## v9 2026-01-01 (pitch)\nx",
                                                                           "body": "b"}]}]}, n=1, kind="pitch")
    heads = [ln for ln in md.splitlines() if ln.startswith("#")]
    assert heads == ["## v1 2026-11-19 (pitch)", "### Call", "### Levels", "### Thesis points", "### Key drivers",
                     "### Risks and tripwires", "### Pre-mortem", "### Catalysts", "### Links"]
    assert md.splitlines()[2] == "Call: Watch" and "Price: $80.19" in md
    assert len(pages.VERSION.findall(md)) == 1


# why: a resumed or repeated write-pitch run must not add the same version twice (the record would show a decision
# that was made once as two); a changed plan on the same day is a new decision and is added
def test_the_same_plan_is_not_added_twice(tmp_path):
    b = pages.ensure(str(tmp_path / "DXCM"), "DXCM")
    assert thesis.add_from_plan(b, PLAN, kind="pitch") == 1
    assert thesis.add_from_plan(b, PLAN, kind="pitch") == 1
    assert len(pages.versions(b)) == 1
    assert thesis.add_from_plan(b, {**PLAN, "call": "Long", "action": "Buy"}, kind="pitch") == 2


# why: ingest.md's backfill and write-pitch's Step 10b call this exact command line
def test_cli_from_plan(tmp_path):
    b = pages.ensure(str(tmp_path / "DXCM"), "DXCM")
    note = tmp_path / "DXCM" / "Reviews" / "2027-01-05 DXCM review.md"
    plan = tmp_path / "pitch_plan.json"
    plan.write_text(json.dumps({**PLAN, "thesis_status": [{"point": 1, "status": "intact", "review_status": "intact",
                                                            "reason": "r"}]}))
    out = subprocess.run([sys.executable, THESIS, "from-plan", "--brain", b, "--plan", str(plan), "--kind", "review",
                          "--review-note", str(note), "--pitch-md", "2027-01-05 DXCM Pitch.md"],
                         capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == {"version": 1}
    v = pages.versions(b)[0]
    assert v["kind"] == "review"
    assert "(<../Reviews/2027-01-05 DXCM review.md>)" in v["text"]      # relative to Brain/, so the link resolves
    assert "(<../Pitch/2027-01-05 DXCM Pitch.md>)" in v["text"]
