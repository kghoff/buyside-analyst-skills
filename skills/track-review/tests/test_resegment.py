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


def test_model_update_no_layout_lines_stop(tmp_path):
    uw = tmp_path / "update" / "Q4 26"
    uw.mkdir(parents=True)
    (uw / "match.json").write_text(json.dumps({"no_layout": [{"label": "Segment A revenue"}]}))
    os.utime(uw / "match.json", (AFTER, AFTER))
    r = resegment.detect(str(tmp_path / "X"), since="2026-11-19", update_work=str(tmp_path / "update"))
    assert r["stop"] and "Segment A revenue" in r["why"][0]


def test_annual_lines_before_a_q4_do_not_stop(tmp_path):
    """match.py also files a release's full-year lines under no_layout before a Q4 (no quarter to go to): routine,
    not a re-segment."""
    uw = tmp_path / "update" / "Q2 26"
    uw.mkdir(parents=True)
    (uw / "match_10q.json").write_text(json.dumps({"no_layout": [{"label": "Revenue (FY)", "annual": True}]}))
    os.utime(uw / "match_10q.json", (AFTER, AFTER))
    assert not resegment.detect(str(tmp_path / "X"), since="2026-11-19", update_work=str(tmp_path / "update"))["stop"]


def test_an_old_match_file_does_not_stop(tmp_path):
    uw = tmp_path / "update" / "Q2 26"
    uw.mkdir(parents=True)
    (uw / "match.json").write_text(json.dumps({"no_layout": [{"label": "Segment A revenue"}]}))
    os.utime(uw / "match.json", (BEFORE, BEFORE))
    assert not resegment.detect(str(tmp_path / "X"), since="2026-11-19", update_work=str(tmp_path / "update"))["stop"]
