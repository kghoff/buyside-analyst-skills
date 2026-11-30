"""The note's before / after table must show the call and the levels as the thesis versions recorded them and the IRR
and R/R as the Valuation tab showed them at that moment; a value read from the wrong version or a stale tab would
tell the user the review changed nothing (or something) when it did not."""
import os
import sys

import openpyxl

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "lib", "brain"))
import pages  # noqa: E402
import values  # noqa: E402

V1 = "## v1 2026-11-19 (pitch)\n### Call\nCall: Watch\nAction: wait\nPrice: $70\n### Levels\nbuy: 62.84\nno-brainer:\ntrim:\n### Thesis points\n1. A\n"
V2 = V1.replace("v1 2026-11-19 (pitch)", "v2 2027-01-05 (review)").replace("Watch", "Long").replace("62.84", "70.5")


def wb(tmp_path, irr, rr):
    w = openpyxl.Workbook()
    ws = w.active
    ws.title = "Valuation"
    ws.append(["IRR", irr])
    ws.append(["Blended reward / risk", rr])
    p = str(tmp_path / f"v{irr}.xlsx")
    w.save(p)
    return p


def test_reads_the_named_version_and_the_valuation_labels(tmp_path):
    b = pages.ensure(str(tmp_path / "DXCM"), "DXCM")
    pages.add_version(b, V1)
    pages.add_version(b, V2)
    assert values.read(wb(tmp_path, 0.12, 1.4), b, 1) == {"call": "Watch", "buy": 62.84, "irr": 0.12, "rr": 1.4,
                                                         "eps": {}, "version": 1}
    assert values.read(wb(tmp_path, 0.21, 2.6), b, None)["call"] == "Long"


def test_missing_labels_are_none_not_zero(tmp_path):
    b = pages.ensure(str(tmp_path / "DXCM"), "DXCM")
    pages.add_version(b, V1)
    w = openpyxl.Workbook()
    w.active.title = "Valuation"
    p = str(tmp_path / "e.xlsx")
    w.save(p)
    r = values.read(p, b, None)
    assert r["irr"] is None and r["rr"] is None
