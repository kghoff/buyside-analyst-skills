# skills/screen-momentum/scripts/layout.py
"""The four tabs (spec 3.2), written with tabkit's W. The screen is a table of measures, not a model: every number is
a typed value (blue) with the universe snapshot as its source. On Screen and Industry Groups each number carries
the note itself; on Leaders & Laggards and the Tracker (thousands of cells) the note sits on the column header.

lay_screen / lay_groups take the table rows after screen.composite and screen.turned; lay_leaders takes
screen.leaders; lay_tracker merges this snapshot's column into the Tracker history read from the workbook and
returns the merged tracker. The Notes cells are yellow inputs kept by GICS code (book.read_state)."""
import book
import screen
from xlsx import colname

PCT, MULT, COUNT, SCORE, GEN = "0.0%", '0.0"x"', "0", "0", "General"
LEVEL = {"sub_industry": "sub-industry", "industry_group": "industry group"}
FILL = {"confirmed": "FFC6EFCE", "early": "FFDDEBF7", "peak on peak": "FFFFEB9C", "off menu": "FFFFC7CE",
        "unknown": "FFEDEDED", "too thin": "FFEDEDED"}
HEAD_FILL = "FFD9D9D9"
EXTENSIONS = ("House extensions: composite = mean percentile rank of 12-1, 3-month, breadth; 1% revision band; "
              "3+ priced members; equal weights; the tape = 3-month sign.")
COLS = ("Code", "Name", "Industry group", "Members (priced / total)", "12-1", "rank", "3-month", "rank", "Breadth",
        "rank", "Up / Down / Unch", "Group NTM chg", "Fwd P/E", "P/E chg (median name)", "Composite", "Quadrant",
        "Label", "Last quadrant", "Turned", "Notes")
HEAD_ROW, FIRST = 6, 7
NOTES_COL = "T"
NOTE_INPUT = "Your note on this group, kept by GICS code across runs (screen-momentum)"


def src(snap):
    return f"universe snapshot {snap['as_of']} ({snap['universe']}); screen-momentum"


def _col(k):
    return colname(k + 1)


def _header(w, title, snap):
    w.text("A1", title, b=True, sz=14)
    w.text("A2", f"Snapshot {snap['as_of']} · universe {snap['universe']} · benchmark {snap.get('benchmark', 'n/a')}")
    w.text("A3", f"Survivorship: {snap.get('survivorship') or 'the universe is today’s members'}", i=True)
    w.text("A4", EXTENSIONS, i=True)


def _num(w, ref, v, fmt, note):
    if v is None:
        w.text(ref, "n/a", i=True)
    else:
        w.typed(ref, v, fmt, note)


def _notes(w, r, code, state):
    w.input_(f"{NOTES_COL}{r}", f"notes:{code}", state.get("notes", {}).get(code, ""), GEN, NOTE_INPUT, wrap=True)


def lay_screen(w, rows, thin, state, snap, level_name="sub-industry"):
    """Screen (or Industry Groups): quadrant blocks in the book's order, composite descending within; thin groups at
    the bottom, unranked. Returns {code: row number}."""
    note = src(snap)
    _header(w, f"Momentum screen: GICS {level_name}s".replace("industrys", "industries"), snap)
    for k, h in enumerate(COLS):
        w.text(f"{_col(k)}{HEAD_ROW}", h, b=True)
    at, r = {}, FIRST
    for q, rs in screen.blocks(rows):
        w.text(f"A{r}", f"{q.upper()} ({len(rs)})", b=True)
        r += 1
        for x in rs:
            at[x["code"]] = r
            w.text(f"A{r}", x["code"])
            w.text(f"B{r}", x["name"])
            w.text(f"C{r}", x.get("parent_name") or "")
            w.text(f"D{r}", f"{x['n_priced']} / {x['n']}")
            for col, k in (("E", "m12_1"), ("G", "m3"), ("I", "breadth")):
                _num(w, f"{col}{r}", x.get(k), PCT, note)
                _num(w, f"{chr(ord(col) + 1)}{r}", (x.get("rank") or {}).get(k), COUNT, note)
            w.text(f"K{r}", f"{x['up']} / {x['down']} / {x['unchanged']}")
            _num(w, f"L{r}", x.get("agg_ntm_change"), PCT, note)
            _num(w, f"M{r}", x.get("pe_now"), MULT, note)
            _num(w, f"N{r}", x.get("pe_change"), PCT, note)
            _num(w, f"O{r}", x.get("composite"), SCORE, note)
            w.text(f"P{r}", x["quadrant"])
            w.restyle(f"P{r}", fill=FILL[x["quadrant"]])
            w.text(f"Q{r}", x.get("label") or "")
            w.text(f"R{r}", f"{x['last']} ({x['last_date']})" if x.get("last") else "")
            w.text(f"S{r}", "turned" if x.get("turned") else "")
            _notes(w, r, x["code"], state)
            if x.get("turned"):
                for k in range(len(COLS) - 1):
                    w.restyle(f"{_col(k)}{r}", b=True)
            r += 1
    w.text(f"A{r}", f"TOO THIN (under {screen.m.MIN_MEMBERS} priced members)", b=True)
    r += 1
    for x in thin:
        at[x["code"]] = r
        w.text(f"A{r}", x["code"])
        w.text(f"B{r}", x["name"])
        w.text(f"C{r}", x.get("parent_name") or "")
        w.text(f"D{r}", f"{x['n_priced']} / {x['n']}")
        w.text(f"P{r}", "too thin")
        _notes(w, r, x["code"], state)
        r += 1
    w.sh.widths.update({1: 11, 2: 34, 3: 28, 4: 12, 11: 14, 16: 13, 17: 30, 18: 13, 19: 8, 20: 40})
    w.sh.freeze = f"C{FIRST}"
    return at


def lay_groups(w, rows, thin, state, snap):
    """Industry Groups: the same columns as Screen (the Industry group column is empty)."""
    return lay_screen(w, rows, thin, state, snap, "industry group")


LEAD_COLS = ("Ticker", "Index", "3-month vs S&P", "3-month vs group", "NTM revision", "Fwd P/E", "P/E vs group median")


def lay_leaders(w, leaders, snap):
    """Leaders & Laggards: the long groups (Confirmed, Early: strongest first), then the short groups (Peak on peak,
    Off menu: weakest first). Returns {code: the group's header row}."""
    note = src(snap)
    _header(w, "Leaders & Laggards (members of the screen's groups)", snap)
    for k, h in enumerate(LEAD_COLS):
        w.text(f"{_col(k)}{HEAD_ROW}", h, b=True)
        if k >= 2:
            w.notes[f"{_col(k)}{HEAD_ROW}"] = note
    at, r = {}, FIRST
    for side, title in (("long", "LONGS: Confirmed and Early groups, strongest first"),
                        ("short", "SHORTS: Peak-on-peak and Off-menu groups, weakest first")):
        w.text(f"A{r}", title, b=True, sz=12)
        r += 1
        for x in (y for y in leaders if y["side"] == side):
            at[x["code"]] = r
            pe = f"{x['pe_now']:.1f}x" if x.get("pe_now") else "n/a"
            m3 = f"{x['m3']:+.1%}" if x.get("m3") is not None else "n/a"
            br = f"{x['breadth']:.0%}" if x.get("breadth") is not None else "n/a"
            w.text(f"A{r}", f"{x['quadrant'].upper()} · {x['code']} {x['name']} ({LEVEL.get(x['level'], x['level'])})"
                            f" · group 3-month {m3}, breadth {br}, fwd P/E {pe}", b=True)
            for k in range(len(LEAD_COLS)):
                w.restyle(f"{_col(k)}{r}", fill=FILL[x["quadrant"]])
            r += 1
            for y in x["members"]:
                w.text(f"A{r}", y["ticker"])
                w.text(f"B{r}", y.get("index") or "")
                for col, k, fmt in (("C", "m3", PCT), ("D", "m3_vs_group", PCT), ("E", "ntm_rev", PCT),
                                    ("F", "pe", MULT), ("G", "pe_vs_group", PCT)):
                    if y.get(k) is None:
                        w.text(f"{col}{r}", "n/a", i=True)
                    else:
                        w.value(f"{col}{r}", y[k], fmt)
                r += 1
        r += 1
    w.sh.widths.update({1: 14, 2: 10, **{k: 15 for k in range(3, 8)}})
    w.sh.freeze = f"A{FIRST}"
    return at


def lay_tracker(w, state, today_rows, snap_date):
    """Tracker: Code, Name, Level, Notes (carried for groups no longer listed), then one quadrant column per snapshot,
    then one forward P/E column per snapshot. today_rows = every group listed this run (both levels; thin ones
    without a quadrant are 'too thin'). Returns the merged tracker."""
    today = {x["code"]: {"quadrant": x.get("quadrant", "too thin"), "pe": x.get("pe_now") if x.get("quadrant") else None,
                         "name": x["name"], "level": LEVEL.get(x["level"], x["level"])} for x in today_rows}
    T = book.merge_tracker(state.get("tracker", {}), today, snap_date)
    w.text("A1", "Tracker: each group's quadrant and median forward P/E, one column per universe snapshot", b=True, sz=14)
    w.text("A2", "History is read from this tab on every run; a rerun on the same snapshot replaces its column.", i=True)
    for k, h in enumerate(("Code", "Name", "Level", "Notes")):
        w.text(f"{_col(k)}3", h, b=True)
    D = T["dates"]
    qcol = {d: colname(5 + i) for i, d in enumerate(D)}
    pcol = {d: colname(5 + len(D) + i) for i, d in enumerate(D)}
    for d in D:
        w.text(f"{qcol[d]}3", book.Q_HEAD.format(d), b=True)
        w.text(f"{pcol[d]}3", book.PE_HEAD.format(d), b=True)
        w.notes[f"{pcol[d]}3"] = f"universe snapshot {d}; median forward P/E (price / NTM EPS); screen-momentum"
    codes = set(T["quadrant"]) | set(T["pe"]) | set(T["names"])
    order = sorted(codes, key=lambda c: (T["levels"].get(c) != "sub-industry", c))
    at = {}
    for i, c in enumerate(order):
        r = 4 + i
        at[c] = r
        w.text(f"A{r}", c)
        w.text(f"B{r}", T["names"].get(c) or "")
        w.text(f"C{r}", T["levels"].get(c) or "")
        if c not in today:
            w.input_(f"D{r}", f"notes:{c}", state.get("notes", {}).get(c, ""), GEN, NOTE_INPUT, wrap=True)
        for d in D:
            q = T["quadrant"].get(c, {}).get(d)
            if q:
                w.text(f"{qcol[d]}{r}", q)
                if q in FILL:
                    w.restyle(f"{qcol[d]}{r}", fill=FILL[q])
            pe = T["pe"].get(c, {}).get(d)
            if pe is not None:
                w.value(f"{pcol[d]}{r}", pe, MULT)
    w.sh.widths.update({1: 11, 2: 34, 3: 14, 4: 30, **{k: 13 for k in range(5, 5 + 2 * len(D))}})
    w.sh.freeze = "E4"
    T["rows"] = at
    return T
