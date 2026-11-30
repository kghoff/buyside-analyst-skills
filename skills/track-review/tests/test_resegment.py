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
