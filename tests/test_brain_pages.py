"""The brain's files are the team's memory; these tests protect the two things that make it trustworthy: the user's
position block is never overwritten by an agent, and thesis versions are only ever added (a post-mortem needs the
version as it stood when the call was made)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "brain"))
import pages  # noqa: E402


def brain(tmp_path):
    return pages.ensure(str(tmp_path / "DXCM"), "DXCM")


def test_ensure_makes_the_skeleton_once(tmp_path):
    b = brain(tmp_path)
    for f in pages.PAGES:
        assert os.path.isfile(os.path.join(b, f)), f
    open(os.path.join(b, "plate.md"), "a").write("kept\n")
    pages.ensure(str(tmp_path / "DXCM"), "DXCM")
    assert open(os.path.join(b, "plate.md")).read().endswith("kept\n")


def test_position_block_round_trips_and_defaults_empty(tmp_path):
    b = brain(tmp_path)
    assert pages.read_position(b) == {"status": None, "since": None, "entry_price": None}
    pages.write_position(b, status="watch", since="2026-11-19")
    assert pages.read_position(b) == {"status": "watch", "since": "2026-11-19", "entry_price": None}


def test_position_status_must_be_known(tmp_path):
    with pytest.raises(ValueError):
        pages.write_position(brain(tmp_path), status="maybe", since="2026-11-19")


def test_versions_are_append_only_and_newest_first(tmp_path):
    b = brain(tmp_path)
    pages.add_version(b, "## v1 2026-11-19 (pitch)\n### Levels\nbuy: 62.84\nno-brainer: 49.43\ntrim:\n")
    pages.add_version(b, "## v2 2027-01-05 (review)\n### Levels\nbuy: 60.00\nno-brainer: 47.00\ntrim: 110.00\n")
    v = pages.versions(b)
    assert [x["n"] for x in v] == [2, 1]
    assert pages.latest_levels(b) == {"buy": 60.0, "no_brainer": 47.0, "trim": 110.0}
    assert "buy: 62.84" in open(os.path.join(b, "thesis.md")).read()


def test_add_version_refuses_a_wrong_number(tmp_path):
    b = brain(tmp_path)
    pages.add_version(b, "## v1 2026-11-19 (pitch)\n")
    with pytest.raises(ValueError):
        pages.add_version(b, "## v3 2027-01-05 (review)\n")


def test_log_appends_greppable_entries(tmp_path):
    b = brain(tmp_path)
    pages.log(b, "ingest", "2026 Q3 DXCM call", day="2026-12-07")
    assert "## [2026-12-07] ingest | 2026 Q3 DXCM call" in open(os.path.join(b, "log.md")).read()
    assert pages.last_log(b, kinds=("ingest", "backfill")) == "2026-12-07"


def test_monitor_runs_are_logged_and_date_the_next_weeks_period(tmp_path):
    """/track-monitor's period starts at its last run: a monitor entry must be accepted and found by kind, and an
    ingest that track-review ran in between must not move the monitor's period."""
    b = brain(tmp_path)
    pages.log(b, "monitor", "2026-11-30 note", day="2026-11-30")
    pages.log(b, "ingest", "3 sources (batch 1)", day="2026-12-03")
    assert pages.last_log(b, kinds=("monitor",)) == "2026-11-30"


def test_key_driver_names_come_from_the_filings_research(tmp_path):
    """R-904: the brain files evidence under the filings research's own driver names, whatever punctuation the driver
    analyst used in its headings; without that file, the driver pages already in the brain; else none."""
    td = tmp_path / "DXCM"
    b = pages.ensure(str(td), "DXCM")
    assert pages.key_drivers(str(td)) == []
    open(os.path.join(b, "drivers", "gross-margin.md"), "w").write("# Gross margin\n")
    assert pages.key_drivers(str(td)) == ["gross-margin"]
    w = td / "Filings Research" / "_work"
    w.mkdir(parents=True)
    (w / "drivers.md").write_text("# x\n### Driver 1: Active customer base (volume)\ntext\n"
                                  "### Driver 2. Revenue per customer\n### Driver 3 — Gross margin\n"
                                  "### Considered and rejected\n")
    assert pages.key_drivers(str(td)) == ["Active customer base (volume)", "Revenue per customer", "Gross margin"]


def test_driver_pages_are_safe_file_names():
    assert pages.driver_page("Cardiovascular revenue (CAS / pulsed-field ablation)") == \
        "drivers/cardiovascular-revenue-cas-pulsed-field-ablation.md"


def test_position_reads_what_a_user_types(tmp_path):
    """The block is the user's to type in; '$82.06' or '82.06 (avg)' must read as 82.06, and the user's extra lines
    survive a rewrite by the confirm step."""
    b = brain(tmp_path)
    t = open(os.path.join(b, "thesis.md")).read()
    for typed in ("$82.06", "82.06 (avg)", "$1,082.06"):
        open(os.path.join(b, "thesis.md"), "w").write(t.replace("entry price:", f"entry price: {typed}"))
        assert pages.read_position(b)["entry_price"] == float(typed.split()[0].strip("$").replace(",", ""))
    open(os.path.join(b, "thesis.md"), "w").write(t.replace("entry price:", "entry price: about half"))
    with pytest.raises(ValueError, match="entry price"):
        pages.read_position(b)
    open(os.path.join(b, "thesis.md"), "w").write(t.replace("entry price:", "entry price:\nnote: half size"))
    pages.write_position(b, status="long", since="2026-12-01", entry_price=70.0)
    assert "note: half size" in open(os.path.join(b, "thesis.md")).read()
    assert pages.read_position(b) == {"status": "long", "since": "2026-12-01", "entry_price": 70.0}


def test_levels_take_the_leading_number(tmp_path):
    b = brain(tmp_path)
    pages.add_version(b, "## v1 2026-11-19 (pitch)\n### Levels\nbuy: 62.84 (3:1 rung)\nno-brainer: $49.43\ntrim:\n")
    assert pages.latest_levels(b) == {"buy": 62.84, "no_brainer": 49.43, "trim": None}
    pages.add_version(b, "## v2 2026-12-19 (pitch)\n### Levels\nbuy: see note\n")
    with pytest.raises(ValueError, match="buy"):
        pages.latest_levels(b)


def test_driver_names_drop_the_analysts_process_notes(tmp_path):
    td = tmp_path / "SFM"
    pages.ensure(str(td), "SFM")
    w = td / "Filings Research" / "_work"
    w.mkdir(parents=True)
    (w / "drivers.md").write_text("### Driver 1: Unit growth (volume)\n"
                                  "### Driver 4: Store operating cost (labor and occupancy), added after the PM review\n"
                                  "### Driver 5: Pricing (added after the PM review)\n")
    assert pages.key_drivers(str(td)) == ["Unit growth (volume)", "Store operating cost (labor and occupancy)",
                                          "Pricing"]


# why: the skeleton's seed plate says "(none yet)"; preflight and model-earnings-after must not take it for a pitch's
# plate, or a rerun reads an empty page while the real last view sits at the old Pitch/_work/plate.md
def test_plate_written_tells_a_pitch_plate_from_the_seed(tmp_path):
    b = brain(tmp_path)
    plate = os.path.join(b, "plate.md")
    assert not pages.plate_written(plate)
    assert not pages.plate_written(os.path.join(b, "nope.md"))
    open(plate, "w").write("# DXCM plate\n\n## Current conclusions\n- Call: Watch\n\n## Links\n")
    assert pages.plate_written(plate)


# why: a pitch after a review keys its thesis_status to the previous version's numbered points (number and head as
# printed), so the points must read back exactly as thesis.py wrote them
def test_version_points_read_the_numbered_heads(tmp_path):
    b = brain(tmp_path)
    assert pages.version_points(b) == []
    pages.add_version(b, "## v1 2026-11-19 (pitch)\n### Call\nCall: Watch\n### Thesis points\n1. Volume runway\n"
                         "2. Set-up — the 2027 guide is low\n### Key drivers\n- 1. not a point\n")
    assert pages.version_points(b) == [{"point": 1, "head": "Volume runway"},
                                       {"point": 2, "head": "Set-up — the 2027 guide is low"}]


# why: plan.py (write-pitch's R28) and review_check.py (track-review) key the reviewer's statuses to these heads; one
# parser means they cannot disagree. An older thesis.py appended " — <status> (reviewer: <status>): <reason>" to the
# point line; that tail is cut, but a head's own " — intact despite X" stays whole.
def test_version_points_cut_only_an_old_status_tail(tmp_path):
    b = brain(tmp_path)
    pages.add_version(b, "## v1 2026-11-19 (pitch)\n### Thesis points\n1. Volume — intact despite X\n"
                         "2. Margin recovery — weakened (reviewer: broken): two quarters down\n3. Estimates low — intact\n"
                         "4. Set-up — intact despite X — broken\n### Key drivers\n")
    assert [p["head"] for p in pages.version_points(b)] == ["Volume — intact despite X", "Margin recovery",
                                                           "Estimates low", "Set-up — intact despite X"]


# why: write-pitch's analyst may change only the plate's conclusions; when the brain check finds it touched anything
# else, code puts the brain back as it was (the librarian's pages, thesis.md, the plate's Links) and keeps the plate
def test_restore_puts_back_all_but_the_plates_conclusions(tmp_path):
    b = brain(tmp_path)
    plate = os.path.join(b, "plate.md")
    open(plate, "w").write("# DXCM plate\n\n## Current conclusions\n(none yet)\n\n## Links\n- [Debate](debate.md)\n")
    snap = pages.snapshot(b, str(tmp_path / "snap"))
    open(plate, "w").write("# DXCM plate\n\n## Current conclusions\n- Call: Long\n\n## Links\n- [Gone](x.md)\n")
    open(os.path.join(b, "debate.md"), "a").write("- edited\n")
    os.remove(os.path.join(b, "guidance.md"))
    open(os.path.join(b, "sources", "stray.md"), "w").write("x\n")
    pages.add_version(b, "## v1 2026-11-19 (pitch)\n### Call\nCall: Long\n")
    done = pages.restore(b, snap)
    assert sorted(done) == ["debate.md", "guidance.md", "plate.md", "sources/stray.md", "thesis.md"]
    for f in ("debate.md", "guidance.md", "thesis.md"):
        assert open(os.path.join(b, f)).read() == open(os.path.join(snap, f)).read(), f
    assert not os.path.exists(os.path.join(b, "sources", "stray.md"))
    assert open(plate).read() == "# DXCM plate\n\n## Current conclusions\n- Call: Long\n\n## Links\n- [Debate](debate.md)\n"
    assert pages.restore(b, snap) == []


# why: lib/brain is shared (check.py, pages.py, sweep.py, thesis.py); a skill that puts it FIRST on sys.path lets those
# names shadow the skill's own modules of the same name (a future scripts/check.py would silently import the brain's).
# Skills append it, so their own folder always wins.
def test_skills_append_lib_brain_to_the_path_rather_than_put_it_first():
    import glob
    import re
    root = os.path.join(os.path.dirname(__file__), "..")
    bad = []
    for f in glob.glob(os.path.join(root, "skills", "*", "scripts", "*.py")):
        for i, line in enumerate(open(f), 1):
            if re.search(r"sys\.path\.insert\(0,.*\"lib\",\s*\"brain\"", line):
                bad.append(f"{os.path.relpath(f, root)}:{i}")
    assert not bad, bad


def test_ensure_adds_the_assumptions_page_to_every_brain(tmp_path):
    """R-909: the brain records each forecast assumption with the catalyst that tests it, so a review can see that the
    base case assumed no CMS decision before reading a pitch that says otherwise. A brain made before the page existed
    gets it on its next run; a page that exists is never touched."""
    b = pages.ensure(str(tmp_path / "DXCM"), "DXCM")
    p = os.path.join(b, "assumptions.md")
    assert open(p).read() == "# DXCM Assumptions\n\n## Timeline\n"
    open(p, "a").write("- kept\n")
    pages.ensure(str(tmp_path / "DXCM"), "DXCM")
    assert open(p).read().endswith("- kept\n")
