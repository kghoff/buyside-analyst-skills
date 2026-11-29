"""The book's cross-checks (R-210, R-211, R-147): Payback Time, the Ten Cap and owner earnings, owner earnings vs EPS
over ten years, the Equity Bond, the bond comparison and normalized FCF. Independent lenses on the same forecast, kept
beside it, never instead of it; cheap on every lens means recheck the inputs (R-210).

collect() reads MOD (the last actual fiscal year and up to ten years of history, rows found by label within their
statement section) and the Multiples tab's 10-year P/E; default_inputs() gives the yellow inputs' defaults (the book's
where it gives one, else a house extension that says so); results() is the math, pure, used by context.md and by
build.py as the value every formula must recalculate to (verify). MOD stores '(-)' rows negative (capex, the tax
provision), as model-dcf assumes for capex.

The book's formulas (Valuation › The Cross-Checks):
  FCF ratio = FCF after SBC / net income, "a ten-year weighted average that leans on recent years": the years with
  net income > 0 among the last ten actual ones, weighted 1..n oldest to newest (the weights are a house extension:
  the book names no scheme); FCF/share = FCF ratio x the last actual year's GAAP diluted EPS (the EPS that matches
  net income).
  Payback Time price = sum over t = 1..8 of FCF/share x (1 + g)^t; the years to payback at today's price: the running
  sum year by year, interpolated linearly within the year it reaches the price, never past 50 years (the reference
  implementation's convention).
  Owner earnings = operating cash flow - stock compensation - maintenance capex + tax provision; Ten Cap price =
  10 x owner earnings / shares. The book's version keeps SBC added back; the house takes it off because SBC is a cost
  (R-110; the user's decision of 2026-11-29). A model without an SBC row keeps the book's version, with a warning.
  Owner earnings should run at 75% or more of EPS over ten years.
  Equity growth = retained ratio (clamped to 0-100%) x ROE; future BVPS = BVPS x (1 + growth)^n; future EPS = future BVPS x ROE;
  future price = future EPS x historical P/E; sticker price = future price / (1 + MARR)^n.
  Bond comparison: EPS / price against the Treasury yield.
  Normalized FCF (The Model › Normalized Free Cash Flow): normal revenue, a normal cash margin before working
  capital, no working-capital swing, maintenance capex (default about 70% of total capex)."""
import math
import re
import statistics

import openpyxl

import subject
import valmath

PAYBACK_YEARS = 8          # R-210: eight years or fewer
TEN_CAP = 10               # R-210: pay ten times owner earnings
OE_FLOOR = 0.75            # R-211: owner earnings at 75% or more of EPS
BOND_YEARS = 5             # the book: "the horizon is the book's five years where the method allows it"
CHEAP_YIELD = 0.10         # Checklists › Thresholds: absolute cheapness, FCF yield above 10%
MAINT_SHARE = 0.70         # the book: maintenance capex defaults to about 70% of total capex
HISTORY = 10               # owner earnings vs EPS "over ten years"; the FCF ratio's "ten-year weighted average"
PAYBACK_CAP = 50           # the reference implementation: no payback within 50 years = never
NORMAL_YEARS = 5           # house extension: the years the normal cash margin and capex share are the median of
EVERY = "cheap on every lens: recheck inputs (R-210)"
NOT_EVERY = "not cheap on every lens"
LENSES = (("payback", "Payback Time lens"), ("tencap", "Ten Cap lens"), ("bond", "Equity Bond lens"),
          ("treasury", "Bond comparison lens"), ("nfcf", "Normalized FCF lens"))
BOOK, HOUSE = "book", "house extension, not in the book"

# yellow input key -> its fixed column-A label (a rerun finds the user's values by it; no years in it)
INPUTS = {"xc.fcf_growth": "Payback: FCF growth a year",
          "xc.maint_share": "Maintenance share of capex",
          "xc.roe": "Equity Bond: ROE",
          "xc.retained": "Equity Bond: retained share of earnings",
          "xc.hist_pe": "Equity Bond: historical P/E",
          "xc.normal_rev": "Normalized FCF: normal revenue ($M)",
          "xc.cash_margin": "Normalized FCF: cash margin before working capital, after SBC",
          "xc.capex_pct": "Normalized FCF: capex, % of revenue"}

ROWS = {  # name: (section regex, label regex, required); labels are subject.norm'd (no '(-)')
    "ocf": (r"operating activities", r"^net cash .*operating", True),
    "capex": (r"investing activities", r"capex|purchase of pp&e|property", True),
    "tax": (r"^income statement:?$", r"^(provision for )?income tax(es| expense| provision)?:?$", True),
    "ni": (r"^income statement:?$", r"^net income:?$", True),
    "equity": (r"liabilities", r"^total (stockholders|shareholders)['’]? equity", True),
    "wc": (r"operating activities", r"working capital.*net", False),
    "sbc": (r"operating activities", r"\bsbc\b|stock[- ]based|share[- ]based", False),
    "roe": (r"roic, roe", r"return on equity", False),
    "div": (r"financing activities", r"dividend", False),
}


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _find(mm):
    lines = [(r, k.split(" | ", 1)[0].lower(), subject.norm(re.sub(r" #\d+$", "", k.split(" | ", 1)[1])))
             for k, r in mm.keys.items()]
    out, missing = {}, []
    for name, (sec, lab, req) in ROWS.items():
        hit = next((r for r, s, l in lines if re.search(sec, s) and re.search(lab, l)), None)
        if hit is not None:
            out[name] = hit
        elif req:
            missing.append(name)
    return out, missing


def hist_pe(values):
    """(value, ref) of the Multiples tab's P/E 10-year median (its ranges table: 'Metric' header, 'P/E' row,
    '10 years median' column), or (None, None)."""
    wb = openpyxl.load_workbook(values, read_only=True, data_only=True)
    if "Multiples" not in wb.sheetnames:
        return None, None
    rows = list(wb["Multiples"].iter_rows(values_only=True))
    wb.close()
    for i, row in enumerate(rows):
        if row and row[0] == "Metric":
            col = next((j for j, h in enumerate(row) if h == "10 years median"), None)
            for k in range(i + 1, min(i + 15, len(rows))):
                if rows[k] and rows[k][0] == "P/E" and col is not None and num(rows[k][col]):
                    return rows[k][col], f"Multiples!${openpyxl.utils.get_column_letter(col + 1)}${k + 1}"
            break
    return None, None


def collect(model, values, mm, eps_row, fcf_row, fcf_end=None):
    """{"ok", "why", "year", "rows", "refs", "vals", "history", "defaults", "warnings", "fcf_end"} for the last actual
    fiscal year. ok False (with why) when MOD lacks a row the lenses need: the tab then says so and the build goes on."""
    rows, missing = _find(mm)
    if missing:
        return {"ok": False, "why": "MOD has no row for " + ", ".join(missing) + " (the cross-checks find them by label "
                                    "within their statement section)"}
    R = subject.find_rows(mm)
    rows.update(rev=R["rev"], shares=R["shares"], eps=eps_row, fcf=fcf_row, eps_gaap=R["eps_gaap"])
    fy = mm.forecast_years()
    year = str(int(fy[0][:4]) - 1)
    end = fcf_end or fy[min(3, len(fy)) - 1]
    if year not in mm.labels:
        return {"ok": False, "why": f"MOD has no {year} column (the last actual year)"}
    g = subject.grid(values, max(rows.values()) + 1)
    at = lambda name, y: subject.num(g, rows[name], mm.col(y)) if name in rows else None    # noqa: E731
    ref = lambda name, y: f"MOD!${mm.col(y)}${rows[name]}"                                  # noqa: E731
    keys = ("ocf", "capex", "tax", "ni", "equity", "rev", "shares", "fcf", "eps", "eps_gaap", "wc", "sbc", "div")
    vals = {k: at(k, year) for k in keys}
    need = [k for k in ("ocf", "capex", "tax", "equity", "rev", "shares", "fcf") if vals[k] is None]
    if need:
        return {"ok": False, "why": f"MOD's {year} column has no number for " + ", ".join(need)}
    refs = {k: ref(k, year) for k in keys if k in rows}
    years = [y for y in mm.labels if y.isdigit() and int(y) <= int(year)]
    history, fcf_hist = [], []
    oe_refs = ("ocf", "capex", "tax", "shares", "eps") + (("sbc",) if "sbc" in rows else ())
    for y in years[-HISTORY:]:
        h = {k: at(k, y) for k in ("ocf", "capex", "tax", "shares", "eps", "rev", "wc", "sbc", "roe")}
        if all(num(h[k]) for k in ("ocf", "capex", "tax", "shares", "eps")) and h["shares"]:
            history.append({"year": y, **h, "refs": {k: ref(k, y) for k in oe_refs}})
        f, n = at("fcf", y), at("ni", y)
        if num(f) and num(n):         # the FCF ratio's years (net income <= 0 shown, left out of the average)
            fcf_hist.append({"year": y, "fcf": f, "ni": n, "refs": {"fcf": ref("fcf", y), "ni": ref("ni", y)}})
    warnings = []
    if "sbc" not in rows:
        warnings.append("Cross-checks: MOD has no SBC row in operating cash flow, so owner earnings (Ten Cap, owner "
                        "earnings vs EPS) keep the book's version with stock compensation added back, not the house's "
                        "after-SBC one (R-110), and the normal cash margin keeps it added back too.")
    if "wc" not in rows:
        warnings.append("Cross-checks: MOD has no 'Working Capital Changes, Net' row, so the normal cash margin "
                        "includes working-capital swings.")
    pe, pe_ref = hist_pe(values)
    d = {"ok": True, "year": year, "fcf_end": end, "rows": rows, "refs": refs, "vals": vals, "history": history,
         "fcf_hist": fcf_hist,
         "warnings": warnings, "hist_pe": {"value": pe, "ref": pe_ref},
         "fcf_end_val": at("fcf", end) if end in mm.labels else None}
    d["defaults"] = _defaults(d)
    return d


def _median(xs):
    xs = [x for x in xs if num(x)]
    return statistics.median(xs) if xs else None


def _defaults(d):
    """{key: {"value", "anchor", "reason"}}: the book's default where it gives one; else a house extension, named."""
    y, v, end = d["year"], d["vals"], d["fcf_end"]
    n = int(end[:4]) - int(y)
    a, z = v["fcf"], d["fcf_end_val"]
    cagr = valmath.cagr(a, z, n) if num(z) else None
    out = {"xc.maint_share": (MAINT_SHARE, BOOK, "The book: maintenance capex is rarely disclosed; default to about "
                                                 "70% of total capex (Ten Cap; R-147). Type the company's own figure "
                                                 "if the 10-K or IR gives one."),
           "xc.fcf_growth": ((cagr, HOUSE, f"MOD's FCF CAGR from {y} to {end}. The book grows FCF 'at the free cash "
                                           "flow growth rate' but names no period.") if num(cagr) else
                             (0.0, HOUSE, f"MOD's FCF is not positive in both {y} and {end}, so it has no CAGR: 0% "
                                          "growth. Type your own rate."))}
    recent = d["history"][-HISTORY:]
    roe = _median(h["roe"] for h in recent)
    out["xc.roe"] = (roe, HOUSE, f"The median of MOD's ROE over {recent[0]['year']}-{recent[-1]['year']}. The book "
                                 "asks for 'a historically reasonable ROE' and warns it fails where leverage or "
                                 "buybacks inflate it.") if num(roe) and recent else \
        ("n/a", HOUSE, "MOD has no ROE row with numbers: type a historically reasonable ROE.")
    if v["div"] is None:
        out["xc.retained"] = (1.0, HOUSE, "MOD shows no dividend row, so all earnings are retained.")
    elif num(v["ni"]) and v["ni"] > 0:
        raw = 1 - abs(v["div"]) / v["ni"]
        out["xc.retained"] = (min(1.0, max(0.0, raw)), HOUSE, f"1 - dividends / net income in {y} (MOD)" +
                              (f", {raw:.0%} clamped to 0-100%." if not 0 <= raw <= 1 else "."))
    else:
        out["xc.retained"] = ("n/a", HOUSE, f"Net income in {y} is not positive: type a normal retained share.")
    pe = d["hist_pe"]
    out["xc.hist_pe"] = (pe["value"], HOUSE, f"The Multiples tab's 10-year median P/E ({pe['ref']}). The book says "
                                             "'historical P/E' and caps the earnings version at the ten-year high.") \
        if num(pe["value"]) else ("n/a", HOUSE, "No 10-year median P/E on the Multiples tab: type a historical P/E.")
    out["xc.normal_rev"] = (v["rev"], HOUSE, f"MOD's {y} revenue ({d['refs']['rev']}). The book asks for 'normal "
                                             "revenue'; type a normal year's if that year was not one.")
    last = [h for h in d["history"] if num(h["rev"]) and h["rev"] > 0][-NORMAL_YEARS:]
    span = f"{last[0]['year']}-{last[-1]['year']}" if last else "n/a"
    cm = _median((h["ocf"] - (h["wc"] or 0) - (h["sbc"] or 0)) / h["rev"] for h in last)
    out["xc.cash_margin"] = (cm, HOUSE, f"The median over {span} of (operating cash flow - working-capital change - "
                                        "SBC) / revenue on MOD: before working capital (the book) and after SBC "
                                        "(R-110).") if num(cm) else ("n/a", HOUSE, "No history to take a median of.")
    cp = _median(-h["capex"] / h["rev"] for h in last)
    out["xc.capex_pct"] = (cp, HOUSE, f"The median over {span} of capex / revenue on MOD.") if num(cp) else \
        ("n/a", HOUSE, "No history to take a median of.")
    return {k: {"value": x, "anchor": anc, "reason": why} for k, (x, anc, why) in out.items()}


def default_inputs(d, pins=False):
    """{key: value} of the defaults, or with pins the {key: {"value", "anchor", "reason", "by": "Default"}} build's
    input notes read."""
    if not d.get("ok"):
        return {}
    if pins:
        return {k: {**x, "by": "Default"} for k, x in d["defaults"].items()}
    return {k: x["value"] for k, x in d["defaults"].items()}


# ---------------------------------------------------------------- the math
def _n(*xs):
    return all(num(x) for x in xs)


def payback_price(f, g, n=PAYBACK_YEARS):
    """The book: sum over t = 1..n of f x (1 + g)^t."""
    if not _n(f, g):
        return None
    return f * n if g == 0 else f * (1 + g) * ((1 + g) ** n - 1) / g


def fcf_ratio(hist):
    """(ratio, years used): FCF / net income over the years with net income > 0 among the last HISTORY in `hist`
    (oldest first), weighted 1..n so the most recent counts most (house extension: the book says the average 'leans
    on recent years' and names no weights); (None, 0) with no such year."""
    use = [h for h in hist[-HISTORY:] if _n(h["fcf"], h["ni"]) and h["ni"] > 0]
    if not use:
        return None, 0
    w = range(1, len(use) + 1)
    return sum(k * h["fcf"] / h["ni"] for k, h in zip(w, use)) / sum(w), len(use)


def payback(f, g, p, cap=PAYBACK_CAP):
    """(year i the running sum of FCF per share, growing at g from year 1, reaches the price p; years to payback =
    (i - 1) + the share of year i's cash still needed), the reference implementation's convention; (None, None) when it
    never does within `cap` years."""
    if not _n(f, g, p) or f <= 0 or g <= -1:
        return None, None
    cum = 0.0
    for i in range(1, cap + 1):
        fi = f * (1 + g) ** i
        cum += fi
        if cum >= p:
            return i, (i - 1) + (p - (cum - fi)) / fi
    return None, None


def payback_years(f, g, p):
    """Years until the cumulative FCF per share repays the price p (see payback); None = never (within 50 years)."""
    return payback(f, g, p)[1]


def owner_earnings(ocf, capex, tax, maint, sbc=0.0):
    """Operating cash flow - stock compensation - maintenance capex + the tax provision (capex and tax stored
    negative, the SBC add-back positive). sbc=0 is the book's own version (SBC left added back)."""
    return ocf - sbc + maint * capex - tax if _n(ocf, capex, tax, maint, sbc) else None


def equity_bond(bvps, roe, retained, n, pe, hurdle, price):
    out = dict.fromkeys(("retained", "growth", "future_bvps", "future_eps", "future_price", "sticker", "ret"))
    if _n(retained):
        out["retained"] = retained = min(1.0, max(0.0, retained))     # paying out more than earned retains nothing
    if not _n(roe, retained):
        return out
    out["growth"] = g = retained * roe
    if not _n(bvps):
        return out
    out["future_bvps"] = fb = bvps * (1 + g) ** n
    out["future_eps"] = fe = fb * roe
    if not _n(pe):
        return out
    out["future_price"] = fp = fe * pe
    out["sticker"] = fp / (1 + hurdle) ** n
    out["ret"] = (fp / price) ** (1 / n) - 1 if fp > 0 else None
    return out


def flag(says):
    answered = [s for s in says.values() if s != "n/a"]
    return EVERY if answered and all(s == "cheap" for s in answered) else NOT_EVERY


def results(d, inp, price, ntm_eps, hurdle, shares_now):
    """Every number and verdict the section shows, from collect()'s data and the inputs in use (a user's text in a
    number cell counts as no value, as the sheet's IFERROR / ISNUMBER guards do)."""
    if not d.get("ok"):
        return {"ok": False, "why": d.get("why")}
    i = {k: (v if num(v) else None) for k, v in inp.items()}
    v = d["vals"]
    sh = v["shares"]
    r = {"ok": True, "year": d["year"]}
    r["fcf_ratio"], r["fcf_ratio_years"] = fcf_ratio(d.get("fcf_hist") or [])
    r["eps_gaap"] = v.get("eps_gaap")
    r["fcfps"] = f = r["fcf_ratio"] * r["eps_gaap"] if _n(r["fcf_ratio"], r["eps_gaap"]) else None
    r["pb_price"] = payback_price(f, i["xc.fcf_growth"])
    r["pb_year"], r["pb_years"] = payback(f, i["xc.fcf_growth"], price)
    yrs = r["pb_years"]
    r["pb_check"] = ("n/a: no FCF per share" if f is None else "never pays back" if yrs is None else
                     f"within {PAYBACK_YEARS} years: cheap" if yrs <= PAYBACK_YEARS else
                     f"over {PAYBACK_YEARS} years (R-210)")
    m = i["xc.maint_share"]
    has_sbc = "sbc" in d["rows"]                   # no SBC row: the book's version, warned in collect()
    r["sbc"] = (v["sbc"] or 0.0) if has_sbc else 0.0
    r["maint_capex"] = -m * v["capex"] if _n(m) else None
    r["oe"] = oe = owner_earnings(v["ocf"], v["capex"], v["tax"], m, r["sbc"])
    r["oeps"] = oe / sh if num(oe) else None
    r["tencap"] = tc = TEN_CAP * r["oeps"] if num(r["oeps"]) else None
    r["tencap_gap"] = price / tc - 1 if num(tc) and tc > 0 else None
    hist = []
    for h in d["history"]:
        o = owner_earnings(h["ocf"], h["capex"], h["tax"], m, (h["sbc"] or 0.0) if has_sbc else 0.0)
        oeps = o / h["shares"] if num(o) else None
        hist.append({"year": h["year"], "oeps": oeps, "eps": h["eps"],
                     "ratio": oeps / h["eps"] if num(oeps) and h["eps"] > 0 else "n/a"})
    r["history"] = hist
    ratios = [x["ratio"] for x in hist if num(x["ratio"])]
    r["oe_under"], r["oe_count"] = sum(x < OE_FLOOR for x in ratios), len(ratios)
    r["oe_check"] = ("n/a" if not ratios else f"{OE_FLOOR:.0%} or more every year" if not r["oe_under"]
                     else f"under {OE_FLOOR:.0%} in {r['oe_under']} of {len(ratios)} years (R-211)")
    r["bvps"] = v["equity"] / sh
    r["bond"] = equity_bond(r["bvps"], i["xc.roe"], i["xc.retained"], BOND_YEARS, i["xc.hist_pe"], hurdle, price)
    r["ey"] = ntm_eps / price if _n(ntm_eps) else None
    t = (d.get("treasury") or {}).get("yield")
    r["treasury"] = t if num(t) else None
    r["spread"] = r["ey"] - t if _n(r["ey"], t) else None
    rev, cm, cp = i["xc.normal_rev"], i["xc.cash_margin"], i["xc.capex_pct"]
    r["maint_pct"] = m * cp if _n(m, cp) else None
    r["nfcf"] = rev * (cm - r["maint_pct"]) if _n(rev, cm, r["maint_pct"]) else None
    r["nfcf_ps"] = r["nfcf"] / shares_now if _n(r["nfcf"]) else None
    r["nfcf_yield"] = r["nfcf_ps"] / price if _n(r["nfcf_ps"]) else None

    def lens(x, cheap):
        return "n/a" if x is None else ("cheap" if cheap(x) else "not cheap")
    says = {"payback": "n/a" if f is None else lens(yrs, lambda y: y <= PAYBACK_YEARS) if yrs is not None
            else "not cheap",
            "tencap": lens(tc, lambda x: price <= x), "bond": lens(r["bond"]["sticker"], lambda x: price <= x),
            "treasury": lens(r["spread"], lambda s: s > 0), "nfcf": lens(r["nfcf_yield"], lambda y: y >= CHEAP_YIELD)}
    r["says"] = says
    r["cheap"] = sum(s == "cheap" for s in says.values())
    r["answered"] = sum(s != "n/a" for s in says.values())
    r["flag"] = flag(says)
    return r


def md_lines(d, r):
    """context.md's cross-check section: what each lens says at the defaults, for the agent to weigh."""
    L = ["## Cross-checks (the book's simple lenses, on the Valuation tab's section 8)", ""]
    if not r.get("ok"):
        return L + [f"Not run: {r.get('why') or d.get('why')}.", ""]

    def p(x, f="{:,.2f}"):
        return f.format(x) if num(x) else "n/a"
    eb, y = r["bond"], r["year"]
    L += [f"At the defaults below (the user may change them on the tab); last actual year {y}.", "",
          f"- Payback Time (R-210): FCF ratio {p(r['fcf_ratio'], '{:.0%}')} (FCF / net income, weighted over "
          f"{r['fcf_ratio_years']} profitable years, recent heaviest) × GAAP diluted EPS {y} ${p(r['eps_gaap'])} = "
          f"FCF per share ${p(r['fcfps'])}; payback price ${p(r['pb_price'])}; years to repay today's price "
          f"{p(r['pb_years'], '{:.1f}')} → {r['pb_check']}",
          f"- Ten Cap: owner earnings" + (", after stock compensation (R-110)," if "sbc" in d["rows"] else
                                          " (the book's version: MOD has no SBC row, so SBC stays added back)")
          + f" ${p(r['oe'], '{:,.0f}')}M, ${p(r['oeps'])} a share; Ten Cap price "
          f"${p(r['tencap'])}; today's price vs it {p(r['tencap_gap'], '{:+.0%}')}",
          f"- Owner earnings vs EPS (R-211): {r['oe_check']} ("
          + ", ".join(f"{h['year']} {p(h['ratio'], '{:.0%}')}" for h in r["history"]) + ")",
          f"- Equity Bond: book value per share ${p(r['bvps'])}, retained share used "
          f"{p(eb['retained'], '{:.0%}')} (clamped to 0-100%), equity growth {p(eb['growth'], '{:.1%}')}, "
          f"future price ${p(eb['future_price'])}, sticker price ${p(eb['sticker'])} (at the hurdle), return a year "
          f"{p(eb['ret'], '{:.1%}')}",
          f"- Bond comparison: earnings yield {p(r['ey'], '{:.2%}')} vs 10-year Treasury "
          f"{p(r['treasury'], '{:.2%}')}" + ("" if r["treasury"] is not None else
                                            f" ({(d.get('treasury') or {}).get('error', 'not fetched')})"),
          f"- Normalized FCF (R-147): ${p(r['nfcf'], '{:,.0f}')}M, ${p(r['nfcf_ps'])} a share, yield "
          f"{p(r['nfcf_yield'], '{:.1%}')} (cheap above 10%)",
          f"- Lenses that say cheap: {r['cheap']} of {r['answered']} answered → {r['flag']}", "",
          "Defaults (key: value, where from):", ""]
    L += [f"- {k}: {x['value'] if not num(x['value']) else round(x['value'], 4)} ({x['anchor']}): {x['reason']}"
          for k, x in d["defaults"].items()]
    L += [f"- Warning: {w}" for w in d.get("warnings") or []]
    return L + [""]
