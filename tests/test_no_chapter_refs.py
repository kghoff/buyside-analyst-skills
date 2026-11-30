"""What the agents read must not cite course or book chapter numbers. The user's book numbers its chapters
differently from the course these skills were first built from, so "chapter 11" or "§14.2" would send an agent to
the wrong place. Section pointers into our own reports ("Filings research §10.2", "the forecast section's §6.1") and the spec ("spec §7") are fine."""
import glob
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), "..")
FILES = (glob.glob(os.path.join(ROOT, "agents", "*.md")) + glob.glob(os.path.join(ROOT, "skills", "*", "SKILL.md"))
         + glob.glob(os.path.join(ROOT, "skills", "*", "references", "*.md"))
         + glob.glob(os.path.join(ROOT, "manual", "*.md"))
         + glob.glob(os.path.join(ROOT, "lib", "brain", "*.md"))
         + glob.glob(os.path.join(ROOT, "lib", "brain", "references", "*.md")))
BAD = [re.compile(r"\bchapter\b", re.I), re.compile(r"\bthe course\b", re.I),
       re.compile(r"(?<!research )(?<!spec )(?<!, )(?<!section's )§\d")]


def test_agent_facing_text_names_no_chapter():
    assert len(FILES) > 20                                   # the glob found the files, so the test can fail
    hits = [f"{os.path.relpath(p, ROOT)}:{i}: {line.strip()[:100]}"
            for p in FILES for i, line in enumerate(open(p), 1) if any(b.search(line) for b in BAD)]
    assert not hits, "\n".join(hits)
