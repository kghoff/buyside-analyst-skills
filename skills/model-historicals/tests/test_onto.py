"""Statement shapes first met at Onto Innovation (ONTO). Each test is the real filing pattern."""
from extract import map_is, map_cf, tot


def test_pretax_income_is_found_when_benefit_sits_in_parentheses_before_for():
    # ONTO 2019-22 10-Ks: 'Income (loss) before provision (benefit) for income taxes'. The pre-tax rule knew
    # 'before (benefit from) provision for income taxes' but not this order, so the statement had no pre-tax line and
    # the tax line was read as a non-operating item.
    rows = [("Revenue", [556.496]), ("Cost of revenue", [278.043]), ("Gross profit", [278.453]),
            ("Operating expenses:", []), ("Research and development", [84.584]), ("Sales and marketing", [48.136]),
            ("General and administrative", [65.31]), ("Amortization", [53.746]), ("Total operating expenses", [251.776]),
            ("Operating income (loss)", [26.677]), ("Interest income, net", [2.899]), ("Other income (expense), net", [-2.708]),
            ("Income (loss) before provision (benefit) for income taxes", [26.868]),
            ("Provision (benefit) for income taxes", [-4.157]), ("Net income", [31.025])]
    I, Ic = map_is(rows, [])
    assert Ic["PRETAX"] == 26.868 and "TAX_MISMATCH" not in Ic
    assert round(tot(I, "TAX"), 3) == 4.157                      # a benefit


CF = [("Cash flows from operating activities:", []), ("Net (loss) income", [-4.404]),
      ("Adjustments to reconcile net income to net cash provided by operating activities:", []),
      ("Amortization of intangibles", [13.732]), ("Depreciation", [3.103]), ("Share-based compensation", [3.955])]
TAIL = [("Cash flows from investing activities:", []), ("Purchases of property, plant and equipment", [-0.997]),
        ("Net cash and cash equivalents used in investing activities", [-0.997]),
        ("Cash flows from financing activities:", []), ("Purchase of common stock", [-33.614]),
        ("Net cash and cash equivalents used in financing activities", [-33.614])]


def test_a_one_line_change_in_operating_assets_and_liabilities_is_counted():
    # ONTO 10-Qs from 2020 print working capital as one line, 'Changes in operating assets and liabilities (18,170)',
    # with no detail under it. The line was taken as a heading, so operating cash flow was 18.2 too high.
    rows = CF + [("Changes in operating assets and liabilities", [-18.17]),
                 ("Net cash and cash equivalents provided by (used in) operating activities", [-1.784])] + TAIL
    C, Cc = map_cf(rows, [])
    assert round(tot(C, "W_OTHAL"), 3) == -18.17
    assert round(tot(C, "NI_CF", "DA", "SBC", "W_OTHAL"), 3) == Cc["CFO"] == -1.784


def test_a_change_in_operating_assets_heading_with_a_total_and_its_parts_is_not_counted_twice():
    # the same label as a heading that also carries the subtotal of the lines under it: the parts are the model's rows
    rows = CF + [("Changes in operating assets and liabilities:", [-18.17]), ("Accounts receivable", [-10.0]),
                 ("Inventories", [-8.17]),
                 ("Net cash and cash equivalents provided by (used in) operating activities", [-1.784])] + TAIL
    C, Cc = map_cf(rows, [])
    assert not C.get("W_OTHAL") and round(tot(C, "W_AR", "W_INV"), 3) == -18.17


def test_purchases_and_retirement_of_common_stock_is_a_buyback():
    # ONTO 2026: 'Purchases and retirement of common stock (204,979)'. Only 'Purchase(s) of common stock' was known as
    # a buyback, so the line fell to the stock issuance row and the model showed no repurchases for the year.
    rows = CF + [("Net cash and cash equivalents provided by operating activities", [16.386])] + TAIL[:4] + [
        ("Purchases and retirement of common stock", [-204.979]),
        ("Issuance of shares through share-based compensation plans", [5.927]),
        ("Net cash and cash equivalents used in financing activities", [-199.052])]
    C, Cc = map_cf(rows, [])
    assert tot(C, "BUYBACK") == -204.979 and tot(C, "STOCK") == 5.927
