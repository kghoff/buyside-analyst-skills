"""solve.py: value per share for the user's inputs and the reverse DCF, one driver at a time, the shift added to their first
five input years after MOD (so the user can reproduce a row by typing it into five yellow cells), for today's price and
the 3-year high and low. No scenarios, blend, grid or tree."""
import pytest

import solve as S
from dcfmath import defaults, prepare, to_scn, value_at_price_date, value_only
from test_dcfmath import _ctx2, _with_history

TAU = 0.4                     # price date to the end of year 0, in years (a Q2-ish price date)


def _ctx(last=60.0):
    c = _with_history(_ctx2())          # history for the sales-to-capital default
    c["tau"], c["valuation_date"] = TAU, {"date": "2026-12-31", "source": "test"}
    c["price"] = {"last": {"date": "2026-11-06", "value": last}, "high3y": {"date": "2024-06-03", "value": 90.0},
                  "low3y": {"date": "2025-03-03", "value": 20.0}}
    return c


def _shifted_value(d, x):
    ctx = _ctx()
    inp = S.shift(defaults(ctx), ctx, d, x)
    c = prepare(ctx, inp)
    return value_at_price_date(to_scn(inp, c), c)


def test_value_per_share_is_dcfmath_for_the_inputs():
    out = S.solve(_ctx())
    c = prepare(_ctx(), out["inputs"])
    assert out["value_per_share"] == pytest.approx(value_only(to_scn(out["inputs"], c), c))
    # the value set against the price is the year-end value rolled back TAU years at the WACC (G0.4)
    assert out["value_at_price_date"] == pytest.approx(out["value_per_share"] / 1.08 ** TAU)
    assert out["tau"] == TAU and out["valuation_date"] == "2026-12-31"
    assert set(out) >= {"inputs", "value_per_share", "tv_share", "reverse", "kept", "defaulted", "as_of", "user",
                        "shift_years"}
    for gone in ("scenario_values", "expected_value", "grid", "implied", "implied_note"):
        assert gone not in out


def test_shift_adds_to_the_first_five_input_years_after_mod():
    """k = 2 (MOD 2027E-2028E): the shift lands on 2029E-2033E, the yellow cells the user would type into."""
    ctx = _ctx()
    inp = defaults(ctx)
    sh = S.shift(inp, ctx, "Price", 0.02)
    for y in ("2029E", "2030E", "2031E", "2032E", "2033E"):
        assert sh["Price"][y] == pytest.approx(inp["Price"][y] + 0.02)
    for y in ("2034E", "2056E"):
        assert sh["Price"][y] == inp["Price"][y]
    assert inp["Price"]["2029E"] != sh["Price"]["2029E"]          # input not mutated
    assert S.shift_years(ctx) == ["2029E", "2030E", "2031E", "2032E", "2033E"]


def test_known_root_recovered_for_each_driver_and_each_price():
    """The drivers are whatever the revenue identity names, plus the gross-margin change."""
    for d, x in (("Units", 0.02), ("Price", -0.015), ("dgm", 25.0)):
        p = _shifted_value(d, x)
        ctx = _ctx(last=p)
        r = S.solve(ctx)["reverse"]
        assert set(r) == {"last", "high3y", "low3y"}
        assert set(r["last"]) == {"price", "Units", "Price", "Other revenue", "dgm"}
        assert r["last"][d]["shift"] == pytest.approx(x, abs=1e-6 if d != "dgm" else 1e-3)
        assert r["last"][d]["value"] == pytest.approx(p, abs=1e-4)
        assert _shifted_value(d, r["last"][d]["shift"]) == pytest.approx(p, abs=1e-4)   # reproducible from the inputs


def test_price_beyond_reach_is_out_of_range():
    r = S.solve(_ctx(last=1e9))["reverse"]["last"]
    assert r["Units"]["status"] == "out of range" and r["dgm"]["status"] == "out of range"


def test_kept_and_defaulted_cover_every_input_cell():
    out = S.solve(_ctx(), kept={"Units": {"2029E": 0.12, "2030E": 0.1}, "wacc": 0.09}, kept_from="existing")
    assert out["kept"] == {"Units": ["2029E", "2030E"], "wacc": ["value"]}
    assert out["defaulted"]["Units"][0] == "2031E" and out["defaulted"]["tv_mult"] == ["value"]
    assert out["defaulted"]["tax"][0] == "2029E" and out["defaulted"]["Price"][0] == "2029E"   # MOD years are links
    assert out["inputs"]["wacc"] == 0.09 and out["kept_from"] == "existing"


def test_driver_cagr_of_a_negative_driver_is_its_own_growth_rate():
    """A 'revenue lost' driver is negative; its levels grow as level x (1 + g), so its CAGR is (end / start)^(1/5) - 1,
    not 'no value' (which reached the sheet as nan and broke the file)."""
    ctx = _ctx()
    ctx["factors"].append({"name": "Revenue lost", "average": False, "long_run": 0.02, "level_prev": 0.0,
                           "level0": 0.0, "mod": [-40.0, -50.0]})
    ctx["terms"] = [[0, 1], [2], [3]]
    ctx["mod"] = dict(ctx["mod"], rev=[4960.0, 5450.0])
    d = defaults(ctx)
    m = S.metrics(d, ctx, "Revenue lost")
    lv = [-50.0]
    for y in S.shift_years(ctx):
        lv.append(lv[-1] * (1 + d["Revenue lost"][y]))
    assert m["driver_cagr5"] == pytest.approx((lv[-1] / lv[0]) ** (1 / 5) - 1)


def test_the_reverse_dcf_solves_the_value_at_the_price_date_not_the_year_end_value():
    """G0.4: the reverse DCF asks what makes the value equal today's price, so it must solve the value at the price
    date. Solving the year-end value would leave the implied drivers too low by about (1 + WACC)^tau."""
    ctx = _ctx()
    out = S.solve(ctx)
    p = out["value_at_price_date"]
    r = S.reverse(p, out["inputs"], ctx)
    for d in ("Units", "Price", "dgm"):                  # at the user's own value, no driver needs to move
        assert r[d]["shift"] == pytest.approx(0.0, abs=1e-6 if d != "dgm" else 1e-3)
    r = S.reverse(out["value_per_share"], out["inputs"], ctx)
    assert r["Units"]["shift"] > 0                       # the year-end value is higher than the value today


def test_stc_flag_sets_sales_to_capital_when_no_default_can_be_computed():
    """A first build on a model with no capex history and no net PP&E stops (no invented constant) and asks for the
    number; --stc is how the user gives it before a tab exists. It counts as theirs, so later reruns keep it."""
    ctx = _ctx()
    ctx.pop("history"), ctx.pop("capex0"), ctx.pop("da0")
    with pytest.raises(ValueError, match="--stc"):
        S.solve(ctx)
    out = S.solve(ctx, kept=S.stc_kept(ctx, 3.0))
    assert set(out["inputs"]["stc"].values()) == {3.0} and len(out["kept"]["stc"]) == 28
