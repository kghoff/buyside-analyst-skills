import os
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
sys.path.insert(0, os.path.join(HERE, "fixtures"))
import make_vendor_files as F  # noqa: E402
import periods as P  # noqa: E402
import vendors as V  # noqa: E402


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    d = tmp_path_factory.mktemp("vendors")
    # misleading names on purpose: the reader must go by content
    return {"canalyst": F.make_canalyst(str(d / "tear_sheet.xlsx")), "tear": F.make_va_tear(str(d / "model.xlsx")),
            "lim": F.make_va_lim(str(d / "whatever.xlsx")), "other": F.make_other(str(d / "Some Model.xlsx"))}


def test_canalyst_splits_actual_from_estimate_and_keeps_fractions(files):
    # why: Canalyst's forecast columns are its own estimates; the tab must label them as such, and its % rows are
    # already fractions, so nothing is divided twice
    v = V.read(files["canalyst"])
    assert v["id"] == "canalyst" and v["kind"] == "estimate" and v["asof"] == "2026-11-06"
    assert v["last_actual"] == "Q3 26"
    assert not V.is_estimate(v, "Q3 26") and V.is_estimate(v, "Q4 26") and V.is_estimate(v, "2026")
    s = v["series"]["Y/Y Medical Devices Organic Revenue growth"]
    assert s["unit"] == "pct" and s["values"]["Q4 26"] == 0.3
    assert v["series"]["Total Revenue"]["unit"] == "mm" and v["series"]["Total Revenue"]["values"]["2027"] == 700
    assert v["series"]["Total Revenue"]["cells"]["Q4 26"] == "Model!L7"


def test_canalyst_per_share_suffix_and_case_insensitive_duplicates(files):
    # why: '$/share' rows are per-share lines, and 'GAAP Gross Margin' is the same line as 'GAAP Gross margin'
    v = V.read(files["canalyst"])
    assert v["series"]["Non-GAAP Diluted Earnings Per Share"]["unit"] == "per_share"
    assert "GAAP Gross margin" in v["series"] and "GAAP Gross Margin" not in v["series"]
    assert v["duplicates"] == {"GAAP Gross margin": [15]}


def test_canalyst_guidance_forward_rows_only(files):
    v = V.read(files["canalyst"])
    assert v["guidance"] == [{"type": "Forward", "item": "Non-GAAP Earnings Per Share - WAD", "period": "2026", "low": 3.2,
                              "high": 3.4, "mid": 3.3, "date": "2026-10-21", "source": "Press Release"}]


def test_va_tear_sheet_percents_become_fractions_and_diff_new_columns_are_skipped(files):
    # why: Visible Alpha prints 13.26 for 13.26%; the 'New' and Diff columns are blank before a print and would
    # otherwise overwrite the 'Current' consensus for the same period
    v = V.read(files["tear"])
    assert v["id"] == "va_consensus" and v["kind"] == "consensus" and v["asof"] == "2026-11-19" and v["last_actual"] == "Q3 26"
    org = v["series"]["Total Medical devices - Organic growth"]
    assert org["unit"] == "pct" and abs(org["values"]["Q4 26"] - 0.1326) < 1e-9 and abs(org["values"]["Q1 25"] - 0.10) < 1e-9
    rev = v["series"]["Total revenue"]
    assert rev["values"]["Q4 26"] == 171.5 and rev["values"]["2026"] == 625      # Current, never the 999 in New
    assert set(rev["values"]) == {"Q1 25", "Q2 25", "Q3 25", "Q4 25", "Q1 26", "Q2 26", "Q3 26", "Q4 26", "Q1 27", "2025", "2026", "2027"}
    assert v["series"]["EPS - Diluted - Operating"]["unit"] == "per_share"
    assert v["duplicates"] == {"Total revenue": [13]}


def test_va_monitor_reads_values_and_dispersion_and_merges_under_the_tear_sheet(files):
    # why: the monitor is the only place the Street's high / low per line comes from; merged, the tear sheet's
    # value wins and the monitor adds the range
    lim = V.read(files["lim"])
    s = lim["series"]["Total revenue"]
    assert s["values"] == {"Q4 26": 171.5, "Q1 27": 180, "2026": 625}
    assert s["high"] == {"Q4 26": 175, "Q1 27": 183, "2026": 630} and s["low"]["2026"] == 620
    assert lim["series"]["Dividend per share"]["unit"] == "per_share"
    m = V.merge(V.read(files["tear"]), lim)
    assert m["series"]["Total revenue"]["values"]["Q4 26"] == 171.5
    assert m["series"]["Total revenue"]["high"]["2026"] == 630 and "Dividend per share" in m["series"]
    assert m["asof"] == "2026-12-02" and m["last_actual"] == "Q3 26"


def test_unknown_workbook_is_none_even_with_a_model_sheet(files):
    assert V.read(files["other"]) is None


def test_period_forms():
    assert [P.norm(x) for x in ("Q4-2026", "4Q-26E", "4QFY-2026", "Q4 2026", "1Q-25")] == ["Q4 26"] * 4 + ["Q1 25"]
    assert [P.norm(x) for x in ("FY2026", "FY-26E", "FY-2026", "2026E", "FY 2026")] == ["2026"] * 5
    assert P.norm("Diff (%)") is None and P.norm("Value") is None
    labels = {"Q4 26E", "2026E", "Q3 26", "2025"}
    assert P.mod_label("4Q-26E", labels) == "Q4 26E" and P.mod_label("Q3-2026", labels) == "Q3 26"
    assert P.mod_label("FY2026", labels) == "2026E" and P.mod_label("FY2024", labels) is None
    assert P.after("2026", "Q3 26") and P.after("Q4 26", "Q3 26") and not P.after("Q3 26", "Q3 26")
