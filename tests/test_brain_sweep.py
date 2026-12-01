"""The sweep decides what the librarian reads. Two failures matter: missing a new source (the brain goes stale and the
review judges old news) and flooding the librarian with ten years of filings or with work files (cost, and
intermediate reasoning passing as evidence)."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "brain"))
import pages  # noqa: E402
import sweep  # noqa: E402


def touch(root, rel, text="x\n", age_days=0):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(text)
    t = time.time() - age_days * 86400
    os.utime(p, (t, t))
    return rel


def setup(tmp_path):
    root = str(tmp_path / "DXCM")
    pages.ensure(root, "DXCM")
    return root


def test_only_markdown_sources_outside_work_folders(tmp_path):
    root = setup(tmp_path)
    keep = [touch(root, "Earnings Calls/_md/2026 Q3 DXCM call.md"), touch(root, "Monitor/_web/2026-12-07/a.md"),
            touch(root, "Analyst Notes/ir call.md"), touch(root, "Valuation/2026-11-19 DXCM Valuation Note.md")]
    for rel in ("Filings Research/_work/drivers.md", "Pitch/_work/plate.md", "_manifest.md", "Brain/plate.md",
                "Earnings Calls/2026 Q3 DXCM call.pdf", "_model_work/x.md", "Filings Research/fig/a.md"):
        touch(root, rel)
    assert sorted(s["path"] for s in sweep.new_sources(root)) == sorted(keep)


def test_ingested_files_are_not_offered_again_unless_changed(tmp_path):
    root = setup(tmp_path)
    rel = touch(root, "Analyst Notes/a.md")
    sweep.mark(root, [rel])
    assert sweep.new_sources(root) == []
    time.sleep(0.01)
    open(os.path.join(root, rel), "a").write("more\n")
    assert [s["path"] for s in sweep.new_sources(root)] == [rel]


def test_backfill_takes_the_recent_stack_and_parks_the_rest(tmp_path):
    root = setup(tmp_path)
    calls = [f"Earnings Calls/_md/{y} Q{q} DXCM call.md" for y in (2024, 2025) for q in (1, 2, 3, 4)]
    for i, rel in enumerate(calls):          # oldest first: 360, 320, ... 80 days old
        touch(root, rel, age_days=360 - i * 40)
    touch(root, "10-Ks/_md/DXCM 2024 10-K.md", age_days=500)
    touch(root, "10-Ks/_md/DXCM 2025 10-K.md", age_days=100)
    touch(root, "Filings Research/2026-11-09 DXCM Filings Research Report.md")
    touch(root, "Filings Research/2026-11-08 DXCM Filings Research Report (long version).md")
    picked, parked = sweep.backfill(root, today="2026-11-30")
    paths = [s["path"] for s in picked]
    assert sum("Earnings Calls" in p for p in paths) == 4
    assert "10-Ks/_md/DXCM 2025 10-K.md" in paths and "10-Ks/_md/DXCM 2024 10-K.md" in parked
    assert "Filings Research/2026-11-09 DXCM Filings Research Report.md" in paths
    assert not any("long version" in p for p in paths)
    sweep.mark(root, paths + parked, parked=parked)
    assert sweep.new_sources(root) == []
    led = json.load(open(os.path.join(root, "Brain", "_ingested.json")))
    assert led["10-Ks/_md/DXCM 2024 10-K.md"]["parked"] is True


def test_batches_are_at_most_twelve(tmp_path):
    root = setup(tmp_path)
    for i in range(30):
        touch(root, f"Analyst Notes/n{i:02d}.md")
    b = sweep.batches(sweep.new_sources(root))
    assert [len(x) for x in b] == [12, 12, 6]


def test_backfill_ranks_same_minute_conversions_by_their_name(tmp_path):
    """collect-documents converts a decade of calls in one go, so file times say nothing about which call is newest;
    the backfill must still read the last four calls, not four arbitrary ones."""
    root = setup(tmp_path)
    calls = [f"Earnings Calls/_md/{y} Q{q} DXCM call.md" for y in (2024, 2025) for q in (1, 2, 3, 4)]
    for rel in reversed(calls):              # newest written first: file times run against the calendar
        touch(root, rel, age_days=10)
    picked, _ = sweep.backfill(root, today="2026-11-30")
    assert sorted(s["path"] for s in picked) == sorted(calls[-4:])


def test_new_sources_come_in_publication_order(tmp_path):
    """The librarian files a batch top to bottom and decides 'new' or 'returning' from what is already filed, so a
    newer call filed before an older one turns the timeline upside down. Same-minute conversions: the name decides."""
    root = setup(tmp_path)
    calls = [f"Earnings Calls/_md/2025 Q{q} DXCM call.md" for q in (1, 2, 3, 4)]
    for rel in reversed(calls):
        touch(root, rel, age_days=10)
    assert [s["path"] for s in sweep.new_sources(root)] == calls
    picked, _ = sweep.backfill(root, today="2026-11-30")
    assert [s["path"] for s in picked] == calls


def test_peer_filings_in_the_industry_tabs_are_not_this_names_sources(tmp_path):
    root = setup(tmp_path)
    touch(root, "Industry P&L/peers/ABT/_md/ABT 2025 10-K.md")
    keep = touch(root, "Analyst Notes/a.md")
    assert [s["path"] for s in sweep.new_sources(root)] == [keep]


def test_backfill_reads_a_year_of_investor_letters_and_sec_correspondence(tmp_path):
    root = setup(tmp_path)
    keep = [touch(root, "Investor Letters/_md/2026-08-01 fund letter.md"),
            touch(root, "SEC Correspondence/_md/2026-03-01 comment letter.md")]
    old = touch(root, "SEC Correspondence/_md/2024-03-01 comment letter.md")
    picked, parked = sweep.backfill(root, today="2026-11-30")
    assert sorted(s["path"] for s in picked) == sorted(keep) and parked == [old]


def test_backfill_reads_a_year_of_the_company_s_other_news(tmp_path):
    """Being informed on a name means every release, not only the earnings ones: a payer decision, a management
    change or a deal filed on an 8-K lands in News Releases (collect-documents). The first filling of a brain must
    read the last twelve months of them, like the decks and events, or the brain starts blind to them."""
    root = setup(tmp_path)
    keep = touch(root, "News Releases/_md/2026-11-19 X 8-K 8.01 EX-99.1.md")
    old = touch(root, "News Releases/_md/2024-02-01 X 8-K 5.02.md")
    picked, parked = sweep.backfill(root, today="2026-11-30")
    assert [s["path"] for s in picked] == [keep] and parked == [old]


def test_fiscal_labels_are_dated_by_the_company_s_own_calendar(tmp_path):
    """B: a May fiscal year makes '2027 Q1' a summer-2026 quarter. Reading it as calendar Q1 2027 would file it after
    sources published months later, and the librarian would call the older point 'returning'. The quarter's release
    dates it; with no release, the fiscal period end (from _manifest.json) plus 35 days."""
    root = str(tmp_path / "NKE")
    pages.ensure(root, "NKE")
    json.dump({"fiscalYearEnd": "0531"}, open(os.path.join(root, "_manifest.json"), "w"))
    order = ["10-Ks/_md/NKE 2026 10-K.md", "Earnings Calls/_md/2026 Q4 NKE call.md",   # same date: by path
             "Press Releases/_md/2026 Q4 NKE release 2026-06-26.md", "Analyst Notes/2026-08-15 note.md",
             "Earnings Calls/_md/2027 Q1 NKE call.md", "Press Releases/_md/2027 Q1 NKE release 2026-10-01.md",
             "Analyst Notes/2026-12-20 later.md", "10-Qs/_md/NKE 2027 Q2 10-Q.md", "Analyst Notes/2027-01-10 x.md"]
    for rel in reversed(order):
        touch(root, rel, age_days=5)
    t = time.time() - 5 * 86400                      # one conversion minute for all of them
    for rel in order:
        os.utime(os.path.join(root, rel), (t, t))
    assert [s["path"] for s in sweep.new_sources(root)] == order


# why: /track-review writes its draft note at the final path before the pitch (the thesis version links there); a
# monitor or ingest run in between must not file a half-written review as a source. The full note has no marker.
def test_a_track_review_draft_is_not_offered(tmp_path):
    root = setup(tmp_path)
    touch(root, "Reviews/2027-01-05 DXCM review.md", "<!-- draft: track-review -->\n# DXCM review\n")
    assert sweep.new_sources(root) == []
    touch(root, "Reviews/2027-01-05 DXCM review.md", "# DXCM review\n**Conclusion:** ...\n")
    assert [s["path"] for s in sweep.new_sources(root)] == ["Reviews/2027-01-05 DXCM review.md"]


def test_backfill_reads_the_newest_forecast_write_up_and_model_update_note(tmp_path):
    """R-909: every judgment agent's output reaches the brain. The forecast write-up (the assumptions behind the
    model) and the latest model-update note (what the last roll changed and why) are the team's own reasoning; the
    first filling of a brain reads the newest of each, like the valuation note and the pitch."""
    root = setup(tmp_path)
    touch(root, "Forecast/2026-06-01 X Forecast Write-up.md", age_days=200)
    keep = [touch(root, "Forecast/2026-11-11 X Forecast Write-up.md"),
            touch(root, "Model Updates/2026-10-30 X 2026 Q3 update.md")]
    picked, parked = sweep.backfill(root, today="2026-11-30")
    assert sorted(s["path"] for s in picked) == sorted(keep)
    assert parked == ["Forecast/2026-06-01 X Forecast Write-up.md"]


# why: iCloud drops "<name> 2.md" copies beside the original; filed again, the same call or report would count as a
# second source (a repeated claim looks like confirmation). A name ending in a number with no original beside it is a
# real document ("... HEDIS 2027.md", "Part 2.md") and is still read.
def test_icloud_copies_beside_their_original_are_not_offered(tmp_path):
    root = setup(tmp_path)
    keep = [touch(root, "Earnings Calls/_md/2025 Q3 DXCM call.md"), touch(root, "Analyst Notes/part 2.md"),
            touch(root, "Sellside Research/_md/2026-08-03 BofA HEDIS 2027.md")]
    touch(root, "Earnings Calls/_md/2025 Q3 DXCM call 2.md")
    touch(root, "Earnings Calls/_md/2025 Q3 DXCM call 3.md")
    assert sorted(s["path"] for s in sweep.new_sources(root)) == sorted(keep)


# why: anchors in the brain are written with "/" (manual/brain.md); on Windows os.path.relpath gives backslashes, and a
# librarian citing those would fail every check. The sweep hands out "/" paths on every platform.
def test_paths_use_forward_slashes_on_every_platform(tmp_path, monkeypatch):
    root = setup(tmp_path)
    touch(root, "Earnings Calls/_md/2025 Q3 DXCM call.md")
    touch(root, "Filings Research/_work/drivers.md")
    real = os.path.relpath
    monkeypatch.setattr(sweep.os.path, "relpath", lambda p, start: real(p, start).replace("/", "\\"))   # what Windows gives
    monkeypatch.setattr(sweep.os, "sep", "\\")
    assert [s["path"] for s in sweep.new_sources(root)] == ["Earnings Calls/_md/2025 Q3 DXCM call.md"]
