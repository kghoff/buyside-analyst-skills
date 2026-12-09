"""Statement shapes first met at RH. Each test is the real filing pattern."""
from extract import map_is, map_cf, tot
from mdtables import find_tables


def test_the_unit_line_is_read_when_it_is_the_last_of_several_header_rows():
    # RH from fiscal 2022: the table opens with an empty row, 'YEAR ENDED', the dates and the years, and only then
    # '(in thousands)'. The unit was looked for in the first four lines of the table, so thousands were read as
    # millions and the model's revenue would have been $3 trillion.
    text = "\n".join([
        "CONSOLIDATED STATEMENTS OF INCOME", "",
        "| | | | | | | |", "| --- | --- | --- | --- | --- | --- | --- |",
        "| | | YEAR ENDED |", "| | | FEBRUARY 3, | | JANUARY 28, |", "| | | 2024 | | 2023 |", "| | | (in thousands) |",
        "| Net revenues | | $ | 3,029,126 | | $ | 3,590,477 |",
        "| Cost of goods sold | | | 1,640,107 | | | 1,778,492 |",
        "| Gross profit | | | 1,389,019 | | | 1,811,985 |",
        "| Selling, general and administrative expenses | | | 1,022,948 | | | 1,089,828 |",
        "| Income from operations | | | 366,071 | | | 722,157 |"]
        + [f"| Filler line {n} | | | 1 | | | 1 |" for n in range(10)])
    t = find_tables(text)
    assert t["_units"]["IS"] == "thousands"
    assert dict(t["IS"])["Net revenues"][0] == 3029.126


def test_a_before_subtotal_after_the_tax_line_is_not_an_item():
    # RH prints 'Income before equity method investments' between the tax line and its share of equity-method losses.
    # The subtotal matched the equity-method rule and was added as an after-tax item, so no filing's tax line tied.
    rows = [("Net revenues", [3029.126]), ("Cost of goods sold", [1640.107]), ("Gross profit", [1389.019]),
            ("Selling, general and administrative expenses", [1022.948]), ("Income from operations", [366.071]),
            ("Other expenses", []), ("Interest expense—net", [198.296]), ("Other expense—net", [1.078]),
            ("Total other expenses", [199.374]),
            ("Income before taxes and equity method investments", [166.697]), ("Income tax expense (benefit)", [28.261]),
            ("Income before equity method investments", [138.436]), ("Share of equity method investments loss", [10.875]),
            ("Net income", [127.561])]
    I, Ic = map_is(rows, [])
    assert "TAX_MISMATCH" not in Ic
    assert round(tot(I, "TAX"), 3) == -28.261 and round(tot(I, "EQAFF_AT"), 3) == -10.875


CF_HEAD = [("CASH FLOWS FROM OPERATING ACTIVITIES", []), ("Net income", [100.0]),
           ("Net cash provided by operating activities", [100.0]),
           ("CASH FLOWS FROM INVESTING ACTIVITIES", []), ("Capital expenditures", [-136.736]),
           ("Net cash used in investing activities", [-136.736]),
           ("CASH FLOWS FROM FINANCING ACTIVITIES", []), ("Proceeds from exercise of stock options", [17.355]),
           ("Net cash provided by financing activities", [17.355]),
           ("Effects of foreign currency exchange rate translation", [-0.13]),
           ("Net decrease in cash and cash equivalents and restricted cash equivalents", [-19.511]),
           ("Cash and cash equivalents", [])]


def test_beginning_and_ending_cash_are_the_totals_when_the_parts_are_printed_first():
    # RH from fiscal 2018 prints cash, then restricted cash, then their total, for the beginning and again for the end.
    # The first line of each (cash alone) was taken, so the roll-forward missed by the restricted cash.
    rows = CF_HEAD + [
        ("Beginning of period—cash and cash equivalents", [17.907]),
        ("Beginning of period—restricted cash equivalents (construction related deposits)", [7.407]),
        ("Beginning of period—cash and cash equivalents and restricted cash equivalents", [25.314]),
        ("End of period—cash and cash equivalents", [3.803]),
        ("End of period—restricted cash equivalents (construction related deposits)", [2.0]),
        ("End of period—cash and cash equivalents and restricted cash equivalents", [5.803])]
    C, Cc = map_cf(rows, [])
    assert Cc["BEG"] == 25.314 and Cc["END"] == 5.803
    assert Cc["RC"] == 2.0                      # the balance sheet's cash + this = the ending total
    assert "restricted cash" in Cc["END_LABEL"].lower()


def test_a_single_beginning_and_ending_cash_line_is_read_as_before():
    rows = CF_HEAD + [("Cash and cash equivalents, beginning of period", [25.314]),
                      ("Cash and cash equivalents, end of period", [5.803])]
    C, Cc = map_cf(rows, [])
    assert Cc["BEG"] == 25.314 and Cc["END"] == 5.803 and "RC" not in Cc


def _cf_pages(third_heading):
    op = ["| CASH FLOWS FROM OPERATING ACTIVITIES | | |", "| Net income | 528,642 | 688,546 |"] + \
         [f"| Operating line {n} | 1 | 1 |" for n in range(12)] + ["| Net cash provided by operating activities | 528,654 | 688,558 |"]
    fin = ["| CASH FLOWS FROM INVESTING ACTIVITIES | | |", "| Capital expenditures | (173,642) | (185,383) |",
           "| Net cash used in investing activities | (173,642) | (185,383) |",
           "| CASH FLOWS FROM FINANCING ACTIVITIES | | |", "| Repurchases of common stock | (1,000,000) | — |",
           "| Net cash used in financing activities | (1,000,000) | — |"]
    cash = ["| Cash and cash equivalents | | |", "| Beginning of period—cash and cash equivalents | 2,177,889 | 100,446 |",
            "| End of period—cash and cash equivalents | 1,532,901 | 603,621 |"]
    hdr = ["| | | |", "| --- | --- | --- |", "| | 2023 | 2022 |", "| | (in thousands) |"]
    foot = ["", "| | |", "| --- | --- |", "| PART II — FINANCIAL STATEMENTS | FORM 10-K | 71 |", "", "[Table of Contents](#TOC)", "", "RH", ""]
    return "\n".join(["CONSOLIDATED STATEMENTS OF CASH FLOWS", ""] + hdr + op + foot +
                     ["CONSOLIDATED STATEMENTS OF CASH FLOWS (continued)", ""] + hdr + fin + foot +
                     [third_heading, ""] + hdr + cash)


def test_a_statement_runs_on_under_every_continued_heading():
    # RH's 10-K cash flow statement is three pages: operating; investing and financing under '... (continued)'; then
    # beginning and ending cash under a second '... (continued)'. Only one continuation was read, so the statement
    # had no beginning or ending cash.
    labels = [lab for lab, _ in find_tables(_cf_pages("CONSOLIDATED STATEMENTS OF CASH FLOWS (continued)"))["CF"]]
    assert "Net cash used in financing activities" in labels
    assert "End of period—cash and cash equivalents" in labels


def test_a_later_heading_not_marked_continued_is_another_table():
    # once the statement has its financing section, only a '(continued)' heading adds to it (a parent-only statement
    # in a schedule has the same name)
    labels = [lab for lab, _ in find_tables(_cf_pages("CONSOLIDATED STATEMENTS OF CASH FLOWS"))["CF"]]
    assert "Net cash used in financing activities" in labels
    assert "End of period—cash and cash equivalents" not in labels


def test_a_page_footer_inside_a_statement_is_not_a_line():
    # RH 10-Qs: the cash flow table runs across the page break, and the footer between ('PART I. FINANCIAL INFORMATION |
    # FORM 10-Q | 7', or '8 | FORM 10-Q | ...' on the facing page) was read as a line worth the page number, so
    # financing missed its own total by 0.007.
    text = "\n".join(["CONDENSED CONSOLIDATED STATEMENTS OF CASH FLOWS", "", "| | | |", "| --- | --- | --- |", "| | (in thousands) |"]
                     + [f"| Line {n} | 1 | 1 |" for n in range(8)]
                     + ["| PART I. FINANCIAL INFORMATION | FORM 10-Q | 7 |", "| 8 | FORM 10-Q | PART I. FINANCIAL INFORMATION |"]
                     + [f"| Line {n} | 1 | 1 |" for n in range(8, 14)] + ["| Net cash used in financing activities | (8,916) | (10,935) |"])
    labels = [lab for lab, _ in find_tables(text)["CF"]]
    assert not any("PART I" in a or "FORM 10-Q" in a for a in labels) and len(labels) == 15


def test_an_after_tax_item_takes_its_sign_from_net_income_in_a_tax_benefit_period():
    # RH Q1 2022: a tax benefit of 163.426 (printed in parentheses) and 'Share of equity method investments losses'
    # printed as (1,375). The after-tax signs were solved as if the tax line were always an expense, so nothing tied
    # and the loss was added to income.
    rows = [("Net revenues", [957.292]), ("Cost of goods sold", [458.709]), ("Gross profit", [498.583]),
            ("Selling, general and administrative expenses", [293.295]), ("Income from operations", [205.288]),
            ("Other expenses", []), ("Interest expense—net", [20.855]), ("Loss on extinguishment of debt", [146.116]),
            ("Other income—net", [-0.343]), ("Total other expenses", [166.628]),
            ("Income before income taxes", [38.66]), ("Income tax expense (benefit)", [-163.426]),
            ("Income before equity method investments", [202.086]), ("Share of equity method investments losses", [-1.375]),
            ("Net income", [200.711])]
    I, Ic = map_is(rows, [])
    assert "TAX_MISMATCH" not in Ic
    assert round(tot(I, "TAX"), 3) == 163.426 and round(tot(I, "EQAFF_AT"), 3) == -1.375


def test_stockholders_deficit_in_parentheses_is_the_equity_section():
    # RH fiscal 2019: the equity heading is "Stockholders' (deficit):" and the total "Total stockholders' (deficit)".
    # Neither was recognised, so the balance sheet had no equity and the preferred and common stock lines were read
    # as temporary equity.
    from extract import map_bs
    rows = [("Cash and cash equivalents", [47.658]), ("Total current assets", [47.658]), ("Total assets", [47.658]),
            ("Accounts payable and accrued expenses", [20.0]), ("Total current liabilities", [20.0]),
            ("Other non-current obligations", [9.007]), ("Total liabilities", [29.007]),
            ("Commitments and contingencies (Note 18)", []), ("Stockholders’ (deficit):", []),
            ("Preferred stock—$0.0001 par value per share, no shares issued", [0.0]),
            ("Additional paid-in capital", [430.662]), ("Accumulated deficit", [-412.011]),
            ("Total stockholders’ (deficit)", [18.651]), ("Total liabilities and stockholders’ (deficit)", [47.658])]
    B, Bc = map_bs(rows, [])
    assert Bc["EQ"] == 18.651 and tot(B, "EQ") == 18.651 and not B.get("MEZZ")


def test_loans_and_credit_facilities_are_debt_on_both_statements():
    # RH: 'Term loan B—net', 'Real estate loans—net', 'Asset based credit facility' and 'Equipment promissory
    # notes—net' went to Other long-term liabilities, and 'Repayments under term loans' to Other financing, so $2.4
    # billion of borrowings was missing from the model's debt rows and its leverage.
    from extract import map_bs
    rows = [("Cash and cash equivalents", [100.0]), ("Total current assets", [100.0]), ("Total assets", [100.0]),
            ("Accounts payable and accrued expenses", [10.0]), ("Total current liabilities", [10.0]),
            ("Asset based credit facility", [5.0]), ("Term loan B—net", [50.0]), ("Real estate loans—net", [7.0]),
            ("Equipment promissory notes—net", [3.0]), ("Other non-current obligations", [5.0]), ("Total liabilities", [80.0]),
            ("Stockholders’ equity:", []), ("Total stockholders’ equity", [20.0]), ("Total liabilities and stockholders’ equity", [100.0])]
    B, Bc = map_bs(rows, [])
    assert tot(B, "LTDEBT") == 65.0 and tot(B, "OTHLTL") == 5.0
    C, Cc = map_cf(CF_HEAD[:7] + [("Borrowings under term loans", [500.0]), ("Repayments under term loans", [-21.25]),
                                  ("Repayments under real estate loans", [-0.01]),
                                  ("Net cash provided by financing activities", [478.74])], [])
    assert round(tot(C, "DEBT"), 2) == 478.74 and not C.get("OTHFIN")


def test_q4_release_share_counts_printed_in_units_are_scaled_to_millions():
    # RH's Q4 releases print weighted-average shares in units (18,268,580). They were divided by 1,000 once, as if
    # printed in thousands, leaving the model's Q4 share count at 18,268 million and Q4 EPS a thousand times too small.
    from extract import scale_q4
    q4 = {"Q4 23": {"SB": 18268580.0, "SD": 19902470.0, "NI": 11.381, "source": "release"}}
    periods = {"FY 23": {"IS_chk": {"SB": 19.880576, "NI": 127.561}}}
    scale_q4(q4, periods)
    assert round(q4["Q4 23"]["SB"], 3) == 18.269 and round(q4["Q4 23"]["SD"], 3) == 19.902
    assert "units" in q4["Q4 23"]["source"]


def test_q4_release_share_counts_in_thousands_are_scaled_once():
    from extract import scale_q4
    q4 = {"Q4 23": {"SB": 18268.58, "SD": 19902.47, "NI": 11.381, "source": "release"}}
    scale_q4(q4, {"FY 23": {"IS_chk": {"SB": 19.880576, "NI": 127.561}}})
    assert round(q4["Q4 23"]["SB"], 3) == 18.269 and q4["Q4 23"]["source"].endswith("(shares scaled from thousands)")
