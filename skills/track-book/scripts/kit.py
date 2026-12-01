# Copied from skills/market-model/scripts/kit.py (shared helper; keep in sync).
"""Small shared pieces for market-model's three tab writers: number formats, dates as Excel serials, an array
formula cell (the median by period), titles and header rows."""
import datetime as dt

from tabkit import BLACK
from xlsx import colname

PCT, PCT2, MULT, NUM, NUM0, EPS, DATE, INT, LOGF = ("0.0%", "0.00%", '0.0"x"', "#,##0.00", "#,##0", "0.00",
                                                     "yyyy-mm-dd", "0", "0.0000")
NAVY = "FF1F4E79"


def serial(day):
    """An ISO date (or a date) as an Excel serial (the 1900 system)."""
    d = dt.date.fromisoformat(day) if isinstance(day, str) else day
    return (d - dt.date(1899, 12, 30)).days


def arr(w, ref, f, fmt, expect):
    """An array formula (Ctrl-Shift-Enter), checked by verify like any formula."""
    w.sh.set(ref, "fa", f, w.style(BLACK, fmt))
    w.kinds[ref], w.fmt[ref], w.expected[ref] = "formula", fmt, expect


def title(w, ref, text, sub=None):
    w.text(ref, text, b=True, sz=14)
    if sub:
        col, row = ref[0], int(ref[1:])
        w.text(f"{col}{row + 1}", sub, i=True)


def head(w, ref, text):
    w.text(ref, text, b=True, color=NAVY)


def header_row(w, row, labels, col0=1):
    for i, t in enumerate(labels):
        if t:
            w.text(f"{colname(col0 + i)}{row}", t, b=True, wrap=True)
