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
    assert i["src"]["revenue"] == ("derived, not printed: the prior fiscal year's total + this year's year-to-date "
                                   "− last year's same year-to-date, to 2026-09-30 (SEC XBRL revenues, tag Revenues)")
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
    assert m["roic"] is None and "no FY2024 balance sheet in the SEC data" in m["why"]["roic"]


def test_rank_counts_the_subject_and_included_peers_with_numbers_in_the_better_direction():
    vals = {"S": 0.20, "A": 0.30, "B": 0.10, "C": None, "D": 0.25}
    inc = lambda t: t != "D"                                  # D left out by the user's toggle
    assert Q.rank(vals, "S", inc, +1) == "2 of 3"            # A beats S; B below; C has no number
    assert Q.rank(vals, "S", inc, -1) == "2 of 3"            # lower is better: B beats S
    assert Q.rank({**vals, "S": None}, "S", inc, +1) is None


def test_a_failed_yahoo_fetch_says_so_rather_than_blaming_the_denominator():
    m = Q.metrics(Q.inputs(X), price=None, mcap=None, ev=None)
    assert m["pe_gaap"] is None and m["why"]["pe_gaap"] == "n/a: Yahoo gave no price for it"
    assert m["gm"] == pytest.approx(0.6)


def test_roic_nm_reason_names_negative_invested_capital_not_the_tax_rate():
    # Why it matters: a reader told "tax rate 20% is outside 0-50%" would hunt for a tax problem that is not there.
    inp = {"fy": 2025, "fy_oi": 100.0, "fy_pretax": 100.0, "fy_tax": 20.0, "ic_end": -50.0, "ic_start": -10.0,
           "why": {}}
    m = Q.metrics(inp, None, None, None)
    assert m["roic"] is None
    assert "invested capital" in m["why"]["roic"] and "tax rate" not in m["why"]["roic"]


def test_roic_needs_income_only_for_the_last_year_and_balances_for_the_last_two():
    # Why it matters: the start-year income statement is not used, so its absence must not blank ROIC.
    x = copy.deepcopy(X)
    del x["annual"]["income"]["2024"]
    assert Q.metrics(Q.inputs(x), 50.0, 3000.0, 3200.0)["roic"] == pytest.approx(
        Q.metrics(Q.inputs(X), 50.0, 3000.0, 3200.0)["roic"])
    x = copy.deepcopy(X)
    del x["annual"]["balance"]["2024"]
    m = Q.metrics(Q.inputs(x), 50.0, 3000.0, 3200.0)
    assert m["roic"] is None and "no FY2024 balance sheet" in m["why"]["roic"]


def test_the_latest_year_without_income_is_not_silently_replaced_by_an_older_one():
    x = copy.deepcopy(X)
    del x["annual"]["income"]["2025"]
    i = Q.inputs(x)
    assert i["fy"] == 2024 and i["fy_oi"] is not None                 # latest year with BOTH statements
    x["annual"]["income"] = {}
    assert "no fiscal-year income statement with a balance sheet" in Q.metrics(Q.inputs(x), 50., 3000., 3200.)["why"]["roic"]


def test_missing_enterprise_value_is_blamed_on_enterprise_value_not_price():
    m = Q.metrics(Q.inputs(X), 50.0, 3000.0, None)
    assert m["why"]["ev_gp"] == "n/a: Yahoo gave no enterprise value for it"
    assert m["pe_gaap"] is not None and m["fcf_yield"] is not None


def test_nan_from_yahoo_is_treated_as_missing():
    m = Q.metrics(Q.inputs(X), float("nan"), float("nan"), float("nan"))
    assert m["pe_gaap"] is None and m["why"]["pe_gaap"] == "n/a: Yahoo gave no price for it"
    assert m["why"]["fcf_yield"] == "n/a: Yahoo gave no market cap for it"


def test_src_note_signs_follow_the_formula_not_the_value():
    x = copy.deepcopy(X)
    x["annual"]["balance"]["2025"]["accounts_payable"] = -5      # a negative payable is still subtracted
    i = Q.inputs(x)
    assert "− accounts_payable" in i["src"]["ic_end"]
    assert ("accounts_payable", 5) in i["ic_end_parts"]


def test_nm_reasons_name_the_denominator():
    x = copy.deepcopy(X)
    x["ttm"]["income"]["gross_profit"] = -1
    x["ttm"]["income"]["diluted_earnings_per_share"] = -1
    x["ttm"]["income"]["net_income_loss"] = -1
    w = Q.metrics(Q.inputs(x), 50.0, 3000.0, 3200.0)["why"]
    assert w["ev_gp"] == "NM: TTM gross profit is not positive"
    assert w["pe_gaap"] == "NM: TTM diluted EPS is not positive"
    assert w["fcf_conv"] == "NM: TTM net income is not positive"
    assert Q.metrics(Q.inputs(X), 50.0, -1.0, 3200.0)["why"]["fcf_yield"] == "NM: market cap is not positive"
    x = copy.deepcopy(X)
    x["ttm"]["income"]["revenues"] = 0
    assert Q.metrics(Q.inputs(x), 50.0, 3000.0, 3200.0)["why"]["sbc_pct"] == "NM: TTM revenue is not positive"


def test_ties_share_a_rank():
    assert Q.rank({"S": 0.2, "A": 0.2, "B": 0.1}, "S", lambda t: True, +1) == "1 of 3"


def test_tax_rate_of_exactly_0_and_50_percent_is_allowed():
    for tax in (0, 100):
        x = copy.deepcopy(X)
        x["annual"]["income"]["2025"]["income_tax"] = tax
        assert Q.metrics(Q.inputs(x), 50.0, 3000.0, 3200.0)["roic"] is not None


def test_ttm_inputs_are_derived_not_printed_and_say_how():
    """House rule: blue = printed in a source. The SEC tool builds a TTM as prior FY + YTD − prior YTD (no filing
    prints it), and diluted EPS as its own net income ÷ diluted average shares, so those inputs are derived."""
    i = Q.inputs(X)
    assert set(i["derived"]) == {"revenue", "gross_profit", "operating_income", "net_income", "eps", "ocf", "capex",
                                 "sbc"}
    assert all(i["src"][n].startswith("derived, not printed: ") for n in i["derived"])
    assert "net income ÷ diluted average shares" in i["src"]["eps"]
    assert not {"fy_oi", "fy_pretax", "fy_tax", "ic_end", "ic_start"} & set(i["derived"])   # printed 10-K figures


def test_a_ttm_at_the_fiscal_year_end_is_the_printed_10k_figure_but_eps_stays_derived():
    """At a fiscal year end (ttm.quarter "FY FY<year>") the tool takes the 10-K's annual value as printed; only its
    EPS is still its own division."""
    x = copy.deepcopy(X)
    x["ttm"]["quarter"] = "FY FY2025"
    i = Q.inputs(x)
    assert set(i["derived"]) == {"eps"}
    assert i["src"]["revenue"].startswith("SEC XBRL 10-K") and "Revenues" in i["src"]["revenue"]


def test_a_field_the_tool_derives_carries_its_formula():
    x = copy.deepcopy(X)
    x["ttm"]["quarter"] = "FY FY2025"
    x["ttm"]["provenance"]["income"]["gross_profit"] = {"tag": None, "derived": True,
                                                        "formula": "revenues - cost_of_revenue"}
    i = Q.inputs(x)
    assert "gross_profit" in i["derived"] and "revenues - cost_of_revenue" in i["src"]["gross_profit"]


# ---- 2026-11-29: SFM's SEC ROIC was 10.9% against MOD's 16.8% (both house definition, FY2025). The SEC tool adds the
# operating-lease ROU assets into property_plant_equipment (Morningstar's Net PPE; edgarFinancials.js), so adding
# operating_lease_rou_asset again counted them twice; and accrued salaries were missing from the liabilities.
SFM25 = {"cash": 257282000, "accounts_receivable": 65221000, "inventory": 427095000, "prepaid_expenses": 60306000,
         "property_plant_equipment": 2738088000, "operating_lease_rou_asset": 1652732000, "goodwill": 381750000,
         "intangible_assets": 208215000, "accounts_payable": 291033000, "accrued_liabilities": 304419000,
         "employee_related_liabilities": 96017000, "operating_lease_liability_current": 177263000}
SFM24 = {"cash": 265159000, "accounts_receivable": 30901000, "inventory": 343329000, "prepaid_expenses": 36131000,
         "property_plant_equipment": 2362092000, "operating_lease_rou_asset": 1466903000, "goodwill": 381750000,
         "intangible_assets": 208094000, "accounts_payable": 213414000, "accrued_liabilities": 216842000,
         "employee_related_liabilities": 97991000, "operating_lease_liability_current": 150400000}


def sfm():
    x = copy.deepcopy(X)
    x["annual"]["balance"] = {"2024": dict(SFM24), "2025": dict(SFM25)}
    x["annual"]["income"] = {"2024": {"operating_income_loss": 504497000, "income_before_tax": 500000000,
                                      "income_tax": 124430000},
                             "2025": {"operating_income_loss": 686158000, "income_before_tax": 688784000,
                                      "income_tax": 165114000}}
    return x


def test_sfm_reproduces_mods_house_invested_capital_to_the_dollar():
    i = Q.inputs(sfm())
    assert i["ic_end"] == 3269225000 and i["ic_start"] == 2948809000          # MOD rows 390, FY2025 / FY2024
    assert dict(i["ic_end_parts"])["property_plant_equipment"] == 1085356000   # the 10-K's "Property and equipment, net"
    assert dict(i["ic_end_parts"])["employee_related_liabilities"] == -96017000
    m = Q.metrics(i, 50.0, 3000.0, 3200.0)
    assert m["roic"] == pytest.approx(0.167793710925961, rel=1e-9)            # MOD row 398, FY2025


def test_ppe_is_taken_as_printed_when_the_tool_had_no_lease_assets_to_add():
    x = sfm()
    for b in x["annual"]["balance"].values():
        del b["operating_lease_rou_asset"]
    assert dict(Q.inputs(x)["ic_end_parts"])["property_plant_equipment"] == 2738088000


def test_employee_liabilities_are_not_subtracted_twice_when_accrued_liabilities_is_that_same_line():
    """accrued_liabilities falls back to EmployeeRelatedLiabilitiesCurrent when a company prints no other accruals:
    then both fields hold the same fact, and it is subtracted once."""
    x = sfm()
    x["annual"]["balance"]["2025"]["accrued_liabilities"] = 96017000
    x["provenance"] = {"balance": {"2025": {"accrued_liabilities": {"tag": "EmployeeRelatedLiabilitiesCurrent"}}}}
    parts = dict(Q.inputs(x)["ic_end_parts"])
    assert parts["accrued_liabilities"] == -96017000 and "employee_related_liabilities" not in parts
