"""A reconciliation the reader cannot read must be said, not passed over (first met at STERIS, STE)."""
import json
import os
import subprocess
import sys

from test_extract import RELEASE, _model

SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "scripts")

# STE: one table, the metrics across the columns and a row of years beneath them - a layout no reader knows
MATRIX = """Non-GAAP Financial Measures

|  |  | Three months ended March 31, |
| --- | --- | --- |
|  |  | Gross Profit |  | Income from Operations |  | Diluted EPS |
|  |  | 2025 |  | 2024 |  | 2025 |  | 2024 |  | 2025 |  | 2024 |
| As reported, U.S. GAAP |  | $ | 641,211 |  |  | $ | 582,902 |  |  | $ | 216,148 |  |  | $ | 220,334 |  |  | $ | 1.48 |  |  | $ | 1.54 |  |
| Adjustments: |  |  |  |  |  |  |  |  |
| Amortization of acquired intangible assets |  | 979 |  |  | 393 |  |  | 70,909 |  |  | 67,760 |  |  |  |  |  |
| Adjusted |  | $ | 656,481 |  |  | $ | 604,311 |  |  | $ | 367,623 |  |  | $ | 335,881 |  |  | $ | 2.74 |  |  | $ | 2.41 |  |
"""


def _run(tmp_path, files):
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    for name, text in files.items(): (src / name).write_text(text)
    m = str(tmp_path / "TEST_model.xlsx"); _model(m); w = str(tmp_path / "w")
    r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "ng_extract.py"), "--src", str(tmp_path / "src"), "--model", m, "--work", w],
                       check=True, capture_output=True, text=True)
    return json.load(open(os.path.join(w, "candidates.json"))), open(os.path.join(w, "inventory.md")).read(), r.stdout


def test_a_release_with_adjusted_figures_in_a_table_that_gave_nothing_is_reported_as_not_read(tmp_path):
    # STE: 31 releases print a GAAP-to-adjusted table and the run ended 'candidates: 0' with nothing else said, so the
    # model had no non-GAAP section and only a person reading the release would know one was published
    C, inv, out = _run(tmp_path, {"Q4 25 TEST release 2025-05-14.md": MATRIX})
    assert C["candidates"] == [] and [os.path.basename(p) for p in C["not_read"]] == ["Q4 25 TEST release 2025-05-14.md"]
    assert "NOT READ" in out and "1 of 1 release" in out
    assert "not read" in inv.lower() and "Q4 25 TEST release 2025-05-14.md" in inv


def test_a_release_that_was_read_and_one_with_no_adjusted_table_are_not_flagged(tmp_path):
    # the flag is for a table the reader passed over: a release it read, and one that only mentions non-GAAP measures
    # in a sentence, are not failures
    prose = "Adjusted EBITDA and non-GAAP net income are discussed on the call.\n\n| Revenue | 100.0 | 90.0 |\n"
    C, inv, out = _run(tmp_path, {"Q2 22 TEST release 2022-07-28.md": RELEASE + "\nNon-GAAP measures are reconciled above.\n",
                                  "Q3 22 TEST release 2022-10-27.md": prose})
    assert C["candidates"] and C["not_read"] == [] and "NOT READ" not in out
