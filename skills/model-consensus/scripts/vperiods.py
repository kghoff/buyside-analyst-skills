# skills/model-consensus/scripts/vperiods.py
# Copied from model-street's periods.py, Dec 2026; keep in sync.
"""Period labels as vendors print them -> the MOD form. Quarters: 'Q4-2026', '4Q-26E', '4QFY-2026', 'Q4 2026' -> 'Q4 26';
years: 'FY2026', 'FY-26E', 'FY-2026', '2026E', 'FY 2026' -> '2026'. MOD's own labels carry an E on forecast columns
('Q4 26E', '2026E'); mod_label() finds whichever form the header has. Fiscal periods are taken as labelled: both
vendors label fiscal periods the way MOD does."""
import re

_Q1 = re.compile(r"^Q([1-4])[- ]?(?:FY)?[- ]?(\d{2}|\d{4})E?$", re.I)
_Q2 = re.compile(r"^([1-4])Q(?:FY)?[- ]?(\d{2}|\d{4})E?$", re.I)
_FY = re.compile(r"^(?:FY|CY)?[- ]?(\d{2}|\d{4})E?$", re.I)


def _yy(y):
    return int(y) % 100


def norm(label):
    """'Q4 26' / '2026' / None for anything that is not a period."""
    s = str(label or "").strip()
    if not s:
        return None
    m = _Q1.match(s) or _Q2.match(s)
    if m:
        return f"Q{m.group(1)} {_yy(m.group(2)):02d}"
    m = _FY.match(s)
    if m:
        y = int(m.group(1))
        return str(y if y > 100 else 2000 + y)
    return None


def key(p):
    """Sort key (year, quarter; a fiscal year sorts after its Q4)."""
    n = norm(p)
    if n is None:
        return (0, 0)
    if n.startswith("Q"):
        return (2000 + int(n.split()[1]), int(n[1]))
    return (int(n), 5)


def is_quarter(p):
    n = norm(p)
    return bool(n and n.startswith("Q"))


def mod_label(p, labels):
    """The MOD header label for period p: the plain form or the one with an E; None when MOD has neither."""
    n = norm(p)
    if n is None:
        return None
    for cand in (n, n + "E"):
        if cand in labels:
            return cand
    return None


def after(p, last):
    """True when period p ends after period `last` (a quarter label); a fiscal year counts as after its own Q4."""
    return key(p) > key(last)
