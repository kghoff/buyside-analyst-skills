"""History only grows, the same snapshot replaces its own row, and a finished year is added from our own data the
first run after it ends: the decomposition and the regime history depend on these rows being right."""
import pytest

import history as h

AGG = {"as_of": "2027-01-01", "basis": "own, bottom-up (Yahoo)", "level": 7000.0, "ntm_eps": 420.0,
       "trailing_eps": 300.0, "div_yield": 0.012, "chg30": 0.01, "chg90": 0.03, "breadth": 0.1, "coverage": 0.99,
       "up": 200, "down": 150}
GSPC = {"dates": ["2026-12-30", "2026-12-31", "2027-01-01"], "close": [6990.0, 7010.0, 7000.0]}
TNX = {"dates": ["2026-12-31", "2027-01-01"], "close": [4.2, 4.25]}


def test_monthly_row_and_replace_same_date():
    old = [{"date": "2026-11-30", "ntm": 410.0}, {"date": "2027-01-01", "ntm": 1.0}]
    rows = h.merge_monthly(old, h.monthly_row(AGG, TNX))
    assert [r["date"] for r in rows] == ["2026-11-30", "2027-01-01"] and rows[-1]["ntm"] == 420.0
    assert rows[-1]["tnx"] == pytest.approx(0.0425)


def test_older_snapshot_stops():
    with pytest.raises(SystemExit, match="older than"):
        h.merge_monthly([{"date": "2027-02-01"}], h.monthly_row(AGG, TNX))


def test_finished_year_added_from_own_data():
    years = [{"year": 2025, "date": "2025-12-31", "price": 6845.5, "ntm": 308.27, "trailing": 246.47, "tnx": 0.045,
              "source": "FE: FactSet", "notes": {}}]
    monthly = [{"date": "2026-11-30", "ntm": 410.0, "trailing": 290.0}, {"date": "2027-01-01", "ntm": 420.0,
                                                                         "trailing": 300.0}]
    out, added = h.add_years(years, monthly, GSPC, TNX, as_of="2027-01-01")
    assert added == [2026]
    y = out[-1]
    assert (y["year"], y["date"], y["price"], y["ntm"], y["tnx"]) == (2026, "2026-12-31", 7010.0, 420.0, 0.042)
    assert "2027-01-01 snapshot" in y["notes"]["ntm"]


def test_finished_year_without_a_near_snapshot_stops():
    years = [{"year": 2025, "date": "2025-12-31"}]
    with pytest.raises(SystemExit, match="no snapshot within 45 days"):
        h.add_years(years, [{"date": "2026-06-30", "ntm": 1.0, "trailing": 1.0}], GSPC, TNX, as_of="2027-01-01")


def test_ytd_row():
    y = h.ytd_row(AGG, TNX)
    assert y["year"] == "2027 YTD" and y["date"] == "2027-01-01" and y["price"] == 7000.0
