"""The PDF's one chart must exist and show the trades and levels the user will look for; a missing chart is said,
never a crash."""
import os

import chart

EV = {"ticker": "T", "period": {"start": "2027-01-08", "end": "2027-01-22"},
      "trades": [{"date": "2027-01-08", "side": "buy", "shares": 100, "price": 100.0},
                 {"date": "2027-01-22", "side": "sell", "shares": 100, "price": 99.75}],
      "versions": [{"date": "2027-01-05", "buy": 90.0, "no_brainer": 80.0, "trim": 130.0}],
      "decisions": [{"id": "t1", "version": 1}],
      "idio_days": [{"date": "2027-01-19", "sigmas": -2.8}]}
ROWS = [{"as_of": "2027-01-15", "price": "105", "ret_since": "0.05", "rel_spx_since": "0.05",
         "rel_group_since": "0.03"},
        {"as_of": "2027-01-22", "price": "99.75", "ret_since": "-0.05", "rel_spx_since": "-0.04",
         "rel_group_since": "-0.02"}]


def test_chart_is_written_with_every_trade_level_and_idio_day(tmp_path):
    out = chart.draw(EV, ROWS, str(tmp_path / "c.png"))
    assert out["png"] and os.path.getsize(out["png"]) > 1000 and out["series"] == 3
    assert out["trades"] == 2 and out["levels"] == 3 and out["idio_days"] == 1


def test_the_series_compound_from_the_rows():
    """The lines must be the monitor's own moves compounded: the stock ends where the rows say it does."""
    s, g, m = chart._series(ROWS)
    assert round(s[-1], 6) == round(100 * 1.05 * 0.95, 6)
    assert round(m[1], 6) == 100.0                      # stock +5% and +5% relative to the S&P: the S&P was flat


def test_no_rows_means_no_chart_and_a_reason(tmp_path):
    out = chart.draw(EV, [], str(tmp_path / "c.png"))
    assert out["png"] is None and "no monitor rows" in out["why"]
