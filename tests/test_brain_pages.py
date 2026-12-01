"""The brain's files are the team's memory; these tests protect the two things that make it trustworthy: the user's
position block is never overwritten by an agent, and thesis versions are only ever added (a post-mortem needs the
version as it stood when the call was made)."""
import json
import os
import subprocess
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
    assert pages.read_position(b) == {"status": None, "since": None, "trades": []}
    pages.write_position(b, status="watch", since="2026-11-19")
    assert pages.read_position(b) == {"status": "watch", "since": "2026-11-19", "trades": []}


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


def test_the_users_extra_lines_survive_a_rewrite(tmp_path):
    """The block is the user's to type in; a note they added under it must survive the confirm step's rewrite."""
    b = brain(tmp_path)
    t = open(os.path.join(b, "thesis.md")).read()
    open(os.path.join(b, "thesis.md"), "w").write(t.replace("trades:", "trades:\nnote: half size"))
    pages.write_position(b, status="long", since="2026-12-01")
    assert "note: half size" in open(os.path.join(b, "thesis.md")).read()
    assert pages.read_position(b) == {"status": "long", "since": "2026-12-01", "trades": []}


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


LADDER = [("2027-01-10", "buy", 200, 64.20), ("2027-02-14", "buy", 100, 58.90),
          ("2027-09-03", "sell", 150, 96.10), ("2028-01-22", "sell", 150, 104.75)]


def laddered(tmp_path):
    b = brain(tmp_path)
    pages.write_position(b, status="long", since="2027-01-10")
    for d, s, n, p in LADDER:
        pages.add_trade(b, d, s, n, p)
    return b


def test_trades_are_the_users_ladder_in_date_order(tmp_path):
    """Laddered entries and exits (PM-6): every fill is kept, oldest first, so average cost and exposure are right."""
    b = laddered(tmp_path)
    t = pages.read_position(b)["trades"]
    assert [(x["date"], x["side"], x["shares"], x["price"]) for x in t] == LADDER
    assert "- 2027-02-14 buy 100 @ 58.90" in open(os.path.join(b, "thesis.md")).read()


def test_shares_held_follow_the_log(tmp_path):
    t = pages.read_position(laddered(tmp_path))["trades"]
    assert pages.shares_held(t, "2027-01-09") == 0
    assert pages.shares_held(t, "2027-02-14") == 300
    assert pages.shares_held(t, "2027-09-03") == 150
    assert pages.shares_held(t, "2028-01-22") == 0


def test_summary_of_a_round_trip_matches_hand_math(tmp_path):
    """Average cost (200*64.20 + 100*58.90)/300 = 62.4333; average exit (96.10 + 104.75)/2 = 100.425;
    P&L = 150*(96.10+104.75) - 300*62.4333 = 11397.50."""
    t = pages.read_position(laddered(tmp_path))["trades"]
    rt = pages.round_trips(t)
    assert len(rt) == 1 and rt[0]["closed"] is True
    s = pages.trip_summary(rt[0])
    assert s["side"] == "long" and s["shares"] == 300
    assert round(s["avg_cost"], 4) == 62.4333 and round(s["avg_exit"], 3) == 100.425
    assert round(s["pnl"], 2) == 11397.50
    assert s["first"] == "2027-01-10" and s["last"] == "2028-01-22"
    assert 0.78 < s["mwr"] < 0.82          # money-weighted annual return on the dated cash flows (hand-checked: NPV is 0 at 0.8015)


def test_short_round_trip_profits_when_the_price_falls(tmp_path):
    b = brain(tmp_path)
    pages.write_position(b, status="short", since="2027-01-10")
    pages.add_trade(b, "2027-01-10", "short", 100, 50.0)
    pages.add_trade(b, "2027-06-10", "cover", 100, 40.0)
    s = pages.trip_summary(pages.round_trips(pages.read_position(b)["trades"])[-1])
    assert s["side"] == "short" and round(s["pnl"], 2) == 1000.0


def test_a_new_round_trip_starts_after_the_shares_net_to_zero(tmp_path):
    b = laddered(tmp_path)
    pages.add_trade(b, "2028-06-01", "buy", 50, 80.0)
    rt = pages.round_trips(pages.read_position(b)["trades"])
    assert [r["closed"] for r in rt] == [True, False] and rt[1]["trades"][0]["date"] == "2028-06-01"


def test_closed_needs_the_log_to_net_to_zero(tmp_path):
    b = brain(tmp_path)
    pages.write_position(b, status="long", since="2027-01-10")
    pages.add_trade(b, "2027-01-10", "buy", 100, 10.0)
    with pytest.raises(ValueError, match="net"):
        pages.write_position(b, status="closed", since="2027-05-01")
    pages.add_trade(b, "2027-05-01", "sell", 100, 12.0)
    pages.write_position(b, status="closed", since="2027-05-01")
    assert pages.read_position(b)["status"] == "closed"


def test_a_pass_is_closed_with_no_trades(tmp_path):
    b = brain(tmp_path)
    pages.write_position(b, status="closed", since="2027-05-01")
    assert pages.read_position(b) == {"status": "closed", "since": "2027-05-01", "trades": []}


def test_bad_trade_lines_name_their_line(tmp_path):
    b = brain(tmp_path)
    t = open(os.path.join(b, "thesis.md")).read().replace("trades:\n", "trades:\n- 2027-01-10 purchase 5 @ 1\n")
    open(os.path.join(b, "thesis.md"), "w").write(t)
    with pytest.raises(ValueError, match="purchase"):
        pages.read_position(b)


def test_selling_more_than_held_is_refused(tmp_path):
    b = brain(tmp_path)
    pages.add_trade(b, "2027-01-10", "buy", 10, 5.0)
    with pytest.raises(ValueError, match="more than"):
        pages.add_trade(b, "2027-01-11", "sell", 11, 5.0)


def test_an_old_block_with_entry_price_still_reads(tmp_path):
    """DXCM and SFM were written before the trade log: 'entry price:' is read and ignored, never an error."""
    b = brain(tmp_path)
    pages.write_position(b, status="watch", since="2026-11-19")
    t = open(os.path.join(b, "thesis.md")).read().replace("trades:\n", "entry price: \n")
    open(os.path.join(b, "thesis.md"), "w").write(t)
    assert pages.read_position(b)["trades"] == []


# --- review fixes (2026-12-01): the user's numbers are theirs, and a position can be re-entered and closed ---
def thesis(b):
    return open(os.path.join(b, "thesis.md")).read()


def edit(b, old, new):
    t = thesis(b).replace(old, new)
    open(os.path.join(b, "thesis.md"), "w").write(t)


def test_a_million_share_fill_survives_a_rewrite(tmp_path):
    """1,234,567 shares must stay readable after the next fill rewrites the block (never '1.23457e+06')."""
    b = brain(tmp_path)
    pages.add_trade(b, "2027-01-10", "buy", "1,234,567", "64.20")
    pages.add_trade(b, "2027-02-10", "buy", 10, 64.20)
    assert "- 2027-01-10 buy 1,234,567 @ 64.20" in thesis(b)
    assert pages.read_position(b)["trades"][0]["shares"] == 1234567


def test_a_four_decimal_price_and_the_typed_text_are_never_reformatted(tmp_path):
    """The log is the user's record: a price typed as $64.2075 is written back exactly, and the CLI's string stays as is."""
    b = brain(tmp_path)
    pages.add_trade(b, "2027-01-10", "buy", "100", "$64.2075")
    pages.add_trade(b, "2027-01-11", "buy", "100.50", "64.2")
    t = thesis(b)
    assert "- 2027-01-10 buy 100 @ $64.2075" in t and "- 2027-01-11 buy 100.50 @ 64.2" in t
    assert pages.read_position(b)["trades"][0]["price"] == 64.2075


def test_fractional_shares_net_to_zero(tmp_path):
    """0.3 - 0.1 - 0.2 is not zero in floats; share sums are exact, so the position closes."""
    b = brain(tmp_path)
    pages.add_trade(b, "2027-01-10", "buy", "0.3", 10.0)
    pages.add_trade(b, "2027-01-11", "sell", "0.1", 10.0)
    pages.add_trade(b, "2027-01-12", "sell", "0.2", 10.0)
    assert pages.round_trips(pages.read_position(b)["trades"])[0]["closed"] is True
    pages.write_position(b, "closed", None)


def test_a_dash_note_above_the_trades_stays_above_them(tmp_path):
    """The user's own extra lines keep their place; a note above trades: must not slide under it and read as a bad fill."""
    b = brain(tmp_path)
    edit(b, "trades:", "- half size until the CMS decision\ntrades:")
    pages.add_trade(b, "2027-01-10", "buy", 100, 10.0)
    t = thesis(b)
    assert t.index("- half size") < t.index("trades:") < t.index("- 2027-01-10 buy")
    assert len(pages.read_position(b)["trades"]) == 1


def test_a_typed_entry_price_is_kept_and_a_blank_one_dropped(tmp_path):
    b = brain(tmp_path)
    edit(b, "trades:", "entry price: 82.06 (avg)\ntrades:")
    pages.write_position(b, "long", "2027-01-01")
    assert "entry price: 82.06 (avg)" in thesis(b)
    edit(b, "entry price: 82.06 (avg)", "entry price:")
    pages.write_position(b, "long", "2027-01-01")
    assert "entry price" not in thesis(b)


def test_a_hand_edited_overlap_is_refused_on_read_and_names_its_line(tmp_path):
    """A hand edit that sells more than held (or flips to a short without closing) must fail loudly, with the line."""
    b = brain(tmp_path)
    edit(b, "trades:", "trades:\n- 2027-01-10 buy 100 @ 10\n"
                                         "- 2027-02-10 sell 150 @ 12")
    with pytest.raises(ValueError, match=r"thesis.md line \d+.*2027-02-10 sell 150.*more than"):
        pages.read_position(b)


def test_a_bad_trade_line_names_its_line_number_in_thesis_md(tmp_path):
    b = brain(tmp_path)
    edit(b, "trades:", "trades:\n- 2027-01-10 purchase 5 @ 1")
    n = thesis(b).splitlines().index("- 2027-01-10 purchase 5 @ 1") + 1
    with pytest.raises(ValueError, match=rf"thesis.md line {n}: .*purchase"):
        pages.read_position(b)


def test_a_profitable_short_has_a_positive_money_weighted_return(tmp_path):
    """A short's capital is the proceeds it took in. Short 100 @ 50, cover 100 @ 40 a year later: flows -5000 then
    +100 x (2 x 50 - 40) = +6000, so the return is +20% (not the -20% a long-style sign gives)."""
    b = brain(tmp_path)
    pages.add_trade(b, "2027-01-10", "short", 100, 50.0)
    pages.add_trade(b, "2028-01-10", "cover", 100, 40.0)
    s = pages.trip_summary(pages.round_trips(pages.read_position(b)["trades"])[-1])
    assert s["pnl"] == 1000.0 and 0.195 < s["mwr"] < 0.205


def test_a_same_day_round_trip_has_no_rate_and_says_why(tmp_path):
    b = brain(tmp_path)
    pages.add_trade(b, "2027-01-10", "buy", 100, 10.0)
    pages.add_trade(b, "2027-01-10", "sell", 100, 11.0)
    s = pages.trip_summary(pages.round_trips(pages.read_position(b)["trades"])[0])
    assert s["mwr"] is None and "no annual rate" in s["mwr_note"] and s["pnl"] == 100.0


def test_re_entry_after_a_close_sets_the_status_and_says_so(tmp_path):
    """A name closed in May that is bought again must become a long again from the new fill, and the user is told."""
    b = brain(tmp_path)
    pages.add_trade(b, "2027-01-10", "buy", 100, 10.0)
    pages.add_trade(b, "2027-05-01", "sell", 100, 12.0)
    pages.write_position(b, "closed", "2027-05-01")
    note = pages.add_trade(b, "2028-01-10", "buy", 50, 9.0)
    assert pages.read_position(b)["status"] == "long" and pages.read_position(b)["since"] == "2028-01-10"
    assert "closed" in note and "long" in note


def test_a_first_fill_on_a_watch_name_makes_it_a_position(tmp_path):
    b = brain(tmp_path)
    pages.write_position(b, "watch", "2026-11-19")
    pages.add_trade(b, "2027-01-10", "short", 10, 5.0)
    assert (pages.read_position(b)["status"], pages.read_position(b)["since"]) == ("short", "2027-01-10")


def test_closed_since_defaults_to_the_last_trade_and_cannot_precede_it(tmp_path):
    b = brain(tmp_path)
    pages.add_trade(b, "2027-01-10", "buy", 100, 10.0)
    pages.add_trade(b, "2027-05-01", "sell", 100, 12.0)
    with pytest.raises(ValueError, match="earlier than the last trade"):
        pages.write_position(b, "closed", "2027-04-01")
    pages.write_position(b, "closed", None)
    assert pages.read_position(b)["since"] == "2027-05-01"


def test_a_pass_needs_its_date(tmp_path):
    with pytest.raises(ValueError, match="needs its date"):
        pages.write_position(brain(tmp_path), "closed", None)


PY = [sys.executable, os.path.join(os.path.dirname(__file__), "..", "lib", "brain", "pages.py")]


def run_cli(*args):
    r = subprocess.run(PY + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def test_cli_trade_summary_and_closing(tmp_path):
    """The user's path: record fills with the command, see the round trip, close it without typing a date."""
    b = brain(tmp_path)
    for d, side, n, pr in (("2027-01-10", "buy", "100", "10.00"), ("2027-05-01", "sell", "100", "12.50")):
        rc, out, err = run_cli("trade", "--brain", b, "--date", d, "--side", side, "--shares", n, "--price", pr)
        assert rc == 0, err
    assert "- 2027-05-01 sell 100 @ 12.50" in thesis(b)
    rc, out, err = run_cli("summary", "--brain", b)
    s = json.loads(out)
    assert rc == 0 and s[0]["closed"] is True and s[0]["pnl"] == 250.0
    rc, out, err = run_cli("position", "--brain", b, "--set-status", "closed")
    assert rc == 0 and json.loads(out)["status"] == "closed" and json.loads(out)["since"] == "2027-05-01"
    rc, out, err = run_cli("trade", "--brain", b, "--date", "2028-01-10", "--side", "buy", "--shares", "5",
                           "--price", "9")
    assert rc == 0 and "note" in json.loads(out)


# --- re-review fixes ---
def test_a_note_below_the_log_stays_out_of_the_log(tmp_path):
    """The user's line under the trades must be separated by a blank line, or the next read takes it for a fill."""
    b = brain(tmp_path)
    edit(b, "trades:\n", "trades:\n- 2027-01-10 buy 100 @ 10\n\n- remember: trim at 15\n")
    pages.write_position(b, "long", "2027-01-10")
    pages.add_trade(b, "2027-02-10", "buy", 50, "11")
    assert len(pages.read_position(b)["trades"]) == 2 and "- remember: trim at 15" in thesis(b)


def test_share_text_the_log_cannot_read_is_refused_before_writing(tmp_path):
    """'1e6' or 'abc' must never reach the file; the CLI says so in one line, not a traceback."""
    b = brain(tmp_path)
    before = thesis(b)
    with pytest.raises(ValueError, match="1e6"):
        pages.add_trade(b, "2027-01-10", "buy", "1e6", "10")
    rc, out, err = run_cli("trade", "--brain", b, "--date", "2027-01-10", "--side", "buy", "--shares", "abc",
                           "--price", "10")
    assert rc == 1 and "abc" in json.loads(out)["error"] and "Traceback" not in err and thesis(b) == before


def test_a_break_even_same_day_trip_has_no_rate(tmp_path):
    """Every cash flow on one date: there is no annual rate, even when the flows sum to exactly zero."""
    t = [{"date": "2027-01-10", "side": "buy", "shares": 10, "price": 10.0},
         {"date": "2027-01-10", "side": "sell", "shares": 10, "price": 10.0}]
    s = pages.trip_summary({"trades": t, "closed": True})
    assert s["mwr"] is None and "mwr_note" in s


def test_a_backdated_fill_does_not_move_status_or_since(tmp_path):
    """Filling in a forgotten earlier buy is not a re-entry: the position's status and date stay."""
    b = brain(tmp_path)
    pages.add_trade(b, "2027-03-01", "buy", 100, 10.0)
    pages.add_trade(b, "2027-02-01", "buy", 50, 9.0)
    p = pages.read_position(b)
    assert (p["status"], p["since"]) == ("long", "2027-03-01") and len(p["trades"]) == 2
