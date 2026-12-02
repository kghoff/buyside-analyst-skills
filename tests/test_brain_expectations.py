"""The expectations page is the brain's point-in-time record of what we and the Street expected. It is worth having
only if nobody retouches it: code appends a section per run date, a same-day rerun replaces that day's section, an
older day is never edited, and the librarian is kept out of it by the permissions check."""
import json
import os
import sys

import openpyxl

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib", "brain"))
import check  # noqa: E402
import expectations as ex  # noqa: E402
import pages  # noqa: E402

HERE = os.path.dirname(__file__)


def compare_json(tmp_path, cons=171.5):
    c = {"ticker": "TST", "asof": "2026-12-02", "model": None, "plan": None,
         "periods": {"quarters": ["Q4 26E"], "years": ["2026E"], "actual_quarters": [], "actual_years": []},
         "vendors": [{"id": "canalyst", "name": "Canalyst (AlphaSense)", "kind": "estimate", "asof": "2026-11-06"},
                     {"id": "va", "name": "Visible Alpha consensus", "kind": "consensus", "asof": "2026-11-19"}],
         "lines": [{"id": "rev", "label": "Revenue", "unit": "level", "group": "Income statement",
                    "mod": {"row": 5, "key": "INCOME STATEMENT | Revenue", "col_of": {"Q4 26E": "D", "2026E": "E"}},
                    "vendors": {"canalyst": {"label": "Total Revenue", "match": "synonym", "values": {"Q4 26E": 170.0, "2026E": 620.0}},
                                "va": {"label": "Total revenue", "match": "synonym", "values": {"Q4 26E": cons, "2026E": 625.0},
                                       "high": {"Q4 26E": 175.0}, "low": {"Q4 26E": 168.0}}}},
                   {"id": "eps_ng", "label": "Non-GAAP EPS, diluted", "unit": "per_share", "group": "Per share",
                    "mod": {"row": 6, "key": "NON-GAAP METRICS | Non-GAAP EPS, Diluted", "col_of": {"Q4 26E": "D", "2026E": "E"}},
                    "vendors": {"canalyst": {"label": "Non-GAAP Diluted EPS", "match": "synonym", "values": {"Q4 26E": 0.9, "2026E": 3.2}},
                                "va": {"label": "EPS - Diluted - Operating", "match": "synonym", "values": {"Q4 26E": 0.91, "2026E": 3.31}}}}],
         "unmapped": {}, "skipped_files": [], "guidance": [], "notes": []}
    p = tmp_path / "compare.json"
    p.write_text(json.dumps(c))
    return str(p)


def model_xlsx(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "MOD"
    ws["D5"], ws["E5"], ws["D6"], ws["E6"] = 168.0, 610.0, 0.88, 3.25
    p = tmp_path / "TST_model.xlsx"
    wb.save(p)
    return str(p)


def yahoo_json(tmp_path):
    snap = {"asof": "2026-11-18", "yahoo": {"trend": [
        {"period": "0q", "endDate": "2026-12-31", "earningsEstimate": {"avg": 0.92}},
        {"period": "0y", "endDate": "2026-12-31", "earningsEstimate": {"avg": 3.3}},
        {"period": "+1y", "endDate": "2027-12-31", "earningsEstimate": {"avg": 3.6}}]}}
    p = tmp_path / "2026-11-18.json"
    p.write_text(json.dumps(snap))
    return str(p)


def test_section_holds_ours_consensus_vendor_and_yahoo_on_one_row(tmp_path):
    b = pages.ensure(str(tmp_path / "TST"), "TST")
    r = ex.append(b, compare_json(tmp_path), yahoo_snapshot=yahoo_json(tmp_path), date="2026-12-02", model=model_xlsx(tmp_path))
    text = open(os.path.join(b, "expectations.md")).read()
    assert text.startswith("# TST expectations")
    assert "## [2026-12-02] model-street run (vendors: Canalyst (AlphaSense) 2026-11-06 estimate; Visible Alpha consensus 2026-11-19 consensus)" in text
    assert "| Revenue | level | Q4 26E | 168.0 | 171.5 | 175.0 | 168.0 | 170.0 |  |" in text          # ours, consensus, high, low, estimate; no Yahoo on revenue
    assert "| Non-GAAP EPS, diluted | per_share | Q4 26E | 0.88 | 0.91 |  |  | 0.90 | 0.92 |" in text  # Yahoo's 0q matched by end date
    assert r["rows"] == 4 and not r["replaced"]
    assert pages.last_log(b, ("ingest",)) == "2026-12-02"


def test_a_later_day_appends_and_the_older_section_is_untouched(tmp_path):
    b = pages.ensure(str(tmp_path / "TST"), "TST")
    ex.append(b, compare_json(tmp_path, cons=171.5), date="2026-12-02")
    before = open(os.path.join(b, "expectations.md")).read()
    ex.append(b, compare_json(tmp_path, cons=173.0), date="2026-12-09")
    after = open(os.path.join(b, "expectations.md")).read()
    assert after.startswith(before.rstrip("\n"))                       # the old section is byte-for-byte still there
    assert [d for d, _ in ex.sections(b)] == ["2026-12-02", "2026-12-09"]
    assert "| 171.5 |" in after and "| 173.0 |" in after


def test_same_day_rerun_replaces_only_that_days_section(tmp_path):
    b = pages.ensure(str(tmp_path / "TST"), "TST")
    ex.append(b, compare_json(tmp_path, cons=171.5), date="2026-12-02")
    ex.append(b, compare_json(tmp_path, cons=172.0), date="2026-12-09")
    r = ex.append(b, compare_json(tmp_path, cons=199.9), date="2026-12-02")
    text = open(os.path.join(b, "expectations.md")).read()
    assert r["replaced"] and text.count("## [2026-12-02]") == 1 and text.count("## [2026-12-09]") == 1
    assert "| 199.9 |" in text and "| 171.5 |" not in text and "| 172.0 |" in text


def test_the_librarian_may_not_write_the_page(tmp_path):
    # Why: the page's value is that it was never retouched; check.py's permissions table keeps every agent out.
    b = pages.ensure(str(tmp_path / "TST"), "TST")
    ex.append(b, compare_json(tmp_path), date="2026-12-02")
    snap = pages.snapshot(b, str(tmp_path / "before"))
    with open(os.path.join(b, "expectations.md"), "a") as f:
        f.write("\n- a librarian bullet\n")
    probs = check.permissions(snap, b, "librarian")
    assert any("expectations.md" in p for p in probs)
    brief = open(os.path.join(HERE, "..", "lib", "brain", "references", "librarian_brief.md")).read()
    assert "expectations.md" in brief and "never write" in brief.lower()
