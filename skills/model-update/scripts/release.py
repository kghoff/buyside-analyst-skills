"""Release (8-K Exhibit 99.1/99.2) or 10-Q Markdown tables -> lines the matcher can use.

usage: python3 release.py FILE.md [FILE2.md ...] --out release_lines.json
Each line: id (file:line), file, line (1-based), label, values (as printed, sign applied), decimals (most printed),
factor (to the model's millions; 1 for per-share lines), kind (is / bs / cf / recon / other), table.
Each table: kind, ytd (a cash-flow table without a three-month column), header, scale, scale_known (False = no
"(In millions...)" found in the caption, the header rows or an earlier table of the file: 1.0 assumed, warn the user),
bad (rows dropped because a number-looking cell could not be read; dropped rather than let later values slide),
layout ("years": period columns read from the header years; "annual": a full-year-only table, e.g. a 10-K's
2025 | 2024 | 2023, read as current year, prior year (the oldest is not read); "assumed": no years in the header, a
two-value line is read as current, prior; "unknown": more value columns than the header's periods explain, e.g.
segment columns) and
periods (the header years in column order).
Each line also has cur_i / prior_i: which of its values is the current period and which the year-ago one (None when
the table's layout can't say; match.py reports such lines, never guesses), and fy_i / fy_prior_i: the current and year-ago full-year values ('Twelve Months Ended' / 'Year Ended'
group) when the table prints them, else None. annual: the line is from an annual table (its current value is the
full year: fy_i = cur_i). balance: a cash-flow line that is a point-in-time balance (cash at the beginning / end of
the period, restricted cash in the end-of-period reconciliation), never a year-to-date flow; below_balance: a
cash-flow line below the first such balance (the supplemental tail)."""
import json
import os
import re
import sys

NUM = re.compile(r"^\(?-?[\d,]*\.?\d+\)?$")
NUMLIKE = re.compile(r"^[($-]*[\d][\d,.]*\)?$")          # looks like a number, whether or not NUM can read it
HEADER_LABEL = re.compile(r"^\((in|dollars|amounts)\b", re.I)
YEAR = re.compile(r"^(19[9]\d|20\d\d|2100)$")
DASH = {"—", "-", "–"}
YEAR_IN = re.compile(r"\b(19\d\d|20\d\d)\b")
GROUP = re.compile(r"\b(three|six|nine|twelve)\s+months|\b(quarter|year|weeks)\s+ended", re.I)
QUARTERLY = re.compile(r"\bthree\s+months|\bquarter\s+ended|\b1[2-4]\s+weeks", re.I)
FULL_YEAR = re.compile(r"\btwelve\s+months|\b(fiscal\s+)?years?\s+ended|\b5[23]\s+weeks", re.I)
SCALE = [(re.compile(r"in thousands", re.I), 0.001), (re.compile(r"in billions", re.I), 1000.0),
         (re.compile(r"in millions", re.I), 1.0)]
PER_SHARE = re.compile(r"per share|\bEPS\b", re.I)
NOT_PER_SHARE = re.compile(r"^(shares|weighted)|used (to|for|in)\b", re.I)


def per_share(label):
    """EPS and dividends per share are never scaled; share counts and the income used for EPS are."""
    return bool(PER_SHARE.search(label)) and not NOT_PER_SHARE.search(label.strip())


def _cells(line):
    return [c.strip().replace("\\", "") for c in line.strip().strip("|").split("|")]


def parse_row(line):
    """'| Purchases | (21.0 | ) |' -> ('Purchases', [-21.0], 1, raw). Percent columns are dropped.
    raw = the printed number cells; None when a number-looking cell could not be read (the row must be dropped,
    or every later value would slide one column). decimals is None for a dash-only row."""
    cells = _cells(line)
    label, vals, dec, raw = None, [], None, []
    for i, c in enumerate(cells):
        c = c.replace("$", "").strip()
        if label is None:
            if c and not NUMLIKE.match(c.replace(" ", "")) and c not in DASH:
                label = c
            continue
        if not c or c in (")", "%", ")%"):
            continue
        if c in DASH:
            vals.append(0.0)
            continue
        s = c.replace(" ", "")
        if s.endswith("%"):
            continue
        nxt = next((x.strip() for x in cells[i + 1:] if x.strip() and x.strip() != ")"), "")
        if nxt.startswith("%"):
            continue
        if NUM.match(s):
            neg = s.startswith("(") or s.startswith("-")
            body = s.strip("()").lstrip("-").replace(",", "")
            v = float(body)
            d = len(body.split(".")[1]) if "." in body else 0
            dec = d if dec is None else max(dec, d)
            vals.append(-v if neg else v)
            raw.append(s)
        elif NUMLIKE.match(s):
            raw = None
            break
    return label, vals, dec, raw


def _is_header(label, raw):
    """'(In millions, except per share data) | 2026 | 2025' is a header, not a line with values [2026, 2025]."""
    if HEADER_LABEL.match(label):
        return True
    return bool(raw) and all(YEAR.match(r) for r in raw)


def _kind(labels, caption):
    low = " ".join(labels).lower()
    cap = caption.lower()
    if "total assets" in low:
        return "bs"
    if "operating activities" in low:
        return "cf"
    if "non-gaap" in cap or "non-gaap" in low or re.search(r"(^| )gaap ", low):
        return "recon"
    if re.search(r"\b(revenues?|net sales|sales)\b", low) and re.search(r"\bnet (income|loss|earnings)\b", low):
        return "is"
    if re.search(r"statements? of (operations|income|earnings)", cap) and "comprehensive" not in cap:
        return "is"
    return "other"


def _full_year(groups, size, years):
    """(current, prior) columns of the full-year group ('Twelve Months Ended' / 'Year Ended'), or None."""
    fy = [i for i, c in enumerate(groups) if FULL_YEAR.search(c) and not QUARTERLY.search(c)]
    if len(fy) != 1:
        return None
    ys = years[fy[0] * size:(fy[0] + 1) * size]
    if len(ys) != 2 or ys[0] == ys[1]:
        return None
    cur = ys.index(max(ys))
    return fy[0] * size + cur, fy[0] * size + 1 - cur


def _layout(head_rows, kind, ytd):
    """(layout, years, (cur, prior) column of the current-period group or None, full-year column or None) from the
    header rows above the data.
    Years: the header row with the most year cells. Groups ('Three Months Ended' / 'Nine Months Ended'): the
    quarterly group is current (the year-to-date one for a year-to-date cash flow); a table whose only group is a full
    year ('Year Ended', a 10-K) is 'annual': its current value is the year's, never a quarter's. Any other table with
    no quarterly group has no quarter to enter. In the group, the latest year is current and the year before it prior
    (a 10-K's three-year tables: the oldest year is not read)."""
    rows = [[c for c in _cells(r) if c] for r in head_rows]
    years = max(([int(YEAR_IN.search(c).group(1)) for c in r if YEAR_IN.search(c)] for r in rows), key=len, default=[])
    if not years:
        return "assumed", [], None, None
    groups = max(([c for c in r if GROUP.search(c)] for r in rows), key=len, default=[])
    g, size, annual = 0, len(years), False
    if groups:
        if len(years) % len(groups):
            return "unknown", years, None, None
        size = len(years) // len(groups)
        quarterly = [i for i, c in enumerate(groups) if QUARTERLY.search(c)]
        if ytd or (kind == "cf" and not quarterly):
            g = 0
        elif quarterly:
            g = quarterly[0]
        elif len(groups) == 1 and FULL_YEAR.search(groups[0]):
            annual = True                                # full-year values only (a 10-K): they go to the year column
        else:
            return "unknown", years, None, None
    ys = years[g * size:(g + 1) * size]
    if len(ys) == 3 and groups and len(set(ys)) == 3 and max(ys) - 1 in ys and (ytd or annual):
        # a 10-K's three-year table (2025 | 2024 | 2023, 'Year Ended'): current year and the year before it
        cur, prior = ys.index(max(ys)), ys.index(max(ys) - 1)
        cp = (g * size + cur, g * size + prior)
        return "annual", years, cp, cp if annual else None
    if len(ys) != 2 or ys[0] == ys[1]:
        return "unknown", years, None, None
    cur = ys.index(max(ys))
    return "years", years, (g * size + cur, g * size + 1 - cur), _full_year(groups, size, years) if groups else None


POINT = re.compile(r"\bbeginning of\b|\bend of\b|\bbalances?\b", re.I)
RECON_BLOCK = re.compile(r"\breconciliation\b|\bend of\b|\bbeginning of\b", re.I)


def _balances(rows):
    """(point-in-time lines, lines below the first one) of a cash-flow table, as Markdown line indexes (0-based).
    Point in time: cash at the beginning / end of the period, a 'balance', and every line of the block under a
    label-only row like 'Reconciliation of cash ... end of period:' (cash, restricted cash) until the next label-only
    row. Balances are never year-to-date flows. 'Below' is the supplemental tail, where a line named like a balance
    sheet row is a balance too (above it, 'Inventory' is the change in inventory: a flow)."""
    out, below, block, seen = set(), set(), False, False
    for k, (lab, v, d, raw) in rows:
        if not lab:
            continue
        if not v:                                        # a label-only row starts a new block
            block = bool(RECON_BLOCK.search(lab))
            continue
        if seen:
            below.add(k)
        if block or POINT.search(lab):
            out.add(k)
            seen = True
    return out, below


def _mode(ds):
    ds = [d for d in ds if d is not None]
    return max(sorted(set(ds)), key=ds.count) if ds else 0


def parse_text(text, name):
    lines = text.split("\n")
    out_t, out_l = [], []
    last_scale = None                                   # a table with no "(In ...)" of its own inherits this
    i = 0
    while i < len(lines):
        if not lines[i].lstrip().startswith("|"):
            i += 1
            continue
        start = i
        while i < len(lines) and lines[i].lstrip().startswith("|"):
            i += 1
        block = list(range(start, i))
        cap, k = [], start - 1
        while k >= 0 and len(cap) < 8 and not lines[k].lstrip().startswith("|"):
            if lines[k].strip():                         # blank lines don't use up the 8
                cap.insert(0, lines[k])                  # caption = text since the previous table only
            k -= 1
        caption = "\n".join(cap)
        rows = [(k, parse_row(lines[k])) for k in block if not re.match(r"^\|\s*-{3}", lines[k].strip())]
        bad = [k + 1 for k, (lab, v, d, raw) in rows if lab and raw is None]
        is_data = lambda lab, v, raw: lab and v and raw is not None and not _is_header(lab, raw)
        data = [(k, lab, v, d) for k, (lab, v, d, raw) in rows if is_data(lab, v, raw)]
        header = "\n".join(lines[k] for k, (lab, v, d, raw) in rows if not is_data(lab, v, raw) and k + 1 not in bad)
        first = next((k for k, (lab, v, d, raw) in rows if is_data(lab, v, raw)), None)
        head_rows = [lines[k] for k, (lab, v, d, raw) in rows if first is not None and k < first and k + 1 not in bad]
        scale = next((f for rx, f in SCALE if rx.search(header)), None)
        if scale is None:
            scale = next((f for rx, f in SCALE if rx.search(caption)), None)
        known = scale is not None or last_scale is not None
        scale = scale if scale is not None else (last_scale if last_scale is not None else 1.0)
        if known:
            last_scale = scale
        if not data:
            continue
        kind = _kind([lab for _, lab, _, _ in data], caption)
        ytd = kind == "cf" and not re.search(r"three months", header, re.I)
        common = _mode([d for _, _, _, d in data])
        layout, years, cp, fyi = _layout(head_rows, kind, ytd)
        balances, below = _balances(rows) if kind == "cf" else (set(), set())
        t = len(out_t)
        out_t.append({"kind": kind, "ytd": ytd, "header": header, "scale": scale, "scale_known": known,
                      "bad": bad, "start": start + 1, "layout": layout, "periods": years})
        for k, lab, v, d in data:
            if layout in ("years", "annual") and len(v) == len(years):
                ci, pi = cp
            elif layout == "assumed" and len(v) == 2:
                ci, pi = 0, 1                            # no header years: releases print current first
            else:
                ci = pi = None
            fy_i, fy_pi = fyi if layout in ("years", "annual") and len(v) == len(years) and fyi else (None, None)
            out_l.append({"id": f"{name}:{k + 1}", "file": name, "line": k + 1, "label": lab, "values": v,
                          "decimals": common if d is None else d, "factor": 1.0 if per_share(lab) else scale,
                          "kind": kind, "table": t, "cur_i": ci, "prior_i": pi, "fy_i": fy_i, "fy_prior_i": fy_pi,
                          "annual": layout == "annual" and not ytd and ci is not None,
                          "balance": kind == "cf" and k in balances, "below_balance": k in below})
    return {"tables": out_t, "lines": out_l}


def tolerance(line):
    """Half a unit of the printed precision, in the model's units."""
    return 0.5 * 10 ** -line["decimals"] * line["factor"] + 1e-9


def parse_files(paths, root=None):
    out = {"tables": [], "lines": []}
    for p in paths:
        name = os.path.relpath(p, root).replace(os.sep, "/") if root else os.path.basename(p)   # "/" on every platform
        r = parse_text(open(p, encoding="utf-8").read(), name)
        off = len(out["tables"])
        for l in r["lines"]:
            l["table"] += off
        out["tables"] += r["tables"]
        out["lines"] += r["lines"]
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    out = args[args.index("--out") + 1]
    root = args[args.index("--root") + 1] if "--root" in args else None
    files = [a for k, a in enumerate(args) if not a.startswith("--") and args[k - 1] not in ("--out", "--root")]
    json.dump(parse_files(files, root), open(out, "w"), indent=1)
    print(out)
