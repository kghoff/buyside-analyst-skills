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
