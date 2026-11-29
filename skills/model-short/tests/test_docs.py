# skills/model-short/tests/test_docs.py
"""What Claude follows must name every step's script, and the agent's brief must carry every row, type and bucket
the code checks for, or the agent can't pass plan.py."""
import os

import shortmath as sm

SK = os.path.join(os.path.dirname(__file__), "..")
ROOT = os.path.join(SK, "..", "..")


def _read(*p):
    return open(os.path.join(*p)).read()


def test_skill_names_every_script_and_the_safety_steps():
    s = _read(SK, "SKILL.md")
    for x in ("fetch_short.mjs", "context.py", "plan.py", "anchors.py", "build.py", "verify.py", "note.py",
              "shasum", "~$", "short-analyst", "check with PB", "inputs_written.next.json"):
        assert x in s, x


def test_brief_and_assignment_carry_every_row_type_and_bucket():
    b = _read(SK, "references", "short_brief.md") + _read(SK, "references", "assignment.md")
    for rid, *_ in sm.ROWS:
        assert rid in b, rid
    for t in (*sm.TYPES, *sm.BUCKETS, *sm.VERDICTS):
        assert t in b, t


def test_agent_has_no_shell_or_web():
    a = _read(ROOT, "agents", "short-analyst.md")
    tools = [x for x in a.splitlines() if x.startswith("tools:")][0]
    assert "Bash" not in tools and "Web" not in tools


def test_skill_stops_without_a_model_and_every_stop_deletes_the_copies():
    """Keep no copies of the user's model: every way the run can stop after context.py (plan fails, verify fails, the
    model changed) and the normal end delete the recalculated copies and the built copy."""
    s = _read(SK, "SKILL.md")
    assert '"status": "build"' in s and "/model-historicals" in s
    rm = 'rm -rf "$W/out.xlsx" "$W/values" "$W/values_out"'
    step3, step6, step7, step8 = (s.split(f"## Step {n}:")[1].split("## Step")[0] for n in (3, 6, 7, 8))
    assert rm in step3 and rm in step6 and rm in step7
    assert step8.count(rm) >= 2                                   # the shasum stop and the normal end


def _brief_sections():
    """{number: heading text} of short_brief.md's numbered sections."""
    import re
    return {int(m[1]): m[2] for m in re.finditer(r"^## (\d+)\. (.+)$", _read(SK, "references", "short_brief.md"), re.M)}


def test_assignment_cites_the_brief_sections_that_hold_what_it_sends_the_agent_for():
    """The agent follows "short_brief.md, section N" literally; a stale number sends it to the wrong rules (the
    rewrite moved the rows to 3, types and buckets to 5, the verdict rule and house inputs to 13)."""
    import re
    a, sec = _read(SK, "references", "assignment.md"), _brief_sections()
    want = {"scorecard rows": "FEV", "Short type and alpha bucket": "types of shorts", "house value": "house inputs",
            "The rule": "verdict rule", "neighborhood": "neighborhood"}
    for line in a.splitlines():
        for n in re.findall(r"short_brief\.md, section (\d+)", line):
            assert int(n) in sec, (n, line)
            for k, head in want.items():
                if k in line:
                    assert head.lower() in sec[int(n)].lower(), (k, n, sec[int(n)])
    assert len(re.findall(r"short_brief\.md, section \d+", a)) >= 5


def test_brief_no_longer_says_the_code_lags_and_names_the_house_lines():
    """B5 / B6 are built: the brief must not tell the agent to override for them, and must carry the decided lines."""
    b = _read(SK, "references", "short_brief.md")
    for stale in ("does not apply yet", "still named", "in code today", "< 70%"):
        assert stale not in b, stale
    for line in ("75%", "FCF after SBC", "Market return (wedge line)", "Alpha-short R/R line (house, not the book's)",
                 "R-173", "neighborhood"):
        assert line in b, line


def test_brief_carries_the_points_of_maximum_risk_and_the_leverage_rule():
    """R-295 (the eight points of maximum risk) and R-083 (the leverage rule of thumb) were in nothing the agent read."""
    b = _read(SK, "references", "short_brief.md")
    cat = b.split("## 11. Catalysts")[1].split("## 12.")[0]
    assert "R-295" in cat and "points of maximum risk" in cat.lower()
    for item in ("crowded name", "second earnings print after a large acquisition", "hockey-stick",
                 "long-term guidance", "dividend cut", "legislative", "secular or competitive threat",
                 "downgrade cycle"):
        assert item in cat, item
    risk = b.split("## 10. The risk case")[1].split("## 11.")[0]
    assert "R-083" in risk and "LBO" in risk
