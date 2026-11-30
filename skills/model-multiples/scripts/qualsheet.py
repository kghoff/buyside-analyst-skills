"""The comp sheet's second table and the blocks under it (spec 2026-11-29 comp-sheet-gics-g44 §6): ONE SBC BASIS AND
QUALITY (one row per comp, in the comp sheet's order, driven by its Include? toggles in column T), PRUNED FROM THE
SUB-INDUSTRY, and SEC INPUTS (the typed facts every ratio is a formula on). It sits under the line block, left of
the charts (which start at column V), so the comp sheet and the charts do not move.

build.py calls layout() before it places the weekly data, then write()."""
import json
import os
import re
import statistics

import openpyxl

import comps_check as CC
import quality as Q
from xlsx import colname

QCOL = {k: colname(2 + j) for j, (k, *_) in enumerate(Q.COLUMNS)}          # B..K
ICOL = {n: colname(2 + j) for j, n in enumerate(Q.INPUTS)}                 # B..R
PRICE_COLS = ("ev_gp", "pe_gaap", "fcf_yield")


def layout(cn, n, n_pruned):
    """Row numbers of the blocks, starting three rows under the line block (which ends at cn + 12), and `end`, the
    last row used. n = comp rows (subject included)."""
    q = cn + 15                                   # title; q+1 GICS line; q+2 headers; rows from q+3
    lay = {"q_title": q, "q_sub": q + 1, "q_head": q + 2, "q0": q + 3, "qn": q + 2 + n}
    lay.update(avg=lay["qn"] + 1, med=lay["qn"] + 2, rank=lay["qn"] + 3)
    r = lay["rank"] + 3
    if n_pruned:
        lay.update(p_title=r, p_head=r + 1, p0=r + 2, pn=r + 1 + n_pruned)
        r = lay["pn"] + 3
    lay.update(i_title=r, i_head=r + 1, i0=r + 2, i_n=r + 1 + n)
    lay["end"] = lay["i_n"]
    return lay


def files_for(cfg, t):
    """comps.json files.<T> for a comp-sheet ticker. fetch_xbrl.py keys files by the comps.json spelling, while the
    comp sheet carries Yahoo's upper-case ticker, so the exact key first, then the same ticker in another case."""
    files = cfg.get("files") or {}
    if t in files:
        return files[t] or {}
    return next((v or {} for k, v in files.items() if str(k).upper() == str(t).upper()), {})


def rows_for(cfg, comp_rows):
    """{ticker: {"inp": quality.inputs(...), "m": quality.metrics(...)}} from each company's XBRL file
    (comps.json files.<T>.xbrl); a missing file or a recorded xbrl_error makes every input n/a with that reason."""
    out = {}
    for r in comp_rows:
        t = r["ticker"]
        f = files_for(cfg, t)
        p = f.get("xbrl")
        if f.get("xbrl_error") or not p or not os.path.exists(p):
            why = f"no SEC XBRL data: {f.get('xbrl_error') or 'no file (Step 5 fetches one per comp)'}"
            inp = {**{n: None for n in Q.INPUTS}, "why": {n: why for n in Q.INPUTS}, "src": {}, "derived": set()}
        else:
            inp = Q.inputs(json.load(open(p)))
        no_price = r.get("price") is None
        m = Q.metrics(inp, r.get("price"), r.get("mcap"), r.get("ev"), not r.get("ccy_mismatch"))
        out[t] = {"inp": inp, "m": m, "no_price": no_price}
    return out


# MOD's house ROIC row, the same patterns model-price-history's modmap.py uses (a copy; keep in sync): /model-ratios
# writes "ROIC asset (Invested Cap Avg) TTM", older hand-built models "ROICasset TTM".
ROIC_PATTERNS = (r"^ROICasset TTM$", r"^ROIC asset \(Invested Cap Avg\) TTM$", r"^ROIC ?asset.*TTM")


def mod_roic(recalced, fy):
    """(MOD's house ROIC for fiscal year fy, None) from its ROIC-asset TTM row at the FY column (/model-ratios), or
    (None, why) when the row, the column or a number is missing: the build reports it, so the cross-check is never
    silently skipped."""
    wb = openpyxl.load_workbook(recalced, read_only=True, data_only=True)
    try:
        ws = wb["MOD"]
        rows = list(ws.iter_rows(min_row=1, values_only=True))
    finally:
        wb.close()
    labels = {i: re.sub(r"\s+", " ", str(r[1] or "")).strip() for i, r in enumerate(rows, 1) if len(r) > 1}
    row = next((i for p in ROIC_PATTERNS for i, lab in labels.items() if re.search(p, lab, re.I)), None)
    if row is None:
        return None, ("MOD has no ROIC asset TTM row (/model-ratios adds it), so the subject's SEC ROIC was not "
                      "compared with the house ROIC.")
    head = rows[1] if len(rows) > 1 else ()
    col = next((k for k, v in enumerate(head) if k > 2 and v is not None and str(v).strip() == str(fy)), None)
    if col is None:
        return None, (f"MOD has no FY{fy} column (the SEC data's last fiscal year), so the subject's SEC ROIC was not "
                      "compared with the house ROIC. A fiscal year MOD labels differently is one cause.")
    v = rows[row - 1][col] if col < len(rows[row - 1]) else None
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return None, (f"MOD's ROIC for FY{fy} ({labels[row]}) is not a number, so the subject's SEC ROIC was not "
                      "compared with the house ROIC.")
    return v, None


AVG_IC_PATTERNS = (r"^Invested Cap Avg \(asset based\)$",)          # /model-ratios' row the house ROIC divides by


def mod_avg_ic(recalced, fy):
    """MOD's average invested capital for fiscal year fy, in MOD's millions, or None. Used only to say where a ROIC gap
    with MOD comes from (invested capital or NOPAT); the ROIC cross-check itself reports a missing row."""
    wb = openpyxl.load_workbook(recalced, read_only=True, data_only=True)
    try:
        rows = list(wb["MOD"].iter_rows(min_row=1, values_only=True))
    finally:
        wb.close()
    row = next((i for i, r in enumerate(rows, 1) if len(r) > 1 and
                any(re.search(p, re.sub(r"\s+", " ", str(r[1] or "")).strip(), re.I) for p in AVG_IC_PATTERNS)), None)
    head = rows[1] if len(rows) > 1 else ()
    col = next((k for k, v in enumerate(head) if k > 2 and v is not None and str(v).strip() == str(fy)), None)
    if row is None or col is None or col >= len(rows[row - 1]):
        return None
    v = rows[row - 1][col]
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def write(w, notes, lay, comp_rows, qual, cfg, cand, ticker, C0, CN, inc, fmt, cheap_flag, mod_roic_value=None,
          mod_ic_value=None):
    """Writes the three blocks. fmt: {"x", "pct", "money", "rawm", "blue", "orange"}. Returns the report facts."""
    X, PCT = fmt["x"], fmt["pct"]
    T_, A_ = f"$T${C0}:$T${CN}", f"$A${C0}:$A${CN}"
    gics = cfg.get("gics")
    w.text(f"A{lay['q_title']}", "ONE SBC BASIS AND QUALITY (SEC filings: TTM, ROIC on the last fiscal year)", b=True)
    w.text(f"A{lay['q_sub']}", (f"Sub-industry: {gics['name']} (GICS {gics['code']}, as of {gics['as_of']}). "
                                 "Rows follow the comp sheet; its Include? toggles (column T) drive the averages, "
                                 "medians and the rank.") if gics else
           "Subject not in the S&P 1500 GICS lists: comps from research. Rows follow the comp sheet and its Include? "
           "toggles.", i=True, color="FF595959")
    w.text(f"A{lay['q_head']}", "Ticker", b=True, fill="FFDDEBF7")
    for k, head, kind, d in Q.COLUMNS:
        w.text(f"{QCOL[k]}{lay['q_head']}", head, b=True, fill="FFDDEBF7")
    notes[f"B{lay['q_head']}"] = "EV (comp sheet, Yahoo) ÷ TTM gross profit (SEC)."
    notes[f"C{lay['q_head']}"] = ("Price (comp sheet) ÷ TTM diluted GAAP EPS (SEC): stock compensation is a cost under "
                                  "GAAP, so every peer is on one SBC basis (R-110). NM when EPS ≤ 0.")
    notes[f"D{lay['q_head']}"] = "(Operating cash flow − capex − SBC) ÷ market cap, TTM (R-110). 10% or more is shaded."
    notes[f"E{lay['q_head']}"] = ("Stock compensation ÷ revenue, TTM: how much a Street-basis (SBC added back) multiple "
                                  "flatters this peer.")
    notes[f"I{lay['q_head']}"] = "FCF after SBC ÷ net income, TTM (R-085: 75% is the prior). NM when net income ≤ 0."
    notes[f"J{lay['q_head']}"] = ("Last fiscal year: operating income × (1 − tax ÷ pre-tax income) ÷ the average of the "
                                  "last two fiscal-year-end invested capitals (operating assets − non-interest-bearing "
                                  "current liabilities, R-069). NM when pre-tax income ≤ 0 or the tax rate is outside "
                                  "0-50%; no substitute rate.")
    notes[f"K{lay['q_head']}"] = "As ROIC, without goodwill and intangibles (R-069: read beside the house ROIC)."
    facts = {"na": {}, "medians": {}, "ranks": {},
             "peers": {r["ticker"]: {k: qual[r["ticker"]]["m"][k] for k in ("pe_gaap", "sbc_pct")} for r in comp_rows}}
    for i, r in enumerate(comp_rows):
        n, c, k = lay["q0"] + i, C0 + i, lay["i0"] + i
        t = r["ticker"]
        w.formula(f"A{n}", f"$A${c}", "General", t)
        m = qual[t]["m"]
        I = {nm: f"{ICOL[nm]}{k}" for nm in Q.INPUTS}
        fcf = f"({I['ocf']}-{I['capex']}-{I['sbc']})"
        f = {"ev_gp": f"IF({I['gross_profit']}>0,$G${c}/{I['gross_profit']},NA())",
             "pe_gaap": f"IF({I['eps']}>0,$C${c}/{I['eps']},NA())",
             "fcf_yield": f"IF($D${c}>0,{fcf}/$D${c},NA())",
             "sbc_pct": f"IF({I['revenue']}>0,{I['sbc']}/{I['revenue']},NA())",
             "gm": f"IF({I['revenue']}>0,{I['gross_profit']}/{I['revenue']},NA())",
             "om": f"IF({I['revenue']}>0,{I['operating_income']}/{I['revenue']},NA())",
             "fcf_margin": f"IF({I['revenue']}>0,{fcf}/{I['revenue']},NA())",
             "fcf_conv": f"IF({I['net_income']}>0,{fcf}/{I['net_income']},NA())"}
        for key, (e, s) in (("roic", ("ic_end", "ic_start")), ("roic_tan", ("tic_end", "tic_start"))):
            rate = f"{I['fy_tax']}/{I['fy_pretax']}"
            f[key] = (f"IF(AND({I['fy_pretax']}>0,{rate}>=0,{rate}<=0.5,{I[e]}+{I[s]}>0),"
                      f"{I['fy_oi']}*(1-{rate})/(({I[e]}+{I[s]})/2),NA())")
        for key, head, kind, d in Q.COLUMNS:
            ref = f"{QCOL[key]}{n}"
            blank = key in PRICE_COLS and (qual[t]["no_price"] or r.get("ccy_mismatch"))
            w.formula(ref, "NA()" if blank else f"IFERROR({f[key]},NA())", X if kind == "x" else PCT, m[key])
            if m[key] is None:
                notes[ref] = m["why"].get(key, "n/a")
                facts["na"].setdefault(t, {})[key] = notes[ref]
        if t == ticker and mod_roic_value is not None and m["roic"] is not None \
                and abs(m["roic"] - mod_roic_value) > 0.01:
            inp = qual[t]["inp"]
            where = ""
            if mod_ic_value is not None and None not in (inp.get("ic_end"), inp.get("ic_start")):
                sec_ic = (inp["ic_end"] + inp["ic_start"]) / 2 / 1e6              # SEC raw dollars, MOD millions
                gap = abs(sec_ic - mod_ic_value) > 0.02 * abs(mod_ic_value)
                where = (f" Average invested capital: MOD ${mod_ic_value:,.0f}M, SEC data ${sec_ic:,.0f}M, so the gap "
                         f"is in {'invested capital (check the balance-sheet lines)' if gap else 'NOPAT'}.")
                facts.setdefault("mod_ic", {"sec": sec_ic, "mod": mod_ic_value})
            notes[f"{QCOL['roic']}{n}"] = (f"MOD: {mod_roic_value:.1%} (/model-ratios, FY{inp['fy']}).{where} "
                                          "This table uses the SEC filings for every company, so the ranks compare "
                                          "like with like.")
            facts["mod_roic"] = {"sec": m["roic"], "mod": mod_roic_value}
    included = lambda t: inc.get(t, 1) == 1
    for key, head, kind, d in Q.COLUMNS:
        col = QCOL[key]
        R = f"${col}${lay['q0']}:${col}${lay['qn']}"
        vals = {r["ticker"]: qual[r["ticker"]]["m"][key] for r in comp_rows}
        inc_vals = [v for t, v in vals.items() if v is not None and included(t)]
        avg = sum(inc_vals) / len(inc_vals) if inc_vals else None
        med = statistics.median(inc_vals) if inc_vals else None
        fm = X if kind == "x" else PCT
        w.formula(f"{col}{lay['avg']}", f"IFERROR(AVERAGE(IF(({T_}=1)*ISNUMBER({R}),{R})),NA())", fm, avg, b=True,
                  kind="fa")
        w.formula(f"{col}{lay['med']}", f"IFERROR(MEDIAN(IF(({T_}=1)*ISNUMBER({R}),{R})),NA())", fm, med, b=True,
                  kind="fa")
        s = f"${col}${lay['q0'] + next(i for i, r in enumerate(comp_rows) if r['ticker'] == ticker)}"
        # ISNUMBER first, in its own IF: a #N/A peer compared with > would poison the whole product
        peers = f"({T_}=1)*({A_}<>\"{ticker}\")"
        cmp_ = ">" if d > 0 else "<"
        rk = Q.rank(vals, ticker, included, d)
        better = f"SUM(IF(ISNUMBER({R}),IF({peers}*({R}{cmp_}{s}),1,0),0))"
        count = f"SUM(IF(ISNUMBER({R}),IF({peers},1,0),0))"
        w.formula(f"{col}{lay['rank']}", f"IF(ISNUMBER({s}),(1+{better})&\" of \"&(1+{count}),\"n/a\")", "General",
                  rk or "n/a", b=True, kind="fa")
        facts["medians"][key], facts["ranks"][key] = med, rk
    w.text(f"A{lay['avg']}", "Average (included rows)", b=True)
    w.text(f"A{lay['med']}", "Median (included rows)", b=True)
    w.text(f"A{lay['rank']}", f"{ticker}'s rank (of included peers + {ticker})", b=True)
    notes[f"A{lay['rank']}"] = ("Rank 1 = the better value: lower for EV/GP, P/E TTM (GAAP) and SBC % of revenue, higher "
                                "for the rest. Only rows with a number count; the Include? toggles apply.")
    cheap_flag(w, f"{QCOL['fcf_yield']}{lay['q0']}:{QCOL['fcf_yield']}{lay['qn']}")

    pruned = cfg.get("pruned") or []
    if pruned:
        names = {CC.norm(m["ticker"]): m.get("security") for m in (cand or {}).get("members", [])}
        w.text(f"A{lay['p_title']}", f"PRUNED FROM THE SUB-INDUSTRY ({len(pruned)}): a different business model",
               b=True)
        for j, h in enumerate(("Ticker", "Company", "Why it is not a comp")):
            w.text(f"{colname(1 + j)}{lay['p_head']}", h, b=True, fill="FFDDEBF7")
        for i, p in enumerate(pruned):
            n = lay["p0"] + i
            w.text(f"A{n}", p["ticker"])
            w.text(f"B{n}", names.get(CC.norm(p["ticker"])) or "")
            w.text(f"C{n}", p["why"])

    w.text(f"A{lay['i_title']}", ("SEC INPUTS (TTM and last fiscal year; typed from each company's XBRL, the table above "
           "is formulas on these)"),
           b=True)
    heads = {"ttm_end": "TTM to", "revenue": "Revenue TTM", "gross_profit": "Gross profit TTM",
             "operating_income": "Operating income TTM", "net_income": "Net income TTM", "eps": "Diluted EPS TTM",
             "ocf": "Operating cash flow TTM", "capex": "Capex TTM", "sbc": "SBC TTM", "fy": "Fiscal year",
             "fy_oi": "Operating income FY", "fy_pretax": "Pre-tax income FY", "fy_tax": "Income tax FY",
             "ic_end": "Invested capital FY end", "ic_start": "Invested capital prior FY end",
             "tic_end": "Tangible IC FY end", "tic_start": "Tangible IC prior FY end"}
    w.text(f"A{lay['i_head']}", "Ticker", b=True, fill="FFDDEBF7")
    for nm in Q.INPUTS:
        w.text(f"{ICOL[nm]}{lay['i_head']}", heads[nm], b=True, fill="FFDDEBF7")
    notes[f"C{lay['i_head']}"] = ("Raw dollars from the SEC XBRL file (edgar-xbrl-financials), shown in millions by "
                                  "number format. Each cell's note names the field and period.")
    for i, r in enumerate(comp_rows):
        k, t = lay["i0"] + i, r["ticker"]
        inp = qual[t]["inp"]
        w.text(f"A{k}", t)
        for nm in Q.INPUTS:
            ref, v = f"{ICOL[nm]}{k}", inp.get(nm)
            if nm == "ttm_end":
                if v:                                   # a printed fact: typed blue with its source
                    w.text(ref, v, color=fmt["blue"])
                    w.typed.append(ref)
                else:
                    w.text(ref, "n/a")
            elif nm in ("ic_end", "ic_start", "tic_end", "tic_start") and v is not None:
                parts = inp[f"{nm}_parts"]
                formula = "".join(f"{'+' if j and a >= 0 else ''}{a!r}" for j, (_, a) in enumerate(parts)) or "0"
                w.sh.set(ref, "f", formula, w.style(fmt["blue"], fmt["rawm"]))
                w.typed.append(ref)
                w.expected[ref] = v
            elif nm in inp["derived"] and v is not None:     # the SEC tool's arithmetic, not printed: orange
                w.sh.set(ref, "n", v, w.style(fmt["orange"], fmt["money"] if nm == "eps" else fmt["rawm"]))
                w.derived.append(ref)
            else:
                w.typed_(ref, v, "0" if nm == "fy" else fmt["money"] if nm == "eps" else fmt["rawm"])
            note = inp["src"].get(nm) or inp["why"].get(nm) or \
                ("SEC XBRL: the TTM block's endDate (the last quarter in the TTM)" if nm == "ttm_end" and v else None)
            if note:
                notes[ref] = note
    return facts
