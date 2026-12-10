"""Statement shapes first met at Genuine Parts (GPC). Twenty-three of its forty-three filings failed on the first read:
the income statement was not found in any filing before Q2 2020, and every 10-K balance sheet was read in the wrong
unit. Two financing lines also went to Other financing. Each test is the real filing pattern."""
from extract import map_cf, tot
from mdtables import find_tables


def _is_table(heading):
    return "\n".join([
        heading, "", "(UNAUDITED)", "",
        "|  |  | Three Months Ended March 31, |",
        "| --- | --- | --- |",
        "| (in thousands, except per share data) |  | 2019 |  | 2018 |",
        "| Net sales |  | $ | 4,736,833 |  |  | $ | 4,586,294 |  |",
        "| Cost of goods sold |  | 3,228,665 |  |  | 3,150,487 |  |",
        "| Gross profit |  | 1,508,168 |  |  | 1,435,807 |  |",
        "| Operating expenses: |  |  |  |  |",
        "| Selling, administrative and other expenses |  | 1,197,220 |  |  | 1,133,771 |  |",
        "| Depreciation and amortization |  | 61,977 |  |  | 58,363 |  |",
        "| Provision for doubtful accounts |  | 3,969 |  |  | 2,701 |  |",
        "| Total operating expenses |  | 1,263,166 |  |  | 1,194,835 |  |",
        "| Non-operating expenses (income): |  |  |  |  |",
        "| Interest expense |  | 23,883 |  |  | 24,109 |  |",
        "| Other |  | 9,607 |  |  | (12,456 | ) |",
        "| Total non-operating expenses (income) |  | 33,490 |  |  | 11,653 |  |",
        "| Income before income taxes |  | 211,512 |  |  | 229,319 |  |",
        "| Income taxes |  | 51,262 |  |  | 52,743 |  |",
        "| Net income |  | $ | 160,250 |  |  | $ | 176,576 |  |",
        "| Basic net income per common share |  | $ | 1.10 |  |  | $ | 1.20 |  |",
        "", "See accompanying notes."])


def test_statements_of_income_and_comprehensive_income_is_the_income_statement():
    # GPC 2016 to Q1 2020 prints one combined 'Statements of Income and Comprehensive Income'. The heading pattern knew
    # 'Operations and Comprehensive Income' but not 'Income and ...', so no income statement was found and 23 filings
    # (four 10-Ks, nineteen 10-Qs) could not be read: the model would have started in 2020
    t = find_tables(_is_table("CONDENSED CONSOLIDATED STATEMENTS OF INCOME AND COMPREHENSIVE INCOME"))
    assert ("Net sales", [4736.833, 4586.294]) in t["IS"] and t["_units"]["IS"] == "thousands"


def test_a_unit_line_with_non_breaking_spaces_is_read():
    # GPC 10-Ks 2020-25: the balance sheet's unit line is '(In\xa0Thousands,\xa0Except ...)'. 'in thousands' was looked
    # for with a plain space, so the balance sheet was read as millions: cash of $990 million became $990 billion and
    # every 10-K failed its cash tie-out
    text = "\n".join([
        "Consolidated Balance Sheets", "",
        "(In\xa0Thousands,\xa0Except\xa0Share Data\xa0and\xa0per\xa0Share\xa0Amounts)", "",
        "|  | As of December 31, |", "| --- | --- |", "|  | 2020 |  | 2019 |",
        "| Assets |  |  |  |", "| Current assets: |  |  |  |",
        "| Cash and cash equivalents | $ | 990,166 |  |  | $ | 276,992 |  |",
        "| Trade accounts receivable, net | 1,556,966 |  |  | 2,440,252 |  |",
        "| Merchandise inventories, net | 3,506,271 |  |  | 3,443,876 |  |",
        "| Total current assets | 6,053,403 |  |  | 6,161,120 |  |",
        "| Total assets | 6,053,403 |  |  | 6,161,120 |  |",
        "| Liabilities and equity |  |  |  |",
        "| Trade accounts payable | 4,000,000 |  |  | 4,000,000 |  |",
        "| Total current liabilities | 4,000,000 |  |  | 4,000,000 |  |",
        "| Total equity | 2,053,403 |  |  | 2,161,120 |  |",
        "| Total liabilities and equity | 6,053,403 |  |  | 6,161,120 |  |",
        "", "See accompanying notes."])
    t = find_tables(text, min_rows=5)
    assert t["_units"]["BS"] == "thousands" and ("Cash and cash equivalents", [990.166, 276.992]) in t["BS"]


def _cf(*financing):
    rows = [("Operating activities:", []), ("Net income", [100]), ("Net cash provided by operating activities", [100]),
            ("Investing activities:", []), ("Purchases of property, plant and equipment", [-40]),
            ("Net cash used in investing activities", [-40]), ("Financing activities:", [])]
    rows += list(financing)
    net = sum(v[0] for _, v in financing)
    rows += [("Net cash used in financing activities", [net]), ("Net increase in cash and cash equivalents", [60 + net])]
    return map_cf(rows, [])[0]


def test_purchase_of_stock_is_a_buyback():
    # GPC: 'Purchase of stock' (10-K) and 'Purchases of stock' (10-Q) are its share repurchases; they went to Other
    # financing, so the buyback row was empty for a company that buys back stock every year
    C = _cf(("Purchase of stock", [-200]), ("Dividends paid", [-50]))
    assert tot(C, "BUYBACK") == -200 and not C.get("OTHFIN")
    C = _cf(("Purchases of stock", [-200]), ("Dividends paid", [-50]))
    assert tot(C, "BUYBACK") == -200 and not C.get("OTHFIN")


def test_shares_issued_from_employee_incentive_plans_is_stock_issuance():
    # GPC from 2023: 'Shares issued from employee incentive plans' is stock issued to employees; it went to Other financing
    C = _cf(("Shares issued from employee incentive plans", [15]), ("Dividends paid", [-50]))
    assert tot(C, "STOCK") == 15 and not C.get("OTHFIN")


def test_a_par_value_per_share_heading_does_not_unscale_the_equity_rows_below_it():
    # GPC 10-Qs 2016 to Q2 2018: the equity section has a valueless heading row 'Common stock, par value - $1 per share'.
    # 'per share' made it a per-share heading, so every row under it (paid-in capital, retained earnings, AOCI, the
    # totals) kept its printed thousands as millions and eight balance sheets did not balance
    text = "\n".join([
        "CONDENSED CONSOLIDATED BALANCE SHEETS", "",
        "|  | March 31, 2017 |  | December 31, 2016 |", "| --- | --- | --- | --- |",
        "|  | (in thousands, except shareand per share data) |",
        "| ASSETS |  |  |  |",
        "| Cash and cash equivalents | $ | 177,917 |  |  | $ | 242,879 |  |",
        "| Merchandise inventories, net | 3,287,042 |  |  | 3,210,320 |  |",
        "| TOTAL CURRENT ASSETS | 3,464,959 |  |  | 3,453,199 |  |",
        "| TOTAL ASSETS | $ | 3,464,959 |  |  | $ | 3,453,199 |  |",
        "| LIABILITIES AND EQUITY |  |  |  |",
        "| Trade accounts payable | $ | 3,230,985 |  |  | $ | 3,081,111 |  |",
        "| TOTAL CURRENT LIABILITIES | 3,230,985 |  |  | 3,081,111 |  |",
        "| EQUITY: |  |  |  |",
        "| Preferred stock, par value – $1 per share |  |  |  |",
        "| Authorized – 10,000,000 shares; none issued | -0- |  |  | -0- |  |",
        "| Common stock, par value – $1 per share |  |  |  |",
        "| Authorized – 450,000,000 shares; issued and outstanding – 2017 – 147,394,019 shares; 2016 – 148,410,422 shares | 147,394 |  |  | 148,410 |  |",
        "| Additional paid-in capital | 57,664 |  |  | 56,605 |  |",
        "| Retained earnings | 28,916 |  |  | 167,073 |  |",
        "| TOTAL EQUITY | 233,974 |  |  | 372,088 |  |",
        "| TOTAL LIABILITIES AND EQUITY | $ | 3,464,959 |  |  | $ | 3,453,199 |  |",
        "", "See notes."])
    rows = dict(find_tables(text, min_rows=5)["BS"])
    assert rows["Additional paid-in capital"] == [57.664, 56.605] and rows["TOTAL EQUITY"] == [233.974, 372.088]
