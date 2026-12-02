"""street_variance.py: the write-up's 'where we differ from the Street' table. Why each test: the table must rank the
biggest gaps to consensus first (that is what the write-up explains), mark them by the R-154 band, quote the plan's
reason so the gap is explained rather than closed, and say plainly when no vendor export exists."""
import json
import os
import subprocess
import sys

import openpyxl

HERE = os.path.dirname(__file__)
SCRIPT = os.path.join(HERE, "..", "scripts", "street_variance.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import street_variance as SV  # noqa: E402


def model_with_values(path):
    """A MOD sheet whose cells hold plain numbers (cached values), so no recalculation is needed."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "MOD"
    ws["E2"], ws["F2"] = "Q4 26E", "2026E"
    ws["E10"], ws["F10"] = 1000.0, 4000.0        # Revenue
    ws["E11"], ws["F11"] = 0.10, 0.08            # % yoy
    ws["E20"], ws["F20"] = 2.00, 8.00            # EPS
    ws["E30"], ws["F30"] = 300.0, None           # a driver with no annual value
    wb.save(path)


def compare_dict():
    v = lambda q, y: {"Q4 26E": q, "2026E": y}
    return {"ticker": "TEST", "periods": {"quarters": ["Q4 26E"], "years": ["2026E"]},
            "vendors": [{"id": "va", "name": "Visible Alpha consensus", "kind": "consensus", "asof": "2026-11-19"},
                        {"id": "cana", "name": "Canalyst (AlphaSense)", "kind": "estimate", "asof": "2026-11-06"}],
            "lines": [
                {"id": "rev", "label": "Revenue", "unit": "level", "group": "Income statement",
                 "mod": {"row": 10, "key": "INCOME STATEMENT | Revenue", "col_of": {"Q4 26E": "E", "2026E": "F"}},
                 "vendors": {"va": {"label": "Total revenue", "values": v(1100.0, 4000.0)}, "cana": {"label": "Total Revenue, mm", "values": v(950.0, 3800.0)}}},
                {"id": "rev-yoy", "label": "Revenue % yoy", "unit": "pct", "group": "Income statement",
                 "mod": {"row": 11, "key": "INCOME STATEMENT | Revenue", "col_of": {"Q4 26E": "E", "2026E": "F"}},
                 "vendors": {"va": {"label": "growth", "values": v(0.12, 0.08)}, "cana": {"label": None, "candidates": []}}},
                {"id": "eps", "label": "EPS, diluted", "unit": "per_share", "group": "Per share",
                 "mod": {"row": 20, "key": "INCOME STATEMENT | EPS, Diluted", "col_of": {"Q4 26E": "E", "2026E": "F"}},
                 "vendors": {"va": {"label": "EPS", "values": v(2.50, 8.10)}, "cana": {"label": "EPS", "values": v(2.60, 8.20)}}},
                {"id": "drv", "label": "Widget Sales", "unit": "level", "group": "Revenue build",
                 "mod": {"row": 30, "key": "REVENUE BUILD | Widget Sales", "col_of": {"Q4 26E": "E", "2026E": "F"}},
                 "vendors": {"va": {"label": None, "candidates": [["Widgets", 0.5]]}, "cana": {"label": "Widget revenue", "values": v(330.0, None)}}},
            ], "unmapped": {}, "skipped_files": [], "guidance": [], "notes": []}


def plan_dict():
    return {"rows": [{"key": "REVENUE BUILD | Widget Sales", "method": "formula", "source": "units x price [filings research §4.2]"}]}


def run(tmp_path, compare, plan, model):
    cp, pp, out = tmp_path / "c.json", tmp_path / "p.json", tmp_path / "v.md"
    if compare is not None:
        json.dump(compare, open(cp, "w"))
    json.dump(plan, open(pp, "w"))
    r = subprocess.run([sys.executable, SCRIPT, "--compare", str(cp), "--plan", str(pp), "--model", str(model), "--out", str(out)],
                       capture_output=True, text=True, check=True)
    return open(out, encoding="utf-8").read(), json.loads(r.stdout)


def test_biggest_gap_to_consensus_first_with_band_marks_and_plan_reason(tmp_path):
    m = tmp_path / "m.xlsx"
    model_with_values(m)
    text, rep = run(tmp_path, compare_dict(), plan_dict(), m)
    q = text.split("## Forecast quarters")[1].split("## Forecast years")[0]
    rows = [l for l in q.splitlines() if l.startswith("| ") and not l.startswith("| Line")]
    # EPS 2.00 vs 2.50 = -20.0% (band), Revenue 1000 vs 1100 = -9.1%, growth 10% vs 12% = -200 bps, Widget: no consensus -> last
    assert [r.split(" | ")[0].strip("| ") for r in rows] == ["EPS, diluted", "Revenue", "Revenue % yoy", "Widget Sales"]
    assert "-20.0%" in rows[0] and "interesting" in rows[0]          # exactly 20%: at the band, not beyond the flag
    assert "-9.1%" in rows[1] and "interesting" in rows[1]
    assert "-200 bps" in rows[2] and "interesting" in rows[2]
    assert "no reason in the plan: review" in rows[0]                 # EPS is not a plan row
    assert "units x price [filings research" in rows[3]               # the driver quotes its plan source
    assert "Gap vs Canalyst (AlphaSense)" in q and "(consensus mean)" in q and "(one house's estimate)" in q
    assert rep["no_export"] is False


def test_year_table_skips_a_line_with_no_values_and_flags_past_twenty_percent(tmp_path):
    m = tmp_path / "m.xlsx"
    model_with_values(m)
    c = compare_dict()
    c["lines"][0]["vendors"]["va"]["values"]["2026E"] = 3000.0        # ours 4000 vs 3000 = +33%
    text, _ = run(tmp_path, c, plan_dict(), m)
    y = text.split("## Forecast years")[1]
    assert "+33.3%" in y and "needs the most backup" in y
    assert "Widget Sales" not in y                                     # no annual value on either side


def test_no_export_is_one_plain_line(tmp_path):
    m = tmp_path / "m.xlsx"
    model_with_values(m)
    c = compare_dict()
    c["vendors"] = []
    for ln in c["lines"]:
        ln["vendors"] = {}
    text, rep = run(tmp_path, c, plan_dict(), m)
    assert text.strip() == SV.NO_EXPORT and rep["no_export"] is True
    text2, rep2 = run(tmp_path, None, plan_dict(), m)                 # compare.json never written at all
    assert text2.strip() == SV.NO_EXPORT and rep2["vendors"] == []


def test_text_never_tells_the_planner_to_close_a_gap():
    t = open(SCRIPT, encoding="utf-8").read().lower()
    assert "land inside" not in t and "move the number" not in t and "explains, the user decides" in t
