"""The 30-year market DCF in Python: the course workbook's MARKET DCF mechanics (spec 5.2, 5.3), for the expected
value of every formula the Market and Market DCF tabs write (verify proves the Excel formulas equal these) and for the
implied WACC. Revenue grows from year 2; the margin adds its bps from year 2 to year 29 and holds in year 30 (the
course sheet's AF24 = 0); invested capital starts at year-1 NOPAT ÷ ROIC and grows with operating profit; capex is a
share of next year's change in invested capital (year 30 repeats year 29); FCF = NOPAT + capex; terminal value = the
multiple × year-30 FCF; net debt is a share of EV and pays a rate; P/E = price ÷ year-1 EPS. The course file labels
operating profit "EBITDA" (there is no D&A line); the tab keeps its label."""

MEDIAN = {"g": 0.045, "m0": 0.15, "bps": 5.0, "tax": 0.25, "roic": 0.15, "tvm": 10.0, "nd": 0.35, "rate": 0.055,
          "capex_share": 0.75}     # the book's median S&P company (Valuation › The Market's Multiple); Q7: not tuned
COURSE = {**MEDIAN, "g": 0.055, "m0": 0.10, "r": 0.08, "rev0": 1_000_000.0, "shares": 150_000.0, "tv_g": 0.02}
GRID = [round(0.04 + 0.0025 * i, 4) for i in range(41)]          # 4.00% to 14.00%
N = 30
BANDS = {"pe_fear": 14.0, "pe_euphoria": 22.0, "erp_fear": 0.06, "erp_euphoria": 0.03}


def rows(p, rev0=1.0, growth=None, bps=None):
    """Every year-row; growth[t] and bps[t] per year (index 0 = year 1, unused); default: flat inputs."""
    growth = growth or [None] + [p["g"]] * (N - 1)
    bps = bps or [None] + [p["bps"]] * (N - 2) + [0.0]
    rev, mg = [rev0], [p["m0"]]
    for t in range(1, N):
        rev.append(rev[-1] * (1 + growth[t]))
        mg.append(mg[-1] + bps[t] / 10000)
    ebit = [a * b for a, b in zip(rev, mg)]
    nopat = [e * (1 - p["tax"]) for e in ebit]
    ic, dic = [nopat[0] / p["roic"]], [None]
    for t in range(1, N):
        dic.append(ic[-1] * (ebit[t] / ebit[t - 1] - 1))
        ic.append(ic[-1] + dic[-1])
    capex = [-dic[t + 1] * p["capex_share"] for t in range(N - 1)]
    capex.append(capex[-1])
    fcf = [a + b for a, b in zip(nopat, capex)]
    return {"rev": rev, "margin": mg, "ebit": ebit, "nopat": nopat, "ic": ic, "dic": dic, "capex": capex, "fcf": fcf}


def ev_at(p, r, rw):
    return sum(f / (1 + r) ** (t + 1) for t, f in enumerate(rw["fcf"])) + p["tvm"] * rw["fcf"][-1] / (1 + r) ** N


def pe_at(p, r, rw=None):
    rw = rw or rows(p)
    ev = ev_at(p, r, rw)
    nd = p["nd"] * ev
    return (ev - nd) / ((rw["ebit"][0] - p["rate"] * nd) * (1 - p["tax"]))


def grid(p):
    """[(WACC, EV, P/E)] on GRID, as the Market tab's grid rows compute them."""
    rw = rows(p)
    return [(r, ev_at(p, r, rw), pe_at(p, r, rw)) for r in GRID]


def implied(pe, g):
    """(WACC, flag) for a P/E: linear between the bracketing grid rows (P/E falls as WACC rises); the edge value and
    "below grid" (under 4%) / "above grid" (over 14%) outside. Mirrors the tab's MATCH(x, P/E, -1) formula."""
    ws, ps = [x[0] for x in g], [x[2] for x in g]
    if pe >= ps[0]:
        return ws[0], "below grid"
    if pe <= ps[-1]:
        return ws[-1], "above grid"
    k = max(i for i, v in enumerate(ps) if v >= pe)   # MATCH -1 on a descending list: the last value >= pe
    return ws[k] + (ps[k] - pe) / (ps[k] - ps[k + 1]) * (ws[k + 1] - ws[k]), "in grid"


def read_pe(pe, b):
    return "fear" if pe < b["pe_fear"] else ("euphoria" if pe > b["pe_euphoria"] else "normal")


def read_erp(erp, b):
    return "fear" if erp > b["erp_fear"] else ("euphoria" if erp < b["erp_euphoria"] else "normal")


def regime(pr, er):
    return pr if pr == er else f"mixed: P/E says {pr}, ERP says {er}"


def course(p, growth=None, bps=None):
    """The whole course MARKET DCF at p["r"] (the Market DCF tab's expected values)."""
    rw = rows(p, p["rev0"], growth, bps)
    r = p["r"]
    disc = [f / (1 + r) ** (t + 1) for t, f in enumerate(rw["fcf"])]
    tv = p["tvm"] * rw["fcf"][-1] / (1 + r) ** N
    ev = sum(disc) + tv
    nd = p["nd"] * ev
    interest = -nd * p["rate"]
    pretax = [e + interest for e in rw["ebit"]]
    ni = [x * (1 - p["tax"]) for x in pretax]
    eps = [x / p["shares"] for x in ni]
    cum, s = [], 0.0
    for x in disc:
        s += x
        cum.append(s)
    price = (ev - nd) / p["shares"]
    base_tv = p["tvm"] * rw["fcf"][-1]
    gordon = rw["fcf"][-1] * (1 + p["tv_g"]) / (r - p["tv_g"])
    return {**rw, "disc": disc, "cum": cum, "pct_ev": [c / ev for c in cum], "tv": tv, "ev": ev, "nd": nd,
            "mcap": ev - nd, "price": price, "interest": interest, "pretax": pretax, "ni": ni, "eps": eps,
            "pe": price / eps[0], "gordon_tv": gordon, "gordon_pv": gordon / (1 + r) ** N, "base_tv": base_tv,
            "implied_tv_g": (base_tv * r - rw["fcf"][-1]) / (base_tv + rw["fcf"][-1]),
            "split": [sum(disc[:5]) / ev, sum(disc[5:15]) / ev, sum(disc[15:]) / ev, tv / ev]}
