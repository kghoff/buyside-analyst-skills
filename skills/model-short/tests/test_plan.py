# skills/model-short/tests/test_plan.py
"""plan.py enforces chapter 12's discipline on the agent: every row answered with a reason, judgment ticks anchored
to a line, code's ticks overridden only with a real reason, a verdict that differs from the rule explained."""
import copy
import json
import os

import pytest

import plan as P


@pytest.fixture(scope="module")
def ctx(work_base):
    return json.load(open(os.path.join(work_base, "context.json")))


@pytest.fixture
def good(work_base):
    return json.load(open(os.path.join(work_base, "short_plan.json")))


def test_example_plan_passes(good, ctx):
    assert P.check(good, ctx) == []


def test_every_row_needs_a_tick_and_a_reason(good, ctx):
    del good["ticks"]["hope"]
    good["ticks"]["miss"]["reason"] = "short"
    p = P.check(good, ctx)
    assert any("ticks.hope: missing" in x for x in p) and any("ticks.miss" in x and "reason" in x for x in p)


def test_judgment_tick_needs_a_line_anchor_with_a_quote(good, ctx):
    g = copy.deepcopy(good)
    g["ticks"]["pricing"].pop("anchor")
    assert any("ticks.pricing" in x and "anchor" in x for x in P.check(g, ctx))
    g = copy.deepcopy(good)
    g["ticks"]["pricing"].pop("quote")
    assert any("ticks.pricing" in x and "quote" in x for x in P.check(g, ctx))


def test_overriding_code_needs_twelve_words(good, ctx):
    good["ticks"]["capex"] = {"tick": "no", "reason": "Capex is growth capex, not maintenance."}
    assert any("ticks.capex" in x and "code says yes" in x for x in P.check(good, ctx))


def test_inputs_types_buckets_and_verdict(good, ctx):
    g = copy.deepcopy(good)
    del g["inputs"]["dream_pe"]
    g["type"]["value"] = "Momentum crash"
    g["inputs"]["reward_pe"].pop("anchor_value")
    p = P.check(g, ctx)
    assert any("inputs.dream_pe: missing" in x for x in p)
    assert any("type" in x and "Momentum crash" in x for x in p)
    assert any("inputs.reward_pe" in x and "anchor_value" in x for x in p)


def test_verdict_against_the_rule(good, ctx):
    g = copy.deepcopy(good)
    g["verdict"] = {"value": "Alpha short", "reason": "Feels right."}
    assert any("rule says Filler short" in x for x in P.check(g, ctx))
    g["verdict"]["reason"] = ("A dated guide cut is coming at the analyst day next month, which the catalyst field "
                              "missed, so this is an alpha short not a filler.")
    assert P.check(g, ctx) == []


def test_judgment_tick_on_a_cell_needs_the_value_printed_there(good, ctx):
    """A ✓ anchored to a cell with no anchor_value would never be checked by anchors.py."""
    g = copy.deepcopy(good)
    g["ticks"]["pricing"] = {"tick": "yes", "anchor": "Multiples!$B$7",
                             "reason": "The trailing P/E of thirty shows the price already assumes pricing holds."}
    assert any("ticks.pricing" in x and "anchor_value" in x for x in P.check(g, ctx))
    g["ticks"]["pricing"]["anchor_value"] = 30.0
    assert P.check(g, ctx) == []


def test_a_catalyst_called_soon_rests_on_a_quoted_line(good, ctx):
    """'Soon' moves the verdict to alpha short, so it needs a dated line in the documents, not a judgment."""
    g = copy.deepcopy(good)
    g["catalyst"].update(soon=True, anchor="judgment")
    assert any("catalyst" in x and "file.md:line" in x for x in P.check(g, ctx))
    g["catalyst"]["anchor"] = "Filings/test_10q.md:5"
    assert any("catalyst" in x and "quote" in x for x in P.check(g, ctx))
    g["catalyst"]["quote"] = "Price reductions of 3%"
    assert P.check(g, ctx) == []


def test_code_ticks_are_judged_at_the_plans_own_hurdle(good, ctx):
    """build.py ticks vs_algo at the plan's market-return line, so plan.py must too. On a rich P/E (price 80, about
    23x against the 17x a 4% grower earns) the 8% line ticks the row; at a 4% line the roll-forward IRR (5%) beats it,
    code's tick turns ✗, and only the old ✓ needs an override reason."""
    ctx = copy.deepcopy(ctx)
    ctx["price"]["value"] = 80.0
    g = copy.deepcopy(good)
    g["ticks"]["vs_algo"] = {"tick": "yes", "reason": "The roll-forward return sits below the market return line."}
    assert not any("ticks.vs_algo" in x for x in P.check(g, ctx))
    g["inputs"]["hurdle"]["value"] = 0.04
    assert any("ticks.vs_algo" in x and "code says no" in x for x in P.check(g, ctx))
    g["ticks"]["vs_algo"] = {"tick": "no", "reason": "The roll-forward return now clears the lower market line."}
    assert not any("ticks.vs_algo" in x for x in P.check(g, ctx))


def test_neighborhood_is_optional_but_must_be_a_known_word(good, ctx):
    """R-056: no group data yet, so a missing neighborhood is "unknown"; a value outside the four words would never
    match the tab's "confirmed" test, and a claimed neighborhood needs a reason."""
    assert "neighborhood" not in good and P.check(good, ctx) == []
    g = copy.deepcopy(good)
    g["neighborhood"] = {"value": "hot", "reason": "The group has been strong for months now in every way."}
    assert any("neighborhood" in x and "hot" in x for x in P.check(g, ctx))
    g["neighborhood"] = {"value": "confirmed", "reason": "Rising."}
    assert any("neighborhood" in x and "reason" in x for x in P.check(g, ctx))


def test_a_confirmed_neighborhood_moves_the_rules_verdict(good, ctx):
    g = copy.deepcopy(good)
    g["neighborhood"] = {"value": "confirmed", "reason": "Group revisions and momentum are both rising per the street report."}
    g["verdict"] = {"value": "Filler short", "reason": "The rule's call."}
    assert any("rule says Watchlist" in x for x in P.check(g, ctx))


def test_with_a_momentum_tab_the_plan_may_not_retype_the_neighborhood(good, ctx):
    """R-056: when the Momentum tab exists the neighborhood is data, not the agent's call. A different value in the
    plan is refused (the agent argues in the reason instead); the same value, or none, is fine, and the rule's verdict
    uses the tab's value."""
    c = copy.deepcopy(ctx)
    c["momentum"] = {"short": "confirmed", "quadrant": "confirmed", "label": "in favor · revisions improving",
                     "level": "sub industry", "as_of": "2026-11-29", "ref": "'Momentum'!$B$10", "source": "Momentum tab"}
    g = copy.deepcopy(good)
    g["verdict"] = {"value": "Watchlist", "reason": "The rule's call."}
    assert P.check(g, c) == []                                  # no neighborhood: the tab's, so Watchlist is the rule
    g["neighborhood"] = {"value": "rolling over", "reason": "The group's revisions turned down in the street research."}
    p = P.check(g, c)
    assert any("comes from the Momentum tab" in x and "reason" in x for x in p)
    g["neighborhood"] = {"value": "confirmed", "reason": "Agree with the tab; the peers' calls sound strong as well."}
    assert P.check(g, c) == []
