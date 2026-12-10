"""Reconciliation layout first met at Bausch + Lomb: adjusted net income is walked in alternating
'Income (Expense) | Earnings per Share Impact' columns, one table for the quarter and another for the year to date,
and the walk's first and last rows name the dollar and per-share figures together ('Net income (loss) and Diluted
income (loss) per share attributable to <the company>' ... 'Adjusted net income (non-GAAP) and Adjusted earnings per
share (non-GAAP)'). Read as plain columns the '$' cells of the first and last rows shift every figure, so no
period's adjusted net income added up and none reached the model."""
from ng_extract import interleaved_tables, interleaved_candidates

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
