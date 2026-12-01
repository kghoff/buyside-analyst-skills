"""A fill said in plain words must land in the trade log exactly, or be refused: a wrong fill corrupts the average
cost and every later post-mortem. Status stays the user's: opening follows the side (P-1), closing is asked."""
import os

import pytest

import pages
import trade
from conftest import TODAY


def test_relative_dates():
    assert trade.day("today", TODAY) == "2026-12-01" and trade.day("yesterday", TODAY) == "2026-11-30"
    assert trade.day("2026-11-15", TODAY) == "2026-11-15"
    with pytest.raises(ValueError):
        trade.day("last week", TODAY)
    with pytest.raises(ValueError):
        trade.day("2026-12-05", TODAY)                       # a fill cannot be in the future


def test_fill_on_a_watch_name_opens_long_and_says_so(rd):
    r = trade.log(rd, "WAT", "today", "buy", "1000", "64.10", TODAY)
    assert r["status"] == "long" and "opening from zero" in r["note"] and r["held"] == 1000
    assert r["in_book"] is True and r["nets_to_zero"] is False
    assert pages.read_position(os.path.join(rd, "WAT", "Brain"))["trades"][0]["price_text"] == "64.10"


def test_no_brain_creates_a_skeleton_and_says_it_is_not_in_the_book(rd):
    r = trade.log(rd, "NEW", "today", "buy", "10", "5.00", TODAY)
    assert r["created_brain"] is True and r["in_book"] is False
    assert os.path.isfile(os.path.join(rd, "NEW", "Brain", "plate.md"))


def test_selling_to_zero_asks_to_close(rd):
    r = trade.log(rd, "LNG", "today", "sell", "200", "55.00", TODAY)
    assert r["nets_to_zero"] is True and r["status"] == "long"           # not closed until the user says so


def test_vague_or_impossible_fills_are_refused(rd):
    with pytest.raises(ValueError):
        trade.log(rd, "LNG", "today", "sell", "half", "55.00", TODAY)
    with pytest.raises(ValueError):
        trade.log(rd, "LNG", "today", "sell", "500", "55.00", TODAY)      # more than held (N8's check)
    with pytest.raises(ValueError):
        trade.log(rd, "LNG", "today", "sold", "10", "55.00", TODAY)
