"""The tabs (spec 5). Typed values carry a note naming their source; today's price drives every formula; each
formula's expected value comes from bookmath with the same inputs (verify compares them after LibreOffice)."""
import datetime as dt

import bookmath as bm
from kit import DATE, MULT, NUM, PCT, head, header_row, serial, title
from tabkit import GEN, W  # noqa: F401
from xlsx import colname, colnum

R0 = 5
HEADERS = ["Ticker", "Status", "Call", "Thesis version", "Price", "Price date", "3-year target", "3-year IRR",
           "Reward price", "Risk price", "Reward %", "Risk %", "R/R", "Buy", "No-brainer", "Trim", "Rung", "% to buy",
           "Street EPS FY1", "Street EPS FY2", "P/E FY1", "P/E FY2", "NTM FCF / share", "FCF yield", "Max size",
           "Conviction", "Conviction size", "Shares held", "Avg cost", "Return since entry", "Quadrant",
           "Industry group", "Sub-industry", "3M ADV ($M)", "Next earnings", "Price at the call", "Valuation date",
           "Stale", "Blended R/R (at valuation)", "Short Check price", "Short Check risk case", "Notes"]
C = {h: colname(i + 1) for i, h in enumerate(HEADERS)}       # header -> column letter (A..AP)
PX = "$#,##0.00"


def _date(w, ref, iso, note):
    """A date as a serial with a date format; verify does not compare date cells. Text that is not an ISO date is
    written as it stands (blue, with its note) rather than stopping the run."""
    if not iso:
        return
    try:
        v = serial(iso)
    except (TypeError, ValueError):
        return w.typed_text(ref, iso, note)
    w.typed(ref, v, DATE, note)
    w.expected.pop(ref, None)


def _f(w, ref, f, fmt, want, check=True):
    w.formula(ref, f, fmt, "" if want is None else want, check=check)


def _all(*refs):
    return "AND(" + ",".join(f"ISNUMBER({r})" for r in refs) + ")"


def name_row(w, r, n, price, user):
    t, s, sh = n["ticker"], n["sum"], n.get("short")
    short = n["status"] == "short"
    ref = lambda h: f"{C[h]}{r}"                                                    # noqa: E731
    p = price.get("price") if price else None
    src = f"{n.get('model') or 'no model'}; {', '.join(n['problems']) or 'no problems'}"
    w.text(ref("Ticker"), t, b=True)
    w.text(ref("Status"), n["status"] or "")
    w.text(ref("Call"), n["version"]["call"] or "")
    w.notes[ref("Call")] = f"thesis v{n['version']['n']} ({n['version']['kind']}): {n['version']['action']}"
    _date(w, ref("Thesis version"), n["version"]["date"], f"Brain/thesis.md v{n['version']['n']}")
    if p is not None:
        w.typed(ref("Price"), p, PX, f"Last price on {price['date']} ({price['source']}); type over it to test a price")
        _date(w, ref("Price date"), price["date"], price["source"])
    else:
        w.text(ref("Price"), "")
        w.notes[ref("Price")] = "no price: the fetch failed for this ticker (see the run's report)"
    E = ref("Price")
    # targets and the reward / risk pair (P-4, P-5)
    if short:
        w.typed(ref("3-year IRR"), sh["irr"], PCT, "Short Check: Expected IRR if the P/E rolls forward")
        w.typed(ref("Reward price"), sh["reward_px"], PX, "Short Check: Reward price")
        w.typed(ref("Short Check price"), sh["price_then"], PX, "Short Check: Price")
        w.typed(ref("Short Check risk case"), sh["risk_case"], PCT, "Short Check: Risk case: the largest of the three")
        risk_px = sh["price_then"] * (1 + sh["risk_case"]) if bm._n(sh["price_then"]) and bm._n(sh["risk_case"]) else None
        _f(w, ref("Risk price"), f'IF({_all(ref("Short Check price"), ref("Short Check risk case"))},'
                                  f'{ref("Short Check price")}*(1+{ref("Short Check risk case")}),"")', PX, risk_px)
        reward_px, irr_v = sh["reward_px"], sh["irr"]
    else:
        w.typed(ref("3-year target"), s["target3"], PX, "SUM: 3-year target price")
        irr_v = bm.irr(p, s["target3"])
        _f(w, ref("3-year IRR"), f'IF(AND({_all(E, ref("3-year target"))},{E}>0,{ref("3-year target")}>0),({ref("3-year target")}/{E})^(1/3)-1,"")',
           PCT, irr_v)
        w.typed(ref("Reward price"), s["reward_px"], PX, "SUM: 12-month target (the primary multiple)")
        w.typed(ref("Risk price"), s["risk_px"], PX, "SUM: Risk price (the primary multiple)")
        reward_px, risk_px = s["reward_px"], s["risk_px"]
    up, down, rr = bm.reward_risk(p, reward_px, risk_px, short)
    I, J = ref("Reward price"), ref("Risk price")
    _f(w, ref("Reward %"), f'IF(AND({_all(E, I)},{E}>0),{f"({E}-{I})/{E}" if short else f"{I}/{E}-1"},"")', PCT, up)
    _f(w, ref("Risk %"), f'IF(AND({_all(E, J)},{E}>0),{f"({J}-{E})/{E}" if short else f"1-{J}/{E}"},"")', PCT, down)
    K, L = ref("Reward %"), ref("Risk %")
    _f(w, ref("R/R"), f'IF(AND({_all(K, L)},{L}>0),{K}/{L},"")', MULT, rr)
    lv = n["levels"]
    for h, k in (("Buy", "buy"), ("No-brainer", "no_brainer"), ("Trim", "trim")):
        w.typed(ref(h), lv.get(k), PX, f"thesis v{n['version']['n']}: {h.lower()}")
    N, O, P = ref("Buy"), ref("No-brainer"), ref("Trim")
    if short:
        _f(w, ref("Rung"), '""', GEN, "")                                  # no ladder on a short (P-5)
    else:
        _f(w, ref("Rung"), f'IF(NOT(ISNUMBER({E})),"",IF(AND(ISNUMBER({O}),{E}<={O}),"no-brainer",'
                           f'IF(AND(ISNUMBER({N}),{E}<={N}),"buy",IF(AND(ISNUMBER({P}),{E}>={P}),"trim","hold"))))', GEN,
           bm.rung(p, lv.get("buy"), lv.get("no_brainer"), lv.get("trim")))
    _f(w, ref("% to buy"), f'IF(AND({_all(E, N)},{E}>0),{N}/{E}-1,"")', PCT,
       lv["buy"] / p - 1 if bm._n(p) and p > 0 and bm._n(lv.get("buy")) else None)
    m = n.get("monitor") or {}
    for h, k, pe in (("Street EPS FY1", "eps_fy1", "P/E FY1"), ("Street EPS FY2", "eps_fy2", "P/E FY2")):
        w.typed(ref(h), m.get(k), NUM, f"Monitor/monitor.csv {m.get('as_of')}: consensus {k} (Yahoo)")
        eps = m.get(k)
        _f(w, ref(pe), f'IF(AND({_all(E, ref(h))},{ref(h)}>0),{E}/{ref(h)},"")', MULT,
           p / eps if bm._n(p) and bm._n(eps) and eps > 0 else None)
    w.typed(ref("NTM FCF / share"), s["fcf_ps"], PX,
            "SUM: NTM FCF " + ("after SBC" if s.get("fcf_after_sbc") else "(SBC added back: not judged)") + " per share")
    Wc = ref("NTM FCF / share")
    _f(w, ref("FCF yield"), f'IF(AND({_all(E, Wc)},{E}>0),{Wc}/{E},"")', PCT,
       s["fcf_ps"] / p if bm._n(p) and bm._n(s["fcf_ps"]) and p > 0 else None)
    budget = bm.SHORT_BUDGET if short else bm.LONG_BUDGET
    size = bm.max_size(down, short)
    _f(w, ref("Max size"), f'IF(AND(ISNUMBER({L}),{L}>0),{budget}/{L},"")', PCT, size)
    mine = user.get(n["ticker"], {})
    conv = "" if mine.get("conviction") is None else mine["conviction"]
    w.input_(ref("Conviction"), f"Conviction {t}", conv, GEN,
             "Yours: A full, B half, C quarter (R-293). Kept on every refresh.")
    Y, Z = ref("Max size"), ref("Conviction")
    # anything but A / B / C (any case, spaces trimmed, as bookmath) leaves the size blank, never an error value
    # a conviction the user wrote as a formula: Python cannot know its value, so verify does not check the size
    by_formula = isinstance(conv, str) and conv.startswith("=")
    _f(w, ref("Conviction size"), f'IF(AND(ISNUMBER({Y}),OR(TRIM({Z})="A",TRIM({Z})="B",TRIM({Z})="C")),'
                                  f'{Y}*IF(TRIM({Z})="A",1,IF(TRIM({Z})="B",0.5,0.25)),"")',
       PCT, None if by_formula else bm.conviction_size(size, str(conv)), check=not by_formula)
    pos = n["position"]
    w.typed(ref("Shares held"), pos["shares"], "#,##0", "Brain/thesis.md trade log")
    w.typed(ref("Avg cost"), pos["avg_cost"], PX,
            "Brain/thesis.md trade log: running average cost of the shares held (sells and covers leave it)")
    AC = ref("Avg cost")
    ret = None
    if bm._n(p) and bm._n(pos["avg_cost"]) and pos["avg_cost"] > 0:
        ret = 1 - p / pos["avg_cost"] if short else p / pos["avg_cost"] - 1
    _f(w, ref("Return since entry"), f'IF(AND({_all(E, AC)},{AC}>0),{f"1-{E}/{AC}" if short else f"{E}/{AC}-1"},"")',
       PCT, ret)
    w.text(ref("Quadrant"), m.get("quadrant") or "")
    # "unclassified" (not blank) so Exposure's COUNTIFS finds the name under the same key Python groups it by
    w.text(ref("Industry group"), n["gics"].get("industry_group") or "unclassified")
    w.text(ref("Sub-industry"), n["gics"].get("sub_industry") or "unclassified")
    w.typed(ref("3M ADV ($M)"), s["adv_m"], "#,##0", "SUM: 3M ADV ($M)")
    _date(w, ref("Next earnings"), m.get("next_earnings"), f"Monitor/monitor.csv {m.get('as_of')}")
    # P-11: the stale flag is measured from the call (SUM's price links to the DCF tab's live price)
    w.typed(ref("Price at the call"), n["version"].get("price"), PX, f"thesis v{n['version']['n']}: Price")
    _date(w, ref("Valuation date"), s["price_date"], "SUM: the price's date (informational)")
    AJ = ref("Price at the call")
    old = "TRUE" if n["version_old"] else "FALSE"            # the version older than 90 days, fixed at build (P-10)
    # nested IFs: AND evaluates every argument, so E/AJ inside it would be an error value when the price is blank;
    # ROUND as bookmath, so exactly 10% is not "more than"
    _f(w, ref("Stale"), f'IF({old},"stale",IF({_all(E, AJ)},IF({AJ}>0,IF(ROUND(ABS({E}/{AJ}-1),6)>{bm.STALE_MOVE},'
                        f'"stale",""),""),""))',
       GEN,
       "stale" if bm.stale(p, n["version"].get("price"), n["version_old"]) else "")
    w.typed(ref("Blended R/R (at valuation)"), s["blended_rr"], MULT, "SUM: Blended reward / risk")
    w.input_(ref("Notes"), f"Notes {t}", "" if mine.get("notes") is None else mine["notes"], GEN, "Yours. Kept on every refresh.", wrap=True)
    w.notes[ref("Ticker")] = src
    return {"irr": irr_v, "rr": rr, "rung": "" if short else bm.rung(p, lv.get("buy"), lv.get("no_brainer"), lv.get("trim")),
            "price": p}


def name_table(w, tab, rows, prices, user, day):
    title(w, "A1", f"{tab}: {'longs and shorts' if tab == 'Book' else 'the watch list (not quite yet)'}",
          f"As of {day}. Blue = copied from the model or the thesis (hover for the source); black = formulas on "
          "today's price (type over a price to test it); yellow = yours.")
    header_row(w, 4, HEADERS)
    w.sh.freeze = "B5"
    for h in ("Thesis version", "Price date", "Next earnings", "Valuation date"):      # wide enough to show a date
        w.sh.widths[colnum(C[h])] = 11
    w.sh.widths[colnum(C["Notes"])] = 40
    out = {}
    for i, n in enumerate(rows):
        out[n["ticker"]] = name_row(w, R0 + i, n, prices.get(n["ticker"]), user)
    last = R0 + max(len(rows), 1) - 1
    green, red = w.st.dxf("FFC6EFCE", "FF006100"), w.st.dxf("FFFFC7CE", "FF9C0006")
    B, H, M, Q, S = (C[h] for h in ("Status", "3-year IRR", "R/R", "Rung", "Stale"))
    # the 20% / 15% hurdle is a long's (R-213): a short's IRR is the stock's own, so its row is not coloured
    lw = f'OR(${B}{R0}="long",${B}{R0}="watch")'
    for col, f, d in ((H, f'AND({lw},ISNUMBER({H}{R0}),{H}{R0}>=0.2)', green),
                      (H, f'AND({lw},ISNUMBER({H}{R0}),{H}{R0}<0.15)', red),
                      (M, f'AND(ISNUMBER({M}{R0}),{M}{R0}>=2)', green),
                      (Q, f'OR({Q}{R0}="buy",{Q}{R0}="no-brainer")', green),
                      (Q, f'{Q}{R0}="trim"', red),
                      (S, f'{S}{R0}="stale"', red)):
        w.sh.cf.append((f"{col}{R0}:{col}{last}", f, d))
    return out


def wedge(w, long_irrs, short_irrs, book_rows):
    """R-225: equal-weighted (no capital base, BK-2) average three-year IRR of the longs against the shorts."""
    a, b = book_rows
    title(w, "A1", "The wedge: long IRR against short IRR (R-225)",
          "Equal-weighted: no capital base (weights are not tracked). A wide wedge is healthy; a compressed one means "
          "the alpha is captured and fresh ideas are needed.")
    avg = lambda xs: sum(xs) / len(xs) if xs else None                              # noqa: E731
    lo, sh = avg([x for x in long_irrs if bm._n(x)]), avg([x for x in short_irrs if bm._n(x)])
    H, S = C["3-year IRR"], C["Status"]
    w.text("A5", "Longs: average 3-year IRR")
    _f(w, "B5", f'IFERROR(AVERAGEIFS(Book!{H}{a}:{H}{b},Book!{S}{a}:{S}{b},"long"),"")', PCT, lo)
    w.text("A6", "Shorts: average 3-year IRR (the stock's own)")
    _f(w, "B6", f'IFERROR(AVERAGEIFS(Book!{H}{a}:{H}{b},Book!{S}{a}:{S}{b},"short"),"")', PCT, sh)
    w.text("A7", "Wedge (longs - shorts)", b=True)
    _f(w, "B7", 'IF(AND(ISNUMBER(B5),ISNUMBER(B6)),B5-B6,"")', PCT, lo - sh if bm._n(lo) and bm._n(sh) else None)
    w.sh.widths[1] = 46


def exposure(w, rows, book_rows):
    """Counts by sub-industry (no weights, BK-2), each group's quadrant, a long in a peak-on-peak or off-menu group
    flagged (R-055)."""
    a, b = book_rows
    title(w, "A1", "Exposure by GICS group (counts only: no capital base)",
          "Caps by group (R-057) need weights: not built. Quadrant from each name's newest monitor row.")
    header_row(w, 4, ["Industry group", "Sub-industry", "Longs", "Shorts", "Quadrant", "Flag"])
    S, IG, SI = C["Status"], C["Industry group"], C["Sub-industry"]
    groups = {}
    for n in rows:
        key = (n["gics"].get("industry_group") or "unclassified", n["gics"].get("sub_industry") or "unclassified")
        groups.setdefault(key, []).append(n)
    for i, (key, ns) in enumerate(sorted(groups.items())):
        r = R0 + i
        w.text(f"A{r}", key[0]), w.text(f"B{r}", key[1])
        for col, st in (("C", "long"), ("D", "short")):
            # the group too: "unclassified" sub-industries in two groups are two rows, never counted twice
            _f(w, f"{col}{r}", f'COUNTIFS(Book!${S}${a}:${S}${b},"{st}",Book!${IG}${a}:${IG}${b},A{r},'
                               f'Book!${SI}${a}:${SI}${b},B{r})', "0",
               sum(1 for n in ns if n["status"] == st))
        quads = sorted({(n.get("monitor") or {}).get("quadrant") for n in ns} - {None})
        w.text(f"E{r}", ", ".join(quads))
        bad = [q for q in ("peak on peak", "off menu") if q in quads]           # the formula's order
        want = f"long in {bad[0]}" if bad and any(n["status"] == "long" for n in ns) else ""
        _f(w, f"F{r}", f'IF(AND(C{r}>0,OR(ISNUMBER(SEARCH("peak on peak",E{r})),ISNUMBER(SEARCH("off menu",E{r})))),'
                       f'"long in "&IF(ISNUMBER(SEARCH("peak on peak",E{r})),"peak on peak","off menu"),"")', GEN, want)


def calendar_rows(rows, day, days=90):
    d0 = dt.date.fromisoformat(day)
    end = (d0 + dt.timedelta(days=days)).isoformat()
    out = []
    for n in rows:
        for c in n["catalysts"]:
            if day <= c["date"] <= end:
                out.append((c["date"], n["ticker"], c["text"], f"thesis v{n['version']['n']}"))
        ne = (n.get("monitor") or {}).get("next_earnings")
        if ne and day <= ne <= end:
            out.append((ne, n["ticker"], "Earnings", "monitor row"))
    return sorted(out)


def calendar(w, rows, day):
    title(w, "A1", "Calendar: the next 90 days", "Catalysts from each newest thesis version; earnings dates from "
                                                 "the newest monitor row.")
    header_row(w, 4, ["Date", "Ticker", "Event", "Source"])
    w.sh.widths[1], w.sh.widths[3] = 11, 40
    for i, (d, t, ev, src) in enumerate(calendar_rows(rows, day)):
        r = R0 + i
        _date(w, f"A{r}", d, src)
        w.text(f"B{r}", t), w.text(f"C{r}", ev), w.text(f"D{r}", src)


def coverage(w, rows):
    title(w, "A1", "Coverage: every pitched name", "Status, what is built and how fresh it is.")
    header_row(w, 4, ["Ticker", "Status", "Call", "Thesis version", "Model", "Valuation date", "Last monitor",
                      "Problems"])
    for c in (4, 6, 7):
        w.sh.widths[c] = 11
    for i, n in enumerate(rows):
        r = R0 + i
        w.text(f"A{r}", n["ticker"], b=True), w.text(f"B{r}", n["status"] or ""), w.text(f"C{r}", n["version"]["call"] or "")
        _date(w, f"D{r}", n["version"]["date"], "Brain/thesis.md")
        w.text(f"E{r}", n["model"] or "none")
        _date(w, f"F{r}", n["sum"]["price_date"], "SUM")
        _date(w, f"G{r}", n.get("last_monitor"), "Brain/log.md")
        w.text(f"H{r}", "; ".join(n["problems"]))


def history(w, hist):
    title(w, "A1", "History: one row per name per refresh", "Values as they stood on each refresh day.")
    header_row(w, 4, ["Date", "Ticker", "Status", "Call", "Price", "3-year IRR", "R/R", "Rung"])
    for i, h in enumerate(hist):
        r = R0 + i
        w.text(f"A{r}", h["date"]), w.text(f"B{r}", h["ticker"]), w.text(f"C{r}", h["status"] or "")
        w.text(f"D{r}", h["call"] or "")
        for col, k, fmt in (("E", "price", PX), ("F", "irr", PCT), ("G", "rr", MULT)):
            if bm._n(h.get(k)):
                w.value(f"{col}{r}", h[k], fmt)
        w.text(f"H{r}", h.get("rung") or "")
