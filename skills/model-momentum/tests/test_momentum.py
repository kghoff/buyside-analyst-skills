"""The neighborhood math. The four groups are the worked examples the user approved on 2026-11-29 (Semis, Homebuilders,
Managed care, Restaurants): if the mapping changes, these fail, and the change goes to the user first."""
import random

import pytest

import momentum as m
from conftest import cal as _cal, series as _series

DXCM = {"fy1": {"end": "2026-12-31", "now": 2.70066, "d90": 2.66466},
        "fy2": {"end": "2027-12-31", "now": 3.14043, "d90": 3.12644}}


def test_ntm_weights_both_years_by_days_left_and_uses_todays_weight_for_90_days_ago():
    n, a, note = m.ntm(DXCM, "2026-11-29")
    w = 32 / 365
    assert n == pytest.approx(w * 2.70066 + (1 - w) * 3.14043)
    assert a == pytest.approx(w * 2.66466 + (1 - w) * 3.12644), "the same w: a roll into FY2 is not a revision"
    assert note is None


def test_ntm_after_fy1_ended_is_fy2_alone_and_one_year_says_so():
    e = {"fy1": {"end": "2026-10-31", "now": 1.0, "d90": 1.0}, "fy2": {"end": "2027-10-31", "now": 2.0, "d90": 1.5}}
    assert m.ntm(e, "2026-11-29")[:2] == (2.0, 1.5)
    assert m.ntm({"fy1": DXCM["fy1"], "fy2": None}, "2026-11-29")[2] == "one fiscal year only (FY1)"
    assert m.ntm(None, "2026-11-29") == (None, None, "no estimates")


def test_revision_band_is_one_percent_either_way():
    assert m.revision(1.011, 1.0)[0] == "up"
    assert m.revision(1.009, 1.0)[0] == "unchanged"
    assert m.revision(0.989, 1.0)[0] == "down"
    assert m.revision(1.0, 0.0) == (None, None), "no % change on a zero base"
    assert m.revision(-0.5, -1.0)[0] == "up", "a smaller loss is an upward revision"


@pytest.mark.parametrize("name, m3, m12, rev, quadrant, tape, revs, long_, short", [
    ("Semis", 0.06, 0.15, {"up": 7, "down": 1, "agg_ntm_change": 0.05}, "confirmed", "in favor", "improving", "full", "confirmed"),
    ("Homebuilders", 0.04, -0.12, {"up": 6, "down": 2, "agg_ntm_change": 0.03}, "confirmed", "turning", "improving", "full", "confirmed"),
    ("Managed care", -0.05, 0.10, {"up": 2, "down": 6, "agg_ntm_change": -0.04}, "off menu", "rolling over", "deteriorating", "half", "rolling over"),
    ("Restaurants", 0.02, -0.03, {"up": 3, "down": 2, "agg_ntm_change": -0.01}, "peak on peak", "turning", "mixed", "half", "mixed"),
    ("All against", -0.05, -0.10, {"up": 1, "down": 5, "agg_ntm_change": -0.02}, "off menu", "out of favor", "deteriorating", "wait or pair", "rolling over"),
    ("Early", -0.03, -0.08, {"up": 5, "down": 1, "agg_ntm_change": 0.02}, "early", "out of favor", "improving", "half", "mixed"),
])
def test_the_approved_quadrant_and_overlay_mapping(name, m3, m12, rev, quadrant, tape, revs, long_, short):
    q = m.quadrant(m3, m12, rev)
    assert (q["quadrant"], q["tape"], q["revisions"]) == (quadrant, tape, revs), name
    assert m.overlay(q, m12) == {"long": long_, "short": short}, name


def test_confirmed_with_mixed_revisions_is_half_not_full():
    q = m.quadrant(0.03, 0.05, {"up": 2, "down": 4, "agg_ntm_change": 0.02})
    assert q["quadrant"] == "confirmed" and q["revisions"] == "mixed"
    assert m.overlay(q, 0.05)["long"] == "half"


def test_no_data_is_unknown_never_a_quadrant():
    q = m.quadrant(None, 0.1, {"up": 1, "down": 0, "agg_ntm_change": 0.1})
    assert q["quadrant"] == "unknown"
    assert m.overlay(q, 0.1) == {"long": "unknown", "short": "unknown"}


def test_relative_returns_windows_and_a_member_without_the_full_window_is_left_out():
    cal = _cal()
    w = m.windows(cal)
    assert w["m3"][1] == cal[-1] and w["m3"][0] == cal[-64]
    assert w["m12_1"] == (cal[-253], cal[-22])
    flat = {"dates": cal, "close": [100.0] * len(cal), "adjclose": [100.0] * len(cal)}
    up = {"dates": cal, "close": [100.0 * 1.001 ** i for i in range(len(cal))], "adjclose": None}
    up["adjclose"] = up["close"]
    young = {"dates": cal[-30:], "close": [1.0] * 30, "adjclose": [1.0] * 30}   # listed a month ago
    g, used, left = m.group_return([up, young], *w["m3"])
    assert (used, left) == (1, 1)
    assert m.relative(g, m.window_return(flat, *w["m3"])) == pytest.approx(1.001 ** 63 - 1)


def test_beta_and_r2_recover_a_known_relationship_on_104_weeks():
    cal = _cal()
    rnd = random.Random(7)
    shocks = [rnd.gauss(0, 0.01) for _ in cal[1:]]
    group = [_series(cal, shocks, 1.0, 0.0003, s) for s in range(5)]
    stock = _series(cal, shocks, 1.5, 0.0, 99)
    weeks = m.fridays(cal)[-(m.WEEKS + 1):]
    b, r2, n = m.ols(m.weekly(stock, weeks), m.basket_weekly(group, weeks))
    assert n == m.WEEKS
    assert 1.3 < b < 1.7 and r2 > 0.7
    roll = m.rolling_r2(m.weekly(stock, weeks), m.basket_weekly(group, weeks))
    assert roll[50] is None and roll[51] is not None


def test_group_revisions_breadth_and_aggregate_weight_by_shares():
    big = {"fy1": {"end": "2026-12-31", "now": 1.10, "d90": 1.00}, "fy2": {"end": "2027-12-31", "now": 1.10, "d90": 1.00}}
    small = {"fy1": {"end": "2026-12-31", "now": 0.90, "d90": 1.00}, "fy2": {"end": "2027-12-31", "now": 0.90, "d90": 1.00}}
    rows = {"BIG": {"estimates": big, "valuation": {"shares": 9e8}}, "S1": {"estimates": small, "valuation": {"shares": 1e8}},
            "S2": {"estimates": small, "valuation": {"shares": 1e8}}, "NONE": {"estimates": None, "valuation": {}}}
    r = m.group_revisions(rows, "2026-11-29")
    assert (r["up"], r["down"], r["counted"]) == (1, 2, 3)
    assert r["breadth"] == pytest.approx(1 / 3)
    assert r["agg_ntm_change"] == pytest.approx((1.1 * 9 + 0.9 * 2) / 11 - 1), "dollars, not an average of %"
    assert m.quadrant(0.02, 0.05, r)["revisions"] == "mixed", "more down than up, but the group total rose"


def test_flip_is_a_review_trigger_on_the_3_month_sign_change():
    assert "re-underwrite" in m.flip({"m3": 0.02}, {"m3": -0.01})
    assert "re-check the short" in m.flip({"m3": -0.02}, {"m3": 0.01})
    assert m.flip({"m3": 0.02}, {"m3": 0.05}) is None
    assert m.flip(None, {"m3": 0.05}) is None


def test_a_series_that_ends_before_the_window_ends_is_left_out():
    """M2: a name whose prices stop (halted, delisted, a failed update) would otherwise carry its last close forward
    as if it had a full window."""
    cal = _cal()
    w = m.windows(cal)
    cut = {"dates": cal[:-10], "close": [1.0] * (len(cal) - 10), "adjclose": [1.0] * (len(cal) - 10)}
    assert m.window_return(cut, *w["m3"]) is None
    assert m.group_return([cut], *w["m3"])[1:] == (0, 1)


def test_ntm_without_an_fy1_end_date_falls_back_to_one_year():
    """M3: no end date means no weight; the one-year path, said in the note, never a crash."""
    e = {"fy1": {"end": None, "now": 1.0, "d90": 1.0}, "fy2": {"end": "2027-12-31", "now": 2.0, "d90": 1.5}}
    n, a, note = m.ntm(e, "2026-11-29")
    assert (n, a) == (2.0, 1.5) and note.startswith("one fiscal year only")


def test_a_tie_in_the_counts_is_mixed_placed_by_the_group_ntm_sign():
    """M4: as many names down as up is not 'more down than up': revisions mixed, placed by the aggregate."""
    q = m.quadrant(-0.02, 0.05, {"up": 3, "down": 3, "agg_ntm_change": -0.01})
    assert (q["quadrant"], q["revisions"]) == ("off menu", "mixed")
    q = m.quadrant(0.02, 0.05, {"up": 3, "down": 3, "agg_ntm_change": 0.01})
    assert (q["quadrant"], q["revisions"]) == ("confirmed", "mixed")
    assert m.overlay(q, 0.05)["long"] == "half"


def _excel(formula, cells):
    """A tiny evaluator for the verdict formulas (IF / AND / OR / NOT / ISNUMBER, comparisons, &): the tab's rule must
    give the same answer as momentum.py's, or Excel and the report disagree."""
    import re
    py = formula
    for ref in sorted(cells, key=len, reverse=True):
        py = py.replace(ref, f"_c[{ref!r}]")
    py = py.replace("<>", "!=").replace("&", "+")
    py = re.sub(r"(?<![<>!=])=(?!=)", "==", py)
    env = {"IF": lambda c, a, b: a if c else b, "AND": lambda *x: all(x), "OR": lambda *x: any(x),
           "NOT": lambda x: not x, "ISNUMBER": lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
           "_c": cells}
    return eval(py, env)


CASES = [(0.06, 0.15, 7, 1, 0.05), (0.04, -0.12, 6, 2, 0.03), (-0.05, 0.10, 2, 6, -0.04), (0.02, -0.03, 3, 2, -0.01),
         (-0.05, -0.10, 1, 5, -0.02), (-0.03, -0.08, 5, 1, 0.02), (0.03, 0.05, 2, 4, 0.02),
         (-0.02, 0.05, 3, 3, -0.01), (0.02, -0.05, 3, 3, 0.01), (-0.02, -0.05, 3, 3, -0.01)]


@pytest.mark.parametrize("m3, m12, up, dn, agg", CASES)
def test_the_tabs_verdict_formulas_match_momentum_py(m3, m12, up, dn, agg):
    import layout
    F = layout.verdict_formulas("$AA$2", "$AA$3", "$AA$4", "$AA$5", "$AA$6")
    c = {"$AA$2": m3, "$AA$3": m12, "$AA$4": up, "$AA$5": dn, "$AA$6": agg}
    q = m.quadrant(m3, m12, {"up": up, "down": dn, "agg_ntm_change": agg})
    ov = m.overlay(q, m12)
    c["B6"] = _excel(F["quadrant"], c)
    c["B10"] = _excel(F["short"], c)
    assert c["B6"] == q["quadrant"]
    assert _excel(F["label"], c) == layout.label_text(q)
    assert _excel(F["long"], c) == ov["long"] and c["B10"] == ov["short"]
    assert _excel(F["rolling_over"], c) == layout.rolling_text(ov["short"])


def test_pe_direction_is_the_median_names_change_not_the_change_in_medians():
    """DXCM's group on 2026-11-29: nearly every name's P/E rose, but the middle name differed between the dates, so
    the median fell. Reading the medians would call an expanding group compressing."""
    day90 = "2026-08-31"
    pes = [(11.0, 12.4), (12.8, 13.1), (19.4, 19.3), (19.5, 20.7), (27.1, 31.5)]   # (90 days ago, now)
    rows, per = {}, {}
    for i, (a, b) in enumerate(pes):
        rows[f"T{i}"] = {"valuation": {"price": b}, "prices": {"dates": [day90], "close": [a], "adjclose": [a]}}
        per[f"T{i}"] = {"ntm": 1.0, "ntm_90d": 1.0}
    rows["T2"]["valuation"]["price"], per["T2"] = 18.3, {"ntm": 1.0, "ntm_90d": 1.0}   # the new middle name
    now, ago, chg = m.forward_pe(rows, per, day90)
    assert now < ago, "the medians fell"
    assert chg > 0, "but the median name's multiple rose: expanding"
