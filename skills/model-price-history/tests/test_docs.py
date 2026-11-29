"""The industry factor is a house choice, and the user must hear it as one: the narrowest liquid sub-industry ETF
(cleanest idio), not the industry-group "trade wind" the book's neighborhood view uses (that belongs to a future
neighborhood skill). Decided 2026-11-28 (D-C)."""
import os

SK = os.path.join(os.path.dirname(__file__), "..")


def test_sub_industry_etf_is_labelled_a_house_choice():
    for name in ("SKILL.md", "NOTES.md"):
        text = open(os.path.join(SK, name)).read()
        assert "house choice" in text and "industry group" in text and "neighborhood" in text, name
