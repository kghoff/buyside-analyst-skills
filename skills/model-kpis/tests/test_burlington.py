"""Reconciliation shapes first met at Burlington Stores (BURL)."""
from mdtable import table_rows
from ng_extract import blocks


def test_the_diluted_share_count_printed_just_above_the_adjusted_eps_line_is_read():
    # BURL: 'Diluted weighted average shares outstanding (f)' sits between 'Adjusted Net Income' and 'Adjusted Earnings
    # per Share'. Only a count printed BELOW the adjusted EPS line was taken (SFM), so BURL had no share count and its
    # adjusted EPS row stayed blank for every period.
    t = ("| Net income |  | $ | 260,767 |  |  | $ | 227,458 |  |\n"
         "| Net favorable lease costs (a) |  |  | 2,230 |  |  |  | 3,434 |  |\n"
         "| Tax effect (e) |  |  | 746 |  |  |  | 4,790 |  |\n"
         "| Adjusted Net Income |  | $ | 263,743 |  |  | $ | 235,682 |  |\n"
         "| Diluted weighted average shares outstanding (f) |  |  | 64,814 |  |  |  | 64,425 |  |\n"
         "| Adjusted Earnings per Share |  | $ | 4.07 |  |  | $ | 3.66 |  |\n")
    got = [b for b in blocks(table_rows(t)) if b[0] == "non-gaap diluted shares"]
    assert len(got) == 1 and got[0][1][0][2] == [64814.0, 64425.0]
    eps = [b for b in blocks(table_rows(t)) if b[0] == "reported non-gaap eps"]
    assert len(eps) == 1 and eps[0][1][0][2] == [4.07, 3.66]


def test_a_count_below_the_adjusted_eps_line_is_still_the_one_taken_when_both_exist():
    # the row above is only used when no count follows the EPS line: one count per EPS line, never two
    t = ("| Adjusted diluted earnings per share | $ | 0.31 |  | $ | 0.32 |\n"
         "| Diluted weighted average shares outstanding | 118.436 |  | 130.012 |\n")
    got = [b for b in blocks(table_rows(t)) if b[0] == "non-gaap diluted shares"]
    assert len(got) == 1 and got[0][1][0][2] == [118.436, 130.012]


def test_a_gaap_share_row_above_the_adjusted_eps_line_is_not_taken():
    t = ("| GAAP diluted weighted average shares |  | 64,814 |  | 64,425 |\n"
         "| Adjusted Earnings per Share |  | $ | 4.07 |  | $ | 3.66 |\n")
    assert [b for b in blocks(table_rows(t)) if b[0] == "non-gaap diluted shares"] == []


def _entry(tmp_path, line, **kw):
    d = tmp_path / "10-Ks" / "_md"; d.mkdir(parents=True, exist_ok=True)
    (d / "TEST 2025 10-K.md").write_text("first line\n" + line + "\n")
    return {"period": "FY 25", "file": "10-Ks/_md/TEST 2025 10-K.md", "line": 2, **kw}


def test_a_count_spelled_out_in_words_is_a_printed_number(tmp_path):
    # BURL's filings say 'we opened six new stores ... and closed three stores'. The check wanted a digit in `raw`,
    # so 24 store openings, closings and relocations that are printed were rejected and left out of the model.
    from kpi_check import check_entry
    line = "During the period we opened six new stores, inclusive of four relocations, and closed three stores."
    assert check_entry(_entry(tmp_path, line, raw="six", value=6), str(tmp_path), None) is None
    assert check_entry(_entry(tmp_path, line, raw="three", value=3), str(tmp_path), None) is None
    assert check_entry(_entry(tmp_path, "we opened twenty-one new stores", raw="twenty-one", value=21), str(tmp_path), None) is None
    # the word must be on the cited line, and the value must be the number it spells
    assert "not printed" in check_entry(_entry(tmp_path, line, raw="nine", value=9), str(tmp_path), None)
    assert "!=" in check_entry(_entry(tmp_path, line, raw="six", value=7), str(tmp_path), None)
    # a word inside another word is not the number: 'eight' in 'freight'
    assert "not printed" in check_entry(_entry(tmp_path, "freight costs rose", raw="eight", value=8), str(tmp_path), None)


def test_flat_is_a_printed_zero_for_a_rate(tmp_path):
    # 'Comparable store sales were flat' (BURL Q4 20, Q1 25): the company's own word for zero growth
    from kpi_check import check_entry
    line = "Comparable store sales were flat compared with the first quarter of Fiscal 2024."
    assert check_entry(_entry(tmp_path, line, raw="flat", value=0), str(tmp_path), None) is None
    assert check_entry(_entry(tmp_path, line, raw="flat", value=0.01), str(tmp_path), None) is not None
    assert check_entry(_entry(tmp_path, "sales rose 2%", raw="flat", value=0), str(tmp_path), None) is not None


PRIOR_PERIOD_RELEASE = """The following table shows the reconciliation of net income to Adjusted Net Income and Adjusted EPS:

|  |  | Three Months Ended |  |
| --- | --- | --- | --- |
|  |  | July 30, |  | July 31, |
|  |  | 2022 |  | 2021 |
| Reconciliation of net income to Adjusted Net Income: |  |  |  |  |
| Net income |  | $ | 80.0 |  | $ | 62.9 |
| Net favorable lease costs (a) |  | 4.0 |  | 5.0 |
| Tax effect (b) |  | (1.0 | ) |  | (1.2 | ) |
| Adjusted Net Income |  | $ | 83.0 |  | $ | 66.7 |
| Diluted weighted average shares outstanding (c) |  | 65.5 |  | 67.1 |
| Adjusted Earnings per Share |  | $ | 1.27 |  | $ | 0.99 |

The following table shows the reconciliation of net income to Adjusted Net Income for the prior period Adjusted EPS amounts used in this press release:

|  |  | Three Months Ended |  | Fiscal Year Ended |
| --- | --- | --- | --- | --- |
|  |  | October 30, 2021 |  | January 29, 2022 |
| Reconciliation of net income to Adjusted Net Income: |  |  |  |  |
| Net income |  | $ | 13.6 |  | $ | 408.8 |
| Net favorable lease costs (a) |  | 5.1 |  | 21.0 |
| Tax effect (b) |  | (1.3 | ) |  | (5.5 | ) |
| Adjusted Net Income |  | $ | 17.4 |  | $ | 424.3 |
| Diluted weighted average shares outstanding (c) |  | 67.6 |  | 67.9 |
| Adjusted Earnings per Share |  | $ | 0.26 |  | $ | 6.25 |
"""


def test_a_prior_period_table_in_a_quarterly_release_is_not_that_quarters_bridge(tmp_path):
    # BURL from Q2 2022: after the quarter's own reconciliation each release prints a second one for next quarter's and
    # the full year's PRIOR-year figures ('Three Months Ended October 30, 2021 | Fiscal Year Ended January 29, 2022'),
    # for its outlook. Read by column position it became a second, wrong bridge for the quarter and its comparative,
    # and because it starts from another net income it marked the quarter 'off the model's basis', which threw away
    # the quarter's real share count and adjusted EPS: the model's adjusted EPS row was blank from Q2 2022 on.
    import json, os, subprocess, sys
    from test_extract import _model
    scripts = os.path.join(os.path.dirname(__file__), "..", "scripts")
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    (src / "Q2 22 TEST release 2022-08-25.md").write_text(PRIOR_PERIOD_RELEASE)
    m = str(tmp_path / "TEST_model.xlsx"); _model(m); w = str(tmp_path / "w")
    subprocess.run([sys.executable, os.path.join(scripts, "ng_extract.py"), "--src", str(tmp_path / "src"), "--model", m, "--work", w],
                   check=True, capture_output=True)
    C = json.load(open(os.path.join(w, "candidates.json")))["candidates"]
    ni = [c for c in C if c["metric"] == "non-gaap net income"]
    assert {(c["period"], c["start"]) for c in ni} == {("Q2 22", 80.0), ("Q2 21", 62.9)}          # the second table gives no bridge
    sh = {c["period"]: c for c in C if c["metric"] == "non-gaap diluted shares"}
    assert set(sh) == {"Q2 22", "Q2 21"} and sh["Q2 22"]["value"] == 65.5 and sh["Q2 22"]["start_matches_model"] is not False
    eps = {c["period"]: c for c in C if c["metric"] == "reported non-gaap eps"}
    assert eps["Q2 22"]["value"] == 1.27 and eps["Q2 22"]["start_matches_model"] is not False
