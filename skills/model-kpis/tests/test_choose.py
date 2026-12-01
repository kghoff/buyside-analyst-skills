"""Which figure wins when documents print different values for one period. With prefer_restated the NEWEST document
must win: that is the point of a restatement. A segment recast is named by its date ("2026-07-15 TEST segment
recast"), not by a fiscal period, and used to rank below every dated document, so the quarter's own release (the old
basis) beat the recast that restated it. The releases' names carry both a fiscal period and a publication date
("2026 Q4 TEST release 2026-06-03"), which is the calendar a date-named document is placed on."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import kpi_check  # noqa: E402

CAL = [("2026-06-03", "Q4 26"), ("2026-09-01", "Q1 27")]


def e(value, file, docper, typ):
    return {"period": "Q2 26", "value": value, "file": file, "line": 1, "_docper": docper, "_type": typ}


RELEASE = e(10, "Press Releases/_md/2026 Q2 TEST release 2026-01-20.md", "Q2 26", "release")
TENK = e(11, "10-Ks/_md/TEST 2026 10-K.md", "FY 26", "10-K")
RECAST = e(12, "Segment Recasts/_md/2026-07-15 TEST segment recast.md", None, "recast")
LATER = e(13, "Press Releases/_md/2027 Q1 TEST release 2026-09-01.md", "Q1 27", "release")


def test_a_recast_after_the_year_end_beats_the_release_and_the_10k():
    assert kpi_check.choose([RELEASE, TENK, RECAST], True, CAL)["value"] == 12


def test_a_release_published_after_the_recast_still_wins():
    assert kpi_check.choose([RELEASE, RECAST, LATER], True, CAL)["value"] == 13


def test_without_a_release_calendar_a_recast_counts_as_newest():
    assert kpi_check.choose([RELEASE, TENK, RECAST], True, [])["value"] == 12


def test_an_undated_document_with_no_period_still_ranks_last():
    other = e(14, "Other/_md/notes.md", None, "other")
    assert kpi_check.choose([RELEASE, other], True, CAL)["value"] == 10


def test_as_originally_reported_is_unchanged():
    """Without prefer_restated the period's own document wins, as before."""
    assert kpi_check.choose([RELEASE, RECAST, LATER], False, CAL)["value"] == 10


def test_the_calendar_is_read_from_release_names(tmp_path):
    d = tmp_path / "Press Releases" / "_md"
    d.mkdir(parents=True)
    for n in ("2026 Q4 TEST release 2026-06-03.md", "2027 Q1 TEST release 2026-09-01.md", "2025 Q3 TEST release.md"):
        (d / n).write_text("x")
    (tmp_path / "Investor Events").mkdir()
    (tmp_path / "Investor Events" / "2026-01-12 TEST conference.md").write_text("x")
    assert kpi_check.release_calendar(str(tmp_path)) == CAL
