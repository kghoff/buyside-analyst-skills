"""Statement shapes first met at Jack Henry (JKHY). No filing tied: interest income and interest expense sit under an
'INTEREST INCOME (EXPENSE)' heading and are followed by their own subtotal, which was counted as a third line.
Each test is the real filing pattern."""
from extract import map_is, tot, NONOP_ROLES

# JKHY 2024 10-K, income statement (first column, $ thousands as printed)
ROWS = [("REVENUE", [2215543]), ("EXPENSES", []), ("Cost of Revenue", [1299477]), ("Research and Development", [148256]),
        ("Selling, General, and Administrative", [278419]), ("Total Expenses", [1726152]), ("OPERATING INCOME", [489391]),
        ("INTEREST INCOME (EXPENSE)", []), ("Interest Income", [25012]), ("Interest Expense", [-16384]),
        ("Total Interest Income (Expense)", [8628]), ("INCOME BEFORE INCOME TAXES", [498019]),
        ("PROVISION FOR INCOME TAXES", [116203]), ("NET INCOME", [381816]),
        ("Basic earnings per share", [5.24]), ("Basic weighted average shares outstanding", [72867]),
        ("Diluted earnings per share", [5.23]), ("Diluted weighted average shares outstanding", [73025])]


def test_a_total_of_the_non_operating_lines_above_it_is_a_subtotal_not_a_line():
    # 'Total Interest Income (Expense) 8,628' = 25,012 - 16,384. Counted as other income it put 8,628 into pre-tax income
    # twice, so no filing tied (41 of 41).
    I, Ic = map_is(ROWS, [], tol=3.15, exact=1.5)
    assert tot(I, "INTINC") == 25012 and tot(I, "INTEXP") == -16384 and not I.get("OTHINC")
    assert Ic["OI"] + tot(I, *NONOP_ROLES) == Ic["PRETAX"] == 498019


def test_a_total_line_that_is_not_the_sum_of_the_lines_above_stays_a_line():
    # the subtotal is recognised by its arithmetic, not by the word 'total' alone: a line such as 'Total return swap
    # gain' after interest income and expense is its own item
    rows = [r for r in ROWS if r[0] != "Total Interest Income (Expense)"]
    rows.insert(10, ("Total return swap gain", [1000]))
    rows = [(a, [499019] if a == "INCOME BEFORE INCOME TAXES" else [117203] if a == "PROVISION FOR INCOME TAXES" else v) for a, v in rows]
    I, Ic = map_is(rows, [], tol=3.15, exact=1.5)
    assert tot(I, "OTHINC") == 1000 and Ic["OI"] + tot(I, *NONOP_ROLES) == 499019
