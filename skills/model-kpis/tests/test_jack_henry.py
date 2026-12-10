"""Reconciliation wording first met at Jack Henry (JKHY): totals are 'Non-GAAP Adjusted Revenue / Operating Income / Net
Income' (two basis words) and, in fiscal 2020-21, the start rows are 'Reported Revenue (GAAP)'. Neither paired with its
start, so 7 releases were not read at all and adjusted operating income was found for 6 periods of 41."""
from ng_extract import blocks, metric_of

# JKHY Q4 2025 release (line number, label, values: quarter, prior-year quarter, year, prior year; $ thousands)
NEW = [(188, "GAAP Revenue**", [615372, 559912, 2375288, 2215543]), (189, "Adjustments:", []),
       (190, "Deconversion revenue", [-20495, -6693, -33905, -16554]),
       (191, "NON-GAAP ADJUSTED REVENUE**", [594877, 553219, 2341383, 2198989]),
       (192, "GAAP Operating Income", [155697, 125626, 568715, 489391]), (193, "Adjustments:", []),
       (194, "Operating (income) loss from deconversions", [-17938, -5594, -27663, -13146]),
       (195, "VEDIP program expense*", [0, 0, 0, 16443]),
       (196, "NON-GAAP ADJUSTED OPERATING INCOME", [137759, 120032, 541052, 492688]),
       (197, "Non-GAAP Adjusted Operating Margin***", []),
       (198, "GAAP Net Income", [127604, 101073, 455748, 381816]), (199, "Adjustments:", []),
       (200, "Net (income) loss from deconversions", [-17938, -5594, -27663, -13146]),
       (201, "VEDIP program expense*", [0, 0, 0, 16443]), (202, "Tax impact of adjustments****", [4305, 1343, 6640, -790]),
       (203, "NON-GAAP ADJUSTED NET INCOME", [113971, 96822, 434725, 384323])]
# JKHY Q2 2021 release
OLD = [(199, "Reported Revenue (GAAP)", [422361, 419119, 874161, 857124]), (200, "Adjustments:", []),
       (201, "Deconversion fees", [-2155, -7717, -8037, -22603]), (202, "Revenue from Divestitures", [0, -1168, 0, -1168]),
       (203, "Non-GAAP Adjusted Revenue", [420206, 410234, 866124, 833353]),
       (204, "Reported Operating Income (GAAP)", [93632, 93704, 211220, 211892]), (205, "Adjustments:", []),
       (206, "Deconversion fees", [-1919, -6800, -7138, -20449]), (207, "Operating income from divestitures", [0, -277, 0, -277]),
       (208, "Gain on disposal of assets, net", [-2040, 0, -2040, 0]),
       (209, "Non-GAAP Adjusted Operating Income", [89673, 86627, 202042, 191166])]


def test_non_gaap_adjusted_is_one_basis_not_part_of_the_measures_name():
    # 'Non-GAAP Adjusted Operating Income' is adjusted operating income: both basis words come off, as one would
    assert metric_of("NON-GAAP ADJUSTED OPERATING INCOME") == metric_of("GAAP Operating Income") == "operating income"
    assert metric_of("Non-GAAP Adjusted Revenue") == "revenue" and metric_of("NON-GAAP ADJUSTED NET INCOME") == "net income"
    assert metric_of("Adjusted EBITDA") == "ebitda"                 # one word still comes off as before


def test_walks_that_end_at_a_non_gaap_adjusted_total_are_read():
    got = {k: r for k, r in blocks(NEW) if k.startswith(("non-gaap", "adjusted"))}
    assert (got["non-gaap operating income"][0][0], got["non-gaap operating income"][-1][0]) == (192, 196)
    assert (got["non-gaap net income"][0][0], got["non-gaap net income"][-1][0]) == (198, 203)
    assert (got["non-gaap revenue"][0][0], got["non-gaap revenue"][-1][0]) == (188, 191)


def test_a_reported_start_row_with_a_gaap_tag_pairs_with_its_adjusted_total():
    # 'Reported Operating Income (GAAP)' ... 'Non-GAAP Adjusted Operating Income': the fiscal 2020-21 wording
    got = {k: r for k, r in blocks(OLD) if k.startswith(("non-gaap", "adjusted"))}
    assert (got["non-gaap operating income"][0][0], got["non-gaap operating income"][-1][0]) == (204, 209)
    assert (got["non-gaap revenue"][0][0], got["non-gaap revenue"][-1][0]) == (199, 203)


def test_operating_income_tagged_gaap_starts_a_walk():
    # fiscal 2022 wording: 'Operating income (GAAP)' ... 'NON-GAAP ADJUSTED OPERATING INCOME'. A '(GAAP)' tag made only a
    # net income row a start, so five quarters and a year of adjusted operating income were missing.
    rows = [(137, "Revenue (GAAP)", [493896, 422361, 981952, 874161]), (139, "Deconversion fee revenue", [-26903, -2155, -30627, -8037]),
            (141, "NON-GAAP ADJUSTED REVENUE", [466897, 420206, 951123, 864942]),
            (142, "Operating income (GAAP)", [125662, 93632, 259257, 211220]), (143, "Adjustments:", []),
            (144, "Operating income from deconversion fees*", [-24356, -1919, -27540, -7138]),
            (145, "Operating (income)/loss from acquisitions, divestitures and gain/loss", [21, -2040, 66, -2409]),
            (146, "NON-GAAP ADJUSTED OPERATING INCOME", [101327, 89673, 231783, 201673])]
    got = {k: r for k, r in blocks(rows) if k == "non-gaap operating income"}
    assert (got["non-gaap operating income"][0][0], got["non-gaap operating income"][-1][0]) == (142, 146)
