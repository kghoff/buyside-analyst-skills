"""Street data is the expectations bar (R-163). The agents must get it as exact numbers with the vendor, the date and
the consensus range next to each one, never retype a 600-line export, and never mistake one house's model for the
Street: consensus comes first, an estimate vendor only fills the lines the consensus lacks, and our own forecast is
set against the consensus only once /model-street has run."""
import json
import os
import sys

import openpyxl

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "fixtures"))
import make_vendor_files as MV  # noqa: E402
import street_expect as SE  # noqa: E402

TODAY = "2026-11-20"


def _src(tmp_path, files=("tear", "lim", "canalyst", "other")):
    src = tmp_path / "ABC"
    d = src / "Sellside Research" / "_Street Data"
    d.mkdir(parents=True)
    makers = {"tear": MV.make_va_tear, "lim": MV.make_va_lim, "canalyst": MV.make_canalyst, "other": MV.make_other}
    for f in files:
        makers[f](str(d / f"2026-11-19 Vendor consensus data - {f}.xlsx"))
    return str(src)


def _lines(path):
    return open(path, encoding="utf-8").read().splitlines()


def test_consensus_first_with_range_and_the_estimate_only_fills_gaps(tmp_path):
    src = _src(tmp_path)
    out = tmp_path / "w" / "expectations.md"
    rep = SE.build(src, str(out), today=TODAY)
    text = open(out, encoding="utf-8").read()
    assert [v["kind"] for v in rep["vendors"]] == ["consensus", "estimate"]      # the Street before one house
    assert rep["periods"] == ["Q4 26", "Q1 27", "2026", "2027"]                  # two quarters, two years, after Q3 26
    # consensus table: revenue with its low-high from the monitor, the segment, its organic growth, operating EPS
    assert "| Total revenue | mm | 171.5 (168.0–175.0) | 180.0 (177.0–183.0) | 625.0 (620.0–630.0) | 690.0 |" in text
    assert "| Total medical device sales | mm | 86.0 |" in text
    assert "| Total Medical devices - Organic growth | pct | 13.3% |" in text
    assert "| EPS - Diluted - Operating | per_share | 0.91 |" in text
    assert "Dividend per share" not in text and "Some Other Row" not in text    # not an expectation line
    # the estimate vendor adds only what the consensus lacks: the margin line, not revenue or EPS again
    i = text.index("## 2. One house's estimate")
    est = text[i:text.index("## 3.")]
    assert "GAAP Gross margin" in est and "Total Revenue" not in est and "Earnings Per Share" not in est
    assert "only the lines the consensus export lacks" in est
    assert "Not available: /model-street has not run" in text                    # no compare.json on a first pass
    assert rep["skipped"] == ["2026-11-19 Vendor consensus data - other.xlsx"] and "Skipped" in text
    assert "[Street data, L<line number>]" in text                               # how the agents cite it


def test_ours_vs_the_street_reads_the_model_and_shows_the_gap(tmp_path):
    src = _src(tmp_path, files=("tear",))
    model = MV.make_mod(str(tmp_path / "ABC_model.xlsx"))
    wb = openpyxl.load_workbook(model)
    ws = wb["MOD"]
    rev = next(r for r in range(1, 40) if ws.cell(row=r, column=2).value == "Revenue:")
    col = next(c for c in range(4, 40) if ws.cell(row=2, column=c).value == "Q4 26E")
    growth = rev + 1
    wb.close()
    from openpyxl.utils import get_column_letter as GL
    compare = {"asof": TODAY, "model": model,
               "periods": {"quarters": ["Q4 26E"], "years": []},
               "vendors": [{"id": "va", "name": "Visible Alpha consensus", "kind": "consensus"}],
               "lines": [{"id": "rev", "label": "Revenue", "unit": "level", "mod": {"row": rev, "col_of": {"Q4 26E": GL(col)}},
                          "vendors": {"va": {"label": "Total revenue", "values": {"Q4 26E": 171.5},
                                             "high": {"Q4 26E": 175.0}, "low": {"Q4 26E": 168.0}}}},
                         {"id": "g", "label": "Revenue growth", "unit": "pct", "mod": {"row": growth, "col_of": {"Q4 26E": GL(col)}},
                          "vendors": {"va": {"label": "Y/Y", "values": {"Q4 26E": 0.12}}}},
                         {"id": "x", "label": "Unmapped line", "unit": "level", "mod": {"row": rev, "col_of": {}},
                          "vendors": {"va": {"label": None, "candidates": []}}}]}
    cp = tmp_path / "compare.json"
    cp.write_text(json.dumps(compare))
    out = tmp_path / "w" / "expectations.md"
    rep = SE.build(src, str(out), compare_path=str(cp), today=TODAY)
    text = open(out, encoding="utf-8").read()
    assert rep["compare"] == str(cp)
    assert "| Revenue | mm | Q4 26E | 172.0 | 171.5 (168.0–175.0) | +0.3% |" in text    # ours 172 vs the bar 171.5
    assert "| Revenue growth | pct | Q4 26E | 10.0% | 12.0% | -200 bps |" in text        # growth gaps in bps
    assert "Unmapped line" not in text                                                 # no vendor line, no row


def test_no_export_writes_a_one_line_file(tmp_path):
    src = tmp_path / "ABC"
    (src / "Sellside Research").mkdir(parents=True)
    out = tmp_path / "w" / "expectations.md"
    rep = SE.build(str(src), str(out), today=TODAY)
    text = open(out, encoding="utf-8").read()
    assert rep["vendors"] == [] and rep["lines"] == 0
    assert "No Street data export" in text and text.count("\n") <= 4


def test_kind_of_keeps_the_lines_that_matter():
    assert SE.kind_of("Total revenue", "mm") == "revenue"
    assert SE.kind_of("Net Sales", "mm") == "revenue"
    assert SE.kind_of("Total diagnostics sales", "mm") == "segment"
    assert SE.kind_of("Diagnostics - int. FX Impact", "pct") is None             # an FX effect is not a driver
    assert SE.kind_of("Core laboratory - int. - Organic growth", "pct") == "organic"
    assert SE.kind_of("Non-GAAP Gross Margin", "pct") == "margin"
    assert SE.kind_of("EPS - Diluted - Operating", "per_share") == "eps"
    assert SE.kind_of("Dividend per share", "per_share") is None
    assert SE.kind_of("Total currency and acquisition impact", "mm") is None
