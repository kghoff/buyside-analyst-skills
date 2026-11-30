"""The Earnings vs Multiple tab (spec 5.4): FE's S&P DECOMP and ATTRIBUTION in one tab, as live formulas over typed
inputs (year-end date, S&P 500 price, NTM EPS, trailing GAAP EPS, the 10-year yield). Price = NTM EPS × P/E, so
Δln price = Δln EPS + Δln P/E exactly. Every formula's value is also worked out in Python (decomp.py) for verify.

The map (rows fixed, so formulas can say $B$6): 1-3 title, method, sources; 5 INPUTS; 6 the small-move threshold;
7 period heads; 8-10 the three periods (label, start, end; yellow); 12 SUMMARY; 13 period labels; 14-18 the period
measures, 19 "Cumulative, point-to-point" and its 4 rows (20-23), 24 "Year-by-Year" and its 6 rows (25-30);
33 ANNUAL DECOMPOSITION; 34 the column heads (HEADS); 35 the base year, one row per year, the YTD row last; the
attribution tables 3 rows under the last data row; charts 8-10 over the summary. The formatting (borders, heights,
widths, the grey attribution shares, the chart places) is the user's own of 2026-11-30, reproduced on every build."""
import charts as C
import decomp
from kit import DATE, EPS, INT, LOGF, MULT, NUM, PCT, arr, head, header_row, serial, title
from tabkit import paint
from xlsx import colname

TAB = "Earnings vs Multiple"
Q = f"'{TAB}'"
R_THR, R_PER, R_SUM_HEAD, R_SUM0, R_HEAD, R0 = 6, (8, 9, 10), 13, 14, 34, 35
HEADS = ["Year", "Date", "Price", "NTM EPS", "Trailing GAAP EPS", "10-year", "Source", "P/E (NTM)", "Price %",
         "EPS %", "P/E %", "Cross term", "Δln price", "Δln EPS", "Δln P/E", "Multiple share of move",
         "Multiple share of gross move", "Larger driver", "Direction", "5-year multiple share",
         "10-year multiple share", "|Δln EPS|", "|Δln P/E|", "(Δln price)²", "Δln P/E × Δln price",
         "Multiple larger (1/0)", "Offsetting (1/0)", "Cumulative Δln price", "Cumulative from earnings",
         "Cumulative from multiple", "Earnings % of the year", "Multiple % of the year", "Check"]
KEYS = ["year", "date", "price", "ntm", "trailing", "tnx", "source", "pe", "price_pct", "eps_pct", "pe_pct", "cross",
        "dlp", "dle", "dlm", "share", "gross", "larger", "direction", "roll5", "roll10", "abs_e", "abs_m", "sq", "mp",
        "mlarger", "offset", "cum_p", "cum_e", "cum_m", "e_share", "m_share", "check"]
C_ = {k: colname(i + 1) for i, k in enumerate(KEYS)}
KEEP_HEADS = tuple(HEADS[:7])
SUMMARY = [("years", "Years in period with data", INT), ("price_cagr", "Price CAGR", PCT),
           ("eps_cagr", "NTM EPS CAGR", PCT), ("pe_start", "P/E at start (NTM)", MULT), ("pe_end", "P/E at end", MULT),
           (None, "Cumulative, point-to-point", None),                  # a bold sub-heading, no values
           ("cum_p", "Price change", "0%"), ("cum_e", "from earnings", "0%"), ("cum_m", "from multiple", "0%"),
           ("share_cum", "Multiple share of the cumulative price change", PCT),
           (None, "Year-by-Year", None),
           ("median_share", "Median yearly multiple share of the move", PCT),
           ("gross", "Multiple share of the gross yearly moves", PCT),
           ("var_share", "Multiple share of the variance of yearly returns", PCT),
           ("larger", "Years the multiple was the larger driver", INT),
           ("larger_pct", "% of years the multiple was the larger driver", PCT),
           ("offset", "Years earnings and the multiple pushed opposite ways", INT)]
S_ROW = {k or label: R_SUM0 + i for i, (k, label, _) in enumerate(SUMMARY)}
INDENTED = ("cum_p", "cum_e", "cum_m", "share_cum")          # the cumulative rows' labels: left, indent 1
BOTTOM, GREY = (None, None, None, "thin"), "FFD9D9D9"
WIDTHS = {1: 36, 2: 11, 3: 10, 4: 10, 5: 11, 6: 9, 7: 11.33, 28: 13.33, 32: 7.66}   # A, ..., G, AB, AF
DEFAULT_PERIODS = [("1992-2010", 1992, 2010), ("2011-latest", 2011, "latest"), ("1992-latest", 1992, "latest")]
FE_METHOD = ("Method (FE's, kept): price = NTM EPS × P/E, so the log change in price = the log change in EPS + the "
             "log change in P/E. Price return only (dividends set aside). Calendar years.")


def read_inputs(ws):
    """The yellow inputs as the user left them: {"threshold", "periods": [(label, start, end or "latest")]}."""
    out = {}
    for r in range(1, R_SUM_HEAD):
        a = ws[f"A{r}"].value
        if a == "Small-move threshold" and isinstance(ws[f"B{r}"].value, (int, float)):
            out["threshold"] = ws[f"B{r}"].value
        if isinstance(a, str) and a.startswith("Period "):
            end = ws[f"D{r}"].value
            out.setdefault("periods", []).append(
                (ws[f"B{r}"].value, ws[f"C{r}"].value, "latest" if isinstance(end, str) and end.startswith("=MAX(") else end))
    return out


def resolve_inputs(saved):
    p = saved.get("periods") or []
    return {"threshold": saved.get("threshold", 0.05),
            "periods": [p[i] if i < len(p) else DEFAULT_PERIODS[i] for i in range(3)]}


def _rng(col, a, b):
    return f"${col}${a}:${col}${b}"


def _check_period(r, start, end, full):
    """A period must sit inside the history: its base year (start - 1) and its end are both full years here, and it
    spans at least two years (one year leaves the variance share dividing by zero)."""
    ok = isinstance(start, int) and isinstance(end, int) and start < end and start - 1 in full and end in full
    if not ok:
        raise SystemExit(f"market-model: '{TAB}'!C{r}:D{r} (Period {r - 7}: {start} to {end}) is outside the history "
                         f"({min(full) + 1} to {max(full)}) or shorter than two years; type a start before the end, "
                         "both inside the history, then rerun")


def lay(w, rows, inputs):
    """rows: base first, one per year, the YTD row last (if any). Returns the row map, the derived values and charts."""
    L = R0 + len(rows) - 1
    der = decomp.derive(rows, inputs["threshold"])
    full = [x["year"] for x in rows if isinstance(x["year"], int)]
    last_full = max(full)
    A1, AL = R0 + 1, L                                        # the change rows (the base has none)
    w.sh.widths.update(WIDTHS)
    w.sh.heights.update({1: 19, R_HEAD: 64})
    w.sh.zoom = 125                                           # no frozen panes: the user's view
    title(w, "A1", "Earnings vs multiple: where the S&P 500's yearly move came from", FE_METHOD)
    w.text("A3", "Inputs typed blue (hover for the source). FE's history (FactSet NTM index aggregate from the 1999 "
                 "year-end, I/B/E/S-linked before) up to 2025; our own bottom-up series (Yahoo) after, labelled per row.",
           i=True)
    head(w, "A5", "INPUTS (yours: yellow, kept across runs)")
    w.text(f"A{R_THR}", "Small-move threshold")
    w.input_(f"B{R_THR}", "threshold", inputs["threshold"], PCT,
             "A year whose price moved less than this shows n.m. for its multiple share (FE's default 5%)")
    header_row(w, 7, ["Period", "Label", "Start", "End"])
    paint(w, "A7:D7", border=BOTTOM)
    periods = []
    for r, (label, start, end) in zip(R_PER, inputs["periods"]):
        label = "" if label is None else (str(int(label)) if isinstance(label, float) and label == int(label)
                                          else str(label))           # a blank label stays blank
        e = last_full if end == "latest" else end
        start, e = (int(v) if isinstance(v, float) and v == int(v) else v for v in (start, e))
        _check_period(r, start, e, full)
        w.text(f"A{r}", f"Period {r - 7}")
        w.input_(f"B{r}", f"label{r}", label, "General", "Your name for the period")
        w.input_(f"C{r}", f"start{r}", start, INT, "First calendar year of the period")
        w.input_(f"D{r}", f"end{r}", f"=MAX({_rng('A', A1, AL)})" if end == "latest" else e, INT,
                 "Last calendar year; the default follows the last full year")
        periods.append((r, start, e, label))

    # ANNUAL DECOMPOSITION
    head(w, f"A{R_HEAD - 1}", "ANNUAL DECOMPOSITION")
    header_row(w, R_HEAD, HEADS)
    paint(w, f"A{R_HEAD}:{C_['check']}{R_HEAD}", align="center", border=BOTTOM)
    year_row = {}
    for i, x in enumerate(rows):
        r, d = R0 + i, der[i]
        year_row[x["year"]] = r
        if isinstance(x["year"], int):
            w.typed(f"A{r}", x["year"], INT, "Calendar year")
            w.restyle(f"A{r}", align=("left", 0))
        else:
            w.typed_text(f"A{r}", x["year"], "Year to date: the latest universe snapshot")
        w.typed(f"B{r}", serial(x["date"]), DATE, "The close date this row is measured at")
        w.typed(f"C{r}", x["price"], NUM, x["notes"].get("price") or x["source"])
        w.typed(f"D{r}", x["ntm"], EPS, x["notes"].get("ntm") or x["source"])
        if x.get("trailing") is not None:
            w.typed(f"E{r}", x["trailing"], EPS, x["notes"].get("trailing") or x["source"])
        if x.get("tnx") is not None:
            w.typed(f"F{r}", x["tnx"], "0.00%", x["notes"].get("tnx") or "^TNX ÷ 100")
        w.typed_text(f"G{r}", x["source"], "Where this row's price and EPS come from")
        w.formula(f"H{r}", f"C{r}/D{r}", MULT, d["pe"])
        if not i:
            continue
        p = r - 1
        F = lambda k, f, fmt: w.formula(f"{C_[k]}{r}", f, fmt, d[k])   # noqa: E731
        F("price_pct", f"C{r}/C{p}-1", PCT)
        F("eps_pct", f"D{r}/D{p}-1", PCT)
        F("pe_pct", f"H{r}/H{p}-1", PCT)
        F("cross", f"J{r}*K{r}", "0.00%")
        F("dlp", f"LN(C{r}/C{p})", LOGF)
        F("dle", f"LN(D{r}/D{p})", LOGF)
        F("dlm", f"LN(H{r}/H{p})", LOGF)
        F("share", f'IF(ABS(I{r})<$B${R_THR},"n.m.",O{r}/M{r})', PCT)
        F("abs_e", f"ABS(N{r})", LOGF)
        F("abs_m", f"ABS(O{r})", LOGF)
        F("gross", f'IF(V{r}+W{r}=0,"n.m.",W{r}/(V{r}+W{r}))', PCT)
        F("larger", f'IF(W{r}>V{r},"Multiple","Earnings")', "General")
        F("direction", f'IF(N{r}*O{r}<0,"Offsetting","Same direction")', "General")
        if "roll5" in d:
            F("roll5", f"SUM(O{r - 4}:O{r})/SUM(M{r - 4}:M{r})", PCT)
        if "roll10" in d:
            F("roll10", f"SUM(O{r - 9}:O{r})/SUM(M{r - 9}:M{r})", PCT)
        F("sq", f"M{r}^2", LOGF)
        F("mp", f"O{r}*M{r}", LOGF)
        F("mlarger", f"IF(W{r}>V{r},1,0)", INT)
        F("offset", f"IF(N{r}*O{r}<0,1,0)", INT)
        F("cum_p", f"M{r}" if i == 1 else f"AB{p}+M{r}", LOGF)
        F("cum_e", f"N{r}" if i == 1 else f"AC{p}+N{r}", LOGF)
        F("cum_m", f"O{r}" if i == 1 else f"AD{p}+O{r}", LOGF)
        w.formula(f"AE{r}", f'IF(V{r}+W{r}=0,"n.m.",V{r}/(V{r}+W{r}))', PCT, d["e_share"])
        w.formula(f"AF{r}", f'IF(V{r}+W{r}=0,"n.m.",W{r}/(V{r}+W{r}))', PCT, d["gross"])
        w.formula(f"AG{r}", f'IF(ISNUMBER(AE{r}),IF(ABS(AE{r}+AF{r}-1)<1E-9,"OK","CHECK"),"n.m.")', "General",
                  "OK" if isinstance(d["e_share"], float) else "n.m.")

    if not isinstance(rows[-1]["year"], int):                # the YTD row: a dotted line above it
        paint(w, f"A{L}:{C_['check']}{L}", border=(None, None, "dotted", None))

    # SUMMARY
    head(w, f"A{R_SUM_HEAD - 1}", "SUMMARY BY PERIOD")
    w.text(f"A{R_SUM_HEAD}", "Measure", b=True)
    sums = []
    for col, (pr, start, end, label) in zip("BCD", periods):
        w.formula(f"{col}{R_SUM_HEAD}", f'$B${pr}&""', "General", label, b=True)   # &"": a blank shows blank, not 0
        s, e = f"$C${pr}", f"$D${pr}"
        v = decomp.summary(rows, der, start, end)
        sums.append(v)
        crit = f'{_rng("A", A1, AL)},">="&{s},{_rng("A", A1, AL)},"<="&{e}'
        sif = lambda k: f"SUMIFS({_rng(C_[k], A1, AL)},{crit})"   # noqa: E731
        at = lambda col_, yr: f"INDEX({_rng(col_, R0, L)},MATCH({yr},{_rng('A', R0, L)},0))"   # noqa: E731
        cell = lambda k: f"{col}{S_ROW[k]}"   # noqa: E731
        fm = {"years": f"COUNTIFS({crit})",
              "price_cagr": f"({at('C', e)}/{at('C', s + '-1')})^(1/({e}-{s}+1))-1",
              "eps_cagr": f"({at('D', e)}/{at('D', s + '-1')})^(1/({e}-{s}+1))-1",
              "pe_start": at("H", s + "-1"), "pe_end": at("H", e),
              "cum_p": sif("dlp"), "cum_e": sif("dle"), "cum_m": sif("dlm"),
              "share_cum": f"{cell('cum_m')}/{cell('cum_p')}",
              "gross": f"{sif('abs_m')}/({sif('abs_e')}+{sif('abs_m')})",
              "var_share": f"({sif('mp')}-{cell('cum_m')}*{cell('cum_p')}/{cell('years')})/"
                           f"({sif('sq')}-{cell('cum_p')}^2/{cell('years')})",
              "larger": sif("mlarger"), "larger_pct": f"{cell('larger')}/{cell('years')}", "offset": sif("offset")}
        for k, label, fmt in SUMMARY:
            if col == "B":
                w.text(f"A{S_ROW[k or label]}", label, b=k is None, align=("left", 1) if k in INDENTED else None)
            if k is None:
                continue
            if k == "median_share":
                A_, P_ = _rng("A", A1, AL), _rng("P", A1, AL)
                arr(w, cell(k), f"MEDIAN(IF(ISNUMBER({A_})*({A_}>={s})*({A_}<={e})*ISNUMBER({P_}),{P_}))", fmt, v[k])
            else:
                w.formula(cell(k), fm[k], fmt, v[k])

    paint(w, f"A{R_SUM_HEAD}:D{R_SUM_HEAD}", border=BOTTOM)

    # ATTRIBUTION
    a0 = L + 3
    head(w, f"A{a0}", "ATTRIBUTION: SHARES THAT SUM TO 100%")
    checks = []

    def period_row(r, pr, start, end, label):
        w.formula(f"A{r}", f'$B${pr}&""', "General", label)
        w.formula(f"B{r}", f"$C${pr}", INT, start)
        w.formula(f"C{r}", f"$D${pr}", INT, end)
        return f'{_rng("A", A1, AL)},">="&B{r},{_rng("A", A1, AL)},"<="&C{r}'

    def shares(r, e, m, tot):
        w.formula(f"G{r}", f"D{r}/F{r}", PCT, e / tot)
        w.formula(f"H{r}", f"E{r}/F{r}", PCT, m / tot)
        w.formula(f"I{r}", f"G{r}+H{r}", PCT, e / tot + m / tot)
        w.formula(f"J{r}", f'IF(ABS(I{r}-1)<1E-9,"OK","CHECK")', "General",
                  "OK" if abs(e / tot + m / tot - 1) < 1e-9 else "CHECK")
        checks.append(f"J{r}")
        paint(w, f"G{r}:I{r}", fill=GREY)

    w.text(f"A{a0 + 1}", "1. By period: share of the yearly moves (size only, direction ignored)", b=True)
    header_row(w, a0 + 2, ["Period", "Start", "End", "Earnings moves", "Multiple moves", "Total moves",
                           "Earnings %", "Multiple %", "Total %", "Check"])
    paint(w, f"A{a0 + 2}:J{a0 + 2}", border=BOTTOM)
    paint(w, f"G{a0 + 2}:I{a0 + 2}", fill=GREY)
    for j, (pr, start, end, label) in enumerate(periods):
        r, v = a0 + 3 + j, sums[j]
        crit = period_row(r, pr, start, end, label)
        w.formula(f"D{r}", f"SUMIFS({_rng('V', A1, AL)},{crit})", LOGF, v["moves_e"])
        w.formula(f"E{r}", f"SUMIFS({_rng('W', A1, AL)},{crit})", LOGF, v["moves_m"])
        w.formula(f"F{r}", f"D{r}+E{r}", LOGF, v["moves_e"] + v["moves_m"])
        shares(r, v["moves_e"], v["moves_m"], v["moves_e"] + v["moves_m"])
    w.text(f"A{a0 + 7}", "2. By period: share of the net price change (direction kept)", b=True)
    header_row(w, a0 + 8, ["Period", "Start", "End", "From earnings", "From multiple", "Price change",
                           "Earnings %", "Multiple %", "Total %", "Check"])
    paint(w, f"A{a0 + 8}:J{a0 + 8}", border=BOTTOM)
    paint(w, f"G{a0 + 8}:I{a0 + 8}", fill=GREY)
    w.sh.heights.update({a0 + 2: 32, a0 + 8: 32})
    for j, (pr, start, end, label) in enumerate(periods):
        r, v = a0 + 9 + j, sums[j]
        crit = period_row(r, pr, start, end, label)
        w.formula(f"D{r}", f"SUMIFS({_rng('N', A1, AL)},{crit})", LOGF, v["cum_e"])
        w.formula(f"E{r}", f"SUMIFS({_rng('O', A1, AL)},{crit})", LOGF, v["cum_m"])
        w.formula(f"F{r}", f"SUMIFS({_rng('M', A1, AL)},{crit})", LOGF, v["cum_p"])
        shares(r, v["cum_e"], v["cum_m"], v["cum_p"])
    r = a0 + 13
    w.text(f"A{r}", "3. By year: each year's earnings and multiple shares are columns AE:AG above.", b=True)
    n_year = sum(1 for d in der[1:] if isinstance(d.get("e_share"), float))
    w.text(f"A{r + 1}", "Checks passing")
    w.formula(f"B{r + 1}", "(" + "+".join(f'COUNTIF({c},"OK")' for c in checks)
              + f'+COUNTIF({_rng("AG", A1, AL)},"OK"))&" of "&({len(checks)}'
              + f'+COUNTIF({_rng("AG", A1, AL)},"OK")+COUNTIF({_rng("AG", A1, AL)},"CHECK"))', "General",
              f"{len(checks) + n_year} of {len(checks) + n_year}")

    # CHARTS (spec charts 8-10; the rolling 10-year share chart removed at the user's request, 2026-11-30)
    years = [x["year"] for x in rows[1:]]
    y0 = rows[0]["year"]
    cat = (f"{Q}!{_rng('A', A1, AL)}", [str(y) for y in years])
    ser = lambda k, name, color: {"name": name, "ref": f"{Q}!{_rng(C_[k], A1, AL)}",   # noqa: E731
                                  "vals": [der[i][k] if isinstance(der[i].get(k), float) else None
                                           for i in range(1, len(rows))], "color": color}
    c8 = C.chart("S&P 500 yearly price change: earnings vs multiple (log points, NTM EPS)", cat,
                 [{"type": "bar", "grouping": "clustered",
                   "series": [ser("dle", "From earnings", C.BAR), ser("dlm", "From multiple", C.SUBJECT)]}],
                 {"fmt": "0.00"}, cat_text=True)
    c9 = C.chart("Share of each year's move: earnings vs multiple", cat,
                 [{"type": "bar", "grouping": "percentStacked",
                   "series": [ser("e_share", "Earnings %", C.BAR), ser("gross", "Multiple %", C.SUBJECT)]}],
                 {"fmt": "0%"}, cat_text=True)
    c10 = C.chart(f"Cumulative since {y0}: price, from earnings, from multiple (log points)", cat,
                  [{"type": "line", "series": [ser("cum_p", "Price", C.INDUSTRY), ser("cum_e", "From earnings", C.BAR),
                                               ser("cum_m", "From multiple", C.SUBJECT)]}], {"fmt": "0.0"}, cat_text=True)
    place = [(14, 9, 10, 18), (5, 9, 10, 18), (24, 6, 10, 22)]   # (col, row, ncols, nrows), 0-based: the user's
    return {"last": L, "last_full": last_full, "year_row": year_row, "rows": rows, "der": der, "summaries": sums,
            "charts": [(x, *pos) for x, pos in zip((c8, c9, c10), place)]}
