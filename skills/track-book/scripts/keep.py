"""What a rebuild keeps from _book.xlsx (read with openpyxl, never saved): each ticker's conviction and notes on the
Book and Pipeline tabs (found by header text in row 4), and the History rows. A ticker that left the book has its
cells archived to <research_dir>/_book/archive.json (P-7)."""
import datetime as dt
import json
import os

import openpyxl

HEAD_ROW = 4


def _iso(v):
    if isinstance(v, dt.datetime):
        return v.date().isoformat()
    if isinstance(v, dt.date):
        return v.isoformat()
    return str(v) if v not in (None, "") else None


def _table(ws):
    heads = {str(c.value).strip(): c.column - 1 for c in ws[HEAD_ROW] if c.value not in (None, "")}
    rows = []
    for r in ws.iter_rows(min_row=HEAD_ROW + 1, values_only=True):
        if not r or r[heads.get("Ticker", 0)] in (None, ""):
            continue
        rows.append({h: r[i] if i < len(r) else None for h, i in heads.items()})
    return rows


def read(path):
    out = {"user": {}, "history": []}
    if not os.path.exists(path):
        return out
    wb = openpyxl.load_workbook(path)
    for tab in ("Book", "Pipeline"):
        if tab in wb.sheetnames:
            for r in _table(wb[tab]):
                conv, notes = r.get("Conviction"), r.get("Notes")
                if conv not in (None, "") or notes not in (None, ""):
                    out["user"][str(r["Ticker"])] = {"conviction": conv or "", "notes": notes or ""}
    if "History" in wb.sheetnames:
        for r in _table(wb["History"]):
            out["history"].append({"date": _iso(r.get("Date")), "ticker": r.get("Ticker"), "status": r.get("Status"),
                                   "call": r.get("Call"), "price": r.get("Price"), "irr": r.get("3-year IRR"),
                                   "rr": r.get("R/R"), "rung": r.get("Rung")})
    wb.close()
    return out


def history(old, new, day):
    return [r for r in old if r["date"] != day] + new


def archive(path, user, in_book, day):
    """Move every ticker's kept cells that are not in the book now into archive.json (added, never removed)."""
    have = json.load(open(path)) if os.path.exists(path) else {}
    for t, cells in user.items():
        if t not in in_book:
            have[t] = {**cells, "left": day}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(have, open(path, "w"), indent=1, sort_keys=True)
    return have
