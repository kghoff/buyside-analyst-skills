"""Reconciliation wording first met at Interface (TILE)."""
from ng_extract import start_metric_of


def test_as_reported_after_the_metric_is_still_the_models_gaap_row():
    # TILE's EBITDA walk starts from 'Net Income as Reported (GAAP)' / 'Net Income (Loss) as Reported (GAAP)'. The
    # words after the metric kept it from being matched to the model's Net Income row, so no column was checked: the
    # six-month, last-twelve-month and prior-year columns went through as if they were the quarter.
    assert start_metric_of("Net Income as Reported (GAAP)") == "net income"
    assert start_metric_of("Net Income (Loss) as Reported (GAAP)") == "net income"
    assert start_metric_of("Operating income, as reported") == "operating income"
    assert start_metric_of("Net income (GAAP)") == "net income"


def test_a_quarter_table_with_a_last_twelve_months_column_is_not_a_trailing_table():
    # TILE 2022-25: the AEBITDA walk's header is 'Second Quarter 2023 | Second Quarter 2022 | First Six Months 2023 | ...
    # | Last Twelve Months (LTM) Ended 7/2/2023 | Fiscal Year 2022'. Any mention of LTM above a walk skipped it (the
    # rule for a net-debt / trailing-twelve-month table), so 12 quarters of adjusted EBITDA were not read.
    from ng_extract import trailing_only
    quarter = ["(In millions)", "", "|  | Second Quarter 2023 |  | Second Quarter 2022 |  | First Six Months 2023 |  | Last Twelve Months (LTM) Ended 7/2/2023 |  | Fiscal Year 2022 |", "| --- | --- |"]
    months = ["|  | Three Months Ended |  | Trailing Twelve Months Ended |", "|  | June 30, 2023 |  | June 30, 2023 |"]
    assert not trailing_only(quarter) and not trailing_only(months)
    assert trailing_only(["Net debt to Adjusted EBITDA", "", "|  | Trailing Twelve Months |", "| --- | --- |"])
    assert trailing_only(["|  | LTM |"]) and not trailing_only(["|  | Three Months Ended |"])
