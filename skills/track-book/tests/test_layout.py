"""The tabs' formulas must equal the book's math (bookmath) at the price written, and the user's cells must land on
their own ticker's row. verify.py checks the same expected values after LibreOffice recalculates."""
import pytest

import bookmath as bm
import layout
from tabkit import W
from xlsx import Styles

STYLES = '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="0"/><fonts count="1"><font/></fonts><fills count="2"><fill/><fill/></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="1"><xf/></cellXfs><dxfs count="0"/></styleSheet>'


def nm(t="LNG", status="long", **kw):
    n = {"ticker": t, "status": status, "version": {"n": 1, "date": "2026-11-28", "kind": "pitch", "call": "Long",
                                                    "action": "Buy", "price": 50.0},
         "levels": {"buy": 52.0, "no_brainer": 45.0, "trim": 70.0}, "catalysts": [],
         "position": {"shares": 200, "avg_cost": 49.0},
         "sum": {"price_then": 50.0, "price_date": "2026-11-28", "target3": 100.0, "reward_px": 75.0, "risk_px": 40.0,
                 "blended_rr": 2.1, "adv_m": 300.0, "fcf_ps": 2.5, "fcf_after_sbc": True},
         "short": None, "monitor": {"as_of": "2026-11-30", "quadrant": "early", "next_earnings": "2026-12-15",
                                    "eps_fy1": 4.0, "eps_fy2": 4.5, "short_pct_float": 0.05},
         "gics": {"industry_group": "IG", "sub_industry": "SI"}, "version_old": False, "problems": []}
    n.update(kw)
    return n


def lay(rows, prices, user=None):
    w = W(Styles(STYLES))
    layout.name_table(w, "Book", rows, prices, user or {}, "2026-12-01")
    return w


def test_long_row_formulas_equal_bookmath():
    w = lay([nm()], {"LNG": {"price": 60.0, "date": "2026-12-01", "source": "Yahoo"}})
    e = w.expected
    up, down, rr = bm.reward_risk(60.0, 75.0, 40.0)
    assert e["H5"] == pytest.approx(bm.irr(60.0, 100.0))
    assert (e["K5"], e["L5"], e["M5"]) == pytest.approx((up, down, rr))
    assert e["Q5"] == "hold" and e["R5"] == pytest.approx(52 / 60 - 1)
    assert e["U5"] == pytest.approx(15.0) and e["X5"] == pytest.approx(2.5 / 60)
    assert e["Y5"] == pytest.approx(bm.max_size(down)) and e["AA5"] == ""          # no conviction typed
    assert e["AD5"] == pytest.approx(60 / 49 - 1) and e["AL5"] == "stale"            # 20% above the price at the call
    # during market hours Yahoo's last bar is intraday: the note must not call it a close
    assert w.notes["E5"].startswith("Last price on 2026-12-01 (Yahoo)")


def test_short_row_uses_short_check_and_the_short_budget():
    s = nm("SHT", "short", short={"price_then": 30.0, "reward_px": 21.0, "risk_case": 0.25, "irr": 0.03},
           position={"shares": -50, "avg_cost": 30.0})
    w = lay([s], {"SHT": {"price": 30.0, "date": "2026-12-01", "source": "Yahoo"}})
    e = w.expected
    assert e["J5"] == pytest.approx(37.5) and e["H5"] == 0.03
    assert (e["K5"], e["L5"]) == pytest.approx((0.30, 0.25)) and e["Y5"] == pytest.approx(0.02)
    assert e["Q5"] == "" and e["AD5"] == pytest.approx(0.0)


def test_conviction_and_notes_follow_the_ticker():
    w = lay([nm("AAA"), nm("LNG")], {}, {"LNG": {"conviction": "B", "notes": "mine"}})
    assert w.inputs["Conviction LNG"] == "Z6" and w.inputs["Notes LNG"] == "AP6"
    assert w.sh.cells[(6, 26)][1] == "B"


def test_failed_price_leaves_formulas_blank():
    w = lay([nm()], {})
    assert all(w.expected[c] == "" for c in ("H5", "K5", "L5", "M5", "Q5", "U5", "X5", "Y5", "AD5"))
    assert "no price" in w.notes["E5"]


def test_wedge_averages_longs_and_shorts():
    w = W(Styles(STYLES))
    layout.wedge(w, long_irrs=[0.25, 0.15], short_irrs=[0.03], book_rows=(5, 6))
    assert w.expected["B5"] == pytest.approx(0.20) and w.expected["B6"] == pytest.approx(0.03)
    assert w.expected["B7"] == pytest.approx(0.17)


def test_exposure_counts_by_sub_industry_and_flags_a_long_in_a_bad_group():
    w = W(Styles(STYLES))
    rows = [nm("A1", gics={"industry_group": "IG", "sub_industry": "SI"},
               monitor={**nm()["monitor"], "quadrant": "peak on peak"}),
            nm("S1", "short", gics={"industry_group": "IG", "sub_industry": "SI"})]
    layout.exposure(w, rows, book_rows=(5, 6))
    assert (w.expected["C5"], w.expected["D5"], w.expected["F5"]) == (1, 1, "long in peak on peak")


def test_calendar_is_the_next_ninety_days_sorted():
    rows = [nm(catalysts=[{"date": "2026-12-10", "text": "Investor day"}, {"date": "2027-06-30", "text": "far"}])]
    got = layout.calendar_rows(rows, "2026-12-01")
    assert got == [("2026-12-10", "LNG", "Investor day", "thesis v1"), ("2026-12-15", "LNG", "Earnings", "monitor row")]


def test_stale_is_measured_from_the_call_not_sums_price():
    # P-11: SUM's price links to the DCF tab's live price; at today's price it would never look stale
    w = lay([nm(sum={**nm()["sum"], "price_then": 60.0})], {"LNG": {"price": 60.0, "date": "2026-12-01", "source": "Y"}})
    assert w.expected["AJ5"] == 50.0 and w.notes["AJ5"] == "thesis v1: Price" and w.expected["AL5"] == "stale"
    assert layout.C["Price at the call"] == "AJ" and layout.C["Valuation date"] == "AK"


def test_exactly_ten_percent_from_the_call_is_not_stale():
    w = lay([nm()], {"LNG": {"price": 55.0, "date": "2026-12-01", "source": "Y"}})
    assert w.expected["AL5"] == ""
    # Excel's own floating point would see 55 / 50 - 1 > 0.1 too: the formula rounds as bookmath does
    assert "ROUND(ABS(E5/AJ5-1),6)>0.1" in w.sh.cells[(5, 38)][1]


def test_a_long_whose_risk_price_is_above_the_price_leaves_rr_and_size_blank():
    w = lay([nm(sum={**nm()["sum"], "risk_px": 70.0})], {"LNG": {"price": 60.0, "date": "2026-12-01", "source": "Y"}})
    assert w.expected["L5"] == pytest.approx(1 - 70 / 60) and w.expected["M5"] == "" and w.expected["Y5"] == ""


def test_a_short_row_whose_price_moved_signs_each_side_the_short_way():
    # a flipped sign is invisible when the price equals the average cost (both sides are zero): move the price
    s = nm("SHT", "short", short={"price_then": 30.0, "reward_px": 21.0, "risk_case": 0.25, "irr": 0.03},
           position={"shares": -50, "avg_cost": 30.0})
    e = lay([s], {"SHT": {"price": 27.0, "date": "2026-12-01", "source": "Yahoo"}}).expected
    assert (e["K5"], e["L5"]) == pytest.approx(((27 - 21) / 27, (37.5 - 27) / 27))
    assert e["M5"] == pytest.approx(6 / 10.5) and e["AD5"] == pytest.approx(0.10)     # down 10% is a 10% gain


def test_the_irr_hurdle_colours_are_for_longs_and_watch_names_only():
    # a short's IRR is the stock's own (Short Check): green at 20% would praise a short that is going against us
    w = lay([nm()], {})
    irr = [(rng, f) for rng, f, _ in w.sh.cf if rng.startswith(layout.C["3-year IRR"])]
    assert len(irr) == 2
    B = layout.C["Status"]
    assert all(f'OR(${B}5="long",${B}5="watch")' in f for _, f in irr)


def test_exposure_counts_match_the_industry_group_too():
    # two names with no sub-industry ("unclassified") in different groups must not count in both rows
    w = W(Styles(STYLES))
    rows = [nm("A1", gics={"industry_group": "G1"}), nm("S1", "short", gics={"industry_group": "G2"})]
    layout.exposure(w, rows, book_rows=(5, 6))
    assert (w.expected["C5"], w.expected["D5"], w.expected["C6"], w.expected["D6"]) == (1, 0, 0, 1)
    ig, si = layout.C["Industry group"], layout.C["Sub-industry"]
    f = w.sh.cells[(5, 3)][1]
    assert f"Book!${ig}$5:${ig}$6,A5" in f and f"Book!${si}$5:${si}$6,B5" in f


def test_a_formula_conviction_is_kept_as_a_formula_and_its_size_is_not_checked():
    # Python cannot know what the user's formula returns: verify must not compare the size it drives
    w = lay([nm()], {"LNG": {"price": 60.0, "date": "2026-12-01", "source": "Y"}},
            {"LNG": {"conviction": '=IF(1,"B","C")', "notes": ""}})
    assert w.sh.cells[(5, 26)][:2] == ("f", 'IF(1,"B","C")')
    assert "Z5" not in w.expected and "AA5" not in w.expected and w.kinds["AA5"] == "formula"


def test_a_zero_conviction_is_written_as_zero_and_sizes_nothing():
    w = lay([nm()], {"LNG": {"price": 60.0, "date": "2026-12-01", "source": "Y"}}, {"LNG": {"conviction": 0, "notes": 0}})
    assert w.sh.cells[(5, 26)][:2] == ("n", 0) and w.expected["AA5"] == ""


def test_a_skeleton_row_lays_out_on_every_tab():
    # build.skeleton is what a name that could not be gathered becomes; it must not crash any tab writer
    import build
    sk = build.skeleton("ZZZ", None, KeyError("boom"))
    w = lay([sk], {})
    assert w.sh.cells[(5, 1)][1] == "ZZZ"
    for fn in (lambda w: layout.coverage(w, [sk]), lambda w: layout.calendar(w, [sk], "2026-12-01"),
               lambda w: layout.history(w, [{"date": "2026-12-01", "ticker": "ZZZ", "status": None, "call": None}])):
        fn(W(Styles(STYLES)))
