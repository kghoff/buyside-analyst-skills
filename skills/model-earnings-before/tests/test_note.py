# skills/model-earnings-before/tests/test_note.py
"""The note tells the user the call, the rule, every set-up side, risk score and judgment call (a call the user never
hears about is the worst outcome), with numbers as the tab shows them and a cover the PDF puts a contents page after."""
import json
import os

import build
import earnmath as em
import note


def test_note_sections_and_calls(model, work, tmp_path):
    build.build(model, work, "TEST", str(tmp_path / "o.xlsx"), variance="consensus")
    md = open(note.write_md(work, "TEST", str(tmp_path), "2026-11-18")).read()
    assert '<div class="cover">' in md
    heads = ("## 1. What this print will tell us about the thesis", "## 2. Net", "## 3. Set-up",
             "## 4. Last quarter", "## 5. Since the last print", "## 6. Expectations", "## 7. Model checks",
             "## 8. Variance", "## 9. Risk / reward", "## 10. Judgment calls and flags")
    for h in heads:                                  # the house seat (neither) leads with the thesis checkpoint
        assert h in md, h
    assert [md.index(h) for h in heads] == sorted(md.index(h) for h in heads)
    assert "**hold** (the rule says **hold**)" in md
    assert "Hockey stick" in md and "Revenue" in md                       # the flag that fired, in plain English
    assert "estimated" in md                                              # the report date is an estimate
    plan = json.load(open(os.path.join(work, "earnings_plan.json")))
    for k, x in plan["inputs"].items():
        assert x["reason"][:30] in md, k
    for c in plan["judgment_calls"]:
        assert c in md
    assert "demand remains solid" in md and "Investor Events/_md/TEST 2026-11-10 conference.md:2" in md
    assert "On the Consensus tab" in md


def test_note_says_when_the_user_overrode_the_stance(model, work, tmp_path):
    build.build(model, work, "TEST", str(tmp_path / "o.xlsx"), variance="earnings")
    p = os.path.join(work, "layout.json")
    lay = json.load(open(p))
    lay["users"] = [build.LABEL["stance"]]
    lay["used"][build.LABEL["stance"]] = "add"
    json.dump(lay, open(p, "w"))
    md = open(note.write_md(work, "TEST", str(tmp_path), "2026-11-18")).read()
    assert "**add** (the rule says **hold**). **You changed this.**" in md


def test_note_prints_a_users_formula_input_at_its_value(model, work, tmp_path):
    """The user typed a formula over an input (=Multiples!$H$7): the note shows the value it works out to, as the
    tab does, never n/a."""
    build.build(model, work, "TEST", str(tmp_path / "o.xlsx"), variance="earnings")
    p = os.path.join(work, "layout.json")
    lay = json.load(open(p))
    lay["used"][build.LABEL["up_pe"]] = "=Multiples!$H$7"
    lay["calc"]["inputs"]["up_pe"] = 22.0
    json.dump(lay, open(p, "w"))
    md = open(note.write_md(work, "TEST", str(tmp_path), "2026-11-18")).read()
    assert "| Upside case | 22.0x |" in md


def test_note_with_an_empty_variance_block(model, work, tmp_path):
    build.build(model, work, "TEST", str(tmp_path / "o.xlsx"), variance="earnings")
    p = os.path.join(work, "layout.json")
    lay = json.load(open(p))
    lay["variance"] = {"where": "consensus", "rows": []}
    json.dump(lay, open(p, "w"))
    md = open(note.write_md(work, "TEST", str(tmp_path), "2026-11-18")).read()
    assert "In the Consensus tab's variance block" in md


def test_offense_note_leads_with_the_call_and_flags_nothing(model, work, tmp_path):
    """On offense the seat plays the print: the note leads with the net and the stance, as a trade preview does,
    and the checkpoint comes after the risk / reward (R-262)."""
    build.build(model, work, "TEST", str(tmp_path / "o.xlsx"), variance="earnings")
    p = os.path.join(work, "layout.json")
    lay = json.load(open(p))
    lay["calc"]["orientation"] = "offense"
    json.dump(lay, open(p, "w"))
    md = open(note.write_md(work, "TEST", str(tmp_path), "2026-11-18")).read()
    assert md.index("## 1. Net") < md.index("## 9. What this print will tell us about the thesis")
    assert "offense case" not in md.split("## 2.", 1)[0]


def test_an_add_under_neither_is_flagged_in_the_note(model, work, tmp_path):
    """The stance rule is unchanged; under neither / defense an add carries the offense-case flag where the PM reads
    the stance, and again in the judgment calls (a call the user never hears about is the worst outcome)."""
    build.build(model, work, "TEST", str(tmp_path / "o.xlsx"), variance="earnings")
    p = os.path.join(work, "layout.json")
    lay = json.load(open(p))
    lay["used"][build.LABEL["stance"]] = "add"
    lay["calc"]["orientation_flag"] = em.OFFENSE_FLAG
    json.dump(lay, open(p, "w"))
    md = open(note.write_md(work, "TEST", str(tmp_path), "2026-11-18")).read()
    net = md.split("## 2. Net", 1)[1].split("\n## ", 1)[0]
    assert em.OFFENSE_FLAG in net
    assert em.OFFENSE_FLAG in md.split("## 10. Judgment calls and flags", 1)[1]


def test_note_says_the_eps_basis_and_the_new_checks(model, work, tmp_path):
    """R-905: the preview note says each side's EPS basis and, when they differ, that the EPS variance is partly the
    GAAP / non-GAAP gap. R-272 / R-149: a hockey stick in the consensus quarter and a tax rate off its average are
    named in the model checks."""
    p = os.path.join(work, "context.json")
    ctx = json.load(open(p))
    ctx["eps_basis"] = {"ours": "GAAP diluted", "street": "non-GAAP (adjusted)", "status": "differ"}
    ctx["checks"]["consensus_hockey"]["cells"]["hockey"] = "yes"
    ctx["checks"]["tax"] = {"rate": {"formula": "x", "value": 0.12}, "avg": {"formula": "y", "value": 0.21}}
    json.dump(ctx, open(p, "w"))
    build.build(model, work, "TEST", str(tmp_path / "o.xlsx"), variance="earnings")
    md = open(note.write_md(work, "TEST", str(tmp_path), "2026-11-18")).read()
    var = md.split("Variance\n", 1)[1].split("\n## ", 1)[0]
    assert "EPS basis: ours GAAP diluted" in var and "the bases differ" in var
    checks = md.split("Model checks\n", 1)[1].split("\n## ", 1)[0]
    assert "consensus quarter" in checks and "12.0%" in checks and "21.0%" in checks
