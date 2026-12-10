"""Reconciliation layout first met at Onto Innovation (ONTO) in 2026: one table per period with the metrics across the
columns (the layout read by ng_stage), but the stage rows are 'Reported (GAAP)' and 'Adjusted (non-GAAP)', the table is
in thousands, a 'Non-GAAP adjustments:' heading and a 'Total adjustments' subtotal sit among the rows, and the second
period's table follows in the same grid. None of the three 2026 releases was read."""
from ng_stage import stage_tables, stage_candidates

TEXT = """GAAP TO NON-GAAP RECONCILIATION

(In thousands, except percentages and per share data) - (Unaudited)

|  | Three Months Ended September 30, 2026 |  |
| --- | --- | --- |
|  | Gross Profit |  |  | Gross Margin |  |  | Operating Income |  |  | Operating Margin |  |  | Net Income |  |  | Diluted EPS |  |
| Reported (GAAP) | $ | 224,482 |  |  |  | 54.8 | % |  | $ | 95,449 |  |  |  | 23.3 | % |  | $ | 46,846 |  |  | $ | 0.95 |  |
| Non-GAAP adjustments: |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| Merger and acquisition related expenses |  | — |  |  |  | — | % |  |  | 5,609 |  |  |  | 1.3 | % |  |  | 47,897 |  |  |  | 0.97 |  |
| Restructuring expenses and other |  | 10,912 |  |  |  | 2.7 | % |  |  | 12,089 |  |  |  | 3.0 | % |  |  | 12,089 |  |  |  | 0.25 |  |
| Amortization of intangibles |  | 608 |  |  |  | 0.1 | % |  |  | 20,307 |  |  |  | 5.0 | % |  |  | 20,307 |  |  |  | 0.41 |  |
| Net tax provision adjustments |  | — |  |  |  | — | % |  |  | — |  |  |  | — | % |  |  | (6,805 | ) |  |  | (0.14 | ) |
| Total adjustments |  | 11,520 |  |  |  | 2.8 | % |  |  | 38,005 |  |  |  | 9.3 | % |  |  | 73,488 |  |  |  | 1.49 |  |
| Adjusted (non-GAAP) | $ | 236,002 |  |  |  | 57.6 | % |  | $ | 133,454 |  |  |  | 32.6 | % |  | $ | 120,334 |  |  | $ | 2.44 |  |
|  | Three Months Ended September 27, 2025 |  |
|  | Gross Profit |  |  | Gross Margin |  |  | Operating Income |  |  | Operating Margin |  |  | Net Income |  |  | Diluted EPS |  |
| Reported (GAAP) | $ | 110,623 |  |  |  | 50.7 | % |  | $ | 23,688 |  |  |  | 10.9 | % |  | $ | 28,224 |  |  | $ | 0.57 |  |
| Non-GAAP adjustments: |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| Restructuring expenses and other |  | 7,303 |  |  |  | 3.3 | % |  |  | 11,377 |  |  |  | 5.2 | % |  |  | 11,377 |  |  |  | 0.24 |  |
| Amortization of intangibles |  | — |  |  |  | — | % |  |  | 8,445 |  |  |  | 3.9 | % |  |  | 8,445 |  |  |  | 0.17 |  |
| Merger and acquisition related expenses |  | — |  |  |  | — | % |  |  | 2,547 |  |  |  | 1.1 | % |  |  | 2,547 |  |  |  | 0.05 |  |
| Net tax provision adjustments |  | — |  |  |  | — | % |  |  | — |  |  |  | — | % |  |  | (5,468 | ) |  |  | (0.11 | ) |
| Total adjustments |  | 7,303 |  |  |  | 3.3 | % |  |  | 22,369 |  |  |  | 10.2 | % |  |  | 16,901 |  |  |  | 0.35 |  |
| Adjusted (non-GAAP) | $ | 117,926 |  |  |  | 54.0 | % |  | $ | 46,057 |  |  |  | 21.1 | % |  | $ | 45,125 |  |  | $ | 0.92 |  |
"""

SRC = {"path": "2026 Q3 release.md", "type": "release"}


def cands():
    c, u = stage_candidates(TEXT, SRC, "Q3 26", lambda text, line: 1)
    return {(x["metric"], x["period"]): x for x in c}, u


def test_both_periods_of_a_reported_gaap_adjusted_non_gaap_table_are_read():
    assert [t["period"] for t in stage_tables(TEXT)] == ["Q3 26", "Q3 25"]
    c, u = cands()
    assert not u                                        # the 'Non-GAAP adjustments:' heading is not an unread row
    assert {m for m, p in c if p == "Q3 26"} == {"non-gaap gross profit", "non-gaap operating income", "non-gaap net income", "reported non-gaap eps"}
    assert c[("non-gaap net income", "Q3 25")]["vintage"] == "comparative"


def test_dollar_columns_are_scaled_from_thousands_and_eps_is_not():
    c, _ = cands()
    ni = c[("non-gaap net income", "Q3 26")]
    assert (ni["start"], ni["end"]) == (46.846, 120.334) and ni["scale"] == 0.001
    assert c[("non-gaap gross profit", "Q3 26")]["end"] == 236.002
    assert c[("reported non-gaap eps", "Q3 26")]["value"] == 2.44


def test_the_total_adjustments_row_is_not_an_adjustment():
    # counted with the lines it sums, the walk would be 73.488 over: 46.846 + 73.488 = 120.334 already
    c, _ = cands()
    ni = c[("non-gaap net income", "Q3 26")]
    assert not any(lab.lower().startswith("total") for lab, _, _ in ni["items"])
    assert round(ni["start"] + sum(v for _, v, _ in ni["items"]), 3) == ni["end"]


def test_a_table_in_millions_with_plain_gaap_and_non_gaap_rows_reads_as_before():
    text = "\n".join(["(in millions, except per share data)", "",
                      "|  | Three Months Ended September 30, 2026 |  |", "| --- | --- | --- |",
                      "|  | Gross Profit |  | Operating Income |  | Net Income |  | Diluted EPS |",
                      "| GAAP | $ | 500.0 |  | $ | 120.0 |  | $ | 90.0 |  | $ | 1.25 |",
                      "| Amortization of intangibles |  | 2.0 |  |  | 5.0 |  |  | 5.0 |  |  | 0.07 |",
                      "| Non-GAAP | $ | 502.0 |  | $ | 125.0 |  | $ | 95.0 |  | $ | 1.32 |"])
    c, u = stage_candidates(text, SRC, "Q3 26", lambda t, l: 1)
    ni = next(x for x in c if x["metric"] == "non-gaap net income")
    assert (ni["start"], ni["end"]) == (90.0, 95.0) and "scale" not in ni and not u
