"""Statement shapes first met at Seagate (STX). From fiscal 2024 its income statement lists six non-operating lines
and then their subtotal, 'Other expense, net'. Each test is the real filing pattern."""
from extract import map_is, tot, NONOP_ROLES

IS_2024 = [   # STX 2024 10-K, first column
    ("Revenue", [6551]), ("Cost of revenue", [5015]), ("Product development", [654]),
    ("Marketing and administrative", [460]), ("Restructuring and other, net", [-30]),
    ("Total operating expenses", [6099]),
    ("Income (loss) from operations", [452]),
    ("Interest income", [15]), ("Interest expense", [-332]),
    ("Net gain from termination of interest rate swap", [104]),
    ("Net gain from business divestiture", [313]),
    ("Net (loss) gain from early redemption of debt", [-29]),
    ("Other, net", [-78]),
    ("Other expense, net", [-7]),
    ("Income (loss) before income taxes", [445]),
    ("Provision for income taxes", [110]), ("Net income (loss)", [335]),
]


def test_a_subtotal_of_six_non_operating_lines_is_not_a_seventh_line():
    # 'Other expense, net' (-7) is the sum of the six lines above it. The subtotal test looked back four lines at most,
    # so it was counted as a line of its own; the signs of real lines were then reversed to land near pre-tax income
    # (the swap gain as a loss of 104, 'Other, net' as income of 78) and a rounding entry of 1 closed the gap.
    I, Ic = map_is(IS_2024, [])
    labels = [lab for r in NONOP_ROLES for lab, _, _ in I.get(r, [])]
    assert "Other expense, net" not in labels and not any("Rounding" in l for l in labels)
    assert ["Net gain from termination of interest rate swap", 104, "primary"] in I["OTHINC"]
    assert ["Other, net", -78, "primary"] in I["OTHINC"]
    assert Ic["OI"] + tot(I, *NONOP_ROLES) == 445


def test_a_last_line_that_is_not_the_sum_of_the_others_is_still_a_line():
    # the guard on the rule above: 'Other income, net' after five lines it does not add up to is its own line
    rows = IS_2024[:13] + [("Other income, net", [20]), ("Income before income taxes", [465]),
                           ("Provision for income taxes", [110]), ("Net income", [355])]
    I, Ic = map_is(rows, [])
    assert ["Other income, net", 20, "primary"] in I["OTHINC"]
