"""What a rebuild keeps from _book.xlsx (read with openpyxl, never saved): each ticker's conviction and notes on the
Book and Pipeline tabs, and the History rows. Each tab's header row is found by its text in the first rows (a row the
user inserted above it is fine) and columns are matched by header text (a column the user inserted is fine); one of
our tabs with content but no header row stops the build, never a rebuild over it. A tab with Book's headers under
another name (a renamed Book or Pipeline) is reported: its cells are not carried.

A ticker that left the book has its cells archived to <research_dir>/_book/archive.json (P-7), but only by
copyover.py after the workbook copy succeeded (build writes W/archive_pending.json); a name that returns with no
cells of its own gets the archived ones back."""
import datetime as dt
import json
import os

import openpyxl

SCAN = 15                                                    # rows searched for the header row
OURS = {"Book": ("Ticker",), "Pipeline": ("Ticker",), "History": ("Date", "Ticker")}


def _iso(v):
    if isinstance(v, dt.datetime):
        return v.date().isoformat()
    if isinstance(v, dt.date):
        return v.isoformat()
    return str(v).strip() if v not in (None, "") else None


def _blank(v):
    return v is None or (isinstance(v, str) and not v.strip())


def _header(ws, need):
    """(row number, {header text: 0-based column}) of the first of the top SCAN rows holding every `need` header."""
    for r, row in enumerate(ws.iter_rows(min_row=1, max_row=SCAN, values_only=True), 1):
        heads = {}
        for i, v in enumerate(row):
            if isinstance(v, str) and v.strip() and v.strip() not in heads:
                heads[v.strip()] = i
        if all(h in heads for h in need):
            return r, heads
    return None, None


def _has_content(ws):
    return any(not _blank(v) for row in ws.iter_rows(values_only=True) for v in row)


def _table(ws, tab, need):
    at, heads = _header(ws, need)
    if at is None:
        if _has_content(ws):
            raise SystemExit(f"track-book: the {tab} tab has no header row with {' and '.join(repr(h) for h in need)} "
                             f"in its first {SCAN} rows. Nothing was rebuilt: put the header row back (or move your "
                             f"cells to a tab of your own and delete {tab}), then rerun.")
        return []
    rows = []
    for r in ws.iter_rows(min_row=at + 1, values_only=True):
        cell = {h: (r[i] if i < len(r) else None) for h, i in heads.items()}
        if any(_blank(cell.get(h)) for h in need):
            continue
        rows.append(cell)
    return rows


def _renamed(wb, headers):
    """Tabs not ours whose header row holds every Book / Pipeline header: a renamed Book or Pipeline."""
    return [n for n in wb.sheetnames if n not in OURS and _header(wb[n], headers)[0] is not None]


def read(path):
    out = {"user": {}, "history": [], "renamed": []}
    if not os.path.exists(path):
        return out
    import layout
    wb = openpyxl.load_workbook(path)                         # typed values: a formula comes back as its "=..." text
    for tab in ("Book", "Pipeline"):
        if tab in wb.sheetnames:
            for r in _table(wb[tab], tab, OURS[tab]):
                conv, notes = r.get("Conviction"), r.get("Notes")
                if not _blank(conv) or not _blank(notes):
                    out["user"][str(r["Ticker"]).strip()] = {"conviction": "" if conv is None else conv,
                                                             "notes": "" if notes is None else notes}
    if "History" in wb.sheetnames:
        for r in _table(wb["History"], "History", OURS["History"]):
            out["history"].append({"date": _iso(r.get("Date")), "ticker": str(r.get("Ticker")).strip(),
                                   "status": r.get("Status"), "call": r.get("Call"), "price": r.get("Price"),
                                   "irr": r.get("3-year IRR"), "rr": r.get("R/R"), "rung": r.get("Rung")})
    out["renamed"] = _renamed(wb, layout.HEADERS)
    wb.close()
    return out


def history(old, new, day):
    """Today's rows replace any rows of the same day; sorted by date, then ticker."""
    return sorted([r for r in old if r["date"] != day] + new, key=lambda r: (str(r["date"]), str(r["ticker"])))


def load_archive(path):
    if not os.path.exists(path):
        return {}
    try:
        got = json.load(open(path))
    except json.JSONDecodeError as e:                         # the user's record: never write over it
        raise SystemExit(f"track-book: _book/archive.json is not valid JSON: {e}")
    if not isinstance(got, dict):
        raise SystemExit("track-book: _book/archive.json is not valid JSON: expected an object of tickers")
    return got


def plan_archive(user, written, archived, day):
    """(user cells to write now, pending archive). A name written now with no cells of its own but archived cells
    gets them back ("restored"); a name not written now with cells of its own is "leaving", unless it is archived
    already (a rerun before the copy-over must not re-date it)."""
    user = dict(user)
    restored = sorted(t for t in written if t not in user and t in archived)
    for t in restored:
        user[t] = {"conviction": archived[t].get("conviction", ""), "notes": archived[t].get("notes", "")}
    leaving = {t: {**c, "left": day} for t, c in sorted(user.items()) if t not in written and t not in archived}
    return user, {"leaving": leaving, "restored": restored}


def apply_archive(pending_path, to):
    """After the workbook copy: drop the restored names (their cells are in the workbook again) and add the leaving
    ones not archived yet (never re-dated)."""
    pend = json.load(open(pending_path))
    have = load_archive(to)
    for t in pend.get("restored", []):
        have.pop(t, None)
    for t, cells in pend.get("leaving", {}).items():
        have.setdefault(t, cells)
    os.makedirs(os.path.dirname(os.path.abspath(to)), exist_ok=True)
    tmp = to + ".tmp"
    with open(tmp, "w") as f:
        json.dump(have, f, indent=1, sort_keys=True, default=str)
    os.replace(tmp, to)
    return have
