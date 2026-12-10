"""Reconciliation layout first met at Teva (releases from Q4 2022): plain walks in whole millions, the net-income walk
starting from 'Net income (loss) attributable to Teva', an 'EBITDA' subtotal inside the adjusted EBITDA walk, and a
dollar row named '... for diluted earnings per share' beside the real per-share rows."""
import json, os, subprocess, sys

import openpyxl

from mdtable import table_rows
from ng_extract import blocks

SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "scripts")

NI = """| ($ in millions except per share amounts) |  | 2025 | 2024 |  |  | 2025 |  | 2024 |
| Net income (Loss) attributable to Teva | ($) | 480 | (217) |  | ($) | 1,410 |  | (1,639) |
| Increase (decrease) for excluded items: |  |  |  |  |  |  |  |  |
|  | Amortization of purchased intangible assets |  | 145 | 144 |  |  | 581 |  | 588 |
|  | Goodwill impairment(2) |  | - | 280 |  |  | - |  | 1,280 |
|  | Impairment of long-lived assets(3) |  | 773 | 517 |  |  | 1,029 |  | 1,275 |
|  | Other non-GAAP items(6) |  | 325 | 206 |  |  | 1,210 |  | 1,199 |
|  | Corresponding tax effects and unusual tax items(7) |  | (594) | (114) |  |  | (819) |  | 157 |
| Non-GAAP net income attributable to Teva | ($) | 1,130 | 816 |  | ($) | 3,411 |  | 2,860 |
| Non-GAAP tax rate(8) |  | 15.5% | 14.8% |  |  | 15.8% |  | 15.3% |
| GAAP diluted earnings (loss) per share attributable to Teva | ($) | 0.41 | (0.19) |  | ($) | 1.21 |  | (1.45) |
| EPS difference(9) |  | 0.55 | 0.90 |  |  | 1.72 |  | 3.94 |
| Non-GAAP diluted EPS attributable to Teva(9) | ($) | 0.96 | 0.71 |  | ($) | 2.93 |  | 2.49 |
| Non-GAAP average number of shares (in millions)(9) |  | 1,173 | 1,157 |  |  | 1,163 |  | 1,150 |
"""

STATEMENT = """| Net income (loss) |  | 481 |  | (275) |  |  | 1,418 |  | (1,959) |
| Net income (loss) attributable to Teva |  | 480 |  | (217) |  |  | 1,410 |  | (1,639) |
| Weighted average number of shares (in millions): | Basic | 1,149 |  | 1,133 |  |  | 1,145 |  | 1,131 |
|  | Diluted | 1,173 |  | 1,133 |  |  | 1,163 |  | 1,131 |
| Non-GAAP net income attributable to Teva for diluted earnings per share:* |  | 1,130 |  | 816 |  |  | 3,411 |  | 2,860 |
| Non-GAAP earnings per share attributable to Teva:* | Diluted ($) | 0.96 |  | 0.71 |  |  | 2.93 |  | 2.49 |
| Non-GAAP average number of shares (in millions): | Diluted | 1,173 |  | 1,157 |  |  | 1,163 |  | 1,150 |
"""


def by_key(text):
    out = {}
    for key, rows in blocks(table_rows(text)): out.setdefault(key, []).append(rows)
    return out


def test_a_plain_walk_from_the_shareholders_net_income_to_non_gaap_net_income_is_read():
    # 'Net income (Loss) attributable to Teva' ... 'Non-GAAP net income attributable to Teva' in ordinary columns. A plain
    # 'attributable to' row started a walk only on the way to adjusted EBITDA, so this one was never read.
    b = by_key(NI)
    w = b["non-gaap net income"][0]
    assert w[0][2] == [480, -217, 1410, -1639] and w[-1][2] == [1130, 816, 3411, 2860]
    assert abs(sum(r[2][0] for r in w[:-1] if r[2]) - 1130) <= 1            # whole millions: a unit of rounding


def test_the_net_income_row_for_diluted_eps_is_dollars_not_the_adjusted_eps():
    # '| Non-GAAP net income attributable to Teva for diluted earnings per share:* | 1,130 | ...' was recorded as the
    # reported adjusted EPS (1,130 a share). The per-share figure is 'Non-GAAP diluted EPS attributable to Teva' (0.96),
    # or 'Non-GAAP earnings per share attributable to Teva: | Diluted ($) | 0.96' in the statement table.
    for text in (NI, STATEMENT):
        eps = [rows[0][2] for key, rows in blocks(table_rows(text)) if key == "reported non-gaap eps"]
        assert eps and all(v == [0.96, 0.71, 2.93, 2.49] for v in eps), eps
    assert not by_key(STATEMENT).get("non-gaap net income")                 # the statement table is not a walk


EBITDA = """| ($ in millions) |  | 2025 | 2024 |
| --- | --- | --- | --- |
| Net income (loss) | $ | 481 | (275) |
| Increase (decrease) for excluded items:(1) |  |  |  |
|  | Financial expenses |  | 220 | 218 |
|  | Income taxes |  | (389) | 29 |
|  | Share in profits (losses) of associated companies –net |  | (11) | (1) |
|  | Depreciation |  | 114 | 119 |
|  | Amortization |  | 145 | 144 |
| EBITDA |  | 560 | 235 |
|  | Legal settlements and loss contingencies |  | 164 | 123 |
|  | Impairment of long lived assets |  | 773 | 797 |
|  | Other non-GAAP items |  | 141 | 127 |
| Adjusted EBITDA | $ | 1,637 | 1,282 |
"""


def _run(tmp_path, name, text, rows):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    for i, h in enumerate(["Q1 24", "Q2 24", "Q3 24", "Q4 24", 2024, None, "Q1 25", "Q2 25", "Q3 25", "Q4 25", 2025]): ws.cell(1, 3 + i, h)
    ws["A2"] = "INCOME STATEMENT"
    for r, (label, q4_24, q4_25) in enumerate(rows, start=5):
        ws.cell(r, 2, label); ws.cell(r, 6, q4_24); ws.cell(r, 12, q4_25)
    ws["A12"] = "BALANCE SHEET"
    m = str(tmp_path / "TEST_model.xlsx"); wb.save(m)
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    (src / name).write_text("Reconciliation\n\n|  | Three months ended December 31, |\n| --- | --- |\n" + text)
    w = str(tmp_path / "w")
    subprocess.run([sys.executable, os.path.join(SCRIPTS, "ng_extract.py"), "--src", str(tmp_path / "src"), "--model", m, "--work", w], check=True, capture_output=True)
    return json.load(open(os.path.join(w, "candidates.json")))


def test_an_ebitda_subtotal_is_dropped_even_when_the_walk_is_a_unit_off(tmp_path):
    # the walk prints 'EBITDA' (560) part-way down; with it counted the lines overshoot by 560. Dropping the subtotal
    # was only tried when the rest then added up exactly; in whole millions it is a unit off (1,638 against 1,637).
    C = _run(tmp_path, "2025 Q4 TEST release 2026-01-28.md", EBITDA, [("Net Income", -275.0, 481.0)])
    c = next(c for c in C["candidates"] if c["metric"] == "adjusted ebitda" and c["period"] == "Q4 25")
    labels = [lab for lab, _, _ in c["items"]]
    assert "EBITDA" not in labels and c["end"] == 1637.0 and c["start_matches_model"] is True
    assert abs(c["start"] + sum(v for _, v, _ in c["items"]) - 1637.0) < 0.01      # with the logged rounding line
    assert any(lab.startswith("Rounding") for lab in labels)


def test_a_whole_million_walk_from_the_shareholders_share_ties_to_the_model_within_rounding(tmp_path):
    # the model's Q4 is the year less three quarters, each a rounded whole million, so net income less the minority
    # share can sit a unit from the release's figure (481 - 2 against 480). In a whole-million table that is rounding.
    C = _run(tmp_path, "2025 Q4 TEST release 2026-01-28.md", "\n".join(l for l in NI.split("\n") if "|" in l),
             [("Net Income", -275.0, 481.0), ("(-) Net Income to Noncontrolling Interests", 58.0, -2.0)])
    c = next(c for c in C["candidates"] if c["metric"] == "non-gaap net income" and c["period"] == "Q4 25")
    assert c["start_matches_model"] is True and c["start"] == 481.0 and c["end"] == 1130.0
    assert abs(c["start"] + sum(v for _, v, _ in c["items"]) - 1130.0) < 0.01


def test_a_named_ebitda_subtotal_a_unit_off_its_lines_is_still_a_subtotal():
    # Teva Q4 24: 'EBITDA 235' under lines that add to 234 (whole millions, each rounded on its own). A subtotal was
    # only recognised when it equalled the running total to 0.15, so EBITDA was added to the walk as if an adjustment.
    from ng_extract import drop_subtotals
    items = [("Financial expenses", 218.0, 1), ("Income taxes", 29.0, 2), ("Share in profits of associated companies", -1.0, 3),
             ("Depreciation", 119.0, 4), ("Amortization", 144.0, 5), ("EBITDA", 235.0, 6),
             ("Legal settlements and loss contingencies", 123.0, 7), ("Impairment of long lived assets", 797.0, 8)]
    kept = [lab for lab, _, _ in drop_subtotals(-275.0, items)]
    assert "EBITDA" not in kept and len(kept) == 7
    # an ordinary line that happens to sit near the running total is not dropped: only a row NAMED as a subtotal
    items2 = [("Depreciation", 119.0, 1), ("Amortization", 144.0, 2), ("Restructuring costs", 264.0, 3)]
    assert len(drop_subtotals(0.0, items2)) == 3
    # and a table printed to one decimal keeps the exact rule
    items3 = [("Depreciation", 119.4, 1), ("Amortization", 144.2, 2), ("EBITDA", 265.0, 3)]
    assert len(drop_subtotals(0.0, items3)) == 3


def test_operating_income_loss_starts_a_walk_like_operating_income():
    # Teva: 'Operating income (loss)' ... 'Non-GAAP operating income (loss)'. A plain GAAP row started a walk only when
    # its label was exactly 'Operating income'; with '(loss)' in the label no operating-income walk was read.
    text = ("| Operating income (loss) | ($) | 300 | (29) |\n| Operating margin |  | 6.4% | (0.7%) |\n"
            "| Increase (decrease) for excluded items:(1) |  |  |  |\n|  | Amortization of purchased intangible assets |  | 145 | 144 |\n"
            "|  | Other non-GAAP items |  | 1,087 | 1,053 |\n| Non-GAAP operating income (loss) | ($) | 1,532 | 1,168 |\n"
            "| Non-GAAP operating margin(2) | ($) | 32.5% | 27.6% |\n")
    b = by_key(text)
    w = b["non-gaap operating income"][0]
    assert w[0][2] == [300, -29] and w[-1][2] == [1532, 1168] and len(b["non-gaap operating income"]) == 1
    g = by_key("| Gross profit (loss) | 2,656 | 2,120 |\n| Equity compensation | 184 | 199 |\n| Non-GAAP gross profit (loss) | 2,840 | 2,319 |\n")
    assert g["non-gaap gross profit"][0][-1][2] == [2840, 2319]


def test_a_26_week_table_in_a_second_quarter_release_is_not_the_quarter(tmp_path):
    # Found when the EBITDA-subtotal rule above made more walks add up: a Q2 release prints the quarter's walk under
    # '13-WeeksEnded ...' and the half year's under '26-WeeksEnded ...', each with a Change column (three values a row).
    # Read by position, the 26-week table's first column became the quarter, failed the model check, and marked the
    # quarter's adjusted EPS and share count in the same release as off the model's basis.
    def table(cap, ni, da, ebitda, other, adj):
        return (f"| ($ in millions) |  | {cap}July 1, 2017 |  |  | {cap}July 2, 2016 |  |  | Change |\n| --- | --- | --- | --- |\n"
                f"| Net income (loss) (GAAP) |  | $ | {ni} |  |  | $ | 10 |  |  | $ | 1 |\n"
                f"| Depreciation and amortization expense |  |  | {da} |  |  |  | 100 |  |  |  | 1 |\n"
                f"| EBITDA (Non-GAAP) |  |  | {ebitda} |  |  |  | 110 |  |  |  | 1 |\n"
                f"| Other |  |  | {other} |  |  |  | 5 |  |  |  | 1 |\n"
                f"| Adjusted EBITDA (Non-GAAP) |  |  | {adj} |  |  |  | 115 |  |  |  | 1 |\n")
    text = (table("13-WeeksEnded", 65, 106, 171, 5, 176) +
            "| Adjusted Diluted EPS (Non-GAAP) |  | $ | 0.37 |  |  | $ | 0.44 |  |  | $ | (0.07 | ) |\n"
            "| Weighted-average diluted shares outstanding (GAAP) |  |  | 226,791,449 |  |  |  | 190,077,211 |  |\n\n"
            "Non-GAAP Reconciliation\n\n" + table("26-WeeksEnded", 92, 212, 304, 10, 314))
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    for i, h in enumerate(["Q1 16", "Q2 16", "Q3 16", "Q4 16", 2016, None, "Q1 17", "Q2 17", "Q3 17", "Q4 17", 2017]): ws.cell(1, 3 + i, h)
    ws["A2"] = "INCOME STATEMENT"; ws["B5"] = "Net Income"; ws.cell(5, 4, 10.0); ws.cell(5, 10, 65.0); ws["A12"] = "BALANCE SHEET"
    m = str(tmp_path / "TEST_model.xlsx"); wb.save(m)
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    (src / "2017 Q2 TEST release 2017-08-09.md").write_text(text)
    w = str(tmp_path / "w")
    subprocess.run([sys.executable, os.path.join(SCRIPTS, "ng_extract.py"), "--src", str(tmp_path / "src"), "--model", m, "--work", w], check=True, capture_output=True)
    C = json.load(open(os.path.join(w, "candidates.json")))["candidates"]
    q = [c for c in C if c["metric"] == "adjusted ebitda" and c["period"] == "Q2 17"]
    assert [c["end"] for c in q] == [176.0] and q[0]["start_matches_model"] is True      # the 13-week table only
    assert all(c["start_matches_model"] is not False for c in C if c["metric"] in ("reported non-gaap eps", "non-gaap diluted shares") and c["period"] == "Q2 17")


def test_a_two_column_q4_table_headed_three_months_then_year_is_the_quarter_and_the_year(tmp_path):
    # Found when 'Operating (loss) income' became a start row: a Q4 release's two-column table headed 'Three Months
    # Ended December 31, | Year Ended December 31,' was read by position as this quarter and the YEAR-AGO quarter, so
    # the full-year figure (66.1) became last year's fourth quarter.
    text = ("|  | Three Months Ended December 31, |  | Year Ended December 31, |\n| --- | --- | --- | --- |\n"
            "| (dollars in millions) | 2020 |  | Percent of Revenue |  | 2020 |  | Percent of Revenue |\n"
            "| Operating (loss) income | $ | (7.3) |  |  | (3.0) | % |  | $ | 51.5 |  |  | 5.7 | % |\n"
            "| Cumulative amortization expense(1) | 14.6 |  |  |  |  | 14.6 |  |  |  |\n"
            "| Adjusted operating income | $ | 7.3 |  |  | 3.0 | % |  | $ | 66.1 |  |  | 7.3 | % |\n")
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    for i, h in enumerate(["Q1 19", "Q2 19", "Q3 19", "Q4 19", 2019, None, "Q1 20", "Q2 20", "Q3 20", "Q4 20", 2020]): ws.cell(1, 3 + i, h)
    ws["A2"] = "INCOME STATEMENT"; ws["B5"] = "Operating Income"; ws.cell(5, 6, 14.0); ws.cell(5, 12, -7.3); ws.cell(5, 13, 51.5)
    ws["A12"] = "BALANCE SHEET"
    m = str(tmp_path / "TEST_model.xlsx"); wb.save(m)
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    (src / "2020 Q4 TEST release 2021-02-23.md").write_text(text)
    w = str(tmp_path / "w")
    subprocess.run([sys.executable, os.path.join(SCRIPTS, "ng_extract.py"), "--src", str(tmp_path / "src"), "--model", m, "--work", w], check=True, capture_output=True)
    C = {(c["period"], c["basis"]): c for c in json.load(open(os.path.join(w, "candidates.json")))["candidates"] if c["metric"] == "non-gaap operating income"}
    assert set(C) == {("Q4 20", "3M"), ("FY 20", "FY")}
    assert C[("Q4 20", "3M")]["end"] == 7.3 and C[("FY 20", "FY")]["end"] == 66.1 and C[("FY 20", "FY")]["vintage"] == "current"


def test_a_one_column_walk_that_misses_the_model_does_not_cast_doubt_on_the_release(tmp_path):
    # Teva Q3 22: after the quarter's tables, a one-column 'Adjusted EBITDA reconciliation' for the PRIOR year's quarter
    # (its period is only in a footnote). Read as Q3 22 it missed the model's net income, and that marked the release's
    # own adjusted EPS and share count for Q3 22 as off the model's basis, so a restated comparative replaced them.
    text = ("|  | Three months ended September 30, |\n| --- | --- |\n|  | 2022 |  | 2021 |\n"
            "| Net income (loss) | $ | 58 |  | $ | 302 |\n| Depreciation | 300 |  | 290 |\n| Other non-GAAP items | 731 |  | 578 |\n"
            "| Adjusted EBITDA | $ | 1,089 |  | $ | 1,170 |\n"
            "| Non-GAAP diluted EPS attributable to Teva | ($) | 0.59 |  | 0.59 |\n"
            "| Non-GAAP average number of shares (in millions) |  | 1,111 |  | 1,109 |\n\n"
            "The tables below are for the three months ended September 30, 2021.\n\n"
            "| Adjusted EBITDA reconciliation |  |\n| Net income (loss) |  | 302 |\n| Depreciation |  | 290 |\n"
            "| Other non-GAAP items |  | 578 |\n| Adjusted EBITDA |  | 1,170 |\n")
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    for i, h in enumerate(["Q1 21", "Q2 21", "Q3 21", "Q4 21", 2021, None, "Q1 22", "Q2 22", "Q3 22", "Q4 22", 2022]): ws.cell(1, 3 + i, h)
    ws["A2"] = "INCOME STATEMENT"; ws["B5"] = "Net Income"; ws.cell(5, 5, 302.0); ws.cell(5, 11, 58.0); ws["A12"] = "BALANCE SHEET"
    m = str(tmp_path / "TEST_model.xlsx"); wb.save(m)
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    (src / "2022 Q3 TEST release 2022-11-03.md").write_text(text)
    w = str(tmp_path / "w")
    subprocess.run([sys.executable, os.path.join(SCRIPTS, "ng_extract.py"), "--src", str(tmp_path / "src"), "--model", m, "--work", w], check=True, capture_output=True)
    C = [c for c in json.load(open(os.path.join(w, "candidates.json")))["candidates"] if c["period"] == "Q3 22"]
    assert any(c["metric"] == "adjusted ebitda" and c["end"] == 1089.0 and c["start_matches_model"] is True for c in C)
    for k in ("reported non-gaap eps", "non-gaap diluted shares"):
        assert [c["start_matches_model"] for c in C if c["metric"] == k] == [None], k


def test_the_eps_and_shares_of_a_dropped_one_column_table_go_with_it(tmp_path):
    # BURL fiscal 2019 Q4 release: a one-column 'Three Months Ended May 4, 2019' table restates an EARLIER quarter's
    # adjusted EPS (1.26) and share count (67,730). Its walk is dropped (it misses the model's Q4); its EPS and shares
    # were then taken as Q4's own figures.
    text = ("|  |  | Three Months Ended |  |\n| --- | --- | --- | --- |\n|  |  | February 1, 2020 |  | February 2, 2019 |\n"
            "| Net income |  | $ | 151,000 |  |  | $ | 140,000 |  |\n| Net favorable lease costs |  |  | 9,000 |  |  |  | 10,000 |  |\n"
            "| Adjusted Net Income |  | $ | 160,000 |  |  | $ | 150,000 |  |\n"
            "| Fully diluted weighted average shares outstanding |  |  | 66,500 |  |  |  | 67,000 |  |\n"
            "| Adjusted Earnings per Share |  | $ | 2.41 |  |  | $ | 2.24 |  |\n\n"
            "The following table shows the reconciliation for the prior period Adjusted EPS amounts used in this press release:\n\n"
            "|  |  | (in thousands, except per share data) |  |\n| --- | --- | --- | --- |\n|  |  | Three Months Ended |  |\n|  |  | May 4, 2019 |  |\n"
            "| Net income |  | $ | 77,765 |  |\n| Net favorable lease costs |  |  | 10,701 |  |\n| Adjusted Net Income |  | $ | 88,466 |  |\n"
            "| Fully diluted weighted average shares outstanding |  |  | 67,730 |  |\n| Adjusted Earnings per Share |  | $ | 1.26 |  |\n")
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    for i, h in enumerate(["Q1 18", "Q2 18", "Q3 18", "Q4 18", 2018, None, "Q1 19", "Q2 19", "Q3 19", "Q4 19", 2019]): ws.cell(1, 3 + i, h)
    ws["A2"] = "INCOME STATEMENT"; ws["B5"] = "Net Income"; ws.cell(5, 6, 140.0); ws.cell(5, 12, 151.0); ws["A12"] = "BALANCE SHEET"
    m = str(tmp_path / "TEST_model.xlsx"); wb.save(m)
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    (src / "2019 Q4 TEST release 2020-03-05.md").write_text("(in thousands, except per share data)\n\n" + text)
    w = str(tmp_path / "w")
    subprocess.run([sys.executable, os.path.join(SCRIPTS, "ng_extract.py"), "--src", str(tmp_path / "src"), "--model", m, "--work", w], check=True, capture_output=True)
    C = [c for c in json.load(open(os.path.join(w, "candidates.json")))["candidates"] if c["period"] == "Q4 19" and c.get("start_matches_model") is not False]
    assert sorted(c["value"] for c in C if c["metric"] == "reported non-gaap eps") == [2.41]
    assert all(abs(c["value"] - 66.5) < 1e-6 for c in C if c["metric"] == "non-gaap diluted shares")
