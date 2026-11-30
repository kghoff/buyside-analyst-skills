"""The four tabs: the blocks read in the book's order of preference, a turned group stands out, the user's notes
land on their own group's row, and the Tracker builds one dated column per snapshot. Temp files only."""
import re
import shutil

import openpyxl
from conftest import NAMES

import book
import layout
import screen
from tabkit import W
from xlsx import colnum

NEXT = "2026-12-31"


def cell(w, ref):
    m = re.match(r"([A-Z]+)(\d+)$", ref)
    c = w.sh.cells.get((int(m.group(2)), colnum(m.group(1))))
    return c[1] if c else None


def col_a(w):
    return [v for (r, c), (_, v, _) in sorted(w.sh.cells.items()) if c == 1]


def screened(universe, tracker=None):
    snap, codes = universe
    codes = {t: c for t, c in codes.items() if t != "ALPC"}
    folded = {"ALPA": ["ALPC"]}
    out = {}
    for lv in screen.LEVELS:
        rows, thin = screen.table(snap, codes, lv, folded=folded, names=NAMES)
        screen.composite(rows)
        screen.turned(rows, tracker or {}, snap["as_of"])
        out[lv] = (rows, thin)
    return snap, folded, out


def tabs(path, universe, state, as_of=None):
    snap, folded, out = screened(universe, state["tracker"])
    snap = {**snap, "as_of": as_of or snap["as_of"]}
    st = book.styles(path)
    T = {n: W(st) for n in book.TABS}
    layout.lay_screen(T["Screen"], *out["sub_industry"], state, snap)
    layout.lay_groups(T["Industry Groups"], *out["industry_group"], state, snap)
    rows = out["sub_industry"][0] + out["industry_group"][0]
    layout.lay_leaders(T["Leaders & Laggards"], screen.leaders(snap, out["sub_industry"][0], folded), snap)
    thin = out["sub_industry"][1] + out["industry_group"][1]
    tracker = layout.lay_tracker(T["Tracker"], state, rows + thin, snap["as_of"])
    return T, tracker


def test_block_headers_in_the_books_order(tmp_path, universe):
    # Confirmed first, then Early, Peak on peak, Off menu, Unknown; the thin group under its own heading at the bottom
    snap, _, out = screened(universe)
    P = str(tmp_path / "_momentum.xlsx")
    book.create(P)
    w = W(book.styles(P))
    at = layout.lay_screen(w, *out["sub_industry"], {"notes": {}}, snap)
    heads = [v for v in col_a(w) if isinstance(v, str) and re.match(r"^[A-Z ]+(\(\d+\)|\(under)", v)]
    assert [h.split(" (")[0] for h in heads] == ["CONFIRMED", "EARLY", "PEAK ON PEAK", "OFF MENU", "UNKNOWN", "TOO THIN"]
    assert at["10101010"] < at["20101010"] < at["10101020"] < at["20101020"] < at["20101030"]
    assert cell(w, f"P{at['20101030']}") == "too thin" and cell(w, f"E{at['20101030']}") is None   # unranked
    assert cell(w, "A3").startswith("Survivorship") and "composite = mean percentile rank" in cell(w, "A4")
    r = at["10101010"]
    assert cell(w, f"D{r}") == "3 / 3" and cell(w, f"P{r}") == "confirmed" and w.notes[f"G{r}"].startswith(
        "universe snapshot 2026-11-27 (S&P 1500)")


def test_turned_group_flagged_and_notes_on_its_row(tmp_path, universe):
    # a group that changed quadrant since the last snapshot is bold and says so; a note lands on its own code's row
    snap, _, out = screened(universe, {"dates": ["2026-10-30"], "quadrant": {"20101010": {"2026-10-30": "off menu"}}})
    P = str(tmp_path / "_momentum.xlsx")
    book.create(P)
    w = W(book.styles(P))
    at = layout.lay_screen(w, *out["sub_industry"], {"notes": {"20101020": "short ideas here"}}, snap)
    r = at["20101010"]
    assert cell(w, f"S{r}") == "turned" and cell(w, f"R{r}") == "off menu (2026-10-30)"   # the snapshot it came from
    st = w.sh.cells[(r, 2)][2]
    assert w.key[st][2] is True                                       # bold
    assert cell(w, f"S{at['10101010']}") == ""
    assert cell(w, f"T{at['20101020']}") == "short ideas here" and cell(w, f"T{at['10101010']}") == ""
    assert w.inputs["notes:20101020"] == f"T{at['20101020']}"


def test_rerun_keeps_notes_and_tracker_gains_a_dated_column(tmp_path, universe):
    # the whole loop through the workbook: first run, the user types a note, a rerun on the same snapshot replaces
    # its Tracker column, the next month's snapshot adds one; quadrant columns first, then P/E, each oldest first
    P = str(tmp_path / "_momentum.xlsx")
    book.create(P)
    out = str(tmp_path / "out.xlsx")
    T, _ = tabs(P, universe, book.read_state(P))
    book.write(P, out, T)
    shutil.copy(out, P)
    wb = openpyxl.load_workbook(P)
    ws = wb["Screen"]
    row = next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 1).value == "20101020")
    ws.cell(row, 20).value = "short ideas here"
    wb.save(P)

    for as_of in (None, NEXT):                                       # same snapshot, then a new one
        state = book.read_state(P)
        assert state["notes"] == {"20101020": "short ideas here"}
        T, tracker = tabs(P, universe, state, as_of)
        book.write(P, out, T)
        shutil.copy(out, P)
    state = book.read_state(P)
    assert state["notes"] == {"20101020": "short ideas here"}
    assert state["tracker"]["dates"] == ["2026-11-27", NEXT]
    assert state["tracker"]["quadrant"]["10101010"] == {"2026-11-27": "confirmed", NEXT: "confirmed"}
    assert state["tracker"]["quadrant"]["20101030"][NEXT] == "too thin"
    hdr = [c.value for c in next(openpyxl.load_workbook(P)["Tracker"].iter_rows(min_row=3, max_row=3))]
    assert hdr == ["Code", "Name", "Level", "Notes", "Quadrant 2026-11-27", f"Quadrant {NEXT}", "Fwd P/E 2026-11-27",
                   f"Fwd P/E {NEXT}"]
    assert tracker["levels"]["1010"] == "industry group"


def test_tracker_carries_the_note_of_a_group_no_longer_listed(tmp_path, universe):
    # a group that leaves the screen keeps its note, on the Tracker, where read_state finds it again
    P = str(tmp_path / "_momentum.xlsx")
    book.create(P)
    state = {"notes": {"45102010": "old idea"}, "tracker": {"dates": ["2026-10-30"],
                                                           "quadrant": {"45102010": {"2026-10-30": "early"}},
                                                           "pe": {}, "names": {"45102010": "Gone"},
                                                           "levels": {"45102010": "sub-industry"}}}
    T, tracker = tabs(P, universe, state)
    out = str(tmp_path / "out.xlsx")
    book.write(P, out, T)
    assert book.read_state(out)["notes"] == {"45102010": "old idea"}
    r = tracker["rows"]["45102010"]
    assert cell(T["Tracker"], f"D{r}") == "old idea" and cell(T["Tracker"], f"D{tracker['rows']['10101010']}") is None
