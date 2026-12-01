"""The user's typed cells survive every refresh (house rule: the user owns yellow cells), keyed by ticker so a
re-sorted table cannot move a conviction onto another name; History is kept and a same-day rerun replaces its rows."""
import json
import os

import openpyxl

import keep


def make_book(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Book"
    ws.append(["title"]); ws.append([]); ws.append([])
    ws.append(["Ticker", "Status", "Conviction", "Notes"])
    ws.append(["LNG", "long", "B", "sized down for the print"])
    ws.append(["OLD", "long", "A", "left the book"])
    h = wb.create_sheet("History")
    h.append(["History"]); h.append([]); h.append([])
    h.append(["Date", "Ticker", "Status", "Call", "Price", "3-year IRR", "R/R", "Rung"])
    h.append(["2026-11-30", "LNG", "long", "Long", 50.0, 0.2, 2.1, "buy"])
    h.append(["2026-12-01", "LNG", "long", "Long", 51.0, 0.19, 2.0, "buy"])
    wb.save(path)


def test_reads_yellow_cells_by_ticker_and_history(tmp_path):
    p = tmp_path / "_book.xlsx"
    make_book(p)
    k = keep.read(str(p))
    assert k["user"] == {"LNG": {"conviction": "B", "notes": "sized down for the print"},
                         "OLD": {"conviction": "A", "notes": "left the book"}}
    assert [r["date"] for r in k["history"]] == ["2026-11-30", "2026-12-01"]


def test_no_workbook_keeps_nothing(tmp_path):
    assert keep.read(str(tmp_path / "none.xlsx")) == {"user": {}, "history": []}


def test_history_same_day_rows_are_replaced():
    old = [{"date": "2026-11-30", "ticker": "LNG"}, {"date": "2026-12-01", "ticker": "LNG"}]
    new = [{"date": "2026-12-01", "ticker": "LNG", "price": 52.0}]
    assert keep.history(old, new, "2026-12-01") == [old[0], new[0]]


def test_departed_names_are_archived_not_lost(tmp_path):
    a = tmp_path / "archive.json"
    keep.archive(str(a), {"LNG": {"conviction": "B", "notes": "x"}, "OLD": {"conviction": "A", "notes": "y"}},
                 ["LNG"], "2026-12-01")
    assert json.load(open(a)) == {"OLD": {"conviction": "A", "notes": "y", "left": "2026-12-01"}}
