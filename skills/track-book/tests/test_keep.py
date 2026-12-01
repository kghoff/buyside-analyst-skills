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
    assert keep.read(str(tmp_path / "none.xlsx")) == {"user": {}, "history": [], "renamed": []}


def test_history_same_day_rows_are_replaced():
    old = [{"date": "2026-11-30", "ticker": "LNG"}, {"date": "2026-12-01", "ticker": "LNG"}]
    new = [{"date": "2026-12-01", "ticker": "LNG", "price": 52.0}]
    assert keep.history(old, new, "2026-12-01") == [old[0], new[0]]


def test_departed_names_are_pending_not_archived_by_the_build(tmp_path):
    # the archive is written only after the workbook copy succeeds (copyover.py): a refused copy-over must not leave
    # an archive that says a name left when the workbook still holds its cells
    user, pend = keep.plan_archive({"LNG": {"conviction": "B", "notes": "x"}, "OLD": {"conviction": "A", "notes": "y"}},
                                   {"LNG"}, {}, "2026-12-01")
    assert pend == {"leaving": {"OLD": {"conviction": "A", "notes": "y", "left": "2026-12-01"}}, "restored": []}
    assert set(user) == {"LNG", "OLD"}


def test_an_archived_name_is_never_re_dated(tmp_path):
    _, pend = keep.plan_archive({"OLD": {"conviction": "A", "notes": "y"}}, set(),
                                {"OLD": {"conviction": "A", "notes": "y", "left": "2026-11-01"}}, "2026-12-01")
    assert pend["leaving"] == {}
    a = tmp_path / "archive.json"
    json.dump({"OLD": {"conviction": "A", "notes": "y", "left": "2026-11-01"}}, open(a, "w"))
    pp = tmp_path / "pending.json"
    json.dump({"leaving": {"OLD": {"conviction": "Z", "notes": "", "left": "2026-12-01"},
                           "NEW": {"conviction": "C", "notes": "", "left": "2026-12-01"}}, "restored": []}, open(pp, "w"))
    keep.apply_archive(str(pp), str(a))
    got = json.load(open(a))
    assert got["OLD"]["left"] == "2026-11-01" and got["NEW"]["left"] == "2026-12-01"


def test_a_returning_name_gets_its_archived_cells_back(tmp_path):
    user, pend = keep.plan_archive({}, {"OLD"}, {"OLD": {"conviction": "A", "notes": "y", "left": "2026-11-01"}},
                                   "2026-12-01")
    assert user == {"OLD": {"conviction": "A", "notes": "y"}} and pend == {"leaving": {}, "restored": ["OLD"]}
    # its own cells in the workbook win over the archive
    user, pend = keep.plan_archive({"OLD": {"conviction": "C", "notes": ""}}, {"OLD"},
                                   {"OLD": {"conviction": "A", "notes": "y", "left": "2026-11-01"}}, "2026-12-01")
    assert user["OLD"]["conviction"] == "C" and pend["restored"] == []
    # after the copy-over the restored name leaves the archive, so leaving again later archives its newer cells
    a, pp = tmp_path / "archive.json", tmp_path / "pending.json"
    json.dump({"OLD": {"conviction": "A", "notes": "y", "left": "2026-11-01"}}, open(a, "w"))
    json.dump({"leaving": {}, "restored": ["OLD"]}, open(pp, "w"))
    assert keep.apply_archive(str(pp), str(a)) == {}


def test_a_corrupt_archive_stops_with_the_file_named(tmp_path):
    a = tmp_path / "archive.json"
    a.write_text("{oops")
    with pytest.raises(SystemExit, match=r"track-book: _book/archive.json is not valid JSON: "):
        keep.load_archive(str(a))

# --- the header is found by its text, not by its row: a user's edit above or beside it must not lose their cells ---

import datetime as dt  # noqa: E402

import pytest  # noqa: E402

import layout  # noqa: E402


def _book(path, pre_rows=3, head=("Ticker", "Status", "Conviction", "Notes"), rows=(("LNG", "long", "B", "mine"),),
          hist_pre=3, hist=(("2026-11-30", "LNG", "long", "Long", 50.0, 0.2, 2.1, "buy"),)):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Book"
    for i in range(pre_rows):
        ws.append(["Book: longs and shorts" if i == 0 else None])
    ws.append(list(head))
    for r in rows:
        ws.append(list(r))
    h = wb.create_sheet("History")
    for i in range(hist_pre):
        h.append(["History" if i == 0 else None])
    h.append(["Date", "Ticker", "Status", "Call", "Price", "3-year IRR", "R/R", "Rung"])
    for r in hist:
        h.append(list(r))
    wb.save(path)
    return str(path)


def test_a_row_inserted_above_the_header_keeps_every_cell(tmp_path):
    # before: the header was assumed in row 4; one inserted row lost every conviction and turned History into "None"
    k = keep.read(_book(tmp_path / "b.xlsx", pre_rows=4, hist_pre=5))
    assert k["user"] == {"LNG": {"conviction": "B", "notes": "mine"}}
    assert k["history"] == [{"date": "2026-11-30", "ticker": "LNG", "status": "long", "call": "Long", "price": 50.0,
                             "irr": 0.2, "rr": 2.1, "rung": "buy"}]


def test_a_column_inserted_before_conviction_is_matched_by_header_text(tmp_path):
    p = _book(tmp_path / "b.xlsx", head=("Ticker", "Status", "My column", "Conviction", "Notes"),
              rows=(("LNG", "long", "x", "A", "n"),))
    assert keep.read(p)["user"] == {"LNG": {"conviction": "A", "notes": "n"}}


def test_a_tab_of_ours_with_no_header_stops_the_build(tmp_path):
    # rebuilding over it would drop the user's cells without a word
    p = _book(tmp_path / "b.xlsx", head=("Symbol", "Status", "Conviction", "Notes"))
    with pytest.raises(SystemExit, match=r"track-book: the Book tab has no header row with 'Ticker'"):
        keep.read(p)


def test_an_empty_tab_of_ours_keeps_nothing_without_stopping(tmp_path):
    wb = openpyxl.Workbook()
    wb.active.title = "Book"
    wb.save(tmp_path / "b.xlsx")
    assert keep.read(str(tmp_path / "b.xlsx"))["user"] == {}


def test_rows_with_an_empty_ticker_or_date_are_skipped(tmp_path):
    p = _book(tmp_path / "b.xlsx", rows=(("LNG", "long", "B", "m"), (None, None, "A", "orphan")),
              hist=(("2026-11-30", "LNG", "long", "Long", 50.0, 0.2, 2.1, "buy"), (None, "LNG", "long", "Long", 1, 1, 1, ""),
                    ("2026-11-29", None, "long", "Long", 1, 1, 1, "")))
    k = keep.read(p)
    assert list(k["user"]) == ["LNG"] and [r["date"] for r in k["history"]] == ["2026-11-30"]


def test_a_zero_and_a_formula_are_the_users_values(tmp_path):
    # 0 is a value, not "nothing"; a formula is kept as the user wrote it (written back as a formula)
    p = _book(tmp_path / "b.xlsx", rows=(("LNG", "long", 0, None), ("SHT", "short", '=IF(1,"B","C")', 0)))
    assert keep.read(p)["user"] == {"LNG": {"conviction": 0, "notes": ""},
                                    "SHT": {"conviction": '=IF(1,"B","C")', "notes": 0}}


def test_a_history_date_typed_as_a_real_date_is_read_as_iso(tmp_path):
    p = _book(tmp_path / "b.xlsx", hist=((dt.datetime(2026, 11, 29), "LNG", "long", "Long", 50.0, 0.2, 2.1, "buy"),))
    assert keep.read(p)["history"][0]["date"] == "2026-11-29"


def test_history_is_written_in_date_then_ticker_order():
    old = [{"date": "2026-11-30", "ticker": "ZZZ"}, {"date": "2026-11-29", "ticker": "LNG"},
           {"date": "2026-11-30", "ticker": "AAA"}]
    got = keep.history(old, [{"date": "2026-12-01", "ticker": "LNG"}], "2026-12-01")
    assert [(r["date"], r["ticker"]) for r in got] == [("2026-11-29", "LNG"), ("2026-11-30", "AAA"),
                                                       ("2026-11-30", "ZZZ"), ("2026-12-01", "LNG")]


def test_a_renamed_book_tab_is_reported(tmp_path):
    # the user renamed Book to "Book old": its cells are not carried (we only read our own tab names); say so
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Book old"
    ws.append(["t"]); ws.append([]); ws.append([])
    ws.append(layout.HEADERS)
    ws.append(["LNG"])
    wb.create_sheet("Scratch").append(["Ticker", "Mine"])                   # a Ticker column alone is not ours
    wb.save(tmp_path / "b.xlsx")
    k = keep.read(str(tmp_path / "b.xlsx"))
    assert k["renamed"] == ["Book old"] and k["user"] == {}
