"""The valuation agent judges superior or inferior against today's market as well as the book's 16x (spec 7); a
missing, unreadable or old reading is said, never silently skipped, and never stops the run."""
import datetime as dt
import json

import context

NOW = {"date": "2026-11-30", "pe_ntm": 22.3, "percentile": 0.93, "implied_wacc": 0.061, "erp": 0.019,
       "regime": "euphoria", "pe_read": "euphoria", "erp_read": "euphoria", "tnx": 0.042, "chg30": 0.01,
       "chg90": 0.03, "breadth": 0.1, "basis": "own, bottom-up (Yahoo)"}


def put(tmp_path, now):
    d = tmp_path / "_market"
    d.mkdir()
    (d / "market_now.json").write_text(json.dumps(now) if isinstance(now, dict) else now)
    return str(tmp_path)


def test_reading_and_lines(tmp_path):
    m = context.market_now(put(tmp_path, NOW), today=dt.date(2026, 12, 5))
    lines = "\n".join(context.market_lines(m))
    assert "## The market today" in lines and "22.3x" in lines and "euphoria" in lines and "R-192" in lines
    assert "93% of the history" in lines and "6.1%" in lines and "1.9%" in lines


def test_missing_and_stale_are_said(tmp_path):
    assert "run /market-model" in context.market_now(str(tmp_path))["error"]
    m = context.market_now(put(tmp_path, NOW), today=dt.date(2027, 2, 1))
    assert "63 days old" in m["error"]
    lines = "\n".join(context.market_lines(m))
    assert "not available" in lines and "16x" in lines and "22.3x" not in lines


def test_unreadable_is_said(tmp_path):
    m = context.market_now(put(tmp_path, "{not json"), today=dt.date(2026, 12, 5))
    assert "not readable" in m["error"]


def test_a_missing_number_reads_na(tmp_path):
    m = context.market_now(put(tmp_path, {**NOW, "chg30": None}), today=dt.date(2026, 12, 5))
    assert "n/a / 3.0%" in "\n".join(context.market_lines(m))
