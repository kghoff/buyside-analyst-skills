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
from xlsx import colname, colnum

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
    assert cell(w, f"D{r}") == "3 / 3" and w.expected[f"P{r}"] == "confirmed" and w.notes[f"G{r}"].startswith(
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


HISTORY = {"dates": ["2026-10-30"], "quadrant": {"10101010": {"2026-10-30": "early"}}, "pe": {"10101010": {"2026-10-30": 18.0}},
           "names": {"10101010": "Sub 10"}, "levels": {"10101010": "sub-industry"}}


def header_cells(w, row):
    return [f"{colname(c)}{r}" for (r, c), (k, v, _) in sorted(w.sh.cells.items()) if r == row and k == "s" and v]


def test_every_header_has_a_note_that_says_what_it_means(tmp_path, universe):
    # the user hovers a header to recall what it is (12-1, breadth, composite, members...): every column header on
    # all four tabs carries an explanation, and the block titles say what the quadrant means and what to do there
    P = str(tmp_path / "_momentum.xlsx")
    book.create(P)
    T, _ = tabs(P, universe, {"notes": {}, "tracker": HISTORY})
    for name, row, n in (("Screen", layout.HEAD_ROW, len(layout.COLS)), ("Industry Groups", layout.HEAD_ROW,
                         len(layout.COLS)), ("Leaders & Laggards", layout.HEAD_ROW, len(layout.LEAD_COLS)),
                         ("Tracker", 3, 4 + 2 * 2)):
        w = T[name]
        heads = header_cells(w, row)
        assert len(heads) == n, (name, heads)
        missing = [ref for ref in heads if len(w.notes.get(ref, "")) < 40]
        assert missing == [], (name, missing)
    S, n = T["Screen"], T["Screen"].notes
    col = {h: f"{colname(i + 1)}{layout.HEAD_ROW}" for i, h in enumerate(layout.COLS) if h != "rank"}
    assert "t-252 to t-21" in n[col["12-1"]] and "(1 + group) / (1 + S&P 500 total return) - 1" in n[col["12-1"]]
    assert "t-63 to t" in n[col["3-month"]]
    assert "more than 1% over 90 days" in n[col["Breadth"]] and "FY1 and FY2" in n[col["Breadth"]]
    assert "PERCENTRANK.INC" in n[col["Composite"]] and "AVERAGE" in n[col["Composite"]]
    assert "priced" in n[col["Members (priced / total)"]] and "Under 3 priced" in n[col["Members (priced / total)"]]
    assert "RANK.EQ" in n["F6"] and "12-1" in n["F6"] and "3-month" in n["H6"] and "breadth" in n["J6"]
    assert "sub-industries" in n["F6"] and "industry groups" in T["Industry Groups"].notes["F6"]
    assert "R-052" in n[col["Quadrant"]] and "R-051" in n[col["Breadth"]]
    # reviewer fixes: a priced member can still miss a window; the NTM sum needs a share count; breadth's denominator
    # is a house extension (said on the tab and in the note); the P/E range is not the peak-on-peak quadrant
    assert "do not cover a window is left out of that return" in n[col["Members (priced / total)"]]
    assert "with a usable revision and a share count" in n[col["Group NTM chg"]]
    assert "n/a = no usable sum" in n[col["Group NTM chg"]]
    assert "is a house extension" in n[col["Breadth"]] and "breadth over names with a usable revision" in cell(S, "A4")
    assert "SPY" in n[col["12-1"]] and "SPY" in n[col["3-month"]] and "1 when only one" in n["U6"]
    titles = {v.split(" (")[0]: ref for ref, v in S.col_a.items() if re.match(r"^[A-Z ]+ \(", v)}
    assert "Ride it" in n[titles["CONFIRMED"]] and "catalyst and a date" in n[titles["EARLY"]]
    assert "shorts" in n[titles["PEAK ON PEAK"]] and "bottoming" in n[titles["OFF MENU"]] and titles["TOO THIN"] in n
    L, Tr = T["Leaders & Laggards"], T["Tracker"]
    assert all("universe snapshot 2026-11-27" in L.notes[f"{c}6"] for c in "CDEFG"), "the column's source stays"
    assert "LONGS" in L.notes[next(r for r, v in L.col_a.items() if v.startswith("LONGS"))]
    pe = next(ref for ref in header_cells(Tr, 3) if cell(Tr, ref) == "Fwd P/E 2026-10-30")
    assert "12+ months" in Tr.notes[pe] and "universe snapshot 2026-10-30" in Tr.notes[pe]
    assert "absolute P/E, not relative to the market" in Tr.notes[pe] and "Not the same as the quadrant" in Tr.notes[pe]


def test_header_notes_are_explanations_not_source_notes(tmp_path, universe):
    # a header is black text, not a typed number: its note explains the column; nothing may count it as a typed
    # value's source (verify only compares formula cells; the header is never one, nor blue)
    P = str(tmp_path / "_momentum.xlsx")
    book.create(P)
    T, _ = tabs(P, universe, {"notes": {}, "tracker": HISTORY})
    for name, row in (("Screen", 6), ("Industry Groups", 6), ("Leaders & Laggards", 6), ("Tracker", 3)):
        w = T[name]
        for ref in header_cells(w, row):
            assert w.kinds[ref] == "text" and ref not in w.expected, (name, ref)
            assert w.key[w.sh.cells[(row, colnum(re.match(r"[A-Z]+", ref).group()))][2]][0] != "FF0000FF"


def test_ranks_composite_and_quadrant_are_formulas_matching_python(tmp_path, universe):
    # the user traces the composite and the quadrant in Excel: they are formulas of the row's own cells (not typed),
    # their expected values are Python's (which sorts the blocks), every range covers each ranked row and no thin one,
    # and the quadrant / label are model-momentum's own verdict formulas, so the screen and a Momentum tab read alike
    snap, _, out = screened(universe)
    P = str(tmp_path / "_momentum.xlsx")
    book.create(P)
    for lv, lay in (("sub_industry", layout.lay_screen), ("industry_group", layout.lay_groups)):
        rows, thin = out[lv]
        w = W(book.styles(P))
        at = lay(w, rows, thin, {"notes": {}}, snap)
        ranked = [at[x["code"]] for x in rows]
        thin_rows = [at[x["code"]] for x in thin]
        C = layout.COL
        for x in rows:
            r = at[x["code"]]
            for k in screen.MEASURES:
                pct, rk = f"{C['pct_' + k]}{r}", f"{C['rank_' + k]}{r}"
                assert w.kinds[pct] == w.kinds[rk] == "formula"
                assert w.expected[pct] == x["pct"][k] and w.expected[rk] == x["rank"][k]
                rng = re.search(r"\$([A-Z]+)\$(\d+):\$[A-Z]+\$(\d+)", cell(w, pct)).groups()
                assert rng[0] == C[k] and int(rng[1]) == min(ranked) and int(rng[2]) == max(ranked)
                assert all(int(rng[2]) < t for t in thin_rows), "a thin group is never inside a rank range"
                assert "PERCENTRANK.INC" in cell(w, pct) and f",{screen.PCT_SIG})" in cell(w, pct)
                assert "RANK.EQ" in cell(w, rk)
            comp = f"{C['composite']}{r}"
            assert w.kinds[comp] == "formula" and w.expected[comp] == x["composite"]
            assert cell(w, comp).startswith(f"IFERROR(AVERAGE({C['pct_m12_1']}{r}:{C['pct_breadth']}{r})*100")
            F = screen._mm_layout.verdict_formulas(f"G{r}", f"E{r}", f"X{r}", f"Y{r}", f"L{r}")
            assert cell(w, f"P{r}") == F["quadrant"] and w.expected[f"P{r}"] == x["quadrant"]
            assert cell(w, f"Q{r}") == F["label"].replace("B6", f"P{r}") and w.expected[f"Q{r}"] == x["label"]
            assert cell(w, f"X{r}") == x["up"] and cell(w, f"Y{r}") == x["down"] and w.kinds[f"X{r}"] == "typed"
        for t in thin_rows:
            assert all(cell(w, f"{C[k]}{t}") is None for k in ("m12_1", "m3", "breadth", "composite"))


def test_long_header_note_box_fits_its_text():
    # Excel shows a note at its stored size: the old fixed 5-row box would clip a 6-line header explanation
    # mid-sentence; a short source note keeps the old box exactly (no change to the cells' notes)
    from xlsx import comments_parts
    long = layout.HEADER_NOTES["screen"]["m12_1"]
    _, vml = comments_parts({"E6": long, "E8": "universe snapshot 2026-11-27 (S&P 1500); screen-momentum"}, 1)
    anchors = re.findall(r"<x:Anchor>([^<]+)</x:Anchor>", vml)
    top, bottom = (int(x) for x in anchors[0].split(", ")[2::4][:1] + anchors[0].split(", ")[6:7])
    assert bottom - top >= len(long) // 45 and "height:80pt" not in vml.split("<v:shape")[2]
    assert anchors[1] == "5, 15, 7, 2, 9, 15, 12, 16" and "width:240pt;height:80pt" in vml.split("<v:shape")[3]
