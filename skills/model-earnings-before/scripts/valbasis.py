"""Which EPS and which EBITDA a valuation prices (R-110: stock compensation is a real cost).

Canonical copy: model-kpis/scripts/valbasis.py. Identical copies (keep in sync; model-kpis/tests/test_sbc_cost.py
fails if one drifts) in model-price-history, model-valuation, model-multiples, model-short and model-earnings-before.

Whether "non-GAAP" adds SBC back differs by company and by metric, so this reads the bridges /model-kpis built in
MOD's NON-GAAP METRICS section; it never assumes. For EPS and for EBITDA, in order:
  1. the "(SBC as a cost)" row /model-kpis writes when a bridge adds SBC back;
  2. else the non-GAAP row, when its bridge has no SBC item (it already keeps SBC as a cost);
  3. else GAAP (EPS, diluted; EBITDA = operating income + D&A), where SBC is a cost.
A model built before the "(SBC as a cost)" rows existed (2026-11-28), whose bridge adds SBC back, keeps today's
choice (the non-GAAP row) with a warning to rerun /model-kpis, so an older model keeps working.

    lines = valbasis.lines(ws)        # any openpyxl worksheet (read-only or not): MOD
    vb = valbasis.choose(lines)       # {"eps": {...}, "ebitda": {...}}
Each pick: basis ("sbc_cost" / "non_gaap" / "gaap"), row (None for GAAP: the caller uses its own GAAP rows),
label, text (a short basis name for labels), why (one sentence for notes and the build summary), warning (or None).
"""
import re

SBC_ITEM = re.compile(r"\bsbc\b|stock[- ]based comp|share[- ]based comp|stock comp|equity[- ]based comp")
SBC_COST = re.compile(r"\(sbc as a cost\)$")
NI_END = re.compile(r"^(non-gaap|adjusted) net income$")
EBITDA_END = re.compile(r"^(adjusted|non-gaap) ebitda$")
EPS_NG = re.compile(r"^(non-gaap|adjusted) (diluted )?eps(, diluted)?$")
EPS_SBC = re.compile(r"eps.*\(sbc as a cost\)$")
EBITDA_SBC = re.compile(r"ebitda.*\(sbc as a cost\)$")
EPS_SBC_LABEL = "Non-GAAP EPS (SBC as a cost)"
EBITDA_SBC_LABEL = "Adjusted EBITDA (SBC as a cost)"


def norm(s):
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def lines(ws):
    """[(row, column A, column B)] of a worksheet, every row, in order."""
    return [(r, str(a or "").strip(), str(b or "").strip())
            for r, (a, b) in enumerate(ws.iter_rows(min_col=1, max_col=2, values_only=True), 1)]


def _is_title(a):
    a = a.strip()
    return bool(a) and a == a.upper() and not a.endswith(":") and "MODEL" not in a.upper() and \
        any(ch.isalpha() for ch in a)


def section(lns, title="NON-GAAP METRICS"):
    """[(row, label)] of column B inside the section (title row excluded), or [] when MOD has no such section."""
    out, inside = [], False
    for r, a, b in lns:
        if _is_title(a):
            if inside:
                break
            inside = norm(a).startswith(norm(title))
            continue
        if inside:
            out.append((r, b))
    return out


def blocks(sec):
    """Runs of consecutive rows with a column-B label: [[(row, label)], ...]."""
    out, cur = [], []
    for r, b in sec:
        if b:
            cur.append((r, b))
        elif cur:
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    return out


def bridge(blks, end_re):
    """{"end": row, "end_label", "sbc": [rows of SBC items before the end], "rows": [(row, label)]} for the block
    whose end label matches and is not its first row (the EPS block starts with a link to non-GAAP net income),
    or None."""
    for blk in blks:
        for i, (r, b) in enumerate(blk):
            if i and end_re.search(norm(b)):
                sbc = [rr for rr, bb in blk[:i] if SBC_ITEM.search(norm(bb)) and not SBC_COST.search(norm(bb))]
                return {"end": r, "end_label": b, "sbc": sbc, "rows": blk}
    return None


def find(sec, rx):
    return next(((r, b) for r, b in sec if rx.search(norm(b))), None)


def read(lns):
    """Everything about MOD's NON-GAAP METRICS a producer or a consumer needs, by label."""
    sec = section(lns)
    blks = blocks(sec)
    return {"section": bool(sec), "ni": bridge(blks, NI_END), "ebitda": bridge(blks, EBITDA_END),
            "eps_ng": find(sec, EPS_NG), "eps_sbc": find(sec, EPS_SBC), "ebitda_sbc": find(sec, EBITDA_SBC)}


def _pick(basis, row, label, text, why, warning=None):
    return {"basis": basis, "row": row, "label": label, "text": text, "why": why, "warning": warning}


def choose(lns):
    m = read(lns)
    # ---- EPS
    if m["eps_sbc"]:
        eps = _pick("sbc_cost", *m["eps_sbc"], "non-GAAP, SBC as a cost",
                    f"MOD's '{m['eps_sbc'][1]}' row: the company's non-GAAP EPS with its stock-compensation add-back "
                    "taken back out after tax (R-110).")
    elif m["eps_ng"] and m["ni"] and not m["ni"]["sbc"]:
        eps = _pick("non_gaap", *m["eps_ng"], "non-GAAP, SBC as a cost",
                    f"MOD's '{m['eps_ng'][1]}' row: the non-GAAP net income bridge adds no stock compensation back, so "
                    "the company's non-GAAP EPS already keeps it as a cost (R-110).")
    elif m["eps_ng"] and m["ni"]:
        eps = _pick("non_gaap", *m["eps_ng"], "non-GAAP, SBC added back",
                    f"MOD's '{m['eps_ng'][1]}' row, kept from before: the model has no '{EPS_SBC_LABEL}' row.",
                    f"MOD's non-GAAP net income bridge adds stock compensation back and MOD has no '{EPS_SBC_LABEL}' "
                    "row (a model built before 2026-11-28), so EPS stays the company's non-GAAP EPS, which flatters "
                    "the P/E. Rerun /model-kpis to add the row, then this skill.")
    elif m["eps_ng"]:
        eps = _pick("non_gaap", *m["eps_ng"], "non-GAAP",
                    f"MOD's '{m['eps_ng'][1]}' row, kept from before.",
                    "MOD has a non-GAAP EPS row but no non-GAAP net income bridge to read, so whether it adds stock "
                    "compensation back is unknown. Rerun /model-kpis to rebuild the bridge.")
    else:
        eps = _pick("gaap", None, "EPS, diluted", "GAAP diluted",
                    "MOD has no non-GAAP EPS row, so GAAP diluted EPS, where stock compensation is already a cost.")
    # ---- EBITDA
    adj = (m["ebitda"]["end"], m["ebitda"]["end_label"]) if m["ebitda"] else None
    if m["ebitda_sbc"]:
        ebitda = _pick("sbc_cost", *m["ebitda_sbc"], "adjusted EBITDA, SBC as a cost",
                       f"MOD's '{m['ebitda_sbc'][1]}' row: Adjusted EBITDA with its stock-compensation add-back taken "
                       "back out (R-110).")
    elif adj and not m["ebitda"]["sbc"]:
        ebitda = _pick("non_gaap", *adj, "adjusted EBITDA, SBC as a cost",
                       f"MOD's '{adj[1]}' row: its bridge adds no stock compensation back, so it already keeps it as "
                       "a cost (R-110).")
    elif adj:
        ebitda = _pick("non_gaap", *adj, "adjusted EBITDA, SBC added back",
                       f"MOD's '{adj[1]}' row, kept from before: the model has no '{EBITDA_SBC_LABEL}' row.",
                       f"MOD's Adjusted EBITDA bridge adds stock compensation back and MOD has no '{EBITDA_SBC_LABEL}' "
                       "row (a model built before 2026-11-28), so EV/EBITDA flatters the stock. Rerun /model-kpis to "
                       "add the row, then this skill.")
    else:
        ebitda = _pick("gaap", None, "EBITDA", "EBITDA = operating income + D&A",
                       "MOD has no Adjusted EBITDA row, so EBITDA = GAAP operating income + D&A, where stock "
                       "compensation is already a cost.")
    return {"eps": eps, "ebitda": ebitda}
