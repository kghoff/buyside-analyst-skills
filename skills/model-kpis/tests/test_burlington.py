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
