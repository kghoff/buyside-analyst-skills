"""Street data is the expectations bar (R-163) and consensus is an average of a distribution (R-150): when the
Street Models tab exists, the preview's agent must see, line by line, the Street's range for the quarter and where
our number sits in it, read from /model-street's compare.json (one mapping, never a second reading of the exports);
a vendor model's guidance log is kept beside the readers' trail and disagreements are flagged, not merged. Without
compare.json the preview says so and carries on."""
import json
import os

import context
from openpyxl.utils import column_index_from_string as ci

Q, FY = "Q4 26E", "2026E"


def _compare(tmp_path, with_consensus=True):
    vendors = [{"id": "can", "name": "Canalyst (AlphaSense)", "kind": "estimate", "file": "/x/can.xlsx"}]
    if with_consensus:
        vendors.insert(0, {"id": "va", "name": "Visible Alpha consensus", "kind": "consensus", "asof": "2026-11-19",
                           "file": "/x/2026-11-19 tear sheet.xlsx"})
    C = {"asof": "2026-12-02", "model": "/x/M.xlsx", "periods": {"quarters": [Q], "years": [FY]}, "vendors": vendors,
         "lines": [
             {"id": "rev", "label": "Revenue", "unit": "level", "mod": {"row": 10, "col_of": {Q: "F", FY: "G"}},
              "vendors": {"va": {"label": "Total revenue", "values": {Q: 100.0, FY: 400.0}, "high": {Q: 104.0}, "low": {Q: 98.0},
                                 "cells": {Q: "Pre!L15"}},
                          "can": {"label": "Total Revenue", "values": {Q: 99.0, FY: 405.0}}}},
             {"id": "org", "label": "Organic growth", "unit": "pct", "mod": {"row": 11, "col_of": {Q: "F"}},
              "vendors": {"va": {"label": "Organic growth", "values": {Q: 0.07}, "high": {Q: 0.08}, "low": {Q: 0.065}},
                          "can": {"label": None, "candidates": []}}},
             {"id": "eps", "label": "EPS, diluted", "unit": "per_share", "mod": {"row": 12, "col_of": {Q: "F"}},
              "vendors": {"va": {"label": "EPS", "values": {Q: 1.64}, "high": {Q: 1.65}, "low": {Q: 1.63}}}},
             {"id": "unm", "label": "Unmapped", "unit": "level", "mod": {"row": 13, "col_of": {Q: "F"}},
              "vendors": {"va": {"label": None, "candidates": [["x", 0.3]]}}}],
         "guidance": [
             {"type": "Forward", "item": "Non-GAAP Earnings Per Share - WAD", "period": "Q4 26", "low": 1.62, "high": 1.67, "mid": 1.645,
              "date": "2026-10-21", "source": "Press Release"},
             {"type": "Forward", "item": "Y/Y Comparable Sales Growth, %", "period": "2026", "low": 0.06, "high": 0.06, "mid": 0.06,
              "date": "2026-10-21", "source": "Press Release"},
             {"type": "Forward", "item": "Non-GAAP Earnings Per Share - WAD", "period": "2027", "low": 6.0, "high": 6.2, "mid": 6.1,
              "date": "2026-10-21", "source": "Press Release"}]}
    p = tmp_path / "compare.json"
    p.write_text(json.dumps(C))
    return str(p)


MOD = {(10, ci("F")): 106.0, (10, ci("G")): 390.0, (11, ci("F")): 0.075, (12, ci("F")): 1.60}


def test_dispersion_by_line_reads_the_range_ours_and_where_we_sit(tmp_path):
    sm = context.street_models(_compare(tmp_path), Q, FY, MOD)
    assert sm["status"] == "ok" and sm["vendor"] == "Visible Alpha consensus" and sm["estimate_vendor"] == "Canalyst (AlphaSense)"
    by = {r["line"]: r for r in sm["rows"]["quarter"]}
    assert set(by) == {"Revenue", "Organic growth", "EPS, diluted"}            # the unmapped line has no row
    rev = by["Revenue"]
    assert rev["spread"] == (104.0 - 98.0) / 100.0 and rev["ours"] == 106.0 and rev["where"] == "above"
    assert abs(rev["vs_mean"] - 0.06) < 1e-9 and rev["estimate"] == 99.0 and rev["cell"] == "Pre!L15"
    org = by["Organic growth"]
    assert round(org["spread"]) == 150 and org["where"] == "inside" and round(org["vs_mean"]) == 50   # bps on a pct line
    assert by["EPS, diluted"]["where"] == "below"
    fy = {r["line"]: r for r in sm["rows"]["fy"]}
    assert fy["Revenue"]["spread"] is None and fy["Revenue"]["where"] is None and fy["Revenue"]["ours"] == 390.0


def test_missing_compare_and_no_consensus_vendor_are_notes_not_stops(tmp_path):
    assert context.street_models(str(tmp_path / "none.json"), Q, FY, MOD)["status"] == "missing"
    sm = context.street_models(_compare(tmp_path, with_consensus=False), Q, FY, MOD)
    assert sm["status"] == "no_consensus" and sm["vendors"] == ["Canalyst (AlphaSense)"]


def test_vendor_guidance_log_is_kept_beside_the_trail_and_disagreements_flagged(tmp_path):
    ours = [{"key": "revenue", "title": "Revenue", "period": "FY2026", "cons": "rev_fy"},
            {"key": "eps", "title": "Adjusted EPS", "period": "Q4 26", "cons": "eps_q"}]
    vg = context.vendor_guidance(_compare(tmp_path), ours, Q, FY)
    assert vg["status"] == "ok" and vg["vendor"] == "Canalyst (AlphaSense)"
    assert [(r["kind"], r["period"]) for r in vg["rows"]] == [("eps", "Q4 26"), ("organic growth", "2026")]   # 2027 is out
    assert vg["flags"] == ["revenue for 2026: in the readers' guidance trail, not in the vendor's log",
                           "organic growth for 2026: in the vendor's log, not in the readers' guidance trail (a release the readers may have missed)"]


def test_context_md_carries_the_sections_and_says_when_absent(tmp_path, work):
    c = json.load(open(os.path.join(work, "context.json")))
    assert c["street_models"]["status"] == "missing" and c["vendor_guidance"]["status"] == "missing"
    md = open(os.path.join(work, "context.md")).read()
    assert "## Street dispersion by line" in md and "/model-street has not run" in md
    c["quarter"], c["fy"] = Q, FY
    c["street_models"] = context.street_models(_compare(tmp_path), Q, FY, MOD)
    c["vendor_guidance"] = context.vendor_guidance(_compare(tmp_path), [], Q, FY)
    md = "\n".join(context._street_models_md(c))
    assert "- Revenue (level): consensus 100.0, low 98.0, high 104.0, spread 6.0% of the mean; ours 106.0 (MOD row 10), above the range, ours vs mean +6.0%; one house 99.0 [Pre!L15]" in md
    assert "Organic growth (pct): consensus 7.0%, low 6.5%, high 8.0%, spread 150 bps" in md
    assert "FLAG: eps for Q4 26: in the vendor's log" in md
