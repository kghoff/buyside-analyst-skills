"""dcfmath: revenue is the forecast plan's revenue identity (any shape: here units x price + other revenue), MOD years
reproduce MOD, each factor's growth fades to its own long-run rate after MOD, costs hold MOD's last year."""
import pytest

from dcfmath import defaults, identity, prepare, run, stc_default, to_scn, value_at_price_date, value_only

MOD2 = {"rev": [5000.0, 5500.0], "gp": [3100.0, 3465.0], "opex": [1900.0, 2000.0], "tax_rate": [0.2, 0.21],
        "da": [250.0, 275.0], "capex": [350.0, 385.0], "wc": [-50.0, -60.0]}


def _factors():
    """Year 0 = 2026E: average units (2.0 -> 3.0) x price 1500 + other 750 = 4500; MOD 2027E-2028E reproduces 5000,
    5500 (k = 2)."""
    return [{"name": "Units", "average": True, "long_run": 0.03, "level_prev": 2.0, "level0": 3.0, "mod": [4.0, 5.0]},
            {"name": "Price", "average": False, "long_run": -0.01, "level_prev": 1500.0, "level0": 1500.0,
             "mod": [4200 / 3.5, 4600 / 4.5]},
            {"name": "Other revenue", "average": False, "long_run": 0.0, "level_prev": 700.0, "level0": 750.0,
             "mod": [800.0, 900.0]}]


def _ctx2():
    return {"k": 2, "year0": "2026E", "rev0": 4500.0, "gm0": 0.6, "opex0": 1800.0, "net_debt": 0.0, "shares": 100.0,
            "history": [{"year": "2025", "rev": 4000.0}], "mod": dict(MOD2), "factors": _factors(),
            "terms": [[0, 1], [2]]}


def _flat_ctx():
    """No MOD years (k = 0 is not allowed by to_scn; run() is fed directly): one factor, revenue = 4500."""
    return {"k": 0, "year0": "2026E", "rev0": 4500.0, "gm0": 0.6, "opex0": 1000.0, "wacc": 0.08, "tv_mult": 10,
            "net_debt": 0.0, "shares": 100.0, "mod": {}, "terms": [[0]],
            "factors": [{"name": "Revenue", "average": False, "long_run": 0.0, "level_prev": 4500.0, "level0": 4500.0,
                         "mod": []}]}


def _scn(n, g=0.0, dgm=0.0):
    flat = lambda v: [v] * 30
    return {"g": [flat(g) for _ in range(n)], "dgm": flat(dgm), "opex_inc": flat(0.0), "tax": flat(0.0),
            "da_pct": flat(0.0), "stc": flat(1.0), "wc_inc": flat(0.0)}


def test_flat_business_is_an_annuity_plus_terminal_multiple():
    r = run(_scn(1), _flat_ctx())
    assert r["ufcf"][0] == pytest.approx(1700) and r["ufcf"][29] == pytest.approx(1700)
    annuity = sum(1700 / 1.08 ** t for t in range(1, 31))
    assert r["ev"] == pytest.approx(annuity + 10 * 1700 / 1.08 ** 30)
    assert value_only(_scn(1), _flat_ctx()) == pytest.approx(r["ev"] / 100)


def test_identity_is_a_sum_of_products_with_averages():
    c = _ctx2()
    assert identity([3.0, 1500.0, 750.0], [2.0, 1500.0, 700.0], c) == pytest.approx(2.5 * 1500 + 750)


def test_mod_years_reproduce_mod_and_later_years_grow_each_factor_at_its_input():
    """2027-2028 come from MOD's driver rows, so revenue and operating income are the user's forecast exactly; after that
    revenue follows the factors."""
    ctx = _ctx2()
    d = defaults(_with_history(ctx), {"Units": {"2029E": 0.10}, "Price": {"2029E": -0.02}, "Other revenue": {"2029E": 0.05}})
    c = prepare(ctx, d)
    r = run(to_scn(d, c), c)
    assert r["rev"][:2] == pytest.approx([5000, 5500]) and r["oi"][:2] == pytest.approx([1200, 1465])
    assert r["capex"][1] == pytest.approx(385) and r["wc"][1] == pytest.approx(-60)
    assert r["rev"][2] == pytest.approx((5.0 + 5.5) / 2 * (4600 / 4.5) * 0.98 + 900 * 1.05)


def test_defaults_fade_each_factor_to_its_own_long_run_over_ten_years():
    """The long-run rates come from the forecast plan (the user owns them); the fade is a straight line, then holds."""
    d = defaults(_with_history(_ctx2()))
    last = {"Units": 5.0 / 4.0 - 1, "Price": (4600 / 4.5) / (4200 / 3.5) - 1, "Other revenue": 900 / 800 - 1}
    lr = {"Units": 0.03, "Price": -0.01, "Other revenue": 0.0}
    dgm_last = (3465 / 5500 - 3100 / 5000) * 10000
    for y, s in (("2029E", 0.1), ("2033E", 0.5), ("2038E", 1.0), ("2056E", 1.0)):
        for n in last:
            assert d[n][y] == pytest.approx(last[n] + (lr[n] - last[n]) * s), (n, y)
        assert d["dgm"][y] == pytest.approx(dgm_last * (1 - s)), y
    assert "2028E" not in d["Units"] and "2028E" not in d["dgm"]       # MOD years are not inputs
    assert d["wacc"] == 0.08 and d["tv_mult"] == 10


def test_default_cost_inputs_hold_the_last_mod_year():
    d = defaults(_with_history(_ctx2()))
    for y in ("2029E", "2056E"):
        assert d["opex_inc"][y] == pytest.approx(100 / 500)
        assert d["tax"][y] == pytest.approx(0.21) and d["da_pct"][y] == pytest.approx(275 / 5500)
        assert d["wc_inc"][y] == pytest.approx(60 / 500)


def test_kept_values_win():
    d = defaults(_with_history(_ctx2()), {"Units": {"2050E": 0.01}, "tax": {"2040E": 0.25}, "wacc": 0.09})
    assert d["Units"]["2050E"] == 0.01 and d["tax"]["2040E"] == 0.25 and d["wacc"] == 0.09


def test_to_scn_names_a_missing_year():
    d = defaults(_with_history(_ctx2()))
    del d["dgm"]["2040E"]
    with pytest.raises(ValueError, match="dgm is missing year 2040E"):
        to_scn(d, prepare(_ctx2(), d))


def test_run_rejects_an_identity_that_misses_year0_revenue():
    c = _flat_ctx()
    c["rev0"] = 5000.0
    with pytest.raises(ValueError):
        run(_scn(1), c)


def test_an_additive_term_that_is_0_through_mod_stays_0_and_defaults_do_not_divide_by_0():
    """A forecast-only term switched off (0 in every MOD year, e.g. a contract loss at its 0 default): growth on 0 has
    no meaning, so its fade starts at its long-run rate; the level stays 0 and the DCF still values."""
    ctx = _ctx2()
    ctx["factors"].append({"name": "Revenue lost", "average": False, "long_run": 0.02, "level_prev": 0.0,
                           "level0": 0.0, "mod": [0.0, 0.0]})
    ctx["terms"] = [[0, 1], [2], [3]]
    d = defaults(_with_history(ctx))
    assert d["Revenue lost"]["2029E"] == pytest.approx(0.02)
    c = prepare(ctx, d)
    r = run(to_scn(d, c), c)
    assert all(lv[3] == 0 for lv in r["levels"])
    base = prepare(_ctx2(), d)
    assert r["value_per_share"] == pytest.approx(run(to_scn(d, base), base)["value_per_share"])


def test_value_compared_with_todays_price_is_the_year_end_value_discounted_back_to_the_price_date():
    """G0.4: the 30 years are discounted to the end of year 0, but the price is today's. Set against the price, the value
    must be rolled back the years between (tau) at the WACC, or it is overstated by (1 + WACC)^tau - 1. tau < 0 (year 0
    already ended) rolls it forward."""
    c = _flat_ctx()
    year_end = run(_scn(1), c)["value_per_share"]
    for tau in (0.156, 0.65, -0.2, 0.0):
        c["tau"] = tau
        r = run(_scn(1), c)
        assert r["value_per_share"] == pytest.approx(year_end)                    # the year-end value is unchanged
        assert r["value_at_price_date"] == pytest.approx(year_end / 1.08 ** tau)
        assert value_at_price_date(_scn(1), c) == pytest.approx(year_end / 1.08 ** tau)


def test_no_valuation_date_is_an_error_not_a_silent_year_end_value():
    with pytest.raises(ValueError, match="valuation date"):
        value_at_price_date(_scn(1), _flat_ctx())


# ---------------------------------------------------------------- G4.5: grow invested capital with revenue (R-168)
def _with_history(ctx):
    """_ctx2 with the history and year-0 capex / D&A the sales-to-capital default reads (years 2023-2025 actual,
    2026E year 0, 2027E-2028E MOD)."""
    ctx = dict(ctx)
    ctx["history"] = [{"year": "2023", "rev": 3400.0, "capex": 300.0, "da": 200.0},
                      {"year": "2024", "rev": 3700.0, "capex": 320.0, "da": 210.0},
                      {"year": "2025", "rev": 4000.0, "capex": 340.0, "da": 230.0}]
    ctx["capex0"], ctx["da0"] = 360.0, 240.0
    return ctx


def test_capex_after_mod_is_maintenance_plus_new_revenue_over_sales_to_capital():
    """R-168, decided G4.5: reinvestment must follow growth. Capex = D&A (keeps the asset base) + new revenue / stc
    (new revenue dollars per dollar of net investment), so as growth fades capex falls toward D&A instead of staying a
    fixed % of revenue; never below 0 when revenue shrinks."""
    ctx = _ctx2()
    d = defaults(_with_history(ctx), {"stc": {f"{y}E": 2.0 for y in range(2029, 2057)},
                                      "da_pct": {f"{y}E": 0.05 for y in range(2029, 2057)}})
    c = prepare(ctx, d)
    r = run(to_scn(d, c), c)
    assert r["capex"][1] == pytest.approx(385)                     # MOD years are still MOD
    for i in (2, 10, 29):
        assert r["capex"][i] == pytest.approx(0.05 * r["rev"][i] + (r["rev"][i] - r["rev"][i - 1]) / 2.0)
    falls = {f"{y}E": -0.5 for y in range(2029, 2057)}
    d2 = dict(d, Units=falls)
    r2 = run(to_scn(d2, c), c)
    assert 0.05 * r2["rev"][2] + (r2["rev"][2] - r2["rev"][1]) / 2.0 < 0 and r2["capex"][2] == 0.0   # floored at 0


def test_stc_default_is_new_revenue_over_net_investment_in_the_5_years_ending_at_the_last_mod_year():
    """The default is the company's own recent ratio (actuals + forecast), not an invented constant: revenue added
    2023 -> 2028E over capex - D&A summed 2024-2028E."""
    ctx = _with_history(_ctx2())
    v, note = stc_default(ctx)
    net = (320 - 210) + (340 - 230) + (360 - 240) + (350 - 250) + (385 - 275)
    assert v == pytest.approx((5500 - 3400) / net)
    assert "2023" in note and "2028E" in note and f"{net:,.1f}" in note and f"{5500 - 3400:,.1f}" in note
    assert defaults(ctx)["stc"]["2029E"] == pytest.approx(v) and defaults(ctx)["stc"]["2056E"] == pytest.approx(v)


def test_stc_default_falls_back_to_revenue_over_net_ppe_when_net_investment_is_not_positive():
    """Capex at or below D&A for five years makes new revenue / net investment meaningless (divide by <= 0); the
    fallback is year-0 revenue over net PP&E, a printed balance, and the note says which and why."""
    ctx = _with_history(_ctx2())
    ctx["history"] = [dict(h, capex=h["da"]) for h in ctx["history"]]
    ctx["capex0"] = ctx["da0"]
    ctx["mod"] = dict(ctx["mod"], capex=list(ctx["mod"]["da"]))
    ctx["ppe0"] = {"value": 1500.0, "ref": "MOD!I245"}
    v, note = stc_default(ctx)
    assert v == pytest.approx(4500 / 1500)
    assert "net PP&E" in note and "MOD!I245" in note and "1,500.0" in note


def test_stc_default_with_neither_stops_and_asks_the_user_to_type_it():
    """No invented constant: with no usable history and no net PP&E the skill stops and asks for the number, unless
    the user already typed every sales-to-capital cell."""
    ctx = _ctx2()                           # no capex / D&A history, no net PP&E
    with pytest.raises(ValueError, match="(?i)sales-to-capital.*type"):
        defaults(ctx)
    typed = {f"{y}E": 3.0 for y in range(2029, 2057)}
    assert defaults(ctx, {"stc": typed})["stc"] == typed


def test_invested_capital_rolls_forward_and_roic_is_nopat_over_average_capital():
    """IC_t = IC_t-1 + capex - D&A + the increase in working capital; ROIC = NOPAT / average IC. With ROIC below the
    WACC in the terminal year, growth destroys value (the tab flags it)."""
    ctx = _with_history(_ctx2())
    ctx["ic0"] = {"value": 2000.0, "source": "test"}
    d = defaults(ctx)
    c = prepare(ctx, d)
    r = run(to_scn(d, c), c)
    ic = 2000.0
    for i in range(30):
        prev, ic = ic, ic + r["capex"][i] - r["da"][i] - r["wc"][i]
        assert r["ic"][i] == pytest.approx(ic)
        assert r["roic"][i] == pytest.approx(r["nopat"][i] / ((ic + prev) / 2))
    assert "ic" not in run(to_scn(d, prepare(_with_history(_ctx2()), d)), prepare(_with_history(_ctx2()), d))


def test_ceiling_rows_revenue_added_years_to_double_and_implied_market_share():
    """R-138: the 30-year taper is checked against its ceiling: dollars added each year, years to double at that
    year's growth, and (only when the user gives a market size) the implied share against a ceiling."""
    import math
    ctx = _with_history(_ctx2())
    d = defaults(ctx)
    assert d["mkt_size"] is None and d["mkt_growth"] is None and d["share_cap"] == 0.5
    c = prepare(ctx, d)
    r = run(to_scn(d, c), c)
    assert "share" not in r                              # blank market size = no check
    for i in (0, 5, 29):
        prev = r["rev"][i - 1] if i else ctx["rev0"]
        assert r["rev_add"][i] == pytest.approx(r["rev"][i] - prev)
        g = r["rev"][i] / prev - 1
        assert r["years_to_double"][i] == (pytest.approx(math.log(2) / math.log(1 + g)) if g > 0 else None)
    d2 = dict(d, mkt_size=20000.0, mkt_growth=0.04)
    c2 = prepare(ctx, d2)
    r2 = run(to_scn(d2, c2), c2)
    for i in (0, 29):
        assert r2["share"][i] == pytest.approx(r2["rev"][i] / (20000 * 1.04 ** (i + 1)))
