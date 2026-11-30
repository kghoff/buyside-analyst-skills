"""The comp sheet's second table (spec 2026-11-29 comp-sheet-gics-g44 §5): one SBC basis and quality, from each
company's SEC XBRL (the edgar-xbrl-financials JSON the core peers already use). The trailing-twelve-month columns come
from the tool's `ttm` block; ROIC and tangible ROIC from the last full fiscal year (the quarterly balances miss
10-K-only fields, so a TTM average was clean for 2 of 18 sampled companies against 15 of 21 on fiscal-year balances).

inputs(x) reads the printed facts; metrics(inp, price, mcap, ev) is the Python twin of the tab's formulas. A missing
fact is never estimated: the column it feeds is n/a, and `why` names the field. Raw dollars, as the XBRL file holds."""
import math

# House invested capital (R-069): operating assets − non-interest-bearing current liabilities, as /model-ratios.
ASSETS = ("cash", "short_term_investments", "accounts_receivable", "inventory", "prepaid_expenses",
          "property_plant_equipment", "operating_lease_rou_asset", "goodwill", "intangible_assets")
NIBCL = ("accounts_payable", "accrued_liabilities", "employee_related_liabilities", "deferred_revenue_current",
         "operating_lease_liability_current")
INTANGIBLE = ("goodwill", "intangible_assets")
# edgar-xbrl-financials adds operating_lease_rou_asset into property_plant_equipment whenever both exist (Morningstar's
# Net PPE, edgarFinancials.js), so the printed PP&E is the tool's figure less the lease assets; counting both as given
# put the leases in twice (SFM FY2025: 2,738,088 − 1,652,732 = the 10-K's 1,085,356). Its accrued_liabilities falls
# back to these tags, so employee_related_liabilities is the same fact when accrued_liabilities came from one of them.
EMPLOYEE_TAGS = ("EmployeeRelatedLiabilitiesCurrent", "AccruedSalariesCurrent")
MIN_SCHEMA = 11                    # the tool's schemaVersion with employee_related_liabilities (fetch_xbrl refetches older)

# The table's columns, left to right: (key, header, number format kind, rank direction: +1 higher is better).
COLUMNS = (
    ("ev_gp", "EV/GP TTM", "x", -1),
    ("pe_gaap", "P/E TTM (GAAP)", "x", -1),
    ("fcf_yield", "FCF yield TTM (after SBC)", "pct", +1),
    ("sbc_pct", "SBC % of revenue TTM", "pct", -1),
    ("gm", "Gross margin TTM", "pct", +1),
    ("om", "Operating margin TTM", "pct", +1),
    ("fcf_margin", "FCF margin TTM (after SBC)", "pct", +1),
    ("fcf_conv", "FCF conversion TTM (after SBC)", "pct", +1),
    ("roic", "ROIC (last fiscal year)", "pct", +1),
    ("roic_tan", "Tangible ROIC (last fiscal year)", "pct", +1),
)
# Typed inputs, left to right after the ticker (the inputs block below the table).
INPUTS = ("ttm_end", "revenue", "gross_profit", "operating_income", "net_income", "eps", "ocf", "capex", "sbc",
          "fy", "fy_oi", "fy_pretax", "fy_tax", "ic_end", "ic_start", "tic_end", "tic_start")
TTM_FIELDS = {"revenue": ("income", "revenues"), "gross_profit": ("income", "gross_profit"),
              "operating_income": ("income", "operating_income_loss"), "net_income": ("income", "net_income_loss"),
              "eps": ("income", "diluted_earnings_per_share"),
              "ocf": ("cashFlow", "net_cash_flow_from_operating_activities"),
              "capex": ("cashFlow", "capital_expenditures"), "sbc": ("cashFlow", "stock_based_compensation")}
FY_FIELDS = {"fy_oi": "operating_income_loss", "fy_pretax": "income_before_tax", "fy_tax": "income_tax"}


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def capital(bal, years, keys, prov=None):
    """{year: (value, [(field, amount)])} invested capital for each year, or (None, reason). A field present in some
    fiscal year on file but missing in this one = n/a; absent in every year on file = the company has none (0).
    prov: the file's balance provenance ({year: {field: {"tag": ...}}}), to tell when accrued_liabilities is the
    employee line itself."""
    out = {}
    for y in years:
        parts, missing = [], []
        b = bal.get(y) or {}
        acc_tag = (((prov or {}).get(y) or {}).get("accrued_liabilities") or {}).get("tag")
        for k in keys:
            if k == "employee_related_liabilities" and acc_tag in EMPLOYEE_TAGS:
                continue                                  # already subtracted as accrued_liabilities
            v = _num(b.get(k))
            if k == "property_plant_equipment" and v is not None and _num(b.get("operating_lease_rou_asset")) is not None:
                v -= b["operating_lease_rou_asset"]       # the tool's Net PPE holds the leases; they have their own line
            if v is None:
                if any(_num((b or {}).get(k)) is not None for b in bal.values()):
                    missing.append(k)
                continue
            parts.append((k, -v if k in NIBCL else v))
        out[y] = (None, f"FY{y} balance has no {', '.join(missing)} (reported in other years)") if missing else \
            (sum(v for _, v in parts), parts)
    return out


def inputs(x):
    """{name: value or None} plus `why` ({name: reason}), `src` ({name: XBRL tag note}) and `derived` (the names that
    are the SEC tool's arithmetic, not a printed figure: orange on the tab) from one XBRL file."""
    inp, why, src, derived = {n: None for n in INPUTS}, {}, {}, set()
    ttm = (x or {}).get("ttm") or {}
    end = inp["ttm_end"] = ttm.get("endDate")
    prov = ttm.get("provenance") or {}
    # edgar-xbrl-financials (computeTTM): at a fiscal year end (quarter "FY FY<year>") a flow is the 10-K's annual
    # value as printed; otherwise prior FY total + this year's YTD − last year's same YTD, which no filing prints.
    # Per-share figures are never read: TTM diluted EPS is its net_income_loss / diluted_average_shares.
    at_fy_end = str(ttm.get("quarter") or "").startswith("FY ")
    for n, (stmt, field) in TTM_FIELDS.items():
        v = _num((ttm.get(stmt) or {}).get(field))
        if v is None:
            why[n] = f"no TTM {field} in the SEC data"
            continue
        inp[n] = abs(v) if n == "capex" else v
        pv = (prov.get(stmt) or {}).get(field) or {}
        tag = pv.get("tag")
        if n == "eps":
            derived.add(n)
            src[n] = (f"derived, not printed: TTM net income ÷ diluted average shares (the SEC tool's "
                      f"{pv.get('formula') or 'net_income_loss / diluted_average_shares'}; SEC XBRL, to {end})")
        elif pv.get("derived"):
            derived.add(n)
            src[n] = f"derived, not printed: {pv.get('formula') or 'computed by the SEC tool'} (SEC XBRL TTM to {end})"
        elif at_fy_end:
            src[n] = f"SEC XBRL 10-K, fiscal year to {end}: {field}" + (f" ({tag})" if tag else "")
        else:
            derived.add(n)
            src[n] = ("derived, not printed: the prior fiscal year's total + this year's year-to-date − last year's "
                      f"same year-to-date, to {end} (SEC XBRL {field}" + (f", tag {tag})" if tag else ")"))
    ann = (x or {}).get("annual") or {}
    inc, bal = ann.get("income") or {}, ann.get("balance") or {}
    both = sorted(y for y in bal if y in inc)
    if not both:
        for n in ("fy", "fy_oi", "fy_pretax", "fy_tax", "ic_end", "ic_start", "tic_end", "tic_start"):
            why[n] = "no fiscal-year income statement with a balance sheet in the SEC data"
        return {**inp, "why": why, "src": src, "derived": derived}
    y1 = both[-1]
    y0 = str(int(y1) - 1)
    inp["fy"] = int(y1)
    for n, field in FY_FIELDS.items():
        v = _num((inc.get(y1) or {}).get(field))
        if v is None:
            why[n] = f"no FY{y1} {field} in the SEC data"
        else:
            inp[n], src[n] = v, f"SEC XBRL FY{y1}: {field}"
    bprov = ((x or {}).get("provenance") or {}).get("balance") or {}
    for pre, keys in (("ic", ASSETS + NIBCL), ("tic", tuple(k for k in ASSETS + NIBCL if k not in INTANGIBLE))):
        caps = capital(bal, [y0, y1], keys, bprov) if y0 in bal else \
            {y0: (None, f"no FY{y0} balance sheet in the SEC data"), y1: capital(bal, [y1], keys, bprov)[y1]}
        for y, end in ((y1, "end"), (y0, "start")):
            v, parts = caps[y]
            n = f"{pre}_{end}"
            if v is None:
                why[n] = parts
            else:
                inp[n] = v
                src[n] = f"SEC XBRL FY{y} balance: " + " ".join(f"{'−' if k in NIBCL else '+'} {k}" for k, _ in parts)
                inp[f"{n}_parts"] = parts
    return {**inp, "why": why, "src": src, "derived": derived}


def _div(a, b):
    return None if a is None or b is None or b <= 0 else a / b


PRICED = {"ev_gp": "enterprise value", "pe_gaap": "price", "fcf_yield": "market cap"}
NM_DENOM = {"ev_gp": "TTM gross profit", "pe_gaap": "TTM diluted EPS", "fcf_yield": "market cap",
            "fcf_conv": "TTM net income"}


def metrics(inp, price, mcap, ev, same_ccy=True):
    """{key: value or None} for COLUMNS, and `why` {key: reason} for every None. The tab's formulas compute the same."""
    g = inp.get
    price, mcap, ev = _num(price), _num(mcap), _num(ev)
    fcf = None if None in (g("ocf"), g("capex"), g("sbc")) else g("ocf") - g("capex") - g("sbc")
    m = {
        "ev_gp": _div(ev, g("gross_profit")) if same_ccy else None,
        "pe_gaap": _div(price, g("eps")) if same_ccy else None,
        "fcf_yield": _div(fcf, mcap) if same_ccy else None,
        "sbc_pct": _div(g("sbc"), g("revenue")),
        "gm": _div(g("gross_profit"), g("revenue")),
        "om": _div(g("operating_income"), g("revenue")),
        "fcf_margin": _div(fcf, g("revenue")),
        "fcf_conv": _div(fcf, g("net_income")),
    }
    for key, (a, b) in (("roic", ("ic_end", "ic_start")), ("roic_tan", ("tic_end", "tic_start"))):
        oi, pt, tx, e, s = g("fy_oi"), g("fy_pretax"), g("fy_tax"), g(a), g(b)
        m[key] = None
        if None in (oi, pt, tx, e, s) or pt <= 0:
            continue
        rate, avg = tx / pt, (e + s) / 2
        if 0 <= rate <= 0.5 and avg > 0:
            m[key] = oi * (1 - rate) / avg
    why = {}
    need = {"ev_gp": ("gross_profit",), "pe_gaap": ("eps",), "fcf_yield": ("ocf", "capex", "sbc"),
            "sbc_pct": ("sbc", "revenue"), "gm": ("gross_profit", "revenue"), "om": ("operating_income", "revenue"),
            "fcf_margin": ("ocf", "capex", "sbc", "revenue"), "fcf_conv": ("ocf", "capex", "sbc", "net_income"),
            "roic": ("fy_oi", "fy_pretax", "fy_tax", "ic_end", "ic_start"),
            "roic_tan": ("fy_oi", "fy_pretax", "fy_tax", "tic_end", "tic_start")}
    for k, v in m.items():
        if v is not None:
            continue
        gone = [inp["why"][n] for n in need[k] if g(n) is None and n in inp.get("why", {})]
        if gone:
            why[k] = "n/a: " + "; ".join(dict.fromkeys(gone))
        elif k in PRICED and {"ev_gp": ev, "pe_gaap": price, "fcf_yield": mcap}[k] is None:
            why[k] = f"n/a: Yahoo gave no {PRICED[k]} for it"
        elif k in PRICED and not same_ccy:
            why[k] = "n/a: the price and the financials are in different currencies"
        elif k.startswith("roic"):
            pt, tx = g("fy_pretax"), g("fy_tax")
            if pt <= 0:
                why[k] = f"NM: FY{g('fy')} pre-tax income is not positive"
            elif not 0 <= tx / pt <= 0.5:
                why[k] = f"NM: FY{g('fy')} effective tax rate {tx / pt:.0%} is outside 0-50% (no substitute rate)"
            else:
                why[k] = "NM: average invested capital is not positive"
        else:
            why[k] = f"NM: {NM_DENOM.get(k, 'TTM revenue')} is not positive"
    return {**m, "why": why}


def rank(values, subject, included, higher_better):
    """'r of n' for the subject among the included peers plus the subject, counting only rows with a number; None when
    the subject has none. values: {ticker: number or None}; included(ticker) -> bool (the Include? toggle)."""
    s = values.get(subject)
    if s is None:
        return None
    peers = [v for t, v in values.items() if t != subject and v is not None and included(t)]
    better = sum(1 for v in peers if (v > s if higher_better > 0 else v < s))
    return f"{better + 1} of {len(peers) + 1}"
