"""A re-segment must stop the chain before the roll (spec 5 step 2): a forecast rolled on segments the model no longer
matches is wrong in a way no later check catches."""
import json
import os
import time

import resegment

AFTER = time.mktime((2026, 12, 1, 12, 0, 0, 0, 0, -1))
BEFORE = time.mktime((2026, 11, 1, 12, 0, 0, 0, 0, -1))


def test_new_recast_file_after_the_version_stops(tmp_path):
    td = tmp_path / "DXCM"
    (td / "Segment Recasts").mkdir(parents=True)
    (td / "Segment Recasts" / "2026-12-10 DXCM segment recast.pdf").write_text("x")
    r = resegment.detect(str(td), since="2026-11-19", update_work=None)
    assert r["stop"] and "Segment Recasts" in r["why"][0]


def test_old_recast_does_not_stop(tmp_path):
    td = tmp_path / "DXCM"
    (td / "Segment Recasts").mkdir(parents=True)
    (td / "Segment Recasts" / "2024-06-13 DXCM segment recast.pdf").write_text("x")
    assert not resegment.detect(str(td), since="2026-11-19", update_work=None)["stop"]


def test_undated_recast_is_judged_by_its_modified_time(tmp_path):
    td = tmp_path / "DXCM"
    (td / "Segment Recasts").mkdir(parents=True)
    f = td / "Segment Recasts" / "DXCM recast.pdf"
    f.write_text("x")
    os.utime(f, (BEFORE, BEFORE))
    assert not resegment.detect(str(td), since="2026-11-19", update_work=None)["stop"]
    os.utime(f, (AFTER, AFTER))
    assert resegment.detect(str(td), since="2026-11-19", update_work=None)["stop"]


def match(uw, q, labels, name="match.json", when=AFTER, annual=False):
    d = uw / q
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(json.dumps({"no_layout": [{"label": x, "annual": annual} for x in labels]}))
    os.utime(d / name, (when, when))
    return str(d / name)


GEO = ["US", "International", "Total"]       # a release's revenue-by-geography table: columns match.py can't place


def test_the_same_unplaceable_table_as_last_quarter_does_not_stop(tmp_path):
    """DXCM's release prints a US | International | Total table every quarter; match.py files its lines under
    no_layout each time. Routine, not a re-segment: a stop here would end every real review."""
    uw = tmp_path / "update"
    match(uw, "Q3 26", GEO, when=BEFORE)
    match(uw, "Q4 26", GEO)
    r = resegment.detect(str(tmp_path / "X"), since="2026-11-19", update_work=str(uw))
    assert not r["stop"] and r["warnings"] == []


def test_a_new_segment_label_stops(tmp_path):
    uw = tmp_path / "update"
    match(uw, "Q3 26", GEO, when=BEFORE)
    match(uw, "Q4 26", GEO + ["Segment A revenue"])
    r = resegment.detect(str(tmp_path / "X"), since="2026-11-19", update_work=str(uw))
    assert r["stop"] and "Segment A revenue" in r["why"][0] and "International" not in r["why"][0]


def test_the_baseline_is_the_newest_earlier_quarter(tmp_path):
    uw = tmp_path / "update"
    match(uw, "Q4 25", ["Segment A revenue"], when=BEFORE)
    match(uw, "Q3 26", GEO, when=BEFORE)
    match(uw, "Q1 27", GEO, when=BEFORE)          # a later quarter is no baseline for Q4 26
    match(uw, "Q4 26", GEO + ["Segment A revenue"])
    assert resegment.detect(str(tmp_path / "X"), since="2026-11-19", update_work=str(uw))["stop"]


def test_no_baseline_is_a_warning_not_a_stop(tmp_path):
    uw = tmp_path / "update"
    match(uw, "Q4 26", ["Segment A revenue"])
    r = resegment.detect(str(tmp_path / "X"), since="2026-11-19", update_work=str(uw))
    assert not r["stop"] and "Segment A revenue" in r["warnings"][0]


def test_one_quarter_check_for_model_update(tmp_path):
    """model-update --stop-on-resegment checks the quarter it just matched, before it writes anything."""
    uw = tmp_path / "update"
    match(uw, "Q3 26", GEO, when=BEFORE)
    p = match(uw, "Q4 26", GEO + ["Segment A revenue"], when=BEFORE)
    r = resegment.check_match(p, str(uw))
    assert r["stop"] and "Segment A revenue" in r["why"][0]
    assert resegment.main(["--match", p, "--update-work", str(uw)]) == 0


def test_a_10q_match_compares_with_the_last_10q_match(tmp_path):
    uw = tmp_path / "update"
    match(uw, "Q2 26", GEO, name="match_10q.json", when=BEFORE)
    match(uw, "Q3 26", GEO, name="match_10q.json")
    assert not resegment.detect(str(tmp_path / "X"), since="2026-11-19", update_work=str(uw))["stop"]


def test_a_recast_filed_on_the_version_date_counts(tmp_path):
    td = tmp_path / "DXCM"
    (td / "Segment Recasts").mkdir(parents=True)
    (td / "Segment Recasts" / "2026-11-19 DXCM segment recast.pdf").write_text("x")
    assert resegment.detect(str(td), since="2026-11-19", update_work=None)["stop"]


def test_annual_lines_before_a_q4_do_not_stop(tmp_path):
    """match.py also files a release's full-year lines under no_layout before a Q4 (no quarter to go to): routine,
    not a re-segment."""
    uw = tmp_path / "update"
    match(uw, "Q2 26", [], name="match_10q.json", when=BEFORE)
    match(uw, "Q3 26", ["Revenue (FY)"], name="match_10q.json", annual=True)
    assert not resegment.detect(str(tmp_path / "X"), since="2026-11-19", update_work=str(uw))["stop"]


def test_an_old_match_file_does_not_stop(tmp_path):
    uw = tmp_path / "update"
    match(uw, "Q2 26", ["Segment A revenue"], when=BEFORE)
    assert not resegment.detect(str(tmp_path / "X"), since="2026-11-19", update_work=str(uw))["stop"]


# Real-shaped 10-Q filing lines (DXCM): rollforward rows carry the period's date, buyback rows the month range,
# exhibits a footnote mark. They change every quarter and land under no_layout; a 10-Q pass never stops.
TENQ_Q2 = ["Balance at March 31, 2026", "Balance at June 30, 2026", "4/01/2026 - 4/30/2026", "5/01/2026 - 5/31/2026",
           "6/01/2026 - 6/30/2026", "Other income (expense), net", "10.1*", "Revenue (1)"]
TENQ_Q3 = ["Balance at June 30, 2026", "Balance at September 30, 2026", "7/01/2026 - 7/31/2026",
           "8/01/2026 - 8/31/2026", "9/01/2026 - 9/30/2026", "Other income (expense), net", "10.2*", "31.1*",
           "Revenue (2)", "Segment A revenue"]


def test_two_consecutive_10q_passes_never_stop(tmp_path):
    """match.py files every unreadable 10-Q / 10-K table under no_layout, and their labels carry the period. A stop
    there would end every 10-Q pass, and the stopped match_10q.json would block every later review."""
    uw = tmp_path / "update"
    match(uw, "Q2 26", TENQ_Q2, name="match_10q.json", when=BEFORE)
    p = match(uw, "Q3 26", TENQ_Q3, name="match_10q.json")
    r = resegment.detect(str(tmp_path / "X"), since="2026-11-19", update_work=str(uw))
    assert not r["stop"]
    assert not resegment.check_match(p, str(uw))["stop"]


def test_dated_labels_compare_equal_once_normalised(tmp_path):
    """Even on a release, a label that differs only by its date, digits or footnote marks is the same line."""
    uw = tmp_path / "update"
    match(uw, "Q2 26", ["Balance at June 30, 2026", "Revenue (1)", "US"], when=BEFORE)
    match(uw, "Q3 26", ["Balance at Sept. 30, 2026", "Revenue (2)*", "U.S."])
    assert not resegment.detect(str(tmp_path / "X"), since="2026-11-19", update_work=str(uw))["stop"]


def test_a_release_with_a_new_segment_label_stops(tmp_path):
    uw = tmp_path / "update"
    match(uw, "Q3 26", ["Direct", "Distributor", "Total revenue"], when=BEFORE)
    match(uw, "Q4 26", ["Direct", "Distributor", "Total revenue", "Segment A revenue"])
    r = resegment.detect(str(tmp_path / "X"), since="2026-11-19", update_work=str(uw))
    assert r["stop"] and "Segment A revenue" in r["why"][0]


def test_an_empty_baseline_warns_rather_than_stops(tmp_path):
    """A quarter before had no unplaceable table at all: the first one is not evidence of a re-segment."""
    uw = tmp_path / "update"
    match(uw, "Q3 26", [], when=BEFORE)
    match(uw, "Q4 26", ["Segment A revenue"])
    r = resegment.detect(str(tmp_path / "X"), since="2026-11-19", update_work=str(uw))
    assert not r["stop"] and "Segment A revenue" in r["warnings"][0]


def test_normalising_keeps_words_that_start_like_a_month():
    """'Market', 'Decrease', 'Mayo', 'Junior' are not dates: cutting them would make two different lines look alike."""
    assert resegment.norm("Market access revenue") == "market access revenue"
    assert resegment.norm("Decrease in inventory") == "decrease in inventory"
    assert resegment.norm("Balance at Dec. 31, 2026") == "balance at"


def handled(uw, recasts=(), quarters=()):
    """What /model-resegment writes once it has carried a re-segment into the model."""
    d = uw.parent / "resegment"
    d.mkdir(parents=True, exist_ok=True)
    (d / "handled.json").write_text(json.dumps([{"recasts": list(recasts), "quarters": list(quarters),
                                                "effective": "Q1 27", "date": "2026-12-05"}]))


def test_a_recast_already_carried_into_the_model_no_longer_stops(tmp_path):
    """Once /model-resegment has layered the new segments, the same recast file must not end every later review."""
    td = tmp_path / "DXCM"
    (td / "Segment Recasts").mkdir(parents=True)
    (td / "Segment Recasts" / "2026-12-10 DXCM segment recast.pdf").write_text("x")
    uw = tmp_path / "model" / "_model_work" / "update"
    uw.mkdir(parents=True)
    handled(uw, recasts=["2026-12-10 DXCM segment recast.pdf"])
    r = resegment.detect(str(td), since="2026-11-19", update_work=str(uw))
    assert not r["stop"] and any("model-resegment" in w for w in r["warnings"])


def test_a_quarter_already_handled_no_longer_stops(tmp_path):
    uw = tmp_path / "model" / "_model_work" / "update"
    match(uw, "Q3 26", GEO, when=BEFORE)
    p = match(uw, "Q4 26", GEO + ["Segment A revenue"])
    handled(uw, quarters=["Q4 26"])
    assert not resegment.detect(str(tmp_path / "X"), since="2026-11-19", update_work=str(uw))["stop"]
    assert not resegment.check_match(p, str(uw))["stop"]


def test_an_unhandled_new_recast_still_stops(tmp_path):
    td = tmp_path / "DXCM"
    (td / "Segment Recasts").mkdir(parents=True)
    (td / "Segment Recasts" / "2027-03-01 DXCM segment recast.pdf").write_text("x")
    uw = tmp_path / "model" / "_model_work" / "update"
    uw.mkdir(parents=True)
    handled(uw, recasts=["2026-12-10 DXCM segment recast.pdf"])
    assert resegment.detect(str(td), since="2026-11-19", update_work=str(uw))["stop"]


def test_a_handled_stem_covers_the_pdf_and_its_markdown_twin(tmp_path):
    td = tmp_path / "DXCM"
    (td / "Segment Recasts").mkdir(parents=True)
    (td / "Segment Recasts" / "2026-12-10 DXCM segment recast.pdf").write_text("x")
    uw = tmp_path / "model" / "_model_work" / "update"
    uw.mkdir(parents=True)
    handled(uw, recasts=["2026-12-10 DXCM segment recast"])
    assert not resegment.detect(str(td), since="2026-11-19", update_work=str(uw))["stop"]
