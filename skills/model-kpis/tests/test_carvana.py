"""Reconciliation shapes first met at Carvana (CVNA)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))


def test_a_walk_from_another_gaap_line_is_not_used_for_a_bridge_that_starts_elsewhere():
    # CVNA from Q3 2024: the release reconciles Adjusted EBITDA from OPERATING income (511 + 90 = 601), the 10-Q from
    # NET income (308 + 293 = 601). Both start from a figure the model has, so both passed. The plan's bridge starts
    # from net income; the builder took the release (the primary source) and added its six items to net income:
    # 398 in the model against 601 reported. A candidate that starts from a different model row than the plan's
    # start row is on another walk and must not fill this bridge.
    from ng_build import same_start
    gaap_rows = {"gross profit": 13, "operating income": 46, "net income": 66}
    release = {"metric": "adjusted ebitda", "start_metric": "operating income", "start": 511.0, "end": 601.0}
    tenq = {"metric": "adjusted ebitda", "start_metric": "net income", "start": 308.0, "end": 601.0}
    assert same_start(tenq, gaap_rows, 66) and not same_start(release, gaap_rows, 66)
    assert same_start(release, gaap_rows, 46) and not same_start(tenq, gaap_rows, 46)
    # shares, add-backs and reported EPS have no start of their own; a start metric the model has no row for (a
    # company-specific line) is not judged here: both behave as before
    assert same_start({"metric": "non-gaap diluted shares", "value": 64.1}, gaap_rows, 66)
    assert same_start({"metric": "adjusted ebitda", "start_metric": "net income attributable to common stockholders"}, gaap_rows, 66)
