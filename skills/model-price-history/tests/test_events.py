"""events.timing: the reaction day depends on when the release went out, read from the call time."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import events  # noqa: E402


def test_call_notice_after_long_tables_still_sets_same_day():
    # Abbott prints its "8 a.m. Central time" call notice after ~20k characters of padded tables. Missing it defaulted
    # 28 pre-market releases to "After close", which would measure each reaction on the wrong (next) day: ABT 2026-11-18.
    text = "Abbott Reports Third-Quarter Results\n" + "|  | 1,021 |  |\n" * 2000 + \
        "Abbott will live-webcast its earnings conference call at 8 a.m. Central time today.\n"
    assert len(text) > 20000
    assert events.timing(text, "After close") == ("Same day", "call at 8 a.m. Central")


def test_no_call_time_keeps_the_default():
    assert events.timing("Abbott announces a dividend.", "After close") == ("After close", None)


def test_a_call_at_the_open_is_same_day():
    # 8:30 a.m. Central = 9:30 ET, the open: the release went out before trading (ABT Q4 19, Q2 20, Q1 21, Q2 23, Q4 24).
    assert events.timing("conference call at 8:30 a.m. Central time today", "After close")[0] == "Same day"


def test_bare_diluted_row_under_a_per_share_heading_is_a_full_results_release():
    # SFM 2022 and 2025-26 releases print 'Net income per share:' then bare 'Basic' / 'Diluted' rows; v1 called 11
    # earnings releases 'other' and left their quarters with no results date
    text = ("Sprouts Farmers Market, Inc. Reports First Quarter 2025 Results\n"
            "| Net income per share: |  |  |\n| Basic | $ | 1.84 |\n| Diluted | $ | 1.81 |\n")
    assert events.is_full(text)
    assert not events.is_full("| Weighted average shares outstanding: |  |\n| Diluted | 99,719 |\n")


def test_main_exhibit_named_ex99_underscore_1_is_the_release():
    # /collect-documents saved SFM's Q1 18 release as 'EX-99._1'; it is the main exhibit, not a side one
    assert events.MAIN_EXHIBIT.match(" EX-99._1")
    assert not events.MAIN_EXHIBIT.match(" EX-99.2")


def test_eps_basis_switch_forces_gaap_pe():
    # SFM printed no adjusted EPS in 2016-17 or after it stopped adjusting (Q4 25): a non-GAAP P/E had holes.
    # The house default stays non-GAAP when MOD has the row; price_history.json 'eps_basis': 'gaap' overrides it.
    import build
    rows = {"eps_ng": {}, "eps_gaap": {}}
    assert build.eps_role({}, rows) == "eps_ng"
    assert build.eps_role({"eps_basis": "gaap"}, rows) == "eps_gaap"
    assert build.eps_role({}, {"eps_gaap": {}}) == "eps_gaap"


def test_pe_chart_right_axis_names_the_eps_basis():
    # the template's right-axis title said 'TTM non-GAAP EPS' even when the P/E ran on GAAP EPS (SFM)
    import build
    s = ("'Px Data'!$A$4", "x", "'Px Data'!$A$5:$A$6", [1.0, 2.0])
    x = build.chart("pe", "SFM P/E", ("'Px Data'!$B$5:$B$6", [1.0, 2.0]), [s, s], [], None, epsb="GAAP")[0]
    assert "TTM GAAP EPS (right axis)" in x and "non-GAAP EPS (right axis)" not in x
