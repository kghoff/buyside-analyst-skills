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
