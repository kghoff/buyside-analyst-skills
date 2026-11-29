"""The DCF math, single source in Python (pure functions). The DCF tab's Excel formulas implement the same math.

Revenue = the forecast plan's revenue identity: the sum over terms of the product of their factors (each a MOD driver
row; an `average` factor uses (this year + last year) / 2). Years 1..k (MOD's forecast years) take the factor levels
and gross margin from MOD, so revenue and gross profit equal MOD; after that each factor grows at the user's yearly input.
inputs (the user's yellow cells, by year label, years k+1..30 only): one growth row per factor (keyed by its name), dgm,
opex_inc / tax / da_pct / stc / wc_inc; plus wacc, tv_mult, and the ceiling check's mkt_size / mkt_growth / share_cap
(single cells; blank market size = no check).
Capital grows with revenue (R-168, decided G4.5): after MOD, capex = D&A + new revenue / stc (sales-to-capital: new
revenue dollars per dollar of net investment), floored at 0. Invested capital (when ctx has ic0) rolls forward:
IC_t = IC_t-1 + capex - D&A + the increase in working capital; ROIC = NOPAT / average IC.
Valuation date = the end of year 0 (its fiscal year end): year t's FCF is discounted t years back to it. Set against
today's price, the value is rolled back tau years more (ctx["tau"] = years from the price date to the valuation date,
negative once year 0 has ended): value at the price date = value per share / (1 + WACC)^tau."""

import math

COST = ("opex_inc", "tax", "da_pct", "stc", "wc_inc")
MARKET = ("mkt_size", "mkt_growth", "share_cap")     # the ceiling check's single cells (R-138)
SHARE_CAP_DEFAULT = 0.5      # house extension (not in the book): the share of a market above which the tab flags
STC_YEARS = 5                # the sales-to-capital default's window: the 5 years ending at the last MOD year
DGM_LONG_RUN = 0.0
FADE_YEARS = 10
WACC_DEFAULT, TV_MULT_DEFAULT = 0.08, 10.0      # house defaults (R-907): the user's inputs to type over


def label(ctx, t):
    """Year label of forecast year t (0 = year 0), e.g. 2026E + 3 -> 2029E."""
    y0 = ctx["year0"]
    return f"{int(y0[:4]) + t}{y0[4:]}"


def factor_names(ctx):
    return [f["name"] for f in ctx["factors"]]


def identity(levels, prev, ctx):
    """Revenue from factor levels this year (and last year, for average factors)."""
    total = 0.0
    for term in ctx["terms"]:
        prod = 1.0
        for i in term:
            f = ctx["factors"][i]
            prod *= (levels[i] + prev[i]) / 2 if f["average"] else levels[i]
        total += prod
    return total


def prepare(ctx, inputs):
    out = dict(ctx)
    out["wacc"], out["tv_mult"] = inputs["wacc"], inputs["tv_mult"]
    for n in MARKET:
        out[n] = inputs.get(n)
    return out


def run(scn, ctx):
    k, mod, wacc = ctx["k"], ctx["mod"], ctx["wacc"]
    F = ctx["factors"]
    lv = [f["level0"] for f in F]
    lv_prev = [f["level_prev"] for f in F]
    if abs(identity(lv, lv_prev, ctx) - ctx["rev0"]) > 0.005 * ctx["rev0"]:
        raise ValueError("the revenue identity does not give year-0 revenue")
    keys = ["levels", "rev", "gm", "gp", "opex", "oi", "taxr", "nopat", "da", "capex", "wc", "ufcf", "df", "pv"]
    o = {x: [] for x in keys}
    gm = ctx["gm0"]
    rev_prev, opex_prev = ctx["rev0"], ctx["opex0"]
    for i in range(30):
        t = i + 1
        new = [f["mod"][i] if t <= k else lv[j] * (1 + scn["g"][j][i]) for j, f in enumerate(F)]
        lv_prev, lv = lv, new
        rev = identity(lv, lv_prev, ctx)
        if t <= k:
            gm = mod["gp"][i] / mod["rev"][i]
            opex, taxr, da, capex, wc = mod["opex"][i], mod["tax_rate"][i], mod["da"][i], mod["capex"][i], mod["wc"][i]
        else:
            gm = gm + scn["dgm"][i] / 10000
            opex = opex_prev + scn["opex_inc"][i] * (rev - rev_prev)
            taxr = scn["tax"][i]
            da = scn["da_pct"][i] * rev
            capex = max(0.0, da + (rev - rev_prev) / scn["stc"][i])
            wc = -scn["wc_inc"][i] * (rev - rev_prev)
        gpd = rev * gm
        oi = gpd - opex
        nopat = oi * (1 - taxr)
        ufcf = nopat + da - capex + wc
        df = 1 / (1 + wacc) ** t
        for name, v in zip(keys, [list(lv), rev, gm, gpd, opex, oi, taxr, nopat, da, capex, wc, ufcf, df, ufcf * df]):
            o[name].append(v)
        rev_prev, opex_prev = rev, opex
    _capital(o, ctx)
    _ceiling(o, ctx)
    o["pv_fcf"] = sum(o["pv"])
    o["tv"] = ctx["tv_mult"] * o["ufcf"][29]
    o["pv_tv"] = o["tv"] * o["df"][29]
    o["ev"] = o["pv_fcf"] + o["pv_tv"]
    o["equity"] = o["ev"] - ctx["net_debt"]
    o["value_per_share"] = o["equity"] / ctx["shares"]
    if "tau" in ctx:                     # the value set against today's price (G0.4)
        o["value_at_price_date"] = o["value_per_share"] / (1 + wacc) ** ctx["tau"]
    o["tv_share"] = o["pv_tv"] / o["ev"] if o["ev"] else float("nan")
    cum, run_sum = [], 0.0
    for v in o["pv"]:
        run_sum += v
        cum.append(run_sum / o["ev"] if o["ev"] else float("nan"))
    o["cum_pv_share"] = cum
    return o


def _capital(o, ctx):
    """Invested capital rolled forward from year 0 (ctx['ic0'], from MOD) and ROIC on its average. wc is the cash-flow
    line (negative = money put into working capital), so the increase in working capital is -wc."""
    if (ctx.get("ic0") or {}).get("value") is None:
        return
    ic, o["ic"], o["roic"] = ctx["ic0"]["value"], [], []
    for capex, da, wc, nopat in zip(o["capex"], o["da"], o["wc"], o["nopat"]):
        prev, ic = ic, ic + capex - da - wc
        o["ic"].append(ic)
        o["roic"].append(nopat / ((ic + prev) / 2) if ic + prev else float("nan"))


def _ceiling(o, ctx):
    """R-138: revenue dollars added each year, years to double at that year's growth (none when not growing), and,
    with a market size, the implied share of a market growing at mkt_growth (blank = 0%) from year 0."""
    prev = [ctx["rev0"]] + o["rev"][:-1]
    o["rev_add"] = [r - p for r, p in zip(o["rev"], prev)]
    o["years_to_double"] = [math.log(2) / math.log(r / p) if p and r / p > 1 else None for r, p in zip(o["rev"], prev)]
    if ctx.get("mkt_size"):
        g = ctx.get("mkt_growth") or 0.0
        o["share"] = [r / (ctx["mkt_size"] * (1 + g) ** t) for t, r in enumerate(o["rev"], 1)]


def stc_default(ctx):
    """(sales-to-capital, note): revenue added over the 5 years ending at the last MOD year / cumulative capex - D&A
    over those years (actuals and forecast from MOD), when that is > 0; else year-0 revenue / net PP&E at year 0 when
    MOD has net PP&E. Neither = ValueError asking the user to type it (no invented constant)."""
    k, mod = ctx["k"], ctx["mod"]
    seq = {}                                       # t (0 = year 0) -> (label, rev, capex, da)
    for j, h in enumerate(reversed(ctx.get("history") or [])):
        seq[-1 - j] = (h["year"], h.get("rev"), h.get("capex"), h.get("da"))
    seq[0] = (ctx["year0"], ctx["rev0"], ctx.get("capex0"), ctx.get("da0"))
    for t in range(1, k + 1):
        seq[t] = (label(ctx, t), mod["rev"][t - 1], mod["capex"][t - 1], mod["da"][t - 1])
    win = range(k - STC_YEARS + 1, k + 1)
    have = all(t in seq and None not in seq[t][2:] for t in win) and k - STC_YEARS in seq and seq[k - STC_YEARS][1] is not None
    why = "MOD lacks capex, D&A or revenue for some of those years"
    if have:
        add = seq[k][1] - seq[k - STC_YEARS][1]
        net = sum(seq[t][2] - seq[t][3] for t in win)
        if net > 0:
            v = add / net
            return v, (f"Default sales-to-capital {v:.2f}: revenue added {seq[k - STC_YEARS][0]} to {seq[k][0]} "
                       f"({add:,.1f}) / capex - D&A summed {seq[win[0]][0]}-{seq[k][0]} ({net:,.1f}), actuals and "
                       "forecast from MOD. Held flat; type over it (higher = less capital per growth dollar).")
        why = f"capex - D&A summed {seq[win[0]][0]}-{seq[k][0]} is {net:,.1f} (not positive)"
    ppe = ctx.get("ppe0") or {}
    if ppe.get("value"):
        v = ctx["rev0"] / ppe["value"]
        return v, (f"Default sales-to-capital {v:.2f}: {ctx['year0']} revenue ({ctx['rev0']:,.1f}) / net PP&E "
                   f"({ppe['value']:,.1f}, {ppe['ref']}), because {why}. Held flat; type over it (higher = less "
                   "capital per growth dollar).")
    raise ValueError(f"no default for sales-to-capital (new revenue per $ of net investment): {why}, and MOD has no "
                     "net PP&E row. Type a value into the DCF tab's Sales-to-capital row, or rerun solve.py with "
                     "--stc <value>.")


def value_only(scn, ctx):
    return run(scn, ctx)["value_per_share"]


def value_at_price_date(scn, ctx):
    """Value per share at the price date: what is compared with a price (return to value, the reverse DCF)."""
    if "tau" not in ctx:
        raise ValueError("the context has no valuation date (tau): rerun context.py")
    return run(scn, ctx)["value_at_price_date"]


def to_scn(inputs, ctx):
    """Inputs -> per-year arrays for run() (index 0 = year 1). MOD years are not inputs (zeros, unused)."""
    k = ctx["k"]
    if not 1 <= k <= 5:
        raise ValueError(f"MOD needs 1-5 forecast years (k={k})")
    lab = [label(ctx, t) for t in range(1, 31)]

    def arr(name):
        try:
            return [0.0] * k + [inputs[name][x] for x in lab[k:]]
        except KeyError as e:
            raise ValueError(f"input {name} is missing year {e.args[0]}")

    scn = {"g": [arr(n) for n in factor_names(ctx)], "dgm": arr("dgm")}
    for n in COST:
        scn[n] = arr(n)
    return scn


def _last_mod(ctx):
    """Last MOD year's factor growths and gross-margin change (bps): where the fades start."""
    k, F, mod = ctx["k"], ctx["factors"], ctx["mod"]
    prev = lambda f: f["mod"][k - 2] if k >= 2 else f["level0"]
    # growth from 0 has no meaning (a term that is 0 until late in MOD): its fade starts at its long-run rate
    g = {f["name"]: f["mod"][k - 1] / prev(f) - 1 if prev(f) else f["long_run"] for f in F}
    gm_k = mod["gp"][k - 1] / mod["rev"][k - 1]
    gm_p = mod["gp"][k - 2] / mod["rev"][k - 2] if k >= 2 else ctx["gm0"]
    return g, (gm_k - gm_p) * 10000


def _mod_costs(ctx):
    """MOD's cost ratios per forecast year 1..k: incremental opex per $ of new revenue, tax rate, D&A % of revenue,
    working-capital investment per $ of new revenue. (Sales-to-capital's default is stc_default's.)"""
    mod = ctx["mod"]
    rev, opex = [ctx["rev0"]] + mod["rev"], [ctx["opex0"]] + mod["opex"]
    out = {n: [] for n in COST if n != "stc"}
    for i in range(ctx["k"]):
        dr = rev[i + 1] - rev[i]
        out["opex_inc"].append((opex[i + 1] - opex[i]) / dr)
        out["tax"].append(mod["tax_rate"][i])
        out["da_pct"].append(mod["da"][i] / rev[i + 1])
        out["wc_inc"].append(-mod["wc"][i] / dr)
    return out


def defaults(ctx, kept=None):
    """The default inputs (no agent). For the 10 years after MOD each factor's growth fades in a straight line from its
    last-MOD-year growth to its long-run growth (from the forecast plan's revenue identity), and the gross-margin
    change from its last-MOD-year value to 0 bps, then holds. Cost inputs hold MOD's last-year values; sales-to-capital
    holds stc_default (computed only when a year is not kept). WACC 8%, terminal multiple 10x. Market size and growth
    blank (no ceiling check), share ceiling 50%. kept: values the user typed (same shape, any subset); they win."""
    kept = kept or {}
    k = ctx["k"]
    if k < 1:
        raise ValueError("MOD has no forecast years (run /model-forecast first)")
    lab = lambda t: label(ctx, t)
    out = {n: {} for n in factor_names(ctx) + ["dgm", *COST]}

    def pick(name, t, v):
        out[name][lab(t)] = kept.get(name, {}).get(lab(t), v)

    g, dgm = _last_mod(ctx)
    for f in ctx["factors"]:
        for t in range(k + 1, 31):
            s = min(t - k, FADE_YEARS) / FADE_YEARS
            pick(f["name"], t, g[f["name"]] + (f["long_run"] - g[f["name"]]) * s)
    for t in range(k + 1, 31):
        s = min(t - k, FADE_YEARS) / FADE_YEARS
        pick("dgm", t, dgm + (DGM_LONG_RUN - dgm) * s)
    costs = _mod_costs(ctx)
    costs["stc"] = [None]
    if any(lab(t) not in kept.get("stc", {}) for t in range(k + 1, 31)):
        costs["stc"] = [stc_default(ctx)[0]]
    for n in COST:
        for t in range(k + 1, 31):
            pick(n, t, costs[n][-1])
    out["wacc"] = kept.get("wacc", WACC_DEFAULT)
    out["tv_mult"] = kept.get("tv_mult", TV_MULT_DEFAULT)
    out["mkt_size"], out["mkt_growth"] = kept.get("mkt_size"), kept.get("mkt_growth")
    out["share_cap"] = kept.get("share_cap", SHARE_CAP_DEFAULT)
    return out
