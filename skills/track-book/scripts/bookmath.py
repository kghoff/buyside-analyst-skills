"""The book's per-name math (spec 5), pure. layout.py writes each as an Excel formula on the price cell; these are
the expected values verify compares. Rules: R-213 (IRR), R-217 / R-218 (reward, risk, 2:1), R-291 (the ladder's
levels), R-293 (2% / risk case, A / B / C), R-321 (about 50 bps on a short)."""

LONG_BUDGET, SHORT_BUDGET = 0.02, 0.005
CONVICTION = {"A": 1.0, "B": 0.5, "C": 0.25}
STALE_MOVE, STALE_DAYS = 0.10, 90


def _n(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def irr(price, target, years=3):
    if not (_n(price) and _n(target)) or price <= 0 or target <= 0:
        return None
    return (target / price) ** (1 / years) - 1


def reward_risk(price, reward_px, risk_px, short=False):
    """(reward %, risk % as a positive number, R/R); None for each that cannot be computed. A short gains toward the
    reward price (below) and loses toward the risk price (above)."""
    if not (_n(price) and price > 0):
        return None, None, None
    up = None if not _n(reward_px) else ((price - reward_px) / price if short else reward_px / price - 1)
    down = None if not _n(risk_px) else ((risk_px - price) / price if short else 1 - risk_px / price)
    rr = up / down if _n(up) and _n(down) and down > 0 else None
    return up, down, rr


def max_size(risk, short=False):
    if not _n(risk) or risk <= 0:
        return None
    return (SHORT_BUDGET if short else LONG_BUDGET) / risk


def conviction_size(size, conviction):
    k = CONVICTION.get((conviction or "").strip().upper())
    return size * k if _n(size) and k else None


def rung(price, buy, no_brainer, trim):
    if not _n(price):
        return ""
    if _n(no_brainer) and price <= no_brainer:
        return "no-brainer"
    if _n(buy) and price <= buy:
        return "buy"
    if _n(trim) and price >= trim:
        return "trim"
    return "hold"


def stale(price, call_price, old):
    """P-11: today's price moved more than 10% from the price at the call (the newest thesis version), or the version
    is older than 90 days (old, fixed at build time). Rounded to 6 places so exactly 10% is not 'more than'."""
    moved = (_n(price) and _n(call_price) and call_price > 0
             and round(abs(price / call_price - 1), 6) > STALE_MOVE)
    return bool(old or moved)
