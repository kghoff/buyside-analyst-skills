"""SUM's and Short Check's numbers from a recalculated copy's grid (rows of values), found by label (model-summary's
layout.py and model-short's build.py write these labels; write-pitch reads SUM the same way)."""
import datetime as dt

SUM_LABELS = {"target3": "3-year target price", "reward_px": "12-month target", "risk_px": "Risk price",
              "blended_rr": "Blended reward / risk", "adv_m": "3M ADV ($M)"}
SHORT_LABELS = {"price_then": "Price", "reward_px": "Reward price", "risk_case": "Risk case: the largest of the three",
                "irr": "Expected IRR if the P/E rolls forward (EPS growth + dividend)"}


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _day(v):
    if isinstance(v, dt.datetime):
        return v.date().isoformat()
    if isinstance(v, dt.date):
        return v.isoformat()
    if _num(v) and v > 1000:                                      # an Excel serial
        return (dt.date(1899, 12, 30) + dt.timedelta(days=int(v))).isoformat()
    return None


def _find(g, pred):
    """(row, col) of the first cell, row by row, whose text passes pred."""
    for r, row in enumerate(g or []):
        for c, v in enumerate(row):
            if isinstance(v, str) and pred(v.strip()):
                return r, c
    return None


def _right(g, at, k=1):
    r, c = at
    return g[r][c + k] if c + k < len(g[r]) else None


def sum_values(g):
    out = {k: None for k in ("price_then", "price_date", *SUM_LABELS, "fcf_ps", "fcf_after_sbc")}
    if not g:
        return out
    at = _find(g, lambda t: t == "Price (date beside it)")
    if at:
        out["price_then"], out["price_date"] = _num(_right(g, at)), _day(_right(g, at, 2))
    for k, lab in SUM_LABELS.items():
        at = _find(g, lambda t, lab=lab: t == lab)
        out[k] = _num(_right(g, at)) if at else None
    at = _find(g, lambda t: t.startswith("NTM ") and t.endswith(" per share"))
    if at:
        out["fcf_ps"] = _num(_right(g, at))
        out["fcf_after_sbc"] = "after SBC" in g[at[0]][at[1]]
    return out


def short_values(g):
    out = {k: None for k in SHORT_LABELS}
    for k, lab in SHORT_LABELS.items():
        at = _find(g, lambda t, lab=lab: t == lab)
        out[k] = _num(_right(g, at)) if at else None
    return out
