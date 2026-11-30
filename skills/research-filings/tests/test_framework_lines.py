"""The report can only carry what the outline and framework ask for. The moat is a required field of every quality
section (R-074); this skill reads only company documents, so peer-relative quality belongs to the street research
(R-070); and three rules of thumb the book gives as numbers (occupancy R-079, leverage R-083, dividend payout R-114)
must reach the writers."""
import os
import re

REF = os.path.join(os.path.dirname(__file__), "..", "references")


def _read(f):
    return open(os.path.join(REF, f), encoding="utf-8").read()


def test_outline_section_02_requires_the_quality_and_moat_heading():
    o = _read("report_outline.md")
    sec02 = re.search(r"## 02 .*?(?=\n## 03 )", o, re.S).group(0)
    assert "### Quality: the four checks and the moat (named, with durability)" in sec02
    assert "required" in sec02.lower()


def test_framework_leaves_peer_relative_quality_to_the_street_research():
    f = _read("framework.md")
    part2 = re.search(r"## Part 2.*?(?=\n## Part 3)", f, re.S).group(0)
    assert "R-070" in part2 and "street research" in part2 and "own history" in part2


def test_framework_carries_occupancy_leverage_and_payout_rules_of_thumb():
    f = _read("framework.md")
    assert "R-079" in f and "10%" in f and "15%" in f
    assert "R-083" in f and "2–3x" in f and "5x" in f
    assert "R-114" in f and "1–2.5%" in f


def _section(o, n, nxt):
    return re.search(rf"## {n} .*?(?=\n## {nxt} )", o, re.S).group(0)


def test_outline_section_04_requires_the_management_judgment_and_the_tone_baseline():
    """N4 (research-management) was folded into this report instead of becoming a skill (2026-11-30): the six
    dimensions and the right manager for the seat (R-102, R-103) and the twelve-call tone baseline (R-106) were only
    framework reading, so a report could skip them. They are required sub-sections now, and a new CEO is named with
    the previous company's playbook handed to the gaps."""
    o = _read("report_outline.md")
    sec04 = _section(o, "04", "05")
    assert "### The six dimensions and the right manager for the seat" in sec04
    assert "R-102" in sec04 and "R-103" in sec04
    assert "### Tone over the last twelve calls" in sec04 and "R-106" in sec04
    assert "option strikes" in sec04.lower() and "R-109" in sec04
    assert "new CEO" in sec04 and "previous company" in sec04


def test_outline_section_03_answers_the_capital_deployment_questions():
    """R-117: every write-up answers self-funding, the FCF-per-share trajectory and where each FCF dollar goes at what
    return; R-113: buyback prices paid are shown, while the judgment against our value is left to Valuation and the
    pitch (this report has no value of its own)."""
    sec03 = _section(_read("report_outline.md"), "03", "04")
    assert "R-117" in sec03 and "FCF per share" in sec03 and "self-funding" in sec03
    assert "R-113" in sec03 and "Purchases of Equity Securities" in sec03 and "model-valuation" in sec03


def test_outline_gaps_carry_the_new_ceo_playbook():
    sec08 = _section(_read("report_outline.md"), "08", "09")
    assert "previous company" in sec08 and "/collect-documents" in sec08
