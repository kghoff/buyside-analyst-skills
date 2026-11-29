"""The comp sheet's one-SBC-basis and quality numbers (quality.py). Each formula is checked by hand on a small fixture
(tests/fixtures/xbrl_small.json, round numbers). Why it matters: a comp's "cheap" multiple that rests on adding stock
compensation back, or a ROIC built on a missing balance-sheet line, would mislead the whole comp sheet."""
import copy
import json
import os

import pytest

import quality as Q
from conftest import FIX

X = json.load(open(os.path.join(FIX, "xbrl_small.json")))
# The fixture's invested capital: assets 940 (with cash 100) − NIBCL 150; FY2024 cash 120, FY2025 cash 140 + goodwill 220.
IC24, IC25 = 940 + 20 - 150, 940 + 40 + 20 - 150          # 810, 850
TIC24, TIC25 = IC24 - 300, IC25 - 320                     # without goodwill (200 / 220) and intangibles (100)


def test_inputs_read_the_printed_facts_and_name_their_source():
    i = Q.inputs(X)
    assert (i["revenue"], i["gross_profit"], i["operating_income"], i["net_income"], i["eps"]) == (1000, 600, 200, 150, 2.5)
    assert (i["ocf"], i["capex"], i["sbc"]) == (250, 60, 40)
    assert (i["fy"], i["fy_oi"], i["fy_pretax"], i["fy_tax"]) == (2025, 190, 200, 40)
    assert (i["ic_end"], i["ic_start"], i["tic_end"], i["tic_start"]) == (IC25, IC24, TIC25, TIC24)
    assert i["src"]["revenue"] == "SEC XBRL TTM to 2026-09-30: revenues (Revenues)"
    assert "− accounts_payable" in i["src"]["ic_end"] and "+ goodwill" in i["src"]["ic_end"]
    assert i["why"] == {}


def test_capex_is_a_positive_outflow_whatever_sign_the_tool_prints():
    x = copy.deepcopy(X)
    x["ttm"]["cashFlow"]["capital_expenditures"] = -60
    assert Q.inputs(x)["capex"] == 60


def test_each_formula_by_hand():
    m = Q.metrics(Q.inputs(X), price=50.0, mcap=3000.0, ev=3200.0)
    fcf = 250 - 60 - 40                                       # 150: FCF after SBC
    assert m["ev_gp"] == pytest.approx(3200 / 600)
    assert m["pe_gaap"] == pytest.approx(50 / 2.5)
    assert m["fcf_yield"] == pytest.approx(fcf / 3000)
    assert m["sbc_pct"] == pytest.approx(0.04)
    assert (m["gm"], m["om"]) == (pytest.approx(0.6), pytest.approx(0.2))
    assert m["fcf_margin"] == pytest.approx(fcf / 1000)
    assert m["fcf_conv"] == pytest.approx(fcf / 150)
    assert m["roic"] == pytest.approx(190 * (1 - 40 / 200) / ((IC25 + IC24) / 2))
    assert m["roic_tan"] == pytest.approx(190 * (1 - 40 / 200) / ((TIC25 + TIC24) / 2))
    assert m["why"] == {}


def test_nm_cases_are_none_with_the_reason_never_a_guess():
    x = copy.deepcopy(X)
    x["ttm"]["income"]["diluted_earnings_per_share"] = -0.4
    x["ttm"]["income"]["net_income_loss"] = -20
    x["annual"]["income"]["2025"]["income_tax"] = 120         # 60% effective rate
    m = Q.metrics(Q.inputs(x), price=50.0, mcap=3000.0, ev=3200.0)
    assert m["pe_gaap"] is None and m["fcf_conv"] is None
    assert m["roic"] is None and "outside 0-50%" in m["why"]["roic"] and "no substitute rate" in m["why"]["roic"]
    x["annual"]["income"]["2025"]["income_before_tax"] = -5
    assert "pre-tax income is not positive" in Q.metrics(Q.inputs(x), 50.0, 3000.0, 3200.0)["why"]["roic"]


def test_a_field_missing_in_one_fiscal_year_is_na_but_absent_in_every_year_counts_as_zero():
    x = copy.deepcopy(X)
    del x["annual"]["balance"]["2025"]["prepaid_expenses"]    # present in 2023 and 2024: a gap, not "none"
    i = Q.inputs(x)
    assert i["ic_end"] is None and "FY2025 balance has no prepaid_expenses" in i["why"]["ic_end"]
    m = Q.metrics(i, 50.0, 3000.0, 3200.0)
    assert m["roic"] is None and m["why"]["roic"].startswith("n/a: FY2025 balance has no prepaid_expenses")
    y = copy.deepcopy(X)
    for b in y["annual"]["balance"].values():                 # the company has no intangibles in any year
        del b["intangible_assets"]
    assert Q.inputs(y)["ic_end"] == IC25 - 100


def test_missing_ttm_sbc_makes_the_sbc_columns_na_not_zero():
    x = copy.deepcopy(X)
    del x["ttm"]["cashFlow"]["stock_based_compensation"]
    m = Q.metrics(Q.inputs(x), 50.0, 3000.0, 3200.0)
    for k in ("fcf_yield", "sbc_pct", "fcf_margin", "fcf_conv"):
        assert m[k] is None and "no TTM stock_based_compensation" in m["why"][k]
    assert m["gm"] == pytest.approx(0.6)


def test_different_currencies_blank_the_price_based_columns():
    m = Q.metrics(Q.inputs(X), 50.0, 3000.0, 3200.0, same_ccy=False)
    assert m["ev_gp"] is None and m["pe_gaap"] is None and m["fcf_yield"] is None
    assert "different currencies" in m["why"]["pe_gaap"]
    assert m["om"] == pytest.approx(0.2)


def test_one_fiscal_year_only_leaves_roic_na():
    x = copy.deepcopy(X)
    x["annual"]["balance"] = {"2025": x["annual"]["balance"]["2025"]}
    m = Q.metrics(Q.inputs(x), 50.0, 3000.0, 3200.0)
    assert m["roic"] is None and "fewer than two fiscal years" in m["why"]["roic"]


def test_rank_counts_the_subject_and_included_peers_with_numbers_in_the_better_direction():
    vals = {"S": 0.20, "A": 0.30, "B": 0.10, "C": None, "D": 0.25}
    inc = lambda t: t != "D"                                  # D left out by the user's toggle
    assert Q.rank(vals, "S", inc, +1) == "2 of 3"            # A beats S; B below; C has no number
    assert Q.rank(vals, "S", inc, -1) == "2 of 3"            # lower is better: B beats S
    assert Q.rank({**vals, "S": None}, "S", inc, +1) is None


def test_a_failed_yahoo_fetch_says_so_rather_than_blaming_the_denominator():
    m = Q.metrics(Q.inputs(X), price=None, mcap=None, ev=None)
    assert m["pe_gaap"] is None and m["why"]["pe_gaap"] == "n/a: Yahoo gave no price / market cap for it"
    assert m["gm"] == pytest.approx(0.6)


def test_roic_nm_reason_names_negative_invested_capital_not_the_tax_rate():
    # Why it matters: a reader told "tax rate 20% is outside 0-50%" would hunt for a tax problem that is not there.
    inp = {"fy": 2025, "fy_oi": 100.0, "fy_pretax": 100.0, "fy_tax": 20.0, "ic_end": -50.0, "ic_start": -10.0,
           "why": {}}
    m = Q.metrics(inp, None, None, None)
    assert m["roic"] is None
    assert "invested capital" in m["why"]["roic"] and "tax rate" not in m["why"]["roic"]
