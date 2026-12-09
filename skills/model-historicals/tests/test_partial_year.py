"""The current partial year is built only as an unbroken run of quarters from Q1.

Cash flow is reported year-to-date, so the model writes Q3 as =YTD9M - Q2 - Q1 and links Q3's beginning cash to Q2's
ending cash. If Q2's 10-Q is missing (not collected, or it could not be parsed) and Q3 is still built, Q2 is a blank
estimate column: every Q3 cash-flow line silently shows Q2 and Q3 combined and Q3's beginning cash is blank. A wrong
number that looks reported is the worst outcome in this codebase; a missing quarter the user is told about is
acceptable. So a quarter after a gap is not built, and the build names it in JUDGMENT_CALLS.md."""
from build import contiguous_partial

P = {"IS": {}, "BS": {}, "CF": {}}


def per(*keys):
    # ten-year history is always there; only the partial year (FY 2026 here, after the last 10-K, FY 25) varies
    return {k: P for k in ("Q1 25", "Q2 25", "Q3 25", "FY 25", "Q1 24", "FY 24") + keys}


def test_all_three_quarters_present_are_all_built():
    # the normal case must not change: nothing is dropped when there is no gap
    assert contiguous_partial(per("Q1 26", "Q2 26", "Q3 26"), 2025) == ([1, 2, 3], [])


def test_q3_after_a_missing_q2_is_not_built():
    # Q3 = YTD9M - Q2 - Q1 with a blank Q2 would show Q2 + Q3 as Q3 on every cash-flow line: build Q1 only, report Q3
    assert contiguous_partial(per("Q1 26", "Q3 26"), 2025) == ([1], [3])


def test_q2_and_q3_without_q1_build_nothing():
    # Q2 = YTD6M - Q1 with a blank Q1 would show the half year as Q2, and Q3 would then be wrong too: both are reported
    assert contiguous_partial(per("Q2 26", "Q3 26"), 2025) == ([], [2, 3])


def test_q1_only_is_built():
    # Q1 needs no earlier quarter (its year-to-date is the quarter), so it is always built when present
    assert contiguous_partial(per("Q1 26"), 2025) == ([1], [])


def test_no_partial_year_quarters():
    # right after a 10-K there is no partial year: nothing built, nothing to report (older years' quarters don't count)
    assert contiguous_partial(per(), 2025) == ([], [])


def test_dropped_quarter_message_names_the_quarter_and_the_gap():
    # the user must be told which quarter is missing from the model and which filing to fix, not just "a quarter"
    from build import dropped_log
    assert dropped_log([1], [3], 2026) == [("Quarter not built", "Q3 26 not built: Q2 26 is missing",
        "cash flow is reported year-to-date, so Q3 cannot be separated from Q2; collect or fix the Q2 26 10-Q and rebuild")]
    assert [w for _, w, _ in dropped_log([], [2, 3], 2026)] == ["Q2 26 not built: Q1 26 is missing", "Q3 26 not built: Q1 26 is missing"]
    assert dropped_log([1, 2, 3], [], 2026) == []
