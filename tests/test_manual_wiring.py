"""Every agent on the team must start from the same house manual (manual/core.md), or the team stops thinking as
one mind: an agent that never read it falls back to generic habits (forecasting to guidance, ranking the sell side
first, valuing on FCF that adds stock comp back). These tests fail when a prompt, an agent or a skill drops the
wiring, and when a new prompt is added without deciding whether it reads the whole manual or its one-page summary."""
import glob
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), "..")
MANUAL = os.path.join(ROOT, "manual")


def _read(*p):
    return open(os.path.join(ROOT, *p)).read()


# Every agent prompt, and what it must read first. "full" = all of core.md (judgment work); "summary" = its one-page
# summary (mechanical work: reading, converting, checking, fetching). The brief named must be in the prompt's header.
PROMPTS = {
    "research-filings/references/reader_prompt.md": ("summary", "framework.md"),
    "research-filings/references/digest_prompt.md": ("summary", None),
    "research-filings/references/driver_prompt.md": ("full", "driver_brief.md"),
    "research-filings/references/pm_review_prompt.md": ("full", "driver_brief.md"),
    "research-filings/references/visuals_prompt.md": ("summary", None),
    "research-filings/references/writer_prompt.md": ("full", "framework.md"),
    "research-filings/references/checker_prompt.md": ("summary", None),
    "research-filings/references/handoff_prompt.md": ("summary", None),
    "research-street/references/ledger_prompt.md": ("summary", "street_brief.md"),
    "research-street/references/sellside_reader_prompt.md": ("summary", "street_brief.md"),
    "research-street/references/expert_reader_prompt.md": ("summary", "street_brief.md"),
    "research-street/references/researcher_prompt.md": ("summary", "street_brief.md"),
    "research-street/references/synthesis_prompt.md": ("full", "street_brief.md"),
    "research-street/references/pm_review_prompt.md": ("full", "street_brief.md"),
    "research-street/references/writer_prompt.md": ("full", "street_brief.md"),
    "research-street/references/visuals_prompt.md": ("summary", None),
    "research-street/references/checker_prompt.md": ("summary", None),
    "model-forecast/references/plan_prompt.md": ("full", "forecast_brief.md"),
    "model-forecast/references/review_prompt.md": ("full", "forecast_brief.md"),
    "model-forecast/references/writeup_prompt.md": ("summary", "forecast_brief.md"),
    "model-update/references/reader_prompt.md": ("summary", None),
    "model-update/references/roll_prompt.md": ("full", "forecast_brief.md"),
    "model-update/references/roll_review_prompt.md": ("full", "forecast_brief.md"),
    "model-valuation/references/assignment.md": ("full", "analyst_brief.md"),
    "model-short/references/assignment.md": ("full", "short_brief.md"),
    "model-earnings-before/references/assignment.md": ("full", "earnings_brief.md"),
    "model-earnings-before/references/web_assignment.md": ("summary", None),
    "model-earnings-after/references/after_assignment.md": ("full", "after_brief.md"),
    "write-pitch/references/assignment.md": ("full", "pitch_brief.md"),
    "write-pitch/references/pm_assignment.md": ("full", "pm_brief.md"),
    "track-monitor/references/web_prompt.md": ("summary", None),
    "track-review/references/assignment.md": ("full", "review_brief.md"),
    "write-postmortem/references/analyst_prompt.md": ("full", "postmortem_brief.md"),
    "write-postmortem/references/challenger_prompt.md": ("full", "postmortem_brief.md"),
    "write-postmortem/references/web_prompt.md": ("summary", None),
}
# Reference files that are not agent prompts: briefs, outlines, schemas.
NOT_PROMPTS = {
    "research-filings/references/framework.md", "research-filings/references/driver_brief.md",
    "research-filings/references/report_outline.md", "research-street/references/report_outline.md",
    "research-street/references/street_brief.md", "model-forecast/references/forecast_brief.md",
    "model-valuation/references/analyst_brief.md", "model-short/references/short_brief.md",
    "model-earnings-before/references/earnings_brief.md", "model-earnings-after/references/after_brief.md",
    "write-pitch/references/pitch_brief.md", "write-pitch/references/pm_brief.md",
    "write-pitch/references/plan_schema.md",
    "track-review/references/review_brief.md", "track-review/references/review_schema.md",
    "write-postmortem/references/postmortem_brief.md", "write-postmortem/references/plan_schema.md",
    "model-resegment/references/reader_prompt.md",      # a mechanical skill's transcriber: no doctrine
}
BRIEFS = [f for f in NOT_PROMPTS if "brief" in f or f.endswith("framework.md")]


def _header(text):
    """The prompt's opening: its title plus the first paragraph, where the read-first line must sit."""
    return "\n\n".join(text.split("\n\n")[:2])


def test_manual_exists_with_the_one_page_summary():
    core = open(os.path.join(MANUAL, "core.md")).read()
    assert "## The house process on one page" in core and "End of the one-page summary" in core
    assert core.index("End of the one-page summary") < core.index("## 1. What we believe about markets")
    assert re.search(r"^\| R-001 \|", open(os.path.join(MANUAL, "rules.md")).read(), re.M)


def test_every_reference_file_is_classified():
    """A new prompt must be added to PROMPTS (and wired) or NOT_PROMPTS, so none reaches an agent unwired."""
    found = {os.path.relpath(p, os.path.join(ROOT, "skills")).replace(os.sep, "/")   # the keys use "/" on every platform
             for p in glob.glob(os.path.join(ROOT, "skills", "*", "references", "*.md"))}
    assert found == set(PROMPTS) | NOT_PROMPTS, sorted(found ^ (set(PROMPTS) | NOT_PROMPTS))


def test_every_prompt_reads_the_manual_first():
    for f, (mode, brief) in PROMPTS.items():
        head = _header(_read("skills", f))
        assert "Before anything else" in head and "core.md" in head, f
        if mode == "full":
            assert "in full" in head and "rules.md" in head, f
        else:
            assert "one-page summary" in head, f
        if brief:
            assert brief in head, (f, brief)


def test_filled_prompts_have_their_manual_path_filled_by_the_skill():
    """A {MANUAL} the skill never fills reaches the agent as literal text, and it reads nothing."""
    for f in PROMPTS:
        if "{MANUAL}" in _read("skills", f):
            skill = _read("skills", f.split("/")[0], "SKILL.md")
            assert "`{MANUAL}`" in skill and "$MANUAL" in skill, f


def test_dispatching_skills_resolve_the_manual_through_symlinks():
    """Skills are often installed as symlinks; only a resolved path (pwd -P) reaches the repo's manual folder."""
    for s in {f.split("/")[0] for f in PROMPTS}:
        skill = _read("skills", s, "SKILL.md")
        assert "pwd -P)/../../manual" in skill, s


def test_briefs_open_by_pointing_at_the_manual():
    for f in BRIEFS:
        assert "core.md" in _header(_read("skills", f)), f


def test_every_agent_persona_names_the_manual():
    for a in glob.glob(os.path.join(ROOT, "agents", "*.md")):
        assert "core.md" in open(a).read(), a


READ_RULES = re.compile(r"`(?:\{MANUAL\}/)?rules\.md` in full")


def test_judgment_prompts_read_the_rules_ledger_in_full():
    """U-13 (2026-11-30): one playbook means the whole ledger, not just the rules an agent happens to look up. A judgment
    prompt that only cites rules.md by id lets two agents on one chain work from different rule sets."""
    for f, (mode, _) in PROMPTS.items():
        if mode == "full":
            head = _header(_read("skills", f))
            assert READ_RULES.search(head), f
            assert head.index("core.md") < head.index("rules.md` in full"), f


def test_agent_personas_name_the_rules_ledger():
    for a in glob.glob(os.path.join(ROOT, "agents", "*.md")):
        assert "rules.md" in open(a).read(), a


# lib/brain is a shared exception (one copy, used by the track skills); its prompts are wired like the skills'.
LIB_PROMPTS = {
    "brain/references/librarian_prompt.md": ("full", "librarian_brief.md"),
    "brain/references/lint_prompt.md": ("full", "librarian_brief.md"),
}
LIB_NOT_PROMPTS = {"brain/references/librarian_brief.md"}


def test_lib_brain_references_are_classified_and_wired():
    found = {os.path.relpath(p, os.path.join(ROOT, "lib")).replace(os.sep, "/")   # the keys use "/" on every platform
             for p in glob.glob(os.path.join(ROOT, "lib", "brain", "references", "*.md"))}
    assert found == set(LIB_PROMPTS) | LIB_NOT_PROMPTS, sorted(found ^ (set(LIB_PROMPTS) | LIB_NOT_PROMPTS))
    for f, (mode, brief) in LIB_PROMPTS.items():
        head = _header(_read("lib", f))
        assert "Before anything else" in head and READ_RULES.search(head) and brief in head, f
        assert head.index("core.md") < head.index("rules.md` in full"), f
        assert "brain.md" in head, f
    assert "core.md" in _header(_read("lib", "brain/references/librarian_brief.md"))
