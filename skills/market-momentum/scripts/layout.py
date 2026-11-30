# skills/market-momentum/scripts/layout.py
"""The four tabs (spec 3.2), written with tabkit's W. The measures are typed values (blue) with the universe snapshot
as their source: on Screen and Industry Groups each number carries the note itself; on Leaders & Laggards and the
Tracker (thousands of cells) the source sits on the column header's note. On Screen and Industry Groups the
percentile ranks, ranks, composite, quadrant and label are formulas (black) of the row's own cells, so the user can
trace them; screen.composite and momentum.quadrant work out the same values, which verify checks.

Every column header (and each block title) carries an explanation note from HEADER_NOTES: what it is, how it is
computed, where it comes from, how to read it. Those are explanation notes on text cells, not typed-number source
notes; the source line some of them end with is the source of the column's values.

lay_screen / lay_groups take the table rows after screen.composite and screen.turned; lay_leaders takes
screen.leaders; lay_tracker merges this snapshot's column into the Tracker history read from the workbook and
returns the merged tracker. The Notes cells are yellow inputs kept by GICS code (book.read_state)."""
import re

import book
import screen
from xlsx import colname, colnum

PCT, MULT, COUNT, SCORE, GEN = "0.0%", '0.0"x"', "0", "0", "General"
PCTRANK = "0.000"                      # a percentile rank, 0 to 1
NA = "n/a"
LEVEL = {"sub_industry": "sub-industry", "industry_group": "industry group"}
FILL = {"confirmed": "FFC6EFCE", "early": "FFDDEBF7", "peak on peak": "FFFFEB9C", "off menu": "FFFFC7CE",
        "unknown": "FFEDEDED", "too thin": "FFEDEDED"}
HEAD_FILL = "FFD9D9D9"
EXTENSIONS = ("House extensions: composite = mean percentile rank of 12-1, 3-month, breadth; 1% revision band; "
              "breadth over names with a usable revision; 3+ priced members; equal weights; the tape = 3-month sign.")
# (key, header) for Screen / Industry Groups, columns A onwards. The formula helpers (U:Y) sit right of Notes,
# visible, narrow and labelled, so a composite or quadrant can be traced without unhiding anything.
SCREEN_COLS = (("code", "Code"), ("name", "Name"), ("parent", "Industry group"),
               ("members", "Members (priced / total)"), ("m12_1", "12-1"), ("rank_m12_1", "rank"),
               ("m3", "3-month"), ("rank_m3", "rank"), ("breadth", "Breadth"), ("rank_breadth", "rank"),
               ("udu", "Up / Down / Unch"), ("agg", "Group NTM chg"), ("pe", "Fwd P/E"),
               ("pe_chg", "P/E chg (median name)"), ("composite", "Composite"), ("quadrant", "Quadrant"),
               ("label", "Label"), ("last", "Last quadrant"), ("turned", "Turned"), ("notes", "Notes"),
               ("pct_m12_1", "pct 12-1"), ("pct_m3", "pct 3m"), ("pct_breadth", "pct breadth"), ("up", "Up"),
               ("down", "Down"))
COLS = tuple(h for _, h in SCREEN_COLS)
COL = {k: colname(i + 1) for i, (k, _) in enumerate(SCREEN_COLS)}
HEAD_ROW, FIRST = 6, 7
NOTES_COL = COL["notes"]
MEAS_COL = {"m12_1": COL["m12_1"], "m3": COL["m3"], "breadth": COL["breadth"]}
NAMES = {"m12_1": "12-1", "m3": "3-month", "breadth": "breadth"}

_SRC_PX = "Source: Yahoo daily prices in the universe snapshot (lib/marketdata)."
_SRC_EST = "Source: Yahoo earningsTrend (consensus now and 90 days ago) in the universe snapshot."
_RANK = ("Rank of this {level}'s {measure} among the ranked {levels} on this tab: 1 = strongest. Formula: "
         "RANK.EQ(this row's {measure}, the {measure} column over every ranked row, 0); ties share the better rank. "
         "Thin groups (bottom) are outside the range. n/a = no {measure}.")
_PCT = ("Percentile rank of this {level}'s {measure} among the ranked {levels}, 0 to 1 (1 = the "
        "strongest). PERCENTRANK.INC(the {measure} column over every ranked row, this row's {measure}, 10) = the "
        "number strictly below / (count - 1), cut to 10 decimals; ties share the lower value; 1 when only one "
        "ranked value. n/a when the "
        "{measure} is n/a, so it drops out of the Composite.")

# Every header note, in one place (reviewable; tests read them). {level} / {levels} are filled per tab; {date} and
# {src} on the Tracker and Leaders & Laggards.
HEADER_NOTES = {
    "screen": {
        "code": "GICS code of the {level} (8 digits = sub-industry, 4 = industry group). Your Notes are kept by this "
                "code across runs. Source: GICS from Wikipedia's S&P 1500 constituent lists (lib/marketdata); share "
                "classes of one company folded into one member.",
        "name": "The GICS name of the {level}. Source: the same GICS lookup as the code.",
        "parent": "The industry group this sub-industry belongs to: the trade wind (R-050; the sub-industry is the "
                  "ranking unit). Empty on Industry Groups, where each row is an industry group.",
        "members": "Members priced / total: members with daily prices in the universe snapshot / every member in it. "
                   "A priced member whose prices do not cover a window is left out of that return. Every member is "
                   "read for the revisions; those with a usable estimate are counted. Share classes of one company "
                   "count once. Under 3 priced = too thin: listed unranked at the bottom (3+ priced members is a "
                   "house extension).",
        "m12_1": "12-1 relative return (R-051): the year to one month ago, trading days t-252 to t-21 on the S&P 500 "
                 "total return's calendar. Group = equal-weighted mean of the members with a full window (adjusted "
                 "close); relative = (1 + group) / (1 + S&P 500 total return) - 1 (SPY's adjusted close if Yahoo "
                 "lacks ^SP500TR; row 2 names the benchmark). Positive = the group beat the market. It labels the "
                 "tape (Label column). " + _SRC_PX,
        "rank_m12_1": _RANK,
        "m3": "3-month relative return (R-051): trading days t-63 to t. Group = equal-weighted mean of the members with "
              "a full window; relative = (1 + group) / (1 + S&P 500 total return) - 1 (SPY's adjusted close if Yahoo "
              "lacks ^SP500TR; row 2 names the benchmark). Its sign is the tape: positive = Confirmed or Peak on "
              "peak, negative = Early or Off menu. " + _SRC_PX,
        "rank_m3": _RANK,
        "breadth": "Revision breadth (R-051): names whose NTM EPS rose more than 1% over 90 days / names with a usable "
                   "revision. NTM EPS = days-weighted blend of FY1 and FY2 (weight = days left in FY1 / 365), today's "
                   "weights for both dates so the roll into next year is not a revision. Higher = more names revised "
                   "up. The denominator (names with a usable revision, not every member) is a house extension. "
                   + _SRC_EST,
        "rank_breadth": _RANK,
        "udu": "Members revised up / down / unchanged: NTM EPS now vs 90 days ago above +1% / below -1% / within 1% "
               "(the 1% band is a house extension). Members with no usable estimate are not counted. Up and Down "
               "also sit as numbers in the Up / Down columns at the right, for the Quadrant formula.",
        "agg": "Group NTM earnings change (R-051): sum of NTM EPS now x shares / the same sum with NTM EPS 90 days ago "
               "(today's shares) - 1, over members with a usable revision and a share count (a company's share "
               "classes' shares summed into one). The earnings-weighted read: big earners count more. Its sign is "
               "part of improving / deteriorating and places a mixed group; n/a = no usable sum. " + _SRC_EST,
        "pe": "Forward P/E: the median of the members' price / NTM EPS, positive NTM EPS only, on the plain close (the "
              "P/E basis). The group's own multiple; the Tracker keeps its history, one column per snapshot. "
              "Source: Yahoo valuation and earningsTrend in the universe snapshot.",
        "pe_chg": "P/E change over 90 days, median name: the median of each member's own change (P/E now / P/E 90 "
                  "days ago - 1, the close 90 days ago over NTM EPS 90 days ago). Positive = multiples expanding. Read "
                  "per name, never from two medians (the middle name differs between the dates).",
        "composite": "Composite (a house extension, 0-100, higher = stronger): AVERAGE(pct 12-1, pct 3m, pct breadth) "
                     "x 100 over the measures present (an n/a drops out). Each pct is PERCENTRANK.INC of the measure "
                     "across every ranked {level} here (columns {pct_cols}: trace them). It orders the groups within "
                     "each quadrant block; it never moves a group between blocks.",
        "quadrant": "Quadrant (R-052), a formula of this row: tape = 3-month sign (house mapping; the 12-1 only labels it); revisions improving = more names up "
                    "than down AND group NTM up, deteriorating = more down than up AND group NTM not up, else mixed "
                    "(placed by the group NTM sign). Price up + good = confirmed, up + bad = peak on peak, down + good "
                    "= early, down + bad = off menu; no 3-month or no group NTM = unknown. The Momentum tab's formula.",
        "label": "Label: the tape from the 3-month and 12-1 signs (3m up and 12-1 up = in favor; 3m up, 12-1 down = "
                 "turning; 3m down, 12-1 up = rolling over; both down = out of favor) and the revisions reading "
                 "(improving / deteriorating / mixed). A formula of this row, as on a stock's Momentum tab. No 12-1 = "
                 "tape n/a; an unknown quadrant labels unknown.",
        "last": "Last quadrant: the group's quadrant on the newest earlier snapshot in the Tracker where it had one of "
                "the four, with that snapshot's date. Thin, unknown and missing snapshots are skipped, so the date can "
                "be older than last month.",
        "turned": "Turned: the quadrant now differs from Last quadrant (both one of the four); the row is bold. A "
                  "prompt to re-check any position in the group. R-055's trigger is the 3-month turning against the "
                  "side; a quadrant turn from revisions alone is a house prompt, not a sell.",
        "notes": "Notes: yours (yellow). Type here; kept by GICS code across runs (a group that leaves the list keeps "
                 "its note on the Tracker). Everything else on this tab is rebuilt every run.",
        "pct_m12_1": _PCT, "pct_m3": _PCT, "pct_breadth": _PCT,
        "up": "Up: members whose NTM EPS rose more than 1% over 90 days (the first count of Up / Down / Unch, as a "
              "number), read by the Quadrant and Label formulas. " + _SRC_EST,
        "down": "Down: members whose NTM EPS fell more than 1% over 90 days (the second count of Up / Down / Unch, as "
                "a number), read by the Quadrant and Label formulas. " + _SRC_EST,
    },
    "blocks": {
        "confirmed": "CONFIRMED: price up (3-month relative > 0) and revisions good. Ride it: the stock screens for "
                     "longs run here first; full overlay size when the revisions also confirm (R-052, R-055).",
        "early": "EARLY: price down, revisions good: the best long neighborhoods, before the tape turns. A long here "
                 "needs a stock-specific catalyst and a date (R-052, R-054).",
        "peak on peak": "PEAK ON PEAK: price up, revisions bad: the market still pays for numbers that are rolling "
                        "over. Trim longs; the hunting ground for shorts (R-052).",
        "off menu": "OFF MENU: price down and revisions bad. Avoid for longs unless the revisions are bottoming; a "
                    "group rolling over supports a short (R-052, R-056).",
        "unknown": "UNKNOWN: ranked, but no quadrant: no 3-month return or no group NTM earnings change. Never assume "
                   "the neighborhood.",
        "too thin": "TOO THIN: under 3 priced members, too few for a group read (a house extension). Listed unranked: "
                    "no measures, outside every rank and percentile range.",
        "long": "LONGS: the members of the Confirmed and Early sub-industries, each group's strongest first (3-month "
                "vs group). Where the long stock screens start.",
        "short": "SHORTS: the members of the Peak-on-peak and Off-menu sub-industries, each group's weakest first "
                 "(3-month vs group). Where the short stock screens start.",
    },
    "leaders": {
        "Ticker": "A member of the group named in the row above (sub-industries only: the ranking unit, R-050). "
                  "Sorted on 3-month vs group: longs strongest first, shorts weakest first; members with no 3-month "
                  "value (no prices, or not the full window) last.",
        "Index": "The member's index in the universe: S&P 500, S&P 400 (mid caps) or S&P 600 (small caps). Source: "
                 "the universe snapshot.",
        "3-month vs S&P": "The member's 3-month return relative to the S&P 500 total return: (1 + stock) / (1 + S&P) "
                          "- 1, trading days t-63 to t, adjusted close. {src}",
        "3-month vs group": "The member's 3-month vs S&P minus its group's (the group row's 3-month). Positive = "
                            "leading its group. The sort key (a house extension). {src}",
        "NTM revision": "The member's NTM EPS now / 90 days ago - 1 (days-weighted FY1 / FY2 blend, today's weights for "
                        "both dates; over the absolute 90-day-ago value when it is negative; n/a when it is about zero). "
                        "Above +1% counts as up in the group's breadth, below -1% as down. {src}",
        "Fwd P/E": "Price / NTM EPS now, positive NTM EPS only (else n/a), on the plain close. {src}",
        "P/E vs group median": "The member's forward P/E / its group's median forward P/E - 1. Negative = cheaper than "
                               "its group: check why before calling it cheap. {src}",
    },
    "tracker": {
        "Code": "GICS code: 8 digits = sub-industry, 4 = industry group. One row per group ever listed, sub-industries "
                "first.",
        "Name": "The GICS name (as of the newest snapshot that listed the group).",
        "Level": "sub-industry (the ranking unit, listed on Screen) or industry group (the trade wind, listed on "
                 "Industry Groups); R-050.",
        "Notes": "Your note, shown here only for groups no longer on Screen / Industry Groups (kept by GICS code; it "
                 "goes back to its row when the group returns).",
        "quadrant": "The group's quadrant on the {date} universe snapshot (too thin = under 3 priced members). One "
                    "column per snapshot, added monthly; a rerun on the same snapshot replaces it. Read across a row "
                    "for the path: early to confirmed = the long set-up working; confirmed to peak on peak = the turn.",
        "pe": "The group's median forward P/E (price / NTM EPS, positive EPS only) on the {date} snapshot: its own P/E "
              "history, one column a month. Once 12+ months exist, read today's against the row's range: near the "
              "top = the neighborhood's multiple at a peak, near the bottom = at a trough (R-053; this is the "
              "absolute P/E, not relative to the market). Not the same as the quadrant named peak on peak. Source: "
              "universe snapshot {date}; market-momentum.",
    },
}
NOTE_INPUT = "Your note on this group, kept by GICS code across runs (market-momentum)"


def src(snap):
    return f"universe snapshot {snap['as_of']} ({snap['universe']}); market-momentum"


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


def header_notes(level_name):
    """{header key: note} for Screen / Industry Groups at that level ("sub-industry" / "industry group")."""
    levels = level_name.replace("industry group", "industry groups").replace("sub-industry", "sub-industries")
    pct_cols = f"{COL['pct_m12_1']}:{COL['pct_breadth']}"
    out = {}
    for k, t in HEADER_NOTES["screen"].items():
        measure = next((NAMES[m] for m in NAMES if k.endswith(m) and k != m), "")
        out[k] = t.format(level=level_name, levels=levels, measure=measure, pct_cols=pct_cols)
    return out


def _verdict(r):
    """model-momentum's verdict formulas (imported, the Momentum tab's own) on this row's cells: {quadrant, label}.
    Its Label formula reads the quadrant from B6 (the Momentum tab's quadrant cell): here, this row's Quadrant cell."""
    F = screen._mm_layout.verdict_formulas(*(f"{COL[k]}{r}" for k in ("m3", "m12_1", "up", "down", "agg")))
    label = re.sub(r"(?<![A-Z$])B6(?!\d)", f"{COL['quadrant']}{r}", F["label"])
    assert "B6" not in label.replace(f"{COL['quadrant']}{r}", ""), "the Label formula still reads B6"
    return F["quadrant"], label


def _rows_at(rows):
    """{code: row number} of the ranked rows, in block order (a block's title row before its rows), and the first and
    last ranked row: the range every rank and percentile formula covers (thin rows come after it)."""
    at, r = {}, FIRST
    for _, rs in screen.blocks(rows):
        r += 1
        for x in rs:
            at[x["code"]] = r
            r += 1
    return at, (min(at.values()), max(at.values())) if at else None, r


def lay_screen(w, rows, thin, state, snap, level_name="sub-industry"):
    """Screen (or Industry Groups): quadrant blocks in the book's order, composite descending within; thin groups at
    the bottom, unranked. Percentile ranks, ranks, composite, quadrant and label are formulas of the row (expected =
    Python's values, which verify checks). Returns {code: row number}."""
    note = src(snap)
    _header(w, f"Momentum screen: GICS {level_name}s".replace("industrys", "industries"), snap)
    hn = header_notes(level_name)
    for k, (key, h) in enumerate(SCREEN_COLS):
        ref = f"{_col(k)}{HEAD_ROW}"
        w.text(ref, h, b=True)
        w.notes[ref] = hn[key]
    w.text(f"{COL['pct_m12_1']}{HEAD_ROW - 1}", "Formula helpers (trace the Composite and Quadrant):", i=True)
    pos, span, _ = _rows_at(rows)
    rng = {k: f"${c}${span[0]}:${c}${span[1]}" for k, c in MEAS_COL.items()} if span else {}
    at, r = {}, FIRST
    for q, rs in screen.blocks(rows):
        w.text(f"A{r}", f"{q.upper()} ({len(rs)})", b=True)
        w.notes[f"A{r}"] = HEADER_NOTES["blocks"][q]
        r += 1
        for x in rs:
            assert pos[x["code"]] == r
            at[x["code"]] = r
            w.text(f"A{r}", x["code"])
            w.text(f"B{r}", x["name"])
            w.text(f"C{r}", x.get("parent_name") or "")
            w.text(f"D{r}", f"{x['n_priced']} / {x['n']}")
            for k, col in MEAS_COL.items():
                _num(w, f"{col}{r}", x.get(k), PCT, note)
                p, rk = (x.get("pct") or {}).get(k), (x.get("rank") or {}).get(k)
                w.formula(f"{COL['pct_' + k]}{r}", f'IFERROR(_xlfn.PERCENTRANK.INC({rng[k]},{col}{r},'
                          f'{screen.PCT_SIG}),"{NA}")', PCTRANK, NA if p is None else p)
                w.formula(f"{COL['rank_' + k]}{r}", f'IFERROR(_xlfn.RANK.EQ({col}{r},{rng[k]},0),"{NA}")', COUNT,
                          NA if rk is None else rk)
            w.text(f"{COL['udu']}{r}", f"{x['up']} / {x['down']} / {x['unchanged']}")
            w.typed(f"{COL['up']}{r}", x["up"], COUNT, note)
            w.typed(f"{COL['down']}{r}", x["down"], COUNT, note)
            _num(w, f"{COL['agg']}{r}", x.get("agg_ntm_change"), PCT, note)
            _num(w, f"{COL['pe']}{r}", x.get("pe_now"), MULT, note)
            _num(w, f"{COL['pe_chg']}{r}", x.get("pe_change"), PCT, note)
            c = x.get("composite")
            w.formula(f"{COL['composite']}{r}", f'IFERROR(AVERAGE({COL["pct_m12_1"]}{r}:{COL["pct_breadth"]}{r})*100,'
                      f'"{NA}")', SCORE, NA if c is None else c)
            fq, fl = _verdict(r)
            w.formula(f"{COL['quadrant']}{r}", fq, GEN, x["quadrant"])
            w.restyle(f"{COL['quadrant']}{r}", fill=FILL[x["quadrant"]])
            w.formula(f"{COL['label']}{r}", fl, GEN, x.get("label") or "")
            w.text(f"{COL['last']}{r}", f"{x['last']} ({x['last_date']})" if x.get("last") else "")
            w.text(f"{COL['turned']}{r}", "turned" if x.get("turned") else "")
            _notes(w, r, x["code"], state)
            if x.get("turned"):
                for k in range(colnum(NOTES_COL) - 1):
                    w.restyle(f"{_col(k)}{r}", b=True)
            r += 1
    w.text(f"A{r}", f"TOO THIN (under {screen.m.MIN_MEMBERS} priced members)", b=True)
    w.notes[f"A{r}"] = HEADER_NOTES["blocks"]["too thin"]
    r += 1
    for x in thin:
        at[x["code"]] = r
        w.text(f"A{r}", x["code"])
        w.text(f"B{r}", x["name"])
        w.text(f"C{r}", x.get("parent_name") or "")
        w.text(f"D{r}", f"{x['n_priced']} / {x['n']}")
        w.text(f"{COL['quadrant']}{r}", "too thin")
        _notes(w, r, x["code"], state)
        r += 1
    w.sh.widths.update({1: 11, 2: 34, 3: 28, 4: 12, 11: 14, 16: 13, 17: 30, 18: 13, 19: 8, 20: 40,
                        **{colnum(COL[k]): 9 for k in ("pct_m12_1", "pct_m3", "pct_breadth")},
                        colnum(COL["up"]): 6, colnum(COL["down"]): 6})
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
        w.notes[f"{_col(k)}{HEAD_ROW}"] = HEADER_NOTES["leaders"][h].format(src=f"Source: {note}.")
    at, r = {}, FIRST
    for side, title in (("long", "LONGS: Confirmed and Early groups, strongest first"),
                        ("short", "SHORTS: Peak-on-peak and Off-menu groups, weakest first")):
        w.text(f"A{r}", title, b=True, sz=12)
        w.notes[f"A{r}"] = HEADER_NOTES["blocks"][side]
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
        w.notes[f"{_col(k)}3"] = HEADER_NOTES["tracker"][h]
    D = T["dates"]
    qcol = {d: colname(5 + i) for i, d in enumerate(D)}
    pcol = {d: colname(5 + len(D) + i) for i, d in enumerate(D)}
    for d in D:
        w.text(f"{qcol[d]}3", book.Q_HEAD.format(d), b=True)
        w.text(f"{pcol[d]}3", book.PE_HEAD.format(d), b=True)
        w.notes[f"{qcol[d]}3"] = HEADER_NOTES["tracker"]["quadrant"].format(date=d)
        w.notes[f"{pcol[d]}3"] = HEADER_NOTES["tracker"]["pe"].format(date=d)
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
