"""Statement shapes first met at Graco (GGG). Every filing tied on the first read, but four things were read wrong
without any check failing: the Q4 diluted share count, a 3-for-1 stock split, and two lines sent to an 'Other' row.
Each test is the real filing pattern."""
from extract import map_is, map_cf, tot
from mdtables import shares_from_release
import diagnose


def test_q4_basic_and_diluted_share_counts_come_from_the_same_table():
    # GGG Q4 2016 release: a non-GAAP table prints 'Weighted Average Diluted Shares' in millions (57.1) above the income
    # statement, which prints both counts in thousands. Taking the first of each mixed the units: basic 55,745 and
    # diluted 57.1, so after scaling the model's Q4 diluted count was 0.0571 million shares.
    text = "\n".join([
        "| Net Earnings, adjusted | $ | 57.2 |  |  | $ | 52.9 |  |",
        "| Weighted Average Diluted Shares | 57.1 |  |  | 57.3 |  |",
        "",
        "| Net Earnings (Loss) | $ | (104,213 | ) |  | $ | 53,544 |  |",
        "| Net Earnings (Loss) per Common Share |  |  |  |  |",
        "| Basic | $ | (1.87 | ) |  | $ | 0.96 |  |",
        "| Diluted | $ | (1.83 | ) |  | $ | 0.94 |  |",
        "| Weighted Average Number of Shares |  |  |  |  |",
        "| Basic | 55,745 |  |  | 55,898 |  |",
        "| Diluted | 57,103 |  |  | 57,257 |  |"])
    sb, sd, ni = shares_from_release(text)
    assert sb[0] == 55745 and sd[0] == 57103


def test_a_lone_count_is_still_used_when_no_table_prints_both():
    # the pair is a preference, not a requirement: a release that prints the two counts in separate tables keeps both
    text = "\n".join(["| Weighted average shares - basic | 96,681 |  | 99,820 |", "",
                      "| Weighted average shares - diluted | 97,536 |  | 101,020 |"])
    sb, sd, ni = shares_from_release(text)
    assert sb[0] == 96681 and sd[0] == 97536


def test_product_development_is_research_and_development():
    # GGG's income statement names its R&D 'Product development'; it went to Other Operating Expense, so the model had
    # no R&D row for a company that spends 4% of sales on it
    rows = [("Net Sales", [1474744]), ("Cost of products sold", [681695]), ("Gross Profit", [793049]),
            ("Product development", [60106]), ("Selling, marketing and distribution", [233009]),
            ("General and administrative", [139487]), ("Operating Earnings", [360447]),
            ("Earnings Before Income Taxes", [360447]), ("Income taxes", [108035]), ("Net Earnings", [252412])]
    I, Ic = map_is(rows, [])
    assert tot(I, "RD") == -60106 and not any(r[0] == "Product development" for r in I.get("OTHOPEX", []))


def test_payments_on_a_line_of_credit_are_debt():
    # GGG: 'Borrowings on long-term line of credit' was debt but 'Payments on long-term line of credit' went to Other
    # financing, so the debt row showed borrowings of 316 and no repayments
    rows = [("Cash Flows From Operating Activities", []), ("Net Earnings", [100]), ("Net cash provided by operating activities", [100]),
            ("Cash Flows From Investing Activities", []), ("Property, plant and equipment additions", [-40]),
            ("Net cash used in investing activities", [-40]),
            ("Cash Flows From Financing Activities", []), ("Borrowings on long-term line of credit", [315920]),
            ("Payments on long-term line of credit", [-401685]), ("Cash dividends paid", [-80]),
            ("Net cash used in financing activities", [-85845]),
            ("Net increase (decrease) in cash and cash equivalents", [-85785])]
    C, Cc = map_cf(rows, [])
    assert tot(C, "DEBT") == 315920 - 401685 and not C.get("OTHFIN")


def test_a_split_is_seen_when_share_counts_are_only_in_the_eps_note():
    # GGG prints no share counts on its income statement, so the split check (which compares share counts as first filed
    # with a later filing's comparatives) saw nothing and the 2017 3-for-1 split went unflagged. Net income over basic
    # EPS stands in for the count: fiscal 2016 EPS was 0.73 as filed and 0.24 in the 2017 10-K.
    def tables(ni, eps):
        IS = [("Net Sales", [1000.0]), ("Cost of products sold", [400.0]), ("Gross Profit", [600.0]),
              ("General and administrative", [300.0]), ("Operating Earnings", [300.0]), ("Earnings Before Income Taxes", [300.0]),
              ("Income taxes", [300.0 - ni]), ("Net Earnings", [ni]), ("Basic Net Earnings per Common Share", [eps])]
        BS = [("Cash and cash equivalents", [50.0]), ("Total current assets", [50.0]), ("Total Assets", [50.0]),
              ("Total current liabilities", [0.0]), ("Total Shareholders' Equity", [50.0]), ("Total Liabilities and Shareholders' Equity", [50.0])]
        CF = [("Cash Flows From Operating Activities", []), ("Net Earnings", [ni]), ("Net cash provided by operating activities", [ni])]
        return {"IS": IS, "BS": BS, "CF": CF}
    filed, later = diagnose.summary(tables(40.674, 0.73))["IS"], diagnose.summary(tables(40.674, 0.24))["IS"]
    assert filed["Shares basic"] and later["Shares basic"] / filed["Shares basic"] > 2.9
