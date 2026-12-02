"""The subject company's point-in-time fundamentals (free path, spec §3.1).

A reported quarter becomes known the day after its full-results release date (Px Events column B): the as-of rule
model-price-history uses, so there's no hindsight. TTM = the last four reported quarters. Each value comes with the
formula behind it (MOD cells) so build.py writes live formulas. Rows are found by label within their statement
section, the way model-dcf finds them."""
import contextlib
import datetime as dt
import re

import openpyxl
from openpyxl.utils import column_index_from_string as ci

import valbasis
from modmap import ModMap

ROLES = [  # (name, section regex, label regex, required): the same anchors as model-dcf/scripts/context.py
    ("rev", r"^income statement:?$", r"^revenue", True),
    ("gp", r"^income statement:?$", r"^gross profit", True),
    ("oi", r"^income statement:?$", r"^operating income", True),
    ("shares", r"^income statement:?$", r"^shares, diluted", True),
    ("eps_gaap", r"^income statement:?$", r"^eps, diluted", True),
    ("eps_ng", r"^non-gaap", r"non-gaap eps, diluted", False),
    ("ebitda_ng", r"^non-gaap", r"^adjusted ebitda", False),
    ("da", r"operating activities", r"depreciation", True),
    ("cash", r"^assets", r"^cash", True),
    ("st", r"^assets", r"short-term (marketable|investments)|marketable securities", False),
]
DEBT = r"debt|notes|borrowing|convertible|credit facilit|commercial paper|finance lease|loan"
NOT_DEBT = r"^total|accounts payable|operating lease|interest payable|accrued|deferred"
FCF = r"free cash flow$"                      # the last match: the FREE CASH FLOW section sits lowest in MOD
FCF_SBC = r"^fcf after sbc$"                  # FCF - SBC (model-ratios, 2026-11-28): the FCF a yield is judged on
METRICS = ("rev", "gp", "ebitda", "eps", "fcf")
MILLIONS = r"(?i)\b(\$\s*)?(m|mm|mn|mil|millions?)\b"                    # MOD's unit column (C) for revenue and shares should say millions


def unit_notes(mm, R):
    """A warning for each of the revenue and shares rows whose MOD unit (column C) is present and not millions."""
    unit = {i: c for i, _, c in mm.lines}
    return [f"MOD's {name} row says its unit is {unit[R[k]]!r}, not millions; the multiples assume millions. Check the "
            "row's unit." for k, name in (("rev", "revenue"), ("shares", "diluted shares"))
            if unit.get(R[k]) and not re.search(MILLIONS, str(unit[R[k]]))]


def norm(t):
    return " ".join(t.lower().replace("(-)", "").replace("(+)", "").replace("(+/-)", "").split())


def find_rows(mm):
    lines = [(r, k.split(" | ", 1)[0].lower(), norm(re.sub(r" #\d+$", "", k.split(" | ", 1)[1])))
             for k, r in mm.keys.items()]
    out, missing = {}, []
    for name, sec, lab, req in ROLES:
        hit = next((r for r, s, l in lines if re.search(sec, s) and re.search(lab, l)), None)
        if hit is not None:
            out[name] = hit
        elif req:
            missing.append(name)
    fcf = [r for r, s, l in lines if re.search(FCF, l)]
    if fcf:
        out["fcf"] = fcf[-1]
    else:
        missing.append("fcf")
    sbc = [r for r, s, l in lines if re.search(FCF_SBC, l)]
    if sbc:
        out["fcf_sbc"] = sbc[-1]
    out["debt"] = [r for r, s, l in lines if "liabilities" in s and re.search(DEBT, l) and not re.search(NOT_DEBT, l)]
    if missing:
        raise SystemExit("model-multiples: MOD has no row for " + ", ".join(missing) + ". It looks for these by label "
                         "within their statement section (as model-dcf does). Check the row labels in the model.")
    return out


def fcf_row(R):
    """MOD's "FCF after SBC" row when the model has it; else the plain FCF row (SBC added back; build.py warns)."""
    return R.get("fcf_sbc", R["fcf"])


def _wb(x, data_only=True):
    """An openpyxl read-only workbook from a path, or the workbook itself if already open."""
    return x if hasattr(x, "worksheets") else openpyxl.load_workbook(x, read_only=True, data_only=data_only)


@contextlib.contextmanager
def _open(x, data_only=True):
    """_wb, closed after use when it was opened here: read-only keeps the file open (Windows locks it)."""
    wb = _wb(x, data_only)
    try:
        yield wb
    finally:
        if wb is not x:
            wb.close()


def eps_basis(model):
    """The GAAP / non-GAAP choice the user made in model-price-history, read from Px Data's P/E header."""
    with _open(model) as wb:
        hdr = next(wb["Px Data"].iter_rows(min_row=4, max_row=4, values_only=True))
    pe = next((str(h) for h in hdr if h and str(h).startswith("P/E")), "")
    return "ng" if "non-gaap" in pe.lower() else "gaap"


def val_basis(model):
    """valbasis.choose on MOD: which EPS and EBITDA keep stock compensation as a cost (R-110)."""
    with _open(model) as wb:
        return valbasis.choose(valbasis.lines(wb["MOD"]))


def eps_pick(R, basis, vb):
    """(MOD row, basis text) the P/E divides by. Px Data on GAAP: GAAP diluted. On non-GAAP: valbasis's EPS (the
    "(SBC as a cost)" row, else non-GAAP EPS when its bridge adds no SBC back or on an older model, with a warning)."""
    if basis != "ng":
        return R["eps_gaap"], "GAAP"
    if vb["eps"]["row"] is None:
        raise SystemExit("model-multiples: Px Data uses non-GAAP EPS but MOD has no 'Non-GAAP EPS, Diluted' row. Add "
                         "the row (run /model-kpis) or rebuild Px Data on the GAAP basis.")
    return vb["eps"]["row"], vb["eps"]["text"]


def ebitda_pick(R, basis, vb):
    """([MOD rows summed], basis text): on non-GAAP, valbasis's EBITDA (the "(SBC as a cost)" row, else Adjusted
    EBITDA); on GAAP or with no Adjusted EBITDA row, operating income + D&A (SBC already a cost)."""
    if basis == "ng" and vb["ebitda"]["row"] is not None:
        return [vb["ebitda"]["row"]], vb["ebitda"]["text"]
    return [R["oi"], R["da"]], "EBITDA = operating income + D&A"


def basis_notes(basis, vb):
    """Plain-English lines for the build summary: which EPS and EBITDA, why, and any fallback warning."""
    if basis != "ng":
        return ["EPS: GAAP diluted (Px Data's basis), where stock compensation is already a cost.",
                "EBITDA: operating income + D&A (GAAP), where stock compensation is already a cost."]
    out = [f"EPS: {vb['eps']['text']}. {vb['eps']['why']}", f"EBITDA: {vb['ebitda']['text']}. {vb['ebitda']['why']}"]
    return out + [w for w in (vb["eps"]["warning"], vb["ebitda"]["warning"]) if w]


def grid(values, maxrow):
    with _open(values) as wb:
        return {i: list(r) for i, r in enumerate(wb["MOD"].iter_rows(min_row=1, max_row=maxrow, values_only=True), 1)}


def num(g, row, col):
    line = g.get(row, [])
    k = ci(col) - 1
    v = line[k] if k < len(line) else None
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def release_dates(model):
    out = {}
    with _open(model) as wb:
        for r, (a, b) in enumerate(wb["Px Events"].iter_rows(min_row=5, max_col=2, values_only=True), 5):
            if a and isinstance(b, dt.datetime):
                out[str(a).strip()] = (b.date(), r)
    return out


def next_q(p):
    n, yy = p.split()
    n, yy = int(n[1]), int(yy[:2])
    return f"Q{n + 1} {yy:02d}" if n < 4 else f"Q1 {(yy + 1) % 100:02d}"


def quarters(model, values):
    """([{label, date, pxe_row, rev|gp|ebitda|eps|eps_gaap|fcf|shares|net_debt: (value, formula)}], notes) for reported quarters
    with a release date and four consecutive quarters of history. values = a recalculated copy of the model
    (lo.recalc). notes = plain-English judgment calls. A TTM or net debt with a missing cell is NM (None, and NA() in
    the formula). eps is on Px Data's basis; eps_gaap is always GAAP, because the S&P and XBRL peer P/Es are on
    reported earnings and the relative rows compare GAAP with GAAP."""
    with _open(model) as mwb, _open(values) as vwb:
        mm = ModMap(model)
        R = find_rows(mm)
        basis = eps_basis(mwb)
        notes = unit_notes(mm, R)
        vb = val_basis(mwb)                             # R-110: the EPS and EBITDA that keep SBC as a cost
        eps_row, _ = eps_pick(R, basis, vb)
        ebitda_rows, _ = ebitda_pick(R, basis, vb)
        notes += basis_notes(basis, vb)
        if basis == "ng" and vb["ebitda"]["row"] is None:
            notes.append("EBITDA = operating income + D&A (no Adjusted EBITDA row in MOD)")
        g = grid(vwb, max(v for k, v in R.items() if k != "debt") + 5)
        rel = release_dates(mwb)
    qs = [p for p in mm.order if mm.is_q(p) and not p.endswith("E")]
    ref = lambda p, row: f"MOD!${mm.col(p)}${row}"
    out = []
    for i, p in enumerate(qs):
        if p not in rel or i < 3:
            continue
        last4 = qs[i - 3:i + 1]
        for a, b in zip(last4, last4[1:]):
            if b != next_q(a):
                raise SystemExit(f"model-multiples: MOD has no column for {next_q(a)} between {a} and {b}; TTM would "
                                 "span five quarters. Add the column or tell Claude which quarters to use.")

        def ttm(rows):
            cells = [(q, row) for q in last4 for row in rows]
            vals = [num(g, row, mm.col(q)) for q, row in cells]
            refs = [ref(q, row) for q, row in cells]
            f = f"IF(COUNT({','.join(refs)})={len(refs)},{'+'.join(refs)},NA())"
            return (sum(vals) if all(v is not None for v in vals) else None, f)

        debt = sum(num(g, r, mm.col(p)) or 0 for r in R["debt"])          # a blank debt cell = no balance
        cash = [num(g, R["cash"], mm.col(p)), num(g, R["st"], mm.col(p)) if "st" in R else 0]
        body = ("+".join(ref(p, r) for r in R["debt"]) or "0") + f"-{ref(p, R['cash'])}" + \
            (f"-{ref(p, R['st'])}" if "st" in R else "")
        nd_f = f"IF(ISNUMBER({ref(p, R['cash'])}),{body},NA())"
        out.append({"label": p, "date": rel[p][0], "pxe_row": rel[p][1],
                    "rev": ttm([R["rev"]]), "gp": ttm([R["gp"]]), "ebitda": ttm(ebitda_rows), "eps": ttm([eps_row]),
                    "eps_gaap": ttm([R["eps_gaap"]]),
                    "fcf": ttm([fcf_row(R)]),
                    "shares": (num(g, R["shares"], mm.col(p)), ref(p, R["shares"])),
                    "net_debt": (debt - (cash[0] or 0) - (cash[1] or 0) if cash[0] is not None else None, nd_f)})
    return sorted(out, key=lambda q: q["date"]), notes


def asof(dates, day, strict=True):
    """Index of the last date before `day` (strict: release day itself doesn't count, like MATCH(day-1, dates, 1)),
    or None."""
    k = None
    for i, d in enumerate(dates):
        if d < day if strict else d <= day:
            k = i
        else:
            break
    return k


def weekly(model):
    """[(date, close, Px Data row, close column letter)]: the last trading day of each ISO week."""
    from openpyxl.utils import get_column_letter
    out = {}
    with _open(model) as wb:
        ws = wb["Px Data"]
        hdr = next(ws.iter_rows(min_row=4, max_row=4, values_only=True))
        cc = next(i for i, h in enumerate(hdr) if h and str(h).endswith(" close"))
        for r, row in enumerate(ws.iter_rows(min_row=5, max_col=cc + 1, values_only=True), 5):
            d, c = row[0], row[cc]
            if isinstance(d, dt.datetime) and isinstance(c, (int, float)):
                out[d.date().isocalendar()[:2]] = (d.date(), c, r, get_column_letter(cc + 1))
    return [out[k] for k in sorted(out)]
