"""The house defaults the agent starts from match the book (R-192, decided C1 2026-11-28): the market grows revenue
about 5% and EPS 6-8%. Section 2 sets the company's growth against these, so a stale 12% EPS reference would make
every compounder look ordinary. The brief no longer tells the agent to override them by hand."""
import os

import context

REFS = os.path.join(os.path.dirname(__file__), "..", "references")


def test_market_growth_references_follow_the_book():
    assert (context.HOUSE["mkt_rev"], context.HOUSE["mkt_oi"], context.HOUSE["mkt_eps"]) == (0.05, 0.06, 0.07)


def test_brief_no_longer_overrides_the_house_inputs_by_hand():
    brief = open(os.path.join(REFS, "analyst_brief.md")).read()
    sec9 = brief.split("## 9.")[1].split("## 10.")[0]
    assert "R-192" in sec9
    assert "lags" not in sec9 and "except where" not in sec9
