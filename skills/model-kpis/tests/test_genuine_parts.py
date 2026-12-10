"""Reconciliation shapes first met at Genuine Parts (GPC)."""
from mdtable import table_rows
from ng_extract import blocks


def test_a_gaap_eps_row_under_gaap_net_income_is_not_an_adjustment():
    # GPC releases 2017-19 print 'Diluted net income per common share' right under 'GAAP net income', inside the dollar
    # walk to adjusted net income. It was read as an adjustment, so the walk did not add up and was dropped: GPC's
    # adjusted net income for 2017 to 2019 was missing from the model
    t = ("| GAAP net income |  | $ | 224,430 |  |  | $ | 226,972 |  |\n"
         "| Diluted net income per common share |  | $ | 1.53 |  |  | $ | 1.54 |  |\n"
         "| Adjustments: |  |  |  |  |  |  |\n"
         "| Realized currency losses |  | $ | — |  |  | $ | — |  |\n"
         "| Transaction and other costs |  | 4,108 |  |  | 9,105 |  |\n"
         "| Tax impact of adjustments |  | 1,727 |  |  | (2,524 | ) |\n"
         "| Adjusted net income |  | $ | 230,265 |  |  | $ | 233,553 |  |\n"
         "| Adjusted diluted net income per common share |  | $ | 1.57 |  |  | $ | 1.59 |  |\n")
    got = [b for b in blocks(table_rows(t)) if b[0] == "non-gaap net income"]
    assert len(got) == 1
    labels = [lab for _, lab, _ in got[0][1]]
    assert "Diluted net income per common share" not in labels
    assert labels[0] == "GAAP net income" and labels[-1] == "Adjusted net income"


def test_net_income_from_continuing_operations_starts_a_net_income_walk():
    # GPC 2020 (Business Products sold, a discontinued operation): the walk starts from 'GAAP net (loss) income from
    # continuing operations'. Only VVV's bare 'Income from continuing operations' was read as net income, so the model's
    # discontinued-operations row was never taken out first and 2020 adjusted net income was off by up to $190M (Q2 20)
    from ng_extract import metric_of
    assert metric_of("GAAP net (loss) income from continuing operations") == "net income"
    assert metric_of("GAAP net income from continuing operations") == "net income"
    assert metric_of("Income from continuing operations") == "net income"
    # THC: the shareholders' share, after minorities, is not net income; nor is THC's plain 'Net income from continuing
    # operations' row (no GAAP tag), which would open dozens of walks THC's model cannot tie
    assert metric_of("Net loss from continuing operations, net of tax") != "net income"
    assert metric_of("Net income from continuing operations") != "net income"
    assert metric_of("Net income (loss) from continuing operations") != "net income"


def test_a_per_share_row_further_down_a_walk_is_still_kept():
    # BLCO: the walk runs from the income statement's net income through its EPS rows into a reconciliation that restarts
    # at 'Net (loss) income and Diluted (loss) income per share attributable to ...'. The GPC rule (skip a per-share row)
    # must apply only right under the start row, or that restart row is lost and BLCO's adjusted net income disappears
    t = ("| Net (loss) income |  | $ | (26) |  |  | $ | 6 |  |\n"
         "| Net income attributable to noncontrolling interest |  | (2) |  |  | (2) |  |\n"
         "| Net (loss) income attributable to Bausch + Lomb Corporation |  | $ | (28) |  |  | $ | 4 |  |\n"
         "| Basic and diluted (loss) income per share attributable to Bausch + Lomb Corporation |  | $ | (0.08) |  |  | $ | 0.01 |  |\n")
    got = [b for b in blocks(table_rows(t + "| Adjusted net income (non-GAAP) |  | $ | 66 |  |  | $ | 46 |  |\n"))
           if b[0] == "non-gaap net income"]
    assert len(got) == 1 and any("per share" in lab for _, lab, _ in got[0][1])


def test_adjusted_diluted_net_income_per_common_share_and_the_count_assuming_dilution_are_read():
    # GPC releases from 2024 Q2: the per-share walk ends at 'Adjusted diluted net income per common share' and the next
    # row is 'Weighted average common shares outstanding – assuming dilution'. Neither was recognised (the EPS rule wanted
    # 'adjusted diluted earnings per share', the count rule the word 'diluted'), so the model's non-GAAP EPS and diluted
    # share rows were empty for every period
    t = ("| GAAP diluted net income per common share |  | $ | 1.62 |  |  | $ | 1.62 |  |\n"
         "| Adjustments: |  |  |  |  |  |  |\n"
         "| Restructuring and other costs (1) |  | 0.48 |  |  | 0.29 |  |\n"
         "| Tax impact of adjustments (3) |  | (0.12) |  |  | (0.06) |  |\n"
         "| Adjusted diluted net income per common share |  | $ | 1.98 |  |  | $ | 1.88 |  |\n"
         "| Weighted average common shares outstanding – assuming dilution |  | 139,406 |  |  | 139,599 |  |\n")
    got = blocks(table_rows(t))
    eps = [b for b in got if b[0] == "reported non-gaap eps"]
    sh = [b for b in got if b[0] == "non-gaap diluted shares"]
    assert len(eps) == 1 and eps[0][1][0][2] == [1.98, 1.88]
    assert len(sh) == 1 and sh[0][1][0][2] == [139406.0, 139599.0]


def test_a_gaap_count_assuming_dilution_far_from_any_adjusted_eps_line_is_not_taken():
    # the statement's own 'assuming dilution' count is the GAAP one: it is taken only right under an adjusted EPS line
    t = ("| Diluted net income per common share |  | $ | 1.62 |  |  | $ | 1.62 |  |\n"
         "| Weighted average common shares outstanding – assuming dilution |  | 139,406 |  |  | 139,599 |  |\n")
    assert [b for b in blocks(table_rows(t)) if b[0] == "non-gaap diluted shares"] == []
