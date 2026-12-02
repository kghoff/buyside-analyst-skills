import json, os

import p2preflight
from fixtures import SELLSIDE, make_src


def test_stop_without_phase1(tmp_path):
    src = make_src(str(tmp_path), phase1=False)
    r = p2preflight.run("DXCM", src, "2026-11-09")
    assert r["status"] == "stop" and "research-filings" in r["missing"][0]["fix"]


def test_stop_when_sellside_markdown_missing(tmp_path):
    src = make_src(str(tmp_path))
    os.remove(os.path.join(src, "Sellside Research", "_md", list(SELLSIDE)[0] + ".md"))
    r = p2preflight.run("DXCM", src, "2026-11-09")
    assert r["status"] == "stop" and "collect-documents" in r["missing"][0]["fix"]


def test_ok_writes_run_json_with_groups(tmp_path):
    src = make_src(str(tmp_path))
    r = p2preflight.run("DXCM", src, "2026-11-09")
    assert r["status"] == "ok"
    run = json.load(open(os.path.join(src, "Street Research", "_work", "run.json")))
    assert run["phase1_as_of"] == "2026-10-29" and run["as_of"] == "2026-11-09"
    labels = [l for g in run["groups"] for l in g["labels"]]
    assert sorted(labels) == sorted(SELLSIDE)                 # every report in exactly one group
    assert [g["id"] for g in run["groups"]][0] == "s1"


def test_expert_calls_form_their_own_groups():
    """An expert call is an interview, not research: its reader weighs the operator's vantage point and incentives
    (R-094), so tier-2 transcripts never share a group with reports, and the group says which prompt to dispatch."""
    items = [{"label": "jpm", "words": 100, "tier": 1}, {"label": "call-a", "words": 100, "tier": 2},
             {"label": "ms", "words": 100, "tier": 3}, {"label": "call-b", "words": 100, "tier": 2}]
    g = p2preflight.groups(items)
    assert [(x["id"], x["kind"], x["labels"]) for x in g] == [("s1", "sellside", ["jpm", "ms"]),
                                                              ("e1", "expert", ["call-a", "call-b"])]
    assert p2preflight.groups([{"label": "jpm", "words": 100}])[0]["kind"] == "sellside"   # an unfiled report reads as a report


def test_prompts_carry_the_same_tier_order_as_the_grouping():
    """R-163's order lives in four prompts and the brief; a renumbering that misses one would have agents ranking
    facts by two different ladders. Expert calls are tier 2 here because p2preflight sends tier 2 to its own reader."""
    ref = os.path.join(os.path.dirname(p2preflight.__file__), "..", "references")
    for name in ("street_brief.md", "sellside_reader_prompt.md", "synthesis_prompt.md", "writer_prompt.md",
                 "pm_review_prompt.md", "expert_reader_prompt.md"):
        text = open(os.path.join(ref, name), encoding="utf-8").read()
        assert "2 independent research" not in text.lower() and "4 news" not in text.lower(), name
    assert p2preflight.EXPERT_TIER == 2
    syn = open(os.path.join(ref, "synthesis_prompt.md"), encoding="utf-8").read()
    assert "`expert`: tier 2" in syn and "tier 5" in syn and "6 street data" in syn


def test_groups_split_on_words_and_file_count():
    items = [{"label": f"r{i}", "words": 6000} for i in range(5)]
    g = p2preflight.groups(items)
    assert [x["labels"] for x in g] == [["r0", "r1"], ["r2", "r3"], ["r4"]]   # 15,000-word cap
    small = [{"label": f"r{i}", "words": 100} for i in range(5)]
    assert [len(x["labels"]) for x in p2preflight.groups(small)] == [4, 1]       # 4-file cap


def test_warns_on_company_documents_newer_than_phase1(tmp_path):
    newer = {"call:2026Q4": {"category": "Earnings Calls", "label": "2026 Q4 DXCM call", "status": "found", "files": []}}
    src = make_src(str(tmp_path), extra_items=newer)
    r = p2preflight.run("DXCM", src, "2026-11-09")
    assert r["status"] == "warn" and r["newer_docs"] == ["2026 Q4 DXCM call"]


def test_empty_sellside_folder_warns_web_only(tmp_path):
    src = make_src(str(tmp_path), sellside={})
    r = p2preflight.run("DXCM", src, "2026-11-09")
    assert r["status"] == "warn" and r["sellside"] == 0


def test_stop_when_new_sellside_pdf_not_registered(tmp_path):
    src = make_src(str(tmp_path))
    open(os.path.join(src, "Sellside Research", "2026-11-05 GS note - New.pdf"), "wb").write(b"%PDF")
    open(os.path.join(src, "Sellside Research", list(SELLSIDE)[0] + ".pdf"), "wb").write(b"%PDF")   # registered: fine
    r = p2preflight.run("DXCM", src, "2026-11-09")
    assert r["status"] == "unfiled" and "2026-11-05 GS note - New.pdf" in r["files"]   # the skill files them itself
    assert "collect-documents" in r["missing"][0]["fix"]
    assert "2026-11-05 GS note - New.pdf" in r["missing"][0]["what"]


def test_stop_when_an_unregistered_spreadsheet_or_screenshot_is_dropped(tmp_path):
    # Why: since 2026-12-02 the intake files spreadsheets and screenshots too; an unfiled one must stop the run the
    # way an unfiled PDF does, or the readers silently miss a vendor export the user dropped in.
    src = make_src(str(tmp_path))
    os.makedirs(os.path.join(src, "Sellside Research", "_Street Data"), exist_ok=True)
    open(os.path.join(src, "Sellside Research", "_Street Data", "vendor export.xlsx"), "wb").write(b"PK")
    open(os.path.join(src, "Sellside Research", "Screenshot 2026-12-02.PNG"), "wb").write(b"\x89PNG")   # any case
    r = p2preflight.run("DXCM", src, "2026-11-09")
    assert r["status"] == "unfiled" and "vendor export.xlsx" in r["files"]
    assert "Screenshot 2026-12-02.PNG" in r["missing"][0]["what"]


def test_stop_when_unregistered_pdf_sits_in_a_tier_folder(tmp_path):
    # The user may drop a PDF straight into a tier folder; it still has to be filed and converted first.
    src = make_src(str(tmp_path))
    os.makedirs(os.path.join(src, "Sellside Research", "4 Independent Analysis"))
    open(os.path.join(src, "Sellside Research", "4 Independent Analysis", "sa.pdf"), "wb").write(b"%PDF")
    r = p2preflight.run("DXCM", src, "2026-11-09")
    assert r["status"] == "unfiled" and "sa.pdf" in r["files"]
