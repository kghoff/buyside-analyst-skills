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
    write(b, "plate.md", "- [2026-11-19] P/E at the 15th percentile [Multiples!F7]")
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


def test_pitch_may_add_a_version_but_not_edit_one(tmp_path):
    root, b = world(tmp_path)
    pages.add_version(b, "## v1 2026-11-19 (pitch)\n### Levels\nbuy: 62.84\n")
    snap = pages.snapshot(b, str(tmp_path / "snap"))
    pages.add_version(b, "## v2 2027-01-05 (review)\n### Levels\nbuy: 60\n")
    assert check.permissions(snap, b, "pitch") == []
    t = open(os.path.join(b, "thesis.md")).read().replace("buy: 62.84", "buy: 70")
    open(os.path.join(b, "thesis.md"), "w").write(t)
    assert any("v1" in p for p in check.permissions(snap, b, "pitch"))


def test_a_batch_is_judged_on_what_it_wrote(tmp_path):
    """The old plate moves into the brain at backfill in write-pitch's own citation style; the librarian cannot edit the
    plate's conclusions, so a batch check that failed on them could never pass. With a snapshot, only new bullets are
    judged, and a bad new one still fails."""
    root, b = world(tmp_path)
    write(b, "plate.md", "- Call: WATCH (Valuation!B3)")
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
