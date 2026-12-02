# skills/model-consensus/scripts/vendors.py
# Copied from model-street, Dec 2026; keep in sync (periods.py travels with it as vperiods.py: this skill has its own periods.py).
"""Readers for the vendor model exports the Street Models tab compares against. read(path) tells the vendor from the
workbook's own content (never the file name) and returns one shape for all of them:

  {"id", "name", "kind" ("estimate": one house's forecast; "consensus": the Street's mean), "asof", "last_actual",
   "sheet", "series": {label: {"unit": "mm" | "pct" | "per_share" | "other", "row", "values": {period: v},
   "cells": {period: "Sheet!A1"}, "high"?, "low"?}}, "duplicates": {label: [rows]}, "guidance": [...]}

Periods are MOD-form ('Q4 26', '2026', see periods.py); percents become fractions so both sides read alike.
Readers never guess: a cell that is not a number is left out, a label that repeats keeps its first row and lists the
rest under duplicates. Vendor files never enter the repo; tests build synthetic workbooks of the same shape."""
import datetime as dt
import os
import re

import openpyxl
from openpyxl.utils import get_column_letter as L

import vperiods as P

UNIT_SUFFIX = [(", mm shares", "mm"), (", mm", "mm"), (", %", "pct"), (", $/share", "per_share"), (", x", "other"), (", date", "other"),
               (", period", "other"), (", days", "other"), (", bps", "other")]
VA_UNITS = {"$m": "mm", "$abs": "per_share", "%": "pct", "x": "other"}


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _text(v):
    return str(v).strip() if isinstance(v, str) and v.strip() else None


def _date(v):
    if isinstance(v, dt.datetime):
        return v.date().isoformat()
    if isinstance(v, dt.date):
        return v.isoformat()
    if isinstance(v, str):
        for f in ("%Y-%m-%d", "%d-%b-%Y", "%d %b %Y", "%m/%d/%Y"):
            try:
                return dt.datetime.strptime(v.strip()[:19].split(" 00:00")[0], f).date().isoformat()
            except ValueError:
                pass
    return None


def _grid(ws):
    return [list(r) for r in ws.iter_rows(values_only=True)]


def _find(grid, label, maxrow=40):
    """The first cell to the right of a cell whose text starts with `label` (case-insensitive), in the top rows."""
    for r in grid[:maxrow]:
        for j, v in enumerate(r):
            if isinstance(v, str) and v.strip().lower().startswith(label.lower()):
                return next((x for x in r[j + 1:] if x is not None and str(x).strip() != ""), None)
    return None


def _first_label(row, upto=4):
    return next((_text(v) for v in row[:upto] if _text(v)), None)


# ----------------------------------------------------------------------------------------------- Canalyst
def _canalyst_unit(label):
    low = label.lower()
    for suf, unit in UNIT_SUFFIX:
        if low.endswith(suf):
            return unit, label[: -len(suf)].strip()
    if "per share" in low or re.search(r"\beps\b", low):
        return "per_share", label
    return "other", label


def read_canalyst(wb, path):
    ws = wb["Model"]
    grid = _grid(ws)
    hdr = grid[4]                                                     # row 5: FY2009 .. Q4-2027 .. FY2030
    cols = {j: P.norm(v) for j, v in enumerate(hdr) if j >= 2 and P.norm(v)}
    series, dups, lower = {}, {}, {}                                  # lower: label.lower() -> first spelling
    for i, row in enumerate(grid[5:], start=6):
        label = _first_label(row)
        if not label or label.lower().startswith("consensus estimate"):
            continue                          # the file's Bloomberg consensus rows are another source, not this vendor's model
        vals = {cols[j]: row[j] for j in cols if j < len(row) and _num(row[j])}
        if not vals:
            continue
        unit, name = _canalyst_unit(label)
        if name.lower() in lower:
            dups.setdefault(lower[name.lower()], []).append(i)
            continue
        lower[name.lower()] = name
        series[name] = {"unit": unit, "row": i, "values": vals,
                        "cells": {cols[j]: f"Model!{L(j + 1)}{i}" for j in cols if j < len(row) and _num(row[j])}}
    front = _grid(wb["Front Page"]) if "Front Page" in wb.sheetnames else []
    guide_ws = wb["Guidance"] if "Guidance" in wb.sheetnames else None
    ggrid = _grid(guide_ws) if guide_ws else []
    last = _find(ggrid, "Most Recent Period") if ggrid else None
    out = {"id": "canalyst", "name": "Canalyst (AlphaSense)", "kind": "estimate", "file": path, "sheet": "Model",
           "asof": _date(_find(front, "Updated")) if front else None,
           "last_actual": P.norm(last) if last else None, "series": series, "duplicates": dups,
           "guidance": _canalyst_guidance(ggrid)}
    return out


def _canalyst_guidance(grid):
    """Forward guidance rows from the Guidance tab: [{type, item, period, low, high, mid, date, source}]."""
    hi = next((i for i, r in enumerate(grid) if "Type" in [_text(v) for v in r] and "Low" in [_text(v) for v in r]), None)
    if hi is None:
        return []
    h = {}
    for j, v in enumerate(grid[hi]):
        t = _text(v)
        if t and t not in h:
            h[t] = j
    out = []
    for r in grid[hi + 1:]:
        g = lambda name: r[h[name]] if name in h and h[name] < len(r) else None   # noqa: E731
        if _text(g("Type")) != "Forward":
            continue
        out.append({"type": "Forward", "item": _text(g("Item")), "period": P.norm(g("Fiscal Period")) or _text(g("Fiscal Period")),
                    "low": g("Low") if _num(g("Low")) else None, "high": g("High") if _num(g("High")) else None,
                    "mid": g("Mid") if _num(g("Mid")) else None, "date": _date(g("Date")), "source": _text(g("Link"))})
    return out


# ----------------------------------------------------------------------------------------------- Visible Alpha
def _va_unit(u):
    return VA_UNITS.get(str(u or "").strip().lower(), "other")


def _va_value(v, unit):
    return v / 100.0 if unit == "pct" else v


def _label_cols(grid, start):
    """(label column, unit column): the first column holding text in the data rows, and the one after it."""
    for r in grid[start:start + 60]:
        for j, v in enumerate(r):
            if isinstance(v, str) and re.search(r"[a-z]", v, re.I) and j + 1 < len(r) and _text(r[j + 1]) \
                    and str(r[j + 1]).strip().lower() in VA_UNITS:
                return j, j + 1
    return 2, 3


def read_va_tear(wb, path):
    name = next(s for s in wb.sheetnames if s.lower().startswith("pre-earning"))
    grid = _grid(wb[name])
    hi = next(i for i, r in enumerate(grid) if sum(1 for v in r if P.norm(v)) >= 3)
    kind, sub = grid[hi + 1], grid[hi + 2]
    cols = {}
    for j, v in enumerate(grid[hi]):
        p = P.norm(v)
        if not p:
            continue
        k = _text(kind[j]) if j < len(kind) else None
        s = _text(sub[j]) if j < len(sub) else None
        if k == "VA Actuals" or (k == "Consensus" and s == "Current"):
            cols[j] = p
    lc, uc = _label_cols(grid, hi + 3)
    series, dups, lower = {}, {}, {}
    for i, row in enumerate(grid[hi + 3:], start=hi + 4):
        label = _text(row[lc]) if lc < len(row) else None
        if not label:
            continue
        unit = _va_unit(row[uc] if uc < len(row) else None)
        vals = {cols[j]: _va_value(row[j], unit) for j in cols if j < len(row) and _num(row[j])}
        if not vals:
            continue
        if label.lower() in lower:
            dups.setdefault(lower[label.lower()], []).append(i)
            continue
        lower[label.lower()] = label
        series[label] = {"unit": unit, "row": i, "values": vals,
                         "cells": {cols[j]: f"{name}!{L(j + 1)}{i}" for j in cols if j < len(row) and _num(row[j])}}
    key = _grid(wb["Key"]) if "Key" in wb.sheetnames else []
    asof = _date(_find(key, "Consensus Calculated", 80)) if key else None
    return {"id": "va_consensus", "name": "Visible Alpha consensus", "kind": "consensus", "file": path, "sheet": name,
            "asof": asof, "last_actual": _va_last_actual(grid[hi], kind), "series": series, "duplicates": dups, "guidance": []}


def _va_last_actual(hdr, kind):
    acts = [P.norm(v) for j, v in enumerate(hdr) if P.norm(v) and j < len(kind) and _text(kind[j]) == "VA Actuals" and P.is_quarter(v)]
    return max(acts, key=P.key) if acts else None


def read_va_lim(wb, path):
    """Line Item Monitor: 'Trend' (consensus values) and 'Dispersion' (max / consensus / min) sheets."""
    series, dups, asof = {}, {}, None
    for sname, which in (("Trend", "value"), ("Dispersion", "range")):
        if sname not in wb.sheetnames:
            continue
        grid = _grid(wb[sname])
        if asof is None:
            asof = _date(_find(grid, "As Of"))
        hi = next((i for i, r in enumerate(grid) if sum(1 for v in r if P.norm(v)) >= 2), None)
        if hi is None:
            continue
        sub = grid[hi + 1]
        cur, cols = None, {}
        for j, v in enumerate(grid[hi]):
            if P.norm(v):
                cur = P.norm(v)
            s = str(sub[j]).strip().lower() if j < len(sub) and sub[j] is not None else ""
            if cur and s in ("value", "max", "min", "consensus"):
                cols[j] = (cur, s)
        lc, uc = _label_cols(grid, hi + 2)
        for i, row in enumerate(grid[hi + 2:], start=hi + 3):
            label = _text(row[lc]) if lc < len(row) else None
            if not label or not any(j < len(row) and _num(row[j]) for j in cols):
                continue
            unit = _va_unit(row[uc] if uc < len(row) else None)
            ent = series.get(label)
            if ent is None:
                if which == "range" and label not in series:
                    ent = series[label] = {"unit": unit, "row": i, "values": {}, "cells": {}}
                elif which == "value":
                    ent = series[label] = {"unit": unit, "row": i, "values": {}, "cells": {}}
            elif which == "value" and ent["values"]:
                dups.setdefault(label, []).append(i)
                continue
            for j, (p, s) in cols.items():
                if j >= len(row) or not _num(row[j]):
                    continue
                v = _va_value(row[j], unit)
                if s in ("value", "consensus"):
                    ent["values"].setdefault(p, v)
                    ent["cells"].setdefault(p, f"{sname}!{L(j + 1)}{i}")
                else:
                    ent.setdefault("high" if s == "max" else "low", {})[p] = v
    return {"id": "va_consensus", "name": "Visible Alpha consensus", "kind": "consensus", "file": path, "sheet": "Trend",
            "asof": asof, "last_actual": None, "series": series, "duplicates": dups, "guidance": []}


# ----------------------------------------------------------------------------------------------- front door
def read(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        names = wb.sheetnames
        if "Model" in names and "Guidance" in names:
            return read_canalyst(wb, path)
        if any(s.lower().startswith("pre-earning") for s in names):
            return read_va_tear(wb, path)
        if "Trend" in names:
            top = " ".join(str(c) for r in wb["Trend"].iter_rows(min_row=1, max_row=6, values_only=True) for c in r if c)
            if "line item monitor" in top.lower():
                return read_va_lim(wb, path)
        return None
    finally:
        wb.close()


def merge(a, b):
    """Two files of the same vendor: a's series first, b fills labels and periods a lacks and adds its high / low."""
    out = {**a, "series": {k: dict(v) for k, v in a["series"].items()}, "files": [a.get("file"), b.get("file")]}
    for label, ent in b["series"].items():
        cur = out["series"].get(label)
        if cur is None:
            out["series"][label] = dict(ent)
            continue
        for p, v in ent["values"].items():
            cur["values"].setdefault(p, v)
            cur["cells"].setdefault(p, ent["cells"].get(p))
        for k in ("high", "low"):
            if ent.get(k):
                cur[k] = {**ent[k], **cur.get(k, {})}
    out["asof"] = max(x for x in (a.get("asof"), b.get("asof")) if x) if (a.get("asof") or b.get("asof")) else None
    out["last_actual"] = a.get("last_actual") or b.get("last_actual")
    out["guidance"] = (a.get("guidance") or []) + (b.get("guidance") or [])
    return out


def is_estimate(vendor, period):
    """True when `period` ends after the vendor's last reported quarter (unknown last actual: False)."""
    return bool(vendor.get("last_actual")) and P.after(period, vendor["last_actual"])


if __name__ == "__main__":
    import json
    import sys
    for p in sys.argv[1:]:
        v = read(p)
        print(os.path.basename(p), "->", None if v is None else {k: v[k] for k in ("id", "asof", "last_actual")},
              "series:", 0 if v is None else len(v["series"]), "dups:", 0 if v is None else len(v["duplicates"]))
        if v and "--json" in sys.argv:
            json.dump(v, open(os.path.splitext(os.path.basename(p))[0] + ".vendor.json", "w"), indent=1, default=str)
