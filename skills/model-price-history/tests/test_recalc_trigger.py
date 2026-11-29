"""When MOD must be recalculated before the prototype reads it.

A model just saved by another skill's script (model-ratios' rebuild, SFM 2026-11-29) holds formulas with no saved
results. The old trigger looked only at revenue and EPS, so a rebuilt ROIC row read as blank and verify expected an
empty ROIC overlay that Excel fills: 2,944 false failures."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from build import needs_recalc  # noqa: E402

Q = ["Q1 25", "Q2 25", "Q3 25", "Q4 25"]


def mod(values):
    return {"rows": {k: 1 for k in values}, "values": values}


def test_a_blank_reported_revenue_or_eps_quarter_needs_it():
    v = {"revenue": {q: 1.0 for q in Q}, "eps_gaap": {**{q: 1.0 for q in Q}, "Q2 25": None}}
    assert needs_recalc(mod(v), Q, ["roic"])


def test_an_overlay_row_with_no_saved_result_in_the_latest_quarter_needs_it():
    v = {"revenue": {q: 1.0 for q in Q}, "eps_gaap": {q: 1.0 for q in Q}, "roic": {q: None for q in Q}}
    assert needs_recalc(mod(v), Q, ["roic"])


def test_an_overlay_blank_only_in_its_first_quarters_is_normal():
    # TTM ROIC has no value until four quarters exist: that alone must not force a LibreOffice run
    v = {"revenue": {q: 1.0 for q in Q}, "eps_gaap": {q: 1.0 for q in Q},
         "roic": {"Q1 25": None, "Q2 25": None, "Q3 25": 0.1, "Q4 25": 0.11}}
    assert not needs_recalc(mod(v), Q, ["roic", "missing_role"])
