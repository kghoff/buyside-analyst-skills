# skills/model-earnings-before/scripts/links.py
"""Links to the other tabs the preview reads, found by their labels: Multiples (P/E today and its 5-year min,
median, max and percentile), Consensus (the mean row: EPS and revenue for next quarter, this year and next year,
and the latest snapshot date; the high, low, count and broker estimates behind the mean) and Filings Charts (each 'Guidance vs actual' block's last 4 years)."""
from openpyxl.utils import column_index_from_string as ci, get_column_letter as L

import earnmath as em

MEAN_COLS = {"eps_q": "J", "eps_fy": "K", "eps_fy1": "L", "rev_q": "M", "rev_fy": "N", "rev_fy1": "O"}  # model-consensus BT
GUIDE = "Guidance vs actual: "
SPREAD_KEYS = ("eps_q", "eps_fy", "rev_q", "rev_fy")   # the quarter being reported and this fiscal year (R-150)


def col_a(g):
    return sorted((r, str(v).strip()) for (r, c), v in g.items() if c == 1 and isinstance(v, str))


def multiples(g):
    a = col_a(g)
    hdr = next((r for r, t in a if t == "Metric"), None)
    if hdr is None:
        return {}
    heads = {str(v).strip(): c for (r, c), v in g.items() if r == hdr and isinstance(v, str)}
    pe = next((r for r, t in a if r > hdr and t == "P/E"), None)
    out = {}
    for name, head in (("pe_today", "Today"), ("pe_min5", "5 years min"), ("pe_med5", "5 years median"),
                       ("pe_max5", "5 years max"), ("pe_pct", "5 years percentile")):
        c = heads.get(head)
        v = g.get((pe, c)) if pe and c else None
        if em._n(v):
            out[name] = {"ref": f"Multiples!${L(c)}${pe}", "value": v}
    return out


def _label_row(g, text, below=0):
    return next((r for (r, c), v in sorted(g.items()) if c == 2 and r > below and isinstance(v, str)
                 and v.strip() == text), None)


def _cols(g, row):
    """{key: (column letter, header)} for the estimate columns, read from the header text model-consensus repeats
    in the row above the mean ('EPS <next Q>', 'EPS <FY>', 'EPS <FY+1>', then 'Rev ...' the same), left to right.
    Without those headers: the columns model-consensus writes today (MEAN_COLS)."""
    heads = sorted((c, str(v).strip()) for (r, c), v in g.items() if r == row - 1 and isinstance(v, str))
    out = {}
    for pre, keys in (("EPS ", ("eps_q", "eps_fy", "eps_fy1")), ("Rev ", ("rev_q", "rev_fy", "rev_fy1"))):
        hit = [(c, h) for c, h in heads if h.startswith(pre)]
        if len(hit) == 3:
            out.update({k: (L(c), h) for k, (c, h) in zip(keys, hit)})
    return out or {k: (col, None) for k, col in MEAN_COLS.items()}


def consensus(g):
    out = {}
    row = _label_row(g, "Consensus mean")
    if row:
        for k, (col, _) in _cols(g, row).items():
            v = g.get((row, ci(col)))
            if em._n(v):
                out[k] = {"ref": f"Consensus!${col}${row}", "value": v}
    top = next((r for r, t in col_a(g) if t.startswith("5. CONSENSUS SNAPSHOTS")), None)
    snaps = []
    if top:
        cs = next((c for (r, c), v in g.items() if r == top + 1 and v == "Snapshot"), None)
        r = top + 2
        while cs and g.get((r, cs)) is not None:
            snaps.append(str(g[(r, cs)])[:10])
            r += 1
    out["snapshot"] = max(snaps) if snaps else None
    return out


def dispersion(g, keys=SPREAD_KEYS):
    """R-150 / R-160, how spread out the Street is: for the quarter being reported and this fiscal year (EPS and
    revenue), the Consensus tab's mean, high, low and '# of estimates' cells (rows by their column-B label under
    the mean, columns by header), and each broker's own typed estimate from the broker table above (rows between
    the 'Firm' header and the first blank firm). A report whose 'Estimates from' says '(stale)' is left out: it is
    not today's Street. {key: {head, mean, high, low, n: {ref, value} or None, brokers: [{firm, ref, value}],
    stale: [firm]}}."""
    mean = _label_row(g, "Consensus mean")
    if not mean:
        return {}
    rows = {k: _label_row(g, t, mean) for k, t in (("high", "Consensus high"), ("low", "Consensus low"),
                                                    ("n", "# of estimates"))}
    rows = {k: r for k, r in rows.items() if r and r - mean <= 6}
    cols = _cols(g, mean)
    top = max((r for (r, c), v in g.items() if c == 2 and r < mean and v == "Firm"), default=None)
    src = next((c for (r, c), v in g.items() if r == top and v == "Estimates from"), None) if top else None
    firms = []
    if top:
        r = top + 1
        while str(g.get((r, 2)) or "").strip():
            firms.append(r)
            r += 1
    cell = lambda r, col: ({"ref": f"Consensus!${col}${r}", "value": g[(r, ci(col))]}   # noqa: E731
                           if r and em._n(g.get((r, ci(col)))) else None)
    out = {}
    for k in keys:
        if k not in cols:
            continue
        col, head = cols[k]
        brokers, stale = [], []
        for r in firms:
            c = cell(r, col)
            if not c:
                continue
            if src and "(stale)" in str(g.get((r, src)) or ""):
                stale.append(str(g[(r, 2)]).strip())
            else:
                brokers.append({"firm": str(g[(r, 2)]).strip(), **c})
        out[k] = {"head": head or k, "mean": cell(mean, col), **{x: cell(rows.get(x), col) for x in ("high", "low", "n")},
                  "brokers": brokers, "stale": stale}
    return out


def guidance(g):
    blocks = []
    for (r, c), v in sorted(g.items()):
        if not (c == 2 and isinstance(v, str) and v.startswith(GUIDE)):
            continue
        hr = next((x for x in range(r + 1, r + 6) if g.get((x, 2)) == "Fiscal year"), None)
        if hr is None:
            continue
        heads = {str(x).strip(): cc for (rr, cc), x in g.items() if rr == hr and isinstance(x, str)}
        cv, cn = heads.get("vs first mid"), heads.get("Changes")
        if not cv:
            continue
        rows, k = [], hr + 1
        while g.get((k, 2)) not in (None, ""):
            rows.append({"year": str(g[(k, 2)]),
                         "vs_mid": {"ref": f"'Filings Charts'!${L(cv)}${k}", "value": g.get((k, cv))},
                         "changes": {"ref": f"'Filings Charts'!${L(cn)}${k}", "value": g.get((k, cn))} if cn else None})
            k += 1
        rows = rows[-4:]
        blocks.append({"title": v[len(GUIDE):], "rows": rows,
                       "habitual": em.flag_text(em.habitual([x["vs_mid"]["value"] for x in rows]))})
    return blocks[:3]
