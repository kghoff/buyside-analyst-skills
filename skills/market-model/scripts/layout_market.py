"""The Market tab (spec 5.2): the gauge. Now (the latest row's level, EPS, P/E, implied WACC and ERP, the two reads
and the regime, revisions), the algorithm against the book, the splice of FE's FactSet series with ours, the yellow
inputs, the fixed median company and its WACC grid (the implied WACC reads off it), and the history since 1991.
Every formula's value is also worked out here in Python (dcfmath) for verify.

The map (constants below; formulas use them, never literal row numbers): 1-2 title; NOW 4, rows 5-27 (27: the grid check); ALGORITHM 28-35;
SPLICE 37-41; INPUTS 43-56 and the Q7 calibration note 57; MEDIAN COMPANY 59-68 (years in C:AF); WACC GRID 70-112;
HISTORY 115, heads 116, rows from 117 (year-ends linked to Earnings vs Multiple, then the typed monthly rows);
charts 1-7 at F:X, rows 3-54."""
import charts as C
import dcfmath as D
from kit import DATE, EPS, INT, MULT, NUM, PCT, PCT2, head, header_row, serial, title
from layout_decomp import R0 as DEC_R0
from xlsx import colname

TAB = "Market"
Q = f"'{TAB}'"
E = "'Earnings vs Multiple'"
R_NOW0, R_ALGO, R_SPLICE, R_INPUTS, R_NOTE, R_MED, R_GRID_HEAD, R_GRID0, R_HIST_HEAD = 5, 28, 37, 43, 57, 59, 70, 72, 116
R_GRID1 = R_GRID0 + len(D.GRID) - 1                         # 112
R_H0 = R_HIST_HEAD + 1                                      # 117, the first history row
YEARS = [colname(3 + t) for t in range(D.N)]                # C..AF
BOOK_PE, BOOK_PROXY = 16.0, 0.08                            # the book's market P/E and proxy return (R-192)
INPUTS = [  # key, label, default, format, note
    ("pe_fear", "P/E read: fear below", D.BANDS["pe_fear"], MULT, "The book's normal range is 14-22x NTM (R-192)"),
    ("pe_euphoria", "P/E read: euphoria above", D.BANDS["pe_euphoria"], MULT, "The book's normal range is 14-22x NTM"),
    ("erp_fear", "ERP read: fear above", D.BANDS["erp_fear"], PCT,
     "House line (approved 2026-11-30), from the book's anchors: the 9x trough of 2008-09 implied about an 11% ERP"),
    ("erp_euphoria", "ERP read: euphoria below", D.BANDS["erp_euphoria"], PCT,
     "House line (approved 2026-11-30), from the book's anchors: 26x peaks implied about a 2% ERP"),
    ("g", "Median company: revenue growth", D.MEDIAN["g"], PCT, "The book's median S&P company: 4.5%"),
    ("m0", "Median company: operating margin, year 1", D.MEDIAN["m0"], PCT, "The book's median company: 15%"),
    ("bps", "Median company: margin change, bps a year", D.MEDIAN["bps"], "0", "The book: plus 5 bps a year"),
    ("tax", "Median company: tax rate", D.MEDIAN["tax"], PCT, "The book: 25%"),
    ("roic", "Median company: ROIC, year 1", D.MEDIAN["roic"], PCT, "The book: 15%"),
    ("tvm", "Median company: terminal multiple (x year-30 FCF)", D.MEDIAN["tvm"], MULT, "The book: 10x"),
    ("nd", "Median company: net debt, % of EV", D.MEDIAN["nd"], PCT, "The course DCF's 35% plug"),
    ("rate", "Median company: interest rate on net debt", D.MEDIAN["rate"], PCT, "The course DCF's 5.5%"),
    ("capex_share", "Median company: capex, share of next year's change in invested capital", D.MEDIAN["capex_share"],
     PCT, "The course DCF's 75%"),
]
IN_ROW = {k: R_INPUTS + 1 + i for i, (k, *_r) in enumerate(INPUTS)}
HIST = ["Date", "Basis", "S&P 500", "NTM EPS", "Trailing EPS", "NTM P/E", "Trailing P/E", "10-year", "Earnings yield",
        "Implied WACC", "WACC on the grid", "ERP", "P/E read", "ERP read", "Regime", "Fear line", "Market P/E (book)",
        "Euphoria line", "Dividend yield", "NTM EPS 30-day change", "NTM EPS 90-day change", "Revision breadth",
        "Coverage", "Names revised up", "Names revised down"]
HIST_HEADS = ("Date", "Basis", "S&P 500", "NTM EPS")
MONTHLY_FIELDS = {"level": "S&P 500", "ntm": "NTM EPS", "trailing": "Trailing EPS", "tnx": "10-year",
                  "dy": "Dividend yield", "chg30": "NTM EPS 30-day change", "chg90": "NTM EPS 90-day change",
                  "breadth": "Revision breadth", "coverage": "Coverage", "up": "Names revised up",
                  "down": "Names revised down"}
HC = {h: colname(i + 1) for i, h in enumerate(HIST)}
NOW = [  # row label, history column (a link to the last row) or None for a formula below, format
    ("Date", "Date", DATE), ("S&P 500", "S&P 500", NUM), ("NTM EPS (index points)", "NTM EPS", EPS),
    ("Trailing EPS (index points)", "Trailing EPS", EPS), ("NTM P/E", "NTM P/E", MULT),
    ("Trailing P/E", "Trailing P/E", MULT), ("NTM P/E: share of history below today", None, PCT),
    ("10-year Treasury", "10-year", PCT2), ("Earnings yield (NTM)", "Earnings yield", PCT2),
    ("Implied WACC (median company)", "Implied WACC", PCT2), ("WACC on the grid", "WACC on the grid", "General"),
    ("Equity risk premium (implied WACC − 10-year)", "ERP", PCT2), ("P/E read", "P/E read", "General"),
    ("ERP read", "ERP read", "General"), ("Regime", "Regime", "General"), ("Dividend yield", "Dividend yield", PCT2),
    ("NTM EPS growth (NTM ÷ trailing − 1, the Street's)", None, PCT), ("Market proxy return (growth + dividend)", None, PCT),
    ("NTM EPS change, 30 days", "NTM EPS 30-day change", PCT), ("NTM EPS change, 90 days", "NTM EPS 90-day change", PCT),
    ("Revision breadth (names up − down, share)", "Revision breadth", PCT), ("Coverage (share of S&P 500 market cap)", "Coverage", PCT),
    ("Grid check", None, "General"),
]
NOW_KEY = {"Date": "date", "S&P 500": "level", "NTM EPS": "ntm", "Trailing EPS": "trailing", "NTM P/E": "pe",
           "Trailing P/E": "pe_tr", "10-year": "tnx", "Earnings yield": "ey", "Implied WACC": "wacc",
           "WACC on the grid": "flag", "ERP": "erp", "P/E read": "pr", "ERP read": "er", "Regime": "regime",
           "Dividend yield": "dy", "NTM EPS 30-day change": "chg30", "NTM EPS 90-day change": "chg90",
           "Revision breadth": "breadth", "Coverage": "coverage"}
NOW_ROW = {label: R_NOW0 + i for i, (label, *_r) in enumerate(NOW)}


def read_inputs(ws):
    labels = {label: k for k, label, *_r in INPUTS}
    out = {}
    for r in range(R_INPUTS, R_INPUTS + len(INPUTS) + 3):
        k = labels.get(ws[f"A{r}"].value)
        v = ws[f"B{r}"].value
        if k and isinstance(v, (int, float)) and not isinstance(v, bool):
            out[k] = v
    return out


def read_fe_point(ws):
    for r in range(R_SPLICE, R_SPLICE + 6):
        if ws[f"A{r}"].value == "FE (FactSet)" and isinstance(ws[f"C{r}"].value, (int, float)):
            d = ws[f"B{r}"].value
            return {"date": d.date().isoformat() if hasattr(d, "date") else str(d), "ntm": ws[f"C{r}"].value,
                    "note": ws[f"C{r}"].comment.text if ws[f"C{r}"].comment else "FE workbook"}
    return None


def resolve_inputs(saved):
    return {k: saved.get(k, default) for k, _l, default, *_r in INPUTS}


def _params(inp):
    return {k: inp[k] for k in D.MEDIAN}


def _bands(inp):
    return {k: inp[k] for k in D.BANDS}


def _row_values(price, ntm, trailing, tnx, g, bands):
    pe = price / ntm
    wacc, flag = D.implied(pe, g)
    erp = wacc - tnx
    pr, er = D.read_pe(pe, bands), D.read_erp(erp, bands)
    return {"pe": pe, "pe_tr": price / trailing if trailing else None, "ey": 1 / pe, "wacc": wacc, "flag": flag,
            "erp": erp, "pr": pr, "er": er, "regime": D.regime(pr, er)}


def lay(w, monthly, dec, inp, fe_point):
    """monthly: the Market tab's own rows (oldest first, this run's last; not changed); dec: layout_decomp.lay's
    result."""
    p, bands = _params(inp), _bands(inp)
    rw, g = D.rows(p), D.grid(p)
    gp = [x[2] for x in g]
    if any(x <= 0 for x in gp) or any(b >= a for a, b in zip(gp, gp[1:])):
        mine = "; ".join(f"{label} = {inp[k]:g}" for k, label, *_r in INPUTS if k in D.MEDIAN)
        raise SystemExit("market-model: with the Market tab's yellow median-company inputs (" + mine + ") the WACC "
                         "grid's P/E is not positive and falling as the WACC rises, so no implied WACC can be read "
                         "from it. Move those inputs back toward the book's (growth 4.5%, margin 15%, ROIC 15%, "
                         "10x terminal) and rerun.")
    book = all(p[k] == D.MEDIAN[k] for k in D.MEDIAN)
    w.sh.widths.update({1: 46, 2: 14, 3: 30, 4: 16})
    title(w, "A1", "The market: S&P 500 valuation, implied WACC and ERP, regime",
          "NTM = next twelve months, the Street's consensus. Our own bottom-up series (Yahoo) since 2026-11; FE's "
          "FactSet series before. Implied WACC: the WACC at which the fixed median company below is worth today's P/E.")

    # INPUTS
    head(w, f"A{R_INPUTS}", "INPUTS (yours: yellow, kept across runs)")
    for k, label, _d, fmt, note in INPUTS:
        w.text(f"A{IN_ROW[k]}", label)
        w.input_(f"B{IN_ROW[k]}", k, inp[k], fmt, note)
    ref = lambda k: f"$B${IN_ROW[k]}"   # noqa: E731
    pe8, w165 = D.pe_at(p, 0.08, rw), D.implied(16.5, g)[0]
    w.text(f"A{R_NOTE}", f"Calibration (decided 2026-11-30): with these inputs the company is worth {pe8:.1f}x at an "
                         f"8% WACC; the book's own run of its median company gave about 16.5x, so a 16.5x market reads "
                         f"about {w165:.1%} here. "
                         + ("The book's inputs are kept as they are" if book else
                            "These are your inputs (changed from the book's)")
                         + "; every year is read on the same company, so the history's swings are unaffected.",
           i=True, wrap=True)

    # MEDIAN COMPANY
    head(w, f"A{R_MED}", "MEDIAN COMPANY (the book's median S&P company on the course DCF's mechanics; scale-free)")
    labels = ["Year", "Revenue", "Operating margin", "Operating profit", "NOPAT", "Change in invested capital",
              "Invested capital", "Capex", "FCF"]
    R = {k: R_MED + 1 + i for i, k in enumerate(["year", "rev", "margin", "ebit", "nopat", "dic", "ic", "capex", "fcf"])}
    for k, label in zip(R, labels):
        w.text(f"A{R[k]}", label)
    for t, c in enumerate(YEARS):
        pc = YEARS[t - 1] if t else None
        nc = YEARS[t + 1] if t + 1 < D.N else None
        w.typed(f"{c}{R['year']}", t + 1, INT, "Year of the forecast")
        if t == 0:
            w.typed(f"{c}{R['rev']}", 1.0, "0.000", "Scale-free: the P/E does not depend on the company's size")
            w.formula(f"{c}{R['margin']}", ref("m0"), PCT2, rw["margin"][0])
            w.formula(f"{c}{R['ic']}", f"{c}{R['nopat']}/{ref('roic')}", "0.000", rw["ic"][0])
        else:
            w.formula(f"{c}{R['rev']}", f"{pc}{R['rev']}*(1+{ref('g')})", "0.000", rw["rev"][t])
            bump = f"+{ref('bps')}/10000" if t < D.N - 1 else ""
            w.formula(f"{c}{R['margin']}", f"{pc}{R['margin']}{bump}", PCT2, rw["margin"][t])
            w.formula(f"{c}{R['dic']}", f"{pc}{R['ic']}*({c}{R['ebit']}/{pc}{R['ebit']}-1)", "0.0000", rw["dic"][t])
            w.formula(f"{c}{R['ic']}", f"{pc}{R['ic']}+{c}{R['dic']}", "0.000", rw["ic"][t])
        w.formula(f"{c}{R['ebit']}", f"{c}{R['rev']}*{c}{R['margin']}", "0.0000", rw["ebit"][t])
        w.formula(f"{c}{R['nopat']}", f"{c}{R['ebit']}*(1-{ref('tax')})", "0.0000", rw["nopat"][t])
        capex = f"-{nc}{R['dic']}*{ref('capex_share')}" if nc else f"{pc}{R['capex']}"
        w.formula(f"{c}{R['capex']}", capex, "0.0000", rw["capex"][t])
        w.formula(f"{c}{R['fcf']}", f"{c}{R['nopat']}+{c}{R['capex']}", "0.0000", rw["fcf"][t])

    # WACC GRID
    head(w, f"A{R_GRID_HEAD}", "WACC GRID (the median company's P/E at each WACC)")
    header_row(w, R_GRID_HEAD + 1, ["WACC", "EV", "P/E"])
    F, L_ = f"$C${R['fcf']}:$AF${R['fcf']}", f"$C${R['year']}:$AF${R['year']}"
    for i, (r_, ev, pe) in enumerate(g):
        r = R_GRID0 + i
        w.typed(f"A{r}", r_, PCT2, "Grid step (4% to 14% by 0.25%)")
        w.formula(f"B{r}", f"SUMPRODUCT({F}/(1+A{r})^{L_})+{ref('tvm')}*$AF${R['fcf']}/(1+A{r})^{D.N}", "0.000", ev)
        w.formula(f"C{r}", f"(B{r}-{ref('nd')}*B{r})/(($C${R['ebit']}-{ref('rate')}*{ref('nd')}*B{r})*(1-{ref('tax')}))",
                  MULT, pe)
    GW, GP = f"$A${R_GRID0}:$A${R_GRID1}", f"$C${R_GRID0}:$C${R_GRID1}"
    # live: the user can change the inputs in Excel without a rerun; the interpolation needs a falling, positive P/E
    w.text(f"D{R_GRID0}", "Grid check", b=True)
    w.formula(f"E{R_GRID0}", f"IF(SUMPRODUCT(($C${R_GRID0 + 1}:$C${R_GRID1}>=$C${R_GRID0}:$C${R_GRID1 - 1})*1)"
                             f'+COUNTIF({GP},"<=0")>0,"CHECK: grid P/E not falling; implied WACC invalid","OK")',
              "General", "OK")

    def implied_f(x):
        k = f"MATCH({x},{GP},-1)"
        return (f"IF({x}>=$C${R_GRID0},$A${R_GRID0},IF({x}<=$C${R_GRID1},$A${R_GRID1},INDEX({GW},{k})+"
                f"(INDEX({GP},{k})-{x})/(INDEX({GP},{k})-INDEX({GP},{k}+1))*(INDEX({GW},{k}+1)-INDEX({GW},{k}))))")

    # HISTORY
    head(w, f"A{R_HIST_HEAD - 1}", "HISTORY (year-ends from Earnings vs Multiple, then one row per universe snapshot)")
    header_row(w, R_HIST_HEAD, HIST)
    hist = []                                                   # (row, values) for NOW and the charts
    r = R_H0
    for x in dec["rows"]:
        if not isinstance(x["year"], int):
            continue
        er = dec["year_row"][x["year"]]
        if x.get("tnx") is None:
            raise SystemExit(f"market-model: the {x['year']} row of Earnings vs Multiple has no 10-year yield "
                             f"('Earnings vs Multiple'!F{er}); the ERP needs it")
        w.link(f"A{r}", f"{E}!B{er}", DATE, None, check=False)
        w.link(f"B{r}", f"{E}!G{er}", "General", x["source"], check=False)
        w.link(f"C{r}", f"{E}!C{er}", NUM, x["price"], check=False)
        w.link(f"D{r}", f"{E}!D{er}", EPS, x["ntm"], check=False)
        if x.get("trailing") is not None:
            w.link(f"E{r}", f"{E}!E{er}", EPS, x["trailing"], check=False)
        w.link(f"H{r}", f"{E}!F{er}", PCT2, x["tnx"], check=False)
        hist.append((r, {"date": x["date"], "level": x["price"], "ntm": x["ntm"], "trailing": x.get("trailing"),
                         "tnx": x["tnx"], "basis": x["source"]}))
        r += 1
    m0 = r
    for m in monthly:
        if m.get("tnx") is None:
            raise SystemExit(f"market-model: the {m['date']} monthly row has no 10-year yield; the ERP needs it")
        note = f"The {m['date']} universe snapshot, S&P 500 members bottom-up ({m['basis']})"
        w.typed(f"A{r}", serial(m["date"]), DATE, "The universe snapshot's date")
        w.typed_text(f"B{r}", m["basis"], "Our own series: the members' consensus, summed on index weights")
        w.typed(f"C{r}", m["level"], NUM, f"^GSPC close on or before {m['date']} (Yahoo, through lib/marketdata)")
        w.typed(f"D{r}", m["ntm"], EPS, note)
        w.typed(f"E{r}", m["trailing"], EPS, note)
        w.typed(f"H{r}", m["tnx"], PCT2, f"^TNX close on or before {m['date']} ÷ 100")
        for k, fmt in (("dy", PCT2), ("chg30", PCT), ("chg90", PCT), ("breadth", PCT), ("coverage", PCT),
                       ("up", INT), ("down", INT)):
            w.typed(f"{HC[MONTHLY_FIELDS[k]]}{r}", m.get(k), fmt, note)
        hist.append((r, dict(m)))
        r += 1
    last = r - 1
    for row, v in hist:
        x = _row_values(v["level"], v["ntm"], v.get("trailing"), v["tnx"], g, bands)
        v.update(x)
        w.formula(f"F{row}", f"C{row}/D{row}", MULT, x["pe"])
        if v.get("trailing") is not None:
            w.formula(f"G{row}", f"C{row}/E{row}", MULT, x["pe_tr"])
        else:
            w.text(f"G{row}", "n/a", i=True)
        w.formula(f"I{row}", f"1/F{row}", PCT2, x["ey"])
        w.formula(f"J{row}", implied_f(f"F{row}"), PCT2, x["wacc"])
        w.formula(f"K{row}", f'IF(F{row}>=$C${R_GRID0},"below grid",IF(F{row}<=$C${R_GRID1},"above grid","in grid"))',
                  "General", x["flag"])
        w.formula(f"L{row}", f"J{row}-H{row}", PCT2, x["erp"])
        w.formula(f"M{row}", f'IF(F{row}<{ref("pe_fear")},"fear",IF(F{row}>{ref("pe_euphoria")},"euphoria","normal"))',
                  "General", x["pr"])
        w.formula(f"N{row}", f'IF(L{row}>{ref("erp_fear")},"fear",IF(L{row}<{ref("erp_euphoria")},"euphoria","normal"))',
                  "General", x["er"])
        w.formula(f"O{row}", f'IF(M{row}=N{row},M{row},"mixed: P/E says "&M{row}&", ERP says "&N{row})', "General",
                  x["regime"])
        w.formula(f"P{row}", ref("pe_fear"), MULT, inp["pe_fear"])
        w.formula(f"Q{row}", f"$B${R_ALGO + 7}", MULT, BOOK_PE)
        w.formula(f"R{row}", ref("pe_euphoria"), MULT, inp["pe_euphoria"])

    # NOW
    head(w, f"A{R_NOW0 - 1}", "NOW")
    lv = hist[-1][1]
    pes = [v["pe"] for _, v in hist]
    pct_below = sum(1 for x in pes if x < lv["pe"]) / (len(pes) - 1)
    growth = lv["ntm"] / lv["trailing"] - 1 if lv.get("trailing") else None
    proxy = growth + lv["dy"] if growth is not None and lv.get("dy") is not None else None
    for label, col, fmt in NOW:
        rr = NOW_ROW[label]
        w.text(f"A{rr}", label)
        if col:
            v = lv.get(NOW_KEY[col])
            if v is None:
                w.text(f"B{rr}", "n/a", i=True)
            else:
                w.formula(f"B{rr}", f"{HC[col]}{last}", fmt, v, check=col != "Date")
    hr = lambda c: f"${HC[c]}${R_H0}:${HC[c]}${last}"   # noqa: E731
    # SUMPRODUCT compares the numbers themselves; COUNTIF's "<"&B9 would round today's P/E to 15 digits as text
    w.formula(f"B{NOW_ROW['NTM P/E: share of history below today']}",
              f'SUMPRODUCT(({hr("NTM P/E")}<B{NOW_ROW["NTM P/E"]})*1)/(COUNT({hr("NTM P/E")})-1)', PCT, pct_below)
    gr = NOW_ROW["NTM EPS growth (NTM ÷ trailing − 1, the Street's)"]
    if growth is not None:
        w.formula(f"B{gr}", f"B{NOW_ROW['NTM EPS (index points)']}/B{NOW_ROW['Trailing EPS (index points)']}-1",
                  PCT, growth)
    else:
        w.text(f"B{gr}", "n/a", i=True)
    pr_ = NOW_ROW["Market proxy return (growth + dividend)"]
    if proxy is not None:
        w.formula(f"B{pr_}", f"B{gr}+B{NOW_ROW['Dividend yield']}", PCT, proxy)
    else:
        w.text(f"B{pr_}", "n/a", i=True)
    w.formula(f"B{NOW_ROW['Grid check']}", f"$E${R_GRID0}", "General", "OK")
    w.text(f"C{NOW_ROW['Grid check']}", "The WACC grid's P/E must be positive and falling for the implied WACC",
           i=True)
    w.text(f"C{NOW_ROW['NTM P/E: share of history below today']}", "Every history row, year-ends and months", i=True)
    w.text(f"C{NOW_ROW['Implied WACC (median company)']}", "Reads off the WACC grid below", i=True)
    w.text(f"C{NOW_ROW['Regime']}", "Both reads agree, or 'mixed' with what each says", i=True)

    # ALGORITHM
    head(w, f"A{R_ALGO}", "ALGORITHM: realized vs forward EPS growth, against the book")
    lf, y0 = dec["last_full"], dec["rows"][0]["year"]
    w.text(f"A{R_ALGO + 1}", "Last full year")
    w.formula(f"B{R_ALGO + 1}", f"MAX({E}!$A${DEC_R0 + 1}:$A${dec['last']})", INT, lf)
    header_row(w, R_ALGO + 2, ["", "Realized: trailing GAAP EPS", "Forward: NTM EPS", "The book (R-192)"])
    by = {x["year"]: x for x in dec["rows"] if isinstance(x["year"], int)}
    yr = f"$B${R_ALGO + 1}"
    for i, (label, n) in enumerate((("5-year CAGR", 5), ("10-year CAGR", 10), (f"CAGR since {y0}", lf - y0))):
        rr = R_ALGO + 3 + i
        w.text(f"A{rr}", label)
        since = i == 2
        back = str(y0) if since else f"{yr}-{n}"
        power = f"(1/({yr}-{y0}))" if since else f"(1/{n})"
        for col, src, k in (("B", "E", "trailing"), ("C", "D", "ntm")):
            at = lambda y: (f"INDEX({E}!${src}${DEC_R0}:${src}${dec['last']},"   # noqa: E731
                            f"MATCH({y},{E}!$A${DEC_R0}:$A${dec['last']},0))")
            a, b = by[lf].get(k), (by.get(lf - n) or {}).get(k)
            if a and b:
                w.formula(f"{col}{rr}", f"({at(yr)}/{at(back)})^{power}-1", PCT, (a / b) ** (1 / n) - 1)
            else:
                w.text(f"{col}{rr}", "n/a", i=True)
        w.text(f"D{rr}", "6-8% EPS a year; about 5% revenue")
    w.text(f"A{R_ALGO + 6}", "Market proxy return (the book: EPS growth + dividend yield)")
    w.typed(f"B{R_ALGO + 6}", BOOK_PROXY, PCT, "The book: about 8% (Expectations › Where Market Returns Come From)")
    w.text(f"A{R_ALGO + 7}", "Market P/E (the book)")
    w.typed(f"B{R_ALGO + 7}", BOOK_PE, MULT, "The book: about 16x over time (R-192)")

    # SPLICE
    head(w, f"A{R_SPLICE}", "SPLICE: FE's FactSet series and ours, side by side")
    header_row(w, R_SPLICE + 1, ["", "Date", "NTM EPS", "Basis"])
    own = monthly[0]
    w.text(f"A{R_SPLICE + 3}", "Own, bottom-up (Yahoo)")
    w.formula(f"B{R_SPLICE + 3}", f"A{m0}", DATE, None, check=False)
    w.formula(f"C{R_SPLICE + 3}", f"D{m0}", EPS, own["ntm"])
    w.text(f"D{R_SPLICE + 3}", "Members' consensus summed on index weights")
    if fe_point:
        w.text(f"A{R_SPLICE + 2}", "FE (FactSet)")
        w.typed(f"B{R_SPLICE + 2}", serial(fe_point["date"]), DATE, "FE's last point")
        w.typed(f"C{R_SPLICE + 2}", fe_point["ntm"], EPS, fe_point["note"])
        w.text(f"D{R_SPLICE + 2}", "FactSet's NTM index aggregate")
        w.text(f"A{R_SPLICE + 4}", "Gap, own vs FE")
        w.formula(f"C{R_SPLICE + 4}", f"C{R_SPLICE + 3}/C{R_SPLICE + 2}-1", PCT, own["ntm"] / fe_point["ntm"] - 1)
        w.text(f"D{R_SPLICE + 4}", "Two constructions; the history labels each row's basis", i=True)
    else:
        w.text(f"A{R_SPLICE + 2}", "FE (FactSet): not available (the seed's point was not kept)", i=True)

    # CHARTS 1-7, at F:X rows 3-54
    dates = (f"{Q}!$A${R_H0}:$A${last}", [serial(v["date"]) for _, v in hist])
    col = lambda c, k: {"ref": f"{Q}!${HC[c]}${R_H0}:${HC[c]}${last}", "vals": [v.get(k) for _, v in hist]}   # noqa: E731
    s = lambda c, k, name, color, **kw: {"name": name, "color": color, **col(c, k), **kw}   # noqa: E731
    line = lambda series: [{"type": "line", "series": series}]   # noqa: E731
    for _, v in hist:
        v["fear"], v["book"], v["euph"] = inp["pe_fear"], BOOK_PE, inp["pe_euphoria"]
    lines = f"{inp['pe_fear']:g} / {BOOK_PE:g} / {inp['pe_euphoria']:g}x"
    c1 = C.chart(f"S&P 500 NTM P/E since {y0}, with the {lines} lines", dates,
                 line([s("NTM P/E", "pe", "NTM P/E", C.SUBJECT), s("Fear line", "fear", "Fear line", "7F7F7F", dash=True, thin=True),
                       s("Market P/E (book)", "book", "16x (book)", C.INDUSTRY, dash=True, thin=True),
                       s("Euphoria line", "euph", "Euphoria line", "7F7F7F", dash=True, thin=True)]), {"fmt": '0"x"'},
                 date_axis=True)
    c2 = C.chart("Implied ERP and the 10-year Treasury (implied WACC for reference)", dates,
                 line([s("ERP", "erp", "ERP", C.SUBJECT), s("10-year", "tnx", "10-year", C.BAR),
                       s("Implied WACC", "wacc", "Implied WACC", C.INDUSTRY, dash=True)]), {"fmt": "0%"}, date_axis=True)
    c3 = C.chart("S&P 500 level vs NTM EPS (log scales)", dates,
                 [{"type": "line", "axis": 1, "series": [s("S&P 500", "level", "S&P 500 (left)", C.INDUSTRY)]},
                  {"type": "line", "axis": 2, "series": [s("NTM EPS", "ntm", "NTM EPS (right)", C.SUBJECT)]}],
                 {"fmt": "#,##0", "log": True}, {"fmt": "0", "log": True}, date_axis=True)
    c4 = C.chart("Earnings yield (NTM) vs the 10-year Treasury", dates,
                 line([s("Earnings yield", "ey", "Earnings yield", C.SUBJECT), s("10-year", "tnx", "10-year", C.BAR)]),
                 {"fmt": "0%"}, date_axis=True)
    c5 = C.xy("P/E vs WACC: the median company, and today", [
        {"name": "Median company", "x": (f"{Q}!{GW}", [x[0] for x in g]), "y": (f"{Q}!{GP}", [x[2] for x in g]),
         "color": C.INDUSTRY, "line": True, "marker": False},
        {"name": "Today", "x": (f"{Q}!$B${NOW_ROW['Implied WACC (median company)']}", [lv["wacc"]]),
         "y": (f"{Q}!$B${NOW_ROW['NTM P/E']}", [lv["pe"]]), "color": C.SUBJECT, "line": False, "marker": True}],
        "0%", '0"x"')
    c6 = C.chart("Forward NTM EPS vs realized trailing EPS (index points)", dates,
                 line([s("NTM EPS", "ntm", "NTM EPS (the Street's)", C.SUBJECT),
                       s("Trailing EPS", "trailing", "Trailing EPS (realized)", C.BAR)]), {"fmt": "0"}, date_axis=True)
    mrows = [v for rr_, v in hist if rr_ >= m0]
    mdates = (f"{Q}!$A${m0}:$A${last}", [serial(v["date"]) for v in mrows])
    mcol = lambda c, k, name, color: {"name": name, "color": color, "ref": f"{Q}!${HC[c]}${m0}:${HC[c]}${last}",   # noqa: E731
                                      "vals": [v.get(k) for v in mrows], "marker": True}   # one row shows as a dot
    c7 = C.chart("Market revisions: NTM EPS change and breadth (monthly, from 2026-11)", mdates,
                 [{"type": "line", "axis": 1, "series": [mcol("NTM EPS 30-day change", "chg30", "30-day change", C.SUBJECT),
                                                         mcol("NTM EPS 90-day change", "chg90", "90-day change", C.INDUSTRY)]},
                  {"type": "line", "axis": 2,   # a line: bars on the second axis bunch up beside a date axis
                   "series": [mcol("Revision breadth", "breadth", "Breadth (right)", C.BAR)]}],
                 {"fmt": "0.0%"}, {"fmt": "0%"}, date_axis=len(mrows) > 1, date_unit=(1, "months"),
                 cat_fmt="mmm yyyy")   # one month: a category axis, where a date axis draws an empty plot
    place = [(5 + (k % 2) * 10, 3 + (k // 2) * 13, 9, 12) for k in range(7)]
    now = {"date": lv["date"], "basis": lv.get("basis"), "level": lv["level"], "ntm_eps": lv["ntm"],
           "trailing_eps": lv["trailing"], "pe_ntm": lv["pe"], "pe_trailing": lv["pe_tr"], "percentile": pct_below,
           "tnx": lv["tnx"], "earnings_yield": lv["ey"], "implied_wacc": lv["wacc"], "wacc_flag": lv["flag"],
           "erp": lv["erp"], "pe_read": lv["pr"], "erp_read": lv["er"], "regime": lv["regime"],
           "div_yield": lv.get("dy"), "ntm_growth": growth, "proxy_return": proxy, "chg30": lv.get("chg30"),
           "chg90": lv.get("chg90"), "breadth": lv.get("breadth"), "coverage": lv.get("coverage"),
           "bands": bands, "median_company": p, "calibration": {"pe_at_8pct": pe8, "wacc_at_16_5x": w165},
           "splice_gap": own["ntm"] / fe_point["ntm"] - 1 if fe_point else None}
    return {"last": last, "first_monthly": m0, "now": now,
            "charts": [(x, *pos) for x, pos in zip((c1, c2, c3, c4, c5, c6, c7), place)]}
