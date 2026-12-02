import copy
import datetime as dt
import os
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
sys.path.insert(0, os.path.join(HERE, "fixtures"))
import make_fixture  # noqa: E402

QUARTERS, YEARS = ["Q1 26E", "Q2 26E"], ["2026E", "2027E", "2028E"]
ACT_Q = ["Q1 24", "Q2 24", "Q3 24", "Q4 24", "Q1 25", "Q2 25", "Q3 25", "Q4 25"]
ACT_Y = ["2023", "2024", "2025"]
VENDORS = [{"id": "canalyst", "name": "Canalyst", "kind": "estimate", "file": "/x/Test Co TEST US.xlsx",
            "sheet": "Model", "asof": "2026-11-06", "last_actual": "Q3-2026"},
           {"id": "va", "name": "Visible Alpha", "kind": "consensus", "file": "/x/TEST tear sheet.xlsx",
            "sheet": "Pre-Earning Consensus", "asof": "2026-11-19", "last_actual": "3Q-26"}]


def compare_dict(model, with_vendors=True):
    """A compare() result written by hand to the contract: 4 lines in 2 groups, one of them a % line, one unmapped for
    Visible Alpha (with candidates), vendor values on every period of both blocks, consensus high / low on EPS."""
    cols = make_fixture.columns(model)
    periods = QUARTERS + YEARS + ACT_Q + ACT_Y

    def mod(row, key):
        return {"row": row, "key": key, "col_of": {p: cols[p] for p in periods}}

    def vals(base, step=1.0):
        return {p: round(base + i * step, 4) for i, p in enumerate(periods)}

    def vend(label, base, step=1.0, match="synonym", hi=None, lo=None, sheet="Model"):
        d = {"label": label, "row": 7, "match": match, "values": vals(base, step),
             "cells": {p: f"{sheet}!{chr(68 + i)}7" for i, p in enumerate(periods)}}
        if hi is not None:
            d["high"] = vals(base + hi, step)
            d["low"] = vals(base - hi, step)
        return d

    lines = [
        {"id": "rev", "label": "Revenue", "unit": "level", "group": "Revenue", "mod": mod(3, "INCOME STATEMENT | Revenue"),
         "vendors": {"canalyst": vend("Total Revenue, mm", 300.0, 2.0), "va": vend("Total revenue", 305.0, 2.0, "synonym", hi=4.0, sheet="Pre-Earning Consensus")}},
        {"id": "rev_g", "label": "Revenue growth", "unit": "pct", "group": "Revenue", "mod": mod(4, "INCOME STATEMENT | Revenue | % yoy"),
         "vendors": {"canalyst": vend("Y/Y Total Revenue growth, %", 0.07, 0.001, "token"), "va": {"label": None, "candidates": [["Total revenue - Y/Y growth", 0.61], ["Total revenue", 0.4]]}}},
        {"id": "gp", "label": "Gross profit", "unit": "level", "group": "Margins", "mod": mod(5, "INCOME STATEMENT | Gross Profit"),
         "vendors": {"canalyst": vend("Gross Profit, mm", 180.0, 1.5), "va": vend("Gross profit - operating", 182.0, 1.5, sheet="Pre-Earning Consensus")}},
        {"id": "eps_ng", "label": "EPS, non-GAAP", "unit": "per_share", "group": "Earnings", "mod": mod(14, "NON-GAAP METRICS | Non-GAAP EPS, Diluted"),
         "vendors": {"canalyst": vend("Non-GAAP Diluted EPS", 1.0, 0.05), "va": vend("EPS - Diluted - Operating", 1.02, 0.05, hi=0.03, sheet="Pre-Earning Consensus")}},
    ]
    C = {"ticker": "TEST", "asof": "2026-12-02", "model": model, "plan": None,
         "periods": {"quarters": QUARTERS, "years": YEARS, "actual_quarters": ACT_Q, "actual_years": ACT_Y},
         "vendors": copy.deepcopy(VENDORS), "lines": lines, "unmapped": {"va": ["rev_g"]}, "skipped_files": [],
         "guidance": [{"type": "Forward", "item": "Non-GAAP EPS", "period": "FY2026", "low": 5.5, "high": 5.55, "mid": 5.525,
                       "date": dt.date(2026, 10, 21), "source": "Press Release"},
                      {"type": "Forward", "item": "Organic growth", "period": "FY2026", "low": 0.065, "high": 0.075, "mid": 0.07,
                       "date": dt.date(2026, 7, 16), "source": "Press Release"}],
         "notes": ["Canalyst's forecast is its own analysts' estimate, not consensus."]}
    if not with_vendors:
        C["vendors"], C["unmapped"], C["guidance"], C["notes"] = [], {}, [], []
        for ln in C["lines"]:
            ln["vendors"] = {}
    return C


class Recorder:
    """Stands in for compare.compare: returns the hand-written dict and remembers what build passed it."""

    def __init__(self, with_vendors=True):
        self.calls, self.with_vendors = [], with_vendors

    def __call__(self, model, files, plan, overrides):
        self.calls.append({"files": list(files), "plan": plan, "overrides": overrides})
        return compare_dict(model, self.with_vendors)


@pytest.fixture(scope="session")
def fixture_model(tmp_path_factory):
    """TEST_model.xlsx, built once per session. Tests that change it copy it first."""
    return make_fixture.build(str(tmp_path_factory.mktemp("fx") / "TEST_model.xlsx"))


@pytest.fixture(scope="session")
def built(fixture_model, tmp_path_factory):
    """One build of the fixture with both vendors: (out path, report, work dir, the recorder)."""
    import build
    work = str(tmp_path_factory.mktemp("work"))
    out = os.path.join(work, "out.xlsx")
    rec = Recorder()
    rep = build.build(fixture_model, work, "TEST", out, vendor_files=["/x/Test Co TEST US.xlsx", "/x/TEST tear sheet.xlsx"],
                      compare_fn=rec, today=dt.date(2026, 12, 2))
    return out, rep, work, rec
