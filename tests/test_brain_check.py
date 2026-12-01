"""The brain is only worth reading if every line traces to a source (R-900) and if only the judgment agents that own
the conclusions can change them (spec 3.4). These tests fail when a paraphrase passes as a quote, a number drifts from
its line, an anchor points nowhere, or the librarian edits the plate's conclusions or the thesis."""
import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "brain"))
import check  # noqa: E402
import pages  # noqa: E402


def world(tmp_path):
    root = str(tmp_path / "DXCM")
    b = pages.ensure(root, "DXCM")
    os.makedirs(os.path.join(root, "Earnings Calls", "_md"))
    open(os.path.join(root, "Earnings Calls", "_md", "call.md"), "w").write(
        "line one\nWe expect gross margin of 62% to 63.8% for the year.\nline three\n")
    return root, b


def write(b, page, line):
    with open(os.path.join(b, page), "a") as f:
        f.write(line + "\n")


def test_a_good_entry_passes(tmp_path):
    root, b = world(tmp_path)
    write(b, "guidance.md", '- [2026-10-29] GM guide "gross margin of 62% to 63.8%" [Earnings Calls/_md/call.md:2]')
    assert check.entries(root) == []


def test_paraphrase_in_quotes_fails(tmp_path):
    root, b = world(tmp_path)
    write(b, "guidance.md", '- [2026-10-29] "margins of about 63%" [Earnings Calls/_md/call.md:2]')
    assert any("quote" in p for p in check.entries(root))


def test_number_not_on_its_line_fails_unless_calc(tmp_path):
    root, b = world(tmp_path)
    write(b, "guidance.md", "- [2026-10-29] GM guide midpoint 62.9% [Earnings Calls/_md/call.md:2]")
    assert any("62.9" in p for p in check.entries(root))
    write(b, "catalysts.md", "- [2026-10-29] midpoint 62.9% (calc: (62+63.8)/2) [Earnings Calls/_md/call.md:2]")
    assert not any("catalysts.md" in p for p in check.entries(root))


def test_entry_without_anchor_or_date_fails(tmp_path):
    root, b = world(tmp_path)
    write(b, "debate.md", "- bears say growth slows")
    probs = check.entries(root)
    assert any("date" in p for p in probs) and any("anchor" in p for p in probs)


def test_anchor_to_missing_line_fails(tmp_path):
    root, b = world(tmp_path)
    write(b, "debate.md", "- [2026-10-29] bear: share loss [Earnings Calls/_md/call.md:99]")
    assert any("line 99" in p for p in check.entries(root))


def test_model_cell_anchor_needs_the_sheet(tmp_path):
    root, b = world(tmp_path)
    write(b, "sources/2026-11-19 note.md", "- P/E at the 15th percentile [Multiples!F7]")
    assert any("Multiples" in p for p in check.entries(root, sheets={"MOD", "SUM"}))
    assert check.entries(root, sheets={"Multiples"}) == []


def test_librarian_may_not_touch_conclusions_or_thesis(tmp_path):
    root, b = world(tmp_path)
    snap = pages.snapshot(b, str(tmp_path / "snap"))
    write(b, "debate.md", "- [2026-10-29] bull: share gains [Earnings Calls/_md/call.md:1]")
    assert check.permissions(snap, b, "librarian") == []
    text = open(os.path.join(b, "plate.md")).read().replace("(none yet)", "Call: Long")
    open(os.path.join(b, "plate.md"), "w").write(text)
    assert any("Current conclusions" in p for p in check.permissions(snap, b, "librarian"))
    shutil.copy(os.path.join(snap, "plate.md"), os.path.join(b, "plate.md"))
    write(b, "thesis.md", "extra")
    assert any("thesis.md" in p for p in check.permissions(snap, b, "librarian"))


def test_the_pitch_analyst_leaves_thesis_md_alone(tmp_path):
    """write-pitch checks the analyst's work before code adds this run's thesis version (Step 9 to 10), so at check
    time thesis.md must be as it was: a version the analyst wrote by hand, or an edit to an earlier one, is reported
    (the version is code's, rendered from the plan; earlier versions are the post-mortem's record)."""
    root, b = world(tmp_path)
    pages.add_version(b, "## v1 2026-11-19 (pitch)\n### Levels\nbuy: 62.84\n")
    snap = pages.snapshot(b, str(tmp_path / "snap"))
    assert check.permissions(snap, b, "pitch") == []
    pages.add_version(b, "## v2 2027-01-05 (review)\n### Levels\nbuy: 60\n")
    assert any("by hand" in p for p in check.permissions(snap, b, "pitch"))
    shutil.copy(os.path.join(snap, "thesis.md"), os.path.join(b, "thesis.md"))
    t = open(os.path.join(b, "thesis.md")).read().replace("buy: 62.84", "buy: 70")
    open(os.path.join(b, "thesis.md"), "w").write(t)
    assert any("v1" in p for p in check.permissions(snap, b, "pitch"))


def test_the_pitch_analyst_keeps_the_plates_links(tmp_path):
    """The plate's ## Links section is the librarian's (it keeps the links current); the analyst owns the rest."""
    root, b = world(tmp_path)
    plate = os.path.join(b, "plate.md")
    snap = pages.snapshot(b, str(tmp_path / "snap"))
    text = open(plate).read().replace("(none yet)", "- Call: Long")
    open(plate, "w").write(text)
    assert check.permissions(snap, b, "pitch") == []
    open(plate, "a").write("- [Mine](x.md)\n")
    assert any("Links" in p for p in check.permissions(snap, b, "pitch"))


def test_a_batch_is_judged_on_what_it_wrote(tmp_path):
    """A batch is held to what it wrote: an entry that went stale before the batch (a source re-converted) is the full
    lint check's to report, not a reason to fail this batch. With a snapshot, only new bullets are judged, and a bad
    new one still fails."""
    root, b = world(tmp_path)
    write(b, "catalysts.md", "- [2026-10-29] an older entry, its line since moved [Earnings Calls/_md/call.md:99]")
    snap = pages.snapshot(b, str(tmp_path / "snap"))
    assert check.entries(root, since=snap) == []
    write(b, "debate.md", "- [2026-10-29] bear · new · rising · stage: violation margins slip [Earnings Calls/_md/call.md:9]")
    probs = check.entries(root, since=snap)
    assert len(probs) == 1 and "debate.md" in probs[0]


def test_writers_stay_on_their_own_pages(tmp_path):
    """Spec 3.4: the log is code's record of what was ingested and when (the monitor's 'since' date reads it), so the
    librarian may not write it; nothing is deleted; the pitch writes only the plate and a new version."""
    root, b = world(tmp_path)
    write(b, "debate.md", "- [2026-10-29] bull · new · rising · stage: formation share gains [Earnings Calls/_md/call.md:1]")
    snap = pages.snapshot(b, str(tmp_path / "snap"))
    write(b, "log.md", "## [2026-12-07] ingest | forged")
    assert any("log.md" in p for p in check.permissions(snap, b, "librarian"))
    shutil.copy(os.path.join(snap, "log.md"), os.path.join(b, "log.md"))
    os.remove(os.path.join(b, "debate.md"))
    assert any("removed debate.md" in p for p in check.permissions(snap, b, "librarian"))
    shutil.copy(os.path.join(snap, "debate.md"), os.path.join(b, "debate.md"))
    write(b, "guidance.md", "- [2026-10-29] x [Earnings Calls/_md/call.md:2]")
    assert any("guidance.md" in p for p in check.permissions(snap, b, "pitch"))
    assert check.permissions(snap, b, "librarian") == []


def test_dates_rule_ids_and_years_are_not_figures(tmp_path):
    root, b = world(tmp_path)
    write(b, "guidance.md", "- [2026-10-29] 2026 GM guide 62% to 63.8%, a soft guide (R-150); seen again 2026-11-02 "
                            "[Earnings Calls/_md/call.md:2]")
    assert check.entries(root) == []
    write(b, "guidance.md", "- [2026-10-29] GM guide $2,026 [Earnings Calls/_md/call.md:2]")
    assert any("2026" in p for p in check.entries(root))


# --- review fixes (2026-11-30). Each test names the way a real entry went wrong. ---

def line_world(tmp_path, text):
    """A ticker folder whose one source line is `text`; returns (root, brain, anchor)."""
    root, b = world(tmp_path)
    open(os.path.join(root, "Earnings Calls", "_md", "q3.md"), "w").write("intro\n" + text + "\n")
    return root, b, "[Earnings Calls/_md/q3.md:2]"


def ok(root, b, page, entry):
    write(b, page, entry)
    return check.entries(root)


# Finding 1: words that carry digits but are not figures must not fail the number check.
def test_thesis_point_and_driver_numbers_are_labels(tmp_path):
    root, b, a = line_world(tmp_path, "Gross margin was 62.5% in the quarter.")
    assert ok(root, b, "guidance.md", f"- [2026-10-29] thesis point 2 and driver 3: GM 62.5% {a}") == []


def test_form_names_are_not_figures(tmp_path):
    root, b, a = line_world(tmp_path, "Gross margin was 62.5% in the quarter.")
    assert ok(root, b, "guidance.md", f"- [2026-10-29] per the 10-K, 10-Q and 8-K, GM 62.5% {a}") == []


def test_index_names_are_not_figures(tmp_path):
    root, b, a = line_world(tmp_path, "Gross margin was 62.5% in the quarter.")
    assert ok(root, b, "guidance.md", f"- [2026-10-29] beat the S&P 500; GM 62.5% {a}") == []


def test_ordinals_are_not_figures(tmp_path):
    root, b, a = line_world(tmp_path, "Gross margin was 62.5% in the quarter.")
    assert ok(root, b, "guidance.md", f"- [2026-10-29] 1st time above 62.5% {a}") == []


def test_quarter_labels_are_not_figures(tmp_path):
    root, b, a = line_world(tmp_path, "Gross margin was 62.5% in the quarter.")
    assert ok(root, b, "guidance.md", f"- [2026-10-29] 3Q26 GM 62.5% {a}") == []


def test_a_year_before_punctuation_is_a_label(tmp_path):
    root, b, a = line_world(tmp_path, "Gross margin was 62.5% in the quarter.")
    assert ok(root, b, "guidance.md", f"- [2026-10-29] for 2029, held; GM 62.5% by early 2028. {a}") == []
    write(b, "guidance.md", f"- [2026-10-29] GM 2028.5 {a}")
    assert any("2028.5" in p for p in check.entries(root))


def test_trailing_zeros_do_not_change_a_number(tmp_path):
    root, b, a = line_world(tmp_path, "Revenue of $5.20 billion.")
    assert ok(root, b, "guidance.md", f"- [2026-10-29] revenue $5.2bn {a}") == []
    write(b, "guidance.md", f"- [2026-10-29] revenue $5.21bn {a}")
    assert any("5.21" in p for p in check.entries(root))


# Finding 2: a calc is arithmetic over anchored numbers, not a pass.
def test_a_calc_alone_is_not_an_anchor(tmp_path):
    root, b = world(tmp_path)
    write(b, "guidance.md", "- [2026-10-29] midpoint 62.9% (calc: (62+63.8)/2)")
    assert any("no anchor" in p for p in check.entries(root))


def test_a_calc_result_must_match_the_text(tmp_path):
    root, b = world(tmp_path)
    write(b, "guidance.md", "- [2026-10-29] Op margin 99.9% (calc: 1+1) [Earnings Calls/_md/call.md:2]")
    assert any("99.9" in p for p in check.entries(root))


def test_calc_operands_must_be_on_the_cited_line(tmp_path):
    root, b = world(tmp_path)
    write(b, "guidance.md", "- [2026-10-29] midpoint 63.4% (calc: (63+63.8)/2) [Earnings Calls/_md/call.md:2]")
    assert any("63" in p and "operand" in p for p in check.entries(root))


def test_a_calc_result_is_read_at_the_precision_shown(tmp_path):
    root, b = world(tmp_path)
    write(b, "guidance.md", "- [2026-10-29] range width 1.8 pts (calc: 63.8-62) [Earnings Calls/_md/call.md:2]")
    write(b, "catalysts.md", "- [2026-10-29] ratio 1.03 (calc: 63.8/62) [Earnings Calls/_md/call.md:2]")
    assert check.entries(root) == []


def test_a_calc_that_is_not_arithmetic_fails(tmp_path):
    root, b = world(tmp_path)
    write(b, "guidance.md", "- [2026-10-29] x 62 (calc: __import__('os')) [Earnings Calls/_md/call.md:2]")
    assert any("calc" in p for p in check.entries(root))


# Finding 4: the librarian keeps the plate's links current, nothing else.
def test_librarian_may_change_the_plate_only_in_links(tmp_path):
    root, b = world(tmp_path)
    open(os.path.join(b, "plate.md"), "a").write("\n## Business\n- old note [Earnings Calls/_md/call.md:1]\n")
    snap = pages.snapshot(b, str(tmp_path / "snap"))
    t = open(os.path.join(b, "plate.md")).read().replace("## Links\n", "## Links\n- [Debate](debate.md)\n")
    open(os.path.join(b, "plate.md"), "w").write(t)
    assert check.permissions(snap, b, "librarian") == []
    open(os.path.join(b, "plate.md"), "w").write(t.replace("old note", "new note"))
    assert any("plate.md" in p for p in check.permissions(snap, b, "librarian"))


# Finding 5: nothing is deleted; condensing keeps the anchors; superseding only appends.
def test_librarian_may_not_delete_or_rewrite_an_entry(tmp_path):
    root, b = world(tmp_path)
    entry = "- [2026-10-29] GM guide 62% to 63.8% [Earnings Calls/_md/call.md:2]"
    write(b, "guidance.md", entry)
    snap = pages.snapshot(b, str(tmp_path / "snap"))
    page = os.path.join(b, "guidance.md")
    t = open(page).read()
    open(page, "w").write(t.replace(entry + "\n", ""))
    assert any("guidance.md" in p for p in check.permissions(snap, b, "librarian"))
    open(page, "w").write(t.replace("62% to 63.8%", "63% to 64%"))
    assert any("guidance.md" in p for p in check.permissions(snap, b, "librarian"))


def test_superseding_and_condensing_are_allowed(tmp_path):
    root, b = world(tmp_path)
    entry = "- [2026-10-29] GM guide 62% to 63.8% [Earnings Calls/_md/call.md:2]"
    write(b, "guidance.md", entry)
    snap = pages.snapshot(b, str(tmp_path / "snap"))
    page = os.path.join(b, "guidance.md")
    t = open(page).read()
    open(page, "w").write(t.replace(entry, entry + " (superseded 2027-02-11 by [Earnings Calls/_md/call.md:3])"))
    assert check.permissions(snap, b, "librarian") == []
    condensed = t.replace(entry + "\n", "") + ("\n## Earlier\n2026: the GM guide was 62% to 63.8% "
                                               "[Earnings Calls/_md/call.md:2].\n")
    open(page, "w").write(condensed)
    assert check.permissions(snap, b, "librarian") == []
    open(page, "w").write(condensed.replace("call.md:2]", "call.md:3]"))
    assert any("guidance.md" in p for p in check.permissions(snap, b, "librarian"))


# Finding 7: an anchor must point at a raw source, not at the brain or a work file.
def test_anchors_into_the_brain_or_work_files_fail(tmp_path):
    root, b = world(tmp_path)
    os.makedirs(os.path.join(root, "Filings Research", "_work"))
    open(os.path.join(root, "Filings Research", "_work", "drivers.md"), "w").write("62%\n")
    open(os.path.join(b, "guidance.md"), "a").write("- [2026-10-29] GM 62% [Earnings Calls/_md/call.md:2]\n")
    write(b, "debate.md", "- [2026-10-29] GM 62% [Brain/guidance.md:4]")
    write(b, "catalysts.md", "- [2026-10-29] GM 62% [Filings Research/_work/drivers.md:1]")
    probs = check.entries(root)
    assert any("debate.md" in p and "raw source" in p for p in probs)
    assert any("catalysts.md" in p and "raw source" in p for p in probs)


# Finding 8: write-pitch's style of citing cells in parentheses is accepted wherever it appears.
def test_parenthesised_cell_lists_are_anchors(tmp_path):
    root, b = world(tmp_path)
    write(b, "sources/2026-11-19 pitch.md", '- Call: WATCH, wait for $62.84 (buy price). Starting verdicts: Valuation "Hold" '
                         '(Valuation!B3), Short Check "No short" (Short Check!B6, B7)')
    assert check.entries(root, sheets={"Valuation", "Short Check"}) == []
    assert any("Short Check" in p for p in check.entries(root, sheets={"Valuation"}))
    write(b, "sources/2026-11-19 pitch.md", "- a view with only (Q3) in brackets")
    assert any("no anchor" in p for p in check.entries(root))


# Finding 9: sheet names with & and ().
def test_sheet_names_with_ampersands_and_brackets(tmp_path):
    import zipfile
    root, b = world(tmp_path)
    m = str(tmp_path / "m.xlsx")
    with zipfile.ZipFile(m, "w") as z:
        z.writestr("xl/workbook.xml", '<workbook><sheets><sheet name="Industry P&amp;L" sheetId="1"/>'
                                      '<sheet name="Industry P&amp;L (Regionals)" sheetId="2"/></sheets></workbook>')
    assert check.sheets_of(m) == {"Industry P&L", "Industry P&L (Regionals)"}
    write(b, "sources/2026-11-19 note.md", "- share [Industry P&L (Regionals)!B3]")
    assert check.entries(root, sheets=check.sheets_of(m)) == []


# Finding 12: a short quoted word must not shift the pairing of the quotes after it.
def test_short_quotes_do_not_shift_the_pairing(tmp_path):
    root, b = world(tmp_path)
    write(b, "guidance.md", '- [2026-10-29] "We" said "gross margin of 62% to 63.8%" [Earnings Calls/_md/call.md:2]')
    assert check.entries(root) == []


# --- re-review (2026-11-30) ---

def test_a_calc_cannot_be_built_from_its_constants(tmp_path):
    """A: the allowed constants (halves, quarters, percent...) scale an anchored number; they cannot make one up."""
    root, b = world(tmp_path)
    write(b, "guidance.md", "- [2026-10-29] gap 93 pts (calc: 100-4-3) [Earnings Calls/_md/call.md:2]")
    assert any("guidance.md" in p for p in check.entries(root))


def test_years_inside_a_calc_are_operands(tmp_path):
    root, b = world(tmp_path)
    write(b, "guidance.md", "- [2026-10-29] 45 years (calc: 2030 - 1985) [Earnings Calls/_md/call.md:2]")
    assert any("operand" in p for p in check.entries(root))


def test_a_midpoint_calc_still_passes(tmp_path):
    root, b = world(tmp_path)
    write(b, "guidance.md", "- [2026-10-29] midpoint 62.9% (calc: (62+63.8)/2) [Earnings Calls/_md/call.md:2]")
    write(b, "catalysts.md", "- [2026-10-29] in points 6380 (calc: 63.8*100) [Earnings Calls/_md/call.md:2]")
    assert check.entries(root) == []


def test_exponent_literals_are_not_arithmetic(tmp_path):
    root, b = world(tmp_path)
    write(b, "guidance.md", "- [2026-10-29] big 6200 (calc: 62e2) [Earnings Calls/_md/call.md:2]")
    assert any("cannot be evaluated" in p for p in check.entries(root))


def test_the_plate_is_not_entry_checked(tmp_path):
    """C (the coordinator's decision): the plate is the pitch analyst's front page; its numbers are checked through the
    pitch plan by write-pitch's anchors.py, and its prose sections cannot all carry anchors."""
    root, b = world(tmp_path)
    write(b, "plate.md", "- Open question: will CMS cover NIT? no source yet")
    write(b, "plate.md", "- [2026-11-19] P/E 99x [Earnings Calls/_md/call.md:99]")
    assert check.entries(root) == []


def test_adding_a_links_section_to_a_plate_without_one(tmp_path):
    root, b = world(tmp_path)
    page = os.path.join(b, "plate.md")
    open(page, "w").write("# DXCM plate\n\n## Current conclusions\n- Call: Watch\n\n## Change log\n- 2026-11-19 first\n")
    snap = pages.snapshot(b, str(tmp_path / "snap"))
    open(page, "a").write("\n## Links\n- [Debate](debate.md)\n")
    assert check.permissions(snap, b, "librarian") == []


def test_v_alone_is_not_a_version_label(tmp_path):
    """D: 'growth 7% v 5%' compares two figures; only 'v1' (no space) is a version label."""
    root, b = world(tmp_path)
    write(b, "guidance.md", "- [2026-10-29] GM 62% v 5% [Earnings Calls/_md/call.md:2]")
    assert any("number 5 " in p for p in check.entries(root))
    write(b, "catalysts.md", "- [2026-10-29] thesis v2 GM 62% [Earnings Calls/_md/call.md:2]")
    assert not any("catalysts.md" in p for p in check.entries(root))


def test_a_missing_sheet_is_reported_once_per_entry(tmp_path):
    root, b = world(tmp_path)
    write(b, "sources/2026-11-19 note.md", "- EPS [Earnings!B7] and again [Earnings!B7]")
    assert len(check.entries(root, sheets={"MOD"})) == 1


def test_the_librarian_files_assumptions_and_each_entry_is_checked(tmp_path):
    """R-909: assumptions.md is the librarian's timeline page (it files the forecast write-up's assumptions and the
    news that tests them), and its entries are held to the same line rules as every timeline page: an assumption
    whose number drifts from its source is worse than none."""
    root, b = world(tmp_path)
    snap = pages.snapshot(b, str(tmp_path / "snap"))
    write(b, "assumptions.md", "- [2026-10-29] gross margin 62% to 63.8% · status: open · test: the Q4 print "
          "[Earnings Calls/_md/call.md:2]")
    assert check.permissions(snap, b, "librarian") == [] and check.entries(root) == []
    write(b, "assumptions.md", "- [2026-10-29] gross margin 65% · status: open · test: Q4 [Earnings Calls/_md/call.md:2]")
    assert any("assumptions.md" in p and "65" in p for p in check.entries(root))
    assert any("assumptions.md" in p for p in check.permissions(snap, b, "pitch"))


# --- the post-mortem writer (2026-12-01) ---
LESSON_LINE = ("- [2028-01-25] stop · decision: entry · rules: {rules} · bucket: none · driver: none · stage: unknown "
               "· Read the source first. [Earnings Calls/_md/call.md:2]")


def test_postmortem_writer_may_add_lessons_and_the_closed_section_only(tmp_path):
    """The post-mortem writes lessons.md and the plate's ## Closed; anything else is a permissions problem, so a
    bug in lessons.py cannot rewrite the record it judges."""
    import lessons
    root, b = world(tmp_path)
    snap = str(tmp_path / "snap")
    pages.snapshot(b, snap)
    write(b, "lessons.md", LESSON_LINE.format(rules="none"))
    lessons.closed_section(b, "2028-01-25", "Verdict (R-909, " + "a rule written out in full words " * 12 + ").", [])
    assert check.permissions(snap, b, "postmortem") == []
    write(b, "debate.md", "- [2028-01-25] bull · new · rising · stage: formation · x [y.md:1]")
    assert any("debate.md" in p for p in check.permissions(snap, b, "postmortem"))


def test_postmortem_may_not_touch_the_thesis_or_the_plates_conclusions(tmp_path):
    root, b = world(tmp_path)
    open(os.path.join(b, "plate.md"), "w").write("# T plate\n\n## Current conclusions\n- Call: LONG.\n\n## Links\n")
    snap = str(tmp_path / "snap")
    pages.snapshot(b, snap)
    open(os.path.join(b, "plate.md"), "a").write("- sneaked in\n")
    pages.add_trade(b, "2028-01-01", "buy", 1, 1.0)
    probs = check.permissions(snap, b, "postmortem")
    assert any("plate.md" in p for p in probs) and any("thesis.md" in p for p in probs)


def test_lessons_entries_are_entry_checked(tmp_path):
    root, b = world(tmp_path)
    write(b, "lessons.md", "- [2028-01-25] keep · decision: entry · rules: none · bucket: none · driver: none · "
                           "stage: unknown · No anchor here.")
    assert any("lessons.md" in p and "no anchor" in p for p in check.entries(root))


def test_a_lessons_entry_may_write_its_rule_out_without_the_rule_text_being_checked_as_a_claim(tmp_path):
    """PM-9 writes each rule's words into the lesson; those words (with their numbers) are the book's, not a claim
    about the cited line, but the lesson's own text is still held to it."""
    root, b = world(tmp_path)
    write(b, "lessons.md", LESSON_LINE.format(rules="R-023 (Cut at 15% below cost, never average down)"))
    assert [p for p in check.entries(root) if "lessons.md" in p] == []
    write(b, "lessons.md", LESSON_LINE.format(rules="none").replace("Read the source first.", "Margin was 71%."))
    assert any("71" in p for p in check.entries(root))


def test_lessons_are_never_removed(tmp_path):
    root, b = world(tmp_path)
    write(b, "lessons.md", LESSON_LINE.format(rules="none"))
    snap = str(tmp_path / "snap")
    pages.snapshot(b, snap)
    open(os.path.join(b, "lessons.md"), "w").write("# DXCM Lessons\n\n## Timeline\n")
    assert any("lessons.md" in p for p in check.permissions(snap, b, "postmortem"))


def test_postmortem_may_not_supersede_or_reorder_an_earlier_lesson(tmp_path):
    """lessons.md is read whole by the portfolio review: for this writer it only grows at the end."""
    root, b = world(tmp_path)
    line = LESSON_LINE.format(rules="none")
    write(b, "lessons.md", line)
    snap = str(tmp_path / "snap")
    pages.snapshot(b, snap)
    t = open(os.path.join(b, "lessons.md")).read().replace(line, line + " (superseded 2029-01-01 by [x.md:1])")
    open(os.path.join(b, "lessons.md"), "w").write(t)
    probs = check.permissions(snap, b, "postmortem")
    assert probs and any("postmortem" in p for p in probs)


def test_the_rules_segment_is_only_skipped_where_a_lesson_puts_it(tmp_path):
    """A 'rules:' typed into the lesson's own text is not a way past the number check."""
    root, b = world(tmp_path)
    write(b, "lessons.md", LESSON_LINE.format(rules="R-002 (Multiple ~ 1 / (r - g), always)").replace(
        "Read the source first.", "Then rules: R-023 (we said 99%) \u00b7 bucket: x."))
    assert any("99" in p for p in check.entries(root))


def test_pitch_check_reports_an_unreadable_position_block_instead_of_a_traceback(tmp_path):
    root, b = world(tmp_path)
    snap = str(tmp_path / "snap")
    pages.snapshot(b, snap)
    tp = os.path.join(b, "thesis.md")
    t = open(tp).read().replace("trades:", "trades:\n- 2027-01-10 purchase 5 @ 1")
    open(tp, "w").write(t)
    assert any("position block could not be read" in p and "purchase" in p for p in check.permissions(snap, b, "pitch"))


def test_an_anchor_cannot_reach_the_brain_or_leave_the_ticker_folder(tmp_path):
    """Anchors must cite the raw layer under the ticker folder: './Brain/...', 'x/../Brain/...', a lower-case
    'brain/' on a case-blind disk, an absolute path or '../' would let the brain (or any file) vouch for itself."""
    for rel in ("./Brain/thesis.md", "Press Releases/../Brain/thesis.md", "brain/thesis.md", "/etc/hosts.md",
                "../OTHER/Press Releases/_md/a.md"):
        assert check._raw_source(rel) is False, rel
    (tmp_path / "a.md").write_text("one\n")
    assert check._lines(str(tmp_path / "sub"), "../a.md", 1, None) is None
    assert check._lines(str(tmp_path), "./a.md", 1, None) == ["one"]
    assert check._raw_source("Press Releases/_md/./a.md") is True
