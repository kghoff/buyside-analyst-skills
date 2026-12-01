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


STATUS = [{"point": 1, "head": "Volume runway", "status": "intact", "review_status": "intact", "reason": ""},
          {"point": 2, "head": "Set-up", "status": "weakened", "review_status": "broken",
           "reason": "PM view differs on the guide"},
          {"point": 3, "head": "Estimates", "status": "replaced by 3", "review_status": "weakened",
           "reason": "now about margins"},
          {"point": 4, "head": "Old point", "status": "dropped", "review_status": "broken", "reason": "gone for good"}]


def test_review_statuses_are_carried_with_the_pitch_view():
    """The statuses are keyed to the previous version's points, so a dropped or replaced point leaves a trace."""
    plan = {**PLAN, "numbers": {**PLAN["numbers"], "trim_price": {"value": 112.0, "shown": "$112.00", "anchor": "Valuation!B80"}},
            "thesis_status": STATUS}
    md = thesis.render(plan, n=2, kind="review", review_note="Reviews/2027-01-05 DXCM review.md")
    assert "trim: 112.00" in md                      # the precision the pitch showed
    since = md.split("### Since the last version\n", 1)[1].split("\n### ", 1)[0].splitlines()
    assert since == ["- v1 point 1, Volume runway — intact (reviewer: intact)",
                     "- v1 point 2, Set-up — weakened (reviewer: broken): PM view differs on the guide",
                     "- v1 point 3, Estimates — replaced by 3 (reviewer: weakened): now about margins",
                     "- v1 point 4, Old point — dropped (reviewer: broken): gone for good"]
    assert "\n1. Volume runway\n2. Set-up\n3. Estimates\n" in md           # this version's points, plain
    assert "Reviews/2027-01-05 DXCM review.md" in md


# why: the review judged each key driver (base view holds, turning); the version records it beside the call it fed
def test_key_drivers_come_from_the_review_plan():
    rp = {"key_drivers": [{"name": "gross margin", "base_view_holds": True, "turning": False},
                          {"name": "volume", "base_view_holds": False, "turning": True}]}
    md = thesis.render(PLAN, n=2, kind="review", review_plan=rp)
    drivers = md.split("### Key drivers\n", 1)[1].split("\n### ", 1)[0].splitlines()
    assert drivers[:2] == ["- gross margin — base view holds: yes; turning: no",
                           "- volume — base view holds: no; turning: yes"]
    assert "base view" not in thesis.render(PLAN, n=1, kind="pitch").split("### Key drivers", 1)[1].split("###")[0]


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
    md = thesis.render({**PLAN, "thesis_status": STATUS}, n=2, kind="pitch")
    assert [ln for ln in md.splitlines() if ln.startswith("###")][2:4] == ["### Thesis points",
                                                                           "### Since the last version"]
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
    plan.write_text(json.dumps({**PLAN, "thesis_status": STATUS[:1]}))
    rp = tmp_path / "review_plan.json"
    rp.write_text(json.dumps({"key_drivers": [{"name": "volume", "base_view_holds": True, "turning": True}]}))
    out = subprocess.run([sys.executable, THESIS, "from-plan", "--brain", b, "--plan", str(plan), "--kind", "review",
                          "--review-note", str(note), "--pitch-md", "2027-01-05 DXCM Pitch.md",
                          "--review-plan", str(rp)],
                         capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == {"version": 1, "notes": []}
    v = pages.versions(b)[0]
    assert v["kind"] == "review"
    assert "(<../Reviews/2027-01-05 DXCM review.md>)" in v["text"]      # relative to Brain/, so the link resolves
    assert "(<../Pitch/2027-01-05 DXCM Pitch.md>)" in v["text"]
    assert "- volume — base view holds: yes; turning: yes" in v["text"]


# ---- plans written before 2026-11-29 (no stress_test, no catalyst calendar) ----
def _section(md, name):
    return md.split(f"### {name}\n", 1)[1].split("\n### ", 1)[0].splitlines()


OLD = {k: v for k, v in PLAN.items() if k not in ("stress_test", "slides")}
OLD["slides"] = [
    {"type": "thesis", "points": [{"head": "Volume runway", "body": "b1"}]},
    {"type": "support", "title": "Pre-mortem", "layout": "two_column", "takeaway": "Pricing is the way it fails",
     "left": {"head": "Most likely reason", "bullets": ["Medicare step", "ASP erodes"]},
     "right": {"head": "What we do", "bullets": ["Trim at {trim_price}"]}},
    {"type": "catalysts", "bullets": ["Feb 11: Q4 print", "Mar: investor day"], "tripwires": ["GM below 62%"]}]


# why: a post-mortem later needs the pre-mortem as it stood; a plan from before the structured field must not silently
# lose the pitch's own pre-mortem slide or its dated events
def test_old_plan_takes_the_premortem_and_catalysts_from_the_slides():
    md = thesis.render(OLD, n=1, kind="pitch")
    assert _section(md, "Pre-mortem") == [
        "- (from the pitch's pre-mortem slide: this plan predates the structured pre-mortem, so no probabilities "
        "or tell-tales)",
        "- Pricing is the way it fails",
        "- Most likely reason: Medicare step", "- Most likely reason: ASP erodes", "- What we do: Trim at {trim_price}"]
    assert _section(md, "Catalysts") == [
        "- (from the pitch's catalysts slide: no per-catalyst estimates in this older plan)",
        "- Feb 11: Q4 print", "- Mar: investor day"]


# why: a one-column old pre-mortem slide lists its bullets; the title match ignores case and the hyphen
def test_old_single_column_premortem_slide():
    plan = {**OLD, "slides": [{"type": "appendix", "title": "PREMORTEM: how it dies", "bullets": ["Share loss"]}]}
    assert _section(thesis.render(plan, 1, "pitch"), "Pre-mortem")[1:] == ["- Share loss"]


# why: an empty section reads as "nobody thought about it"; say outright that the plan had none, and tell the caller
def test_plan_with_neither_says_none_and_returns_notes(tmp_path):
    bare = {**OLD, "slides": [{"type": "thesis", "points": []}]}
    md = thesis.render(bare, 1, "pitch")
    assert _section(md, "Pre-mortem") == ["- None in the pitch plan."]
    assert _section(md, "Catalysts") == ["- None in the pitch plan."]
    assert thesis.plan_notes(bare) == ["no pre-mortem in the pitch plan", "no catalysts in the pitch plan"]
    assert thesis.plan_notes(OLD) == ["pre-mortem taken from the pitch's pre-mortem slide (an older plan)",
                                      "catalysts taken from the pitch's catalysts slide (an older plan)"]
    assert thesis.plan_notes(PLAN) == []
    b = pages.ensure(str(tmp_path / "X"), "X")
    assert thesis.add_from_plan(b, bare, kind="pitch") == 1
    assert thesis.add_from_plan(b, bare, kind="pitch") == 1 and len(pages.versions(b)) == 1


# why: the CLI is what write-pitch and the backfill run; the user must hear the notes
def test_cli_prints_notes(tmp_path):
    b = pages.ensure(str(tmp_path / "X"), "X")
    p = tmp_path / "plan.json"
    p.write_text(json.dumps(OLD))
    out = subprocess.run([sys.executable, THESIS, "from-plan", "--brain", b, "--plan", str(p), "--kind", "pitch"],
                         capture_output=True, text=True, check=True).stdout
    got = json.loads(out)
    assert got["version"] == 1 and len(got["notes"]) == 2


# why: a new-format plan never touches the fallbacks
def test_new_format_plan_unchanged():
    md = thesis.render(PLAN, 1, "pitch")
    assert _section(md, "Pre-mortem") == ["- Medicare step (our probability 20%); tell-tale: ASP"]
    assert _section(md, "Catalysts")[0].startswith("- 2027-02-11 Q4 print")
