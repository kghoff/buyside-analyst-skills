"""Reconciliation layout first met at Bausch + Lomb: adjusted net income is walked in alternating
'Income (Expense) | Earnings per Share Impact' columns, one table for the quarter and another for the year to date,
and the walk's first and last rows name the dollar and per-share figures together ('Net income (loss) and Diluted
income (loss) per share attributable to <the company>' ... 'Adjusted net income (non-GAAP) and Adjusted earnings per
share (non-GAAP)'). Read as plain columns the '$' cells of the first and last rows shift every figure, so no
period's adjusted net income added up and none reached the model."""
from ng_extract import interleaved_tables, interleaved_candidates, interleaved_shares

S = {"path": "Press Releases/_md/2026 Q3 TEST release 2026-10-28.md", "type": "release"}

Q3 = """| Test Corporation |  |  |  |  |  |  |  | Table 2 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Reconciliation of GAAP Net Income (Loss) and Diluted Income (Loss) per Share Attributable to Test Corporation to Adjusted Net Income (non-GAAP) and Adjusted Earnings Per Share (non-GAAP) |  |  |  |  |  |  |
| For the Three and Nine Months Ended September 30, 2026 and 2025 |  |  |  |  |  |  |  |  |
| (unaudited) |  |  |  |  |  |  |  |  |
|  |  | Three Months Ended September 30, |
|  |  | 2026 |  | 2025 |
| (in millions, except per share amounts) |  | Income (Expense) |  | Earnings per Share Impact |  | Income (Expense) |  | Earnings per Share Impact |
| Net income (loss) and Diluted income (loss) per share attributable to Test Corporation |  | $ | 32 |  |  | $ | 0.09 |  |  | $ | (28) |  |  | $ | (0.08) |  |
| Non-GAAP adjustments: (a) |  |  |  |  |  |  |  |  |
| Amortization of intangible assets |  | 57 |  |  | 0.16 |  |  | 68 |  |  | 0.19 |  |
| Asset impairments |  | 4 |  |  | 0.01 |  |  | — |  |  | — |  |
| Restructuring, integration and transformation costs |  | 17 |  |  | 0.05 |  |  | 23 |  |  | 0.06 |  |
| Acquisition-related costs and adjustments (excluding amortization of intangible assets) |  | 9 |  |  | 0.02 |  |  | (2) |  |  | (0.01) |  |
| Loss on extinguishment of debt and write-down of financing fees |  | — |  |  | — |  |  | (1) |  |  | — |  |
| Gain on sale of assets |  | — |  |  | — |  |  | (6) |  |  | (0.02) |  |
| Other |  | 8 |  |  | 0.02 |  |  | 3 |  |  | 0.01 |  |
| Tax effect of non-GAAP adjustments |  | (4) |  |  | (0.01) |  |  | 9 |  |  | 0.03 |  |
| Total non-GAAP adjustments |  | 91 |  |  | 0.25 |  |  | 94 |  |  | 0.26 |  |
| Adjusted net income (non-GAAP) and Adjusted earnings per share (non-GAAP) |  | $ | 123 |  |  | $ | 0.34 |  |  | $ | 66 |  |  | $ | 0.18 |  |
| Acquired IPR&D |  | — |  |  | — |  |  | — |  |  | — |  |
| Adjusted net income excluding Acquired IPR&D (non-GAAP) and Adjusted earnings per share excluding Acquired IPR&D (non-GAAP) |  | $ | 123 |  |  | $ | 0.34 |  |  | $ | 66 |  |  | $ | 0.18 |  |

|  |  | Nine Months Ended September 30, |
| --- | --- | --- |
|  |  | 2026 |  | 2025 |
| (in millions, except per share amounts) |  | Income (Expense) |  | Earnings per Share Impact |  | Income (Expense) |  | Earnings per Share Impact |
| Net loss and Diluted loss per share attributable to Test Corporation |  | $ | (53) |  |  | $ | (0.15) |  |  | $ | (302) |  |  | $ | (0.85) |  |
| Non-GAAP adjustments: (a) |  |  |  |  |  |  |  |  |
| Amortization of intangible assets |  | 171 |  |  | 0.47 |  |  | 202 |  |  | 0.57 |  |
| Tax effect of non-GAAP adjustments |  | (18) |  |  | (0.04) |  |  | (45) |  |  | (0.13) |  |
| Other |  | 97 |  |  | 0.27 |  |  | 182 |  |  | 0.51 |  |
| Total non-GAAP adjustments |  | 250 |  |  | 0.70 |  |  | 339 |  |  | 0.95 |  |
| Adjusted net income (non-GAAP) and Adjusted earnings per share (non-GAAP) |  | $ | 197 |  |  | $ | 0.55 |  |  | $ | 37 |  |  | $ | 0.10 |  |
"""


def test_income_and_earnings_per_share_impact_columns_are_read_by_position():
    assert len(interleaved_tables(Q3)) == 2
    cands, unresolved = interleaved_candidates(Q3, S, "Q3 26")
    assert unresolved == []
    ni = {(c["period"], c["basis"]): c for c in cands if c["metric"] == "non-gaap net income"}
    assert set(ni) == {("Q3 26", "3M"), ("Q3 25", "3M")}                  # the nine-month table is not the quarter's
    q = ni[("Q3 26", "3M")]
    assert q["start"] == 32 and q["end"] == 123 and q["vintage"] == "current"
    assert "Total non-GAAP adjustments" not in [lab for lab, _, _ in q["items"]]   # the printed subtotal is not an adjustment
    assert q["start"] + sum(v for _, v, _ in q["items"]) == q["end"]        # dollars only, no per-share cell
    p = ni[("Q3 25", "3M")]
    assert p["start"] == -28 and p["end"] == 66 and ("Asset impairments", 0.0) in [(lab, v) for lab, v, _ in p["items"]]


def test_the_per_share_cell_of_the_total_is_the_reported_adjusted_eps():
    cands, _ = interleaved_candidates(Q3, S, "Q3 26")
    eps = {(c["period"], c["basis"]): c["value"] for c in cands if c["metric"] == "reported non-gaap eps"}
    assert eps == {("Q3 26", "3M"): 0.34, ("Q3 25", "3M"): 0.18}


def test_a_footnote_tag_on_the_per_share_header_and_a_loss_first_label_are_the_same_layout():
    # the 2022-23 releases: 'Earnings per Share Impact (b)', 'Net (loss) income and Diluted (loss) income per share ...'
    text = Q3.replace("Earnings per Share Impact |", "Earnings per Share Impact (b) |").replace(
        "Net income (loss) and Diluted income (loss) per share", "Net (loss) income and Diluted (loss) income per share")
    assert len(interleaved_tables(text)) == 2
    cands, _ = interleaved_candidates(text, S, "Q3 26")
    ni = {(c["period"], c["basis"]): c for c in cands if c["metric"] == "non-gaap net income"}
    assert set(ni) == {("Q3 26", "3M"), ("Q3 25", "3M")} and ni[("Q3 26", "3M")]["end"] == 123


def test_a_loss_quarters_end_row_names_the_loss_too():
    # Q1 releases: 'Adjusted net income (loss) (non-GAAP) and Adjusted earnings (loss) per share (non-GAAP)'
    text = Q3.replace("Adjusted net income (non-GAAP) and Adjusted earnings per share (non-GAAP)",
                      "Adjusted net income (loss) (non-GAAP) and Adjusted earnings (loss) per share (non-GAAP)")
    cands, _ = interleaved_candidates(text, S, "Q3 26")
    ni = {(c["period"], c["basis"]): c for c in cands if c["metric"] == "non-gaap net income"}
    assert set(ni) == {("Q3 26", "3M"), ("Q3 25", "3M")} and ni[("Q3 25", "3M")]["end"] == 66


def test_the_diluted_weighted_average_row_is_the_share_count_adjusted_eps_uses():
    # the income statement in the same release; there is no separate count for adjusted EPS
    text = ("| Basic weighted-average common shares |  | 357.6 |  |  | 354.2 |  |  | 356.6 |  |  | 353.6 |  |\n"
            "| Diluted weighted-average common shares |  | 361.5 |  |  | 354.2 |  |  | 356.6 |  |  | 353.6 |  |\n")
    sh = {(c["period"], c["basis"]): c["value"] for c in interleaved_shares(text, S, "Q3 26")}
    assert sh == {("Q3 26", "3M"): 361.5, ("Q3 25", "3M"): 354.2}             # the nine-month counts are not the quarter's


def test_an_adjustment_equal_to_the_running_total_by_chance_is_kept_and_the_named_total_dropped():
    # Q1 26: -71 + 57 + 17 = 3, and the next adjustment is 3; the printed subtotal is the row named 'Total ...'
    text = """|  |  | Three Months Ended March 31, |
|  |  | 2026 |  | 2025 |
| (in millions, except per share amounts) |  | Income (Expense) |  | Earnings per Share Impact |  | Income (Expense) |  | Earnings per Share Impact |
| Net loss and Diluted loss per share attributable to Test Corporation |  | $ | (71) |  |  | $ | (0.20) |  |  | $ | (212) |  |  | $ | (0.60) |  |
| Non-GAAP adjustments: (a) |  |  |  |  |  |  |  |  |
| Amortization of intangible assets |  | 57 |  |  | 0.16 |  |  | 67 |  |  | 0.19 |  |
| Restructuring, integration and transformation costs |  | 17 |  |  | 0.05 |  |  | 38 |  |  | 0.11 |  |
| Acquisition-related costs and adjustments (excluding amortization of intangible assets) |  | 3 |  |  | 0.01 |  |  | 14 |  |  | 0.04 |  |
| Loss on extinguishment of debt and write-down of financing fees |  | 7 |  |  | 0.02 |  |  | — |  |  | — |  |
| Separation costs and separation-related costs |  | 1 |  |  | — |  |  | — |  |  | — |  |
| Gain on sale of assets |  | (3) |  |  | (0.01) |  |  | — |  |  | — |  |
| Other |  | 7 |  |  | 0.02 |  |  | 2 |  |  | 0.01 |  |
| Tax effect of non-GAAP adjustments |  | 1 |  |  | — |  |  | 37 |  |  | 0.10 |  |
| Total non-GAAP adjustments |  | 90 |  |  | 0.25 |  |  | 158 |  |  | 0.45 |  |
| Adjusted net income (loss) (non-GAAP) and Adjusted earnings (loss) per share (non-GAAP) |  | $ | 19 |  |  | $ | 0.05 |  |  | $ | (54) |  |  | $ | (0.15) |  |
"""
    cands, _ = interleaved_candidates(text, dict(S, path="Press Releases/_md/2026 Q1 TEST release 2026-04-29.md"), "Q1 26")
    q = next(c for c in cands if c["metric"] == "non-gaap net income" and c["period"] == "Q1 26")
    labels = [lab for lab, _, _ in q["items"]]
    assert "Total non-GAAP adjustments" not in labels and any(l.startswith("Acquisition-related") for l in labels)
    assert q["start"] + sum(v for _, v, _ in q["items"]) == q["end"] == 19


def test_one_row_for_basic_and_diluted_is_the_diluted_count():
    # 2022-23 releases, when the two are equal: 'Basic and diluted weighted-average common shares'
    text = "| Basic and diluted weighted-average common shares |  | 350 |  |  | 350.1 |  |  | 350 |  |  | 350 |  |\n"
    sh = {(c["period"], c["basis"]): c["value"] for c in interleaved_shares(text, S, "Q3 26")}
    assert sh == {("Q3 26", "3M"): 350, ("Q3 25", "3M"): 350.1}
