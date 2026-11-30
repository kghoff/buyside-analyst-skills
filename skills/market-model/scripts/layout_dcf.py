"""The Market DCF tab (spec 5.3): the user's 30-year sandbox, the course workbook's MARKET DCF rebuilt row for row
(dcfmath.course is its Python twin). Written once; build.py never rewrites it unless --reset-dcf.

Changes from the course file (said in the tab's A1 note): every input is yellow; net debt % of EV, the interest rate
and the capex share sit in I8:I10 instead of inside formulas; the Gordon TV growth in F7; "Your additions" for the
course's personal label; FE's scratch cells (AG48, AH49, AI49) dropped; row 15 links today's market NTM P/E from the
Market tab; rows 61-66 split EV by period; charts 12 and 13 from row 68."""
import charts as C
import dcfmath as D
from kit import EPS, INT, MULT, NUM0, PCT, PCT2, head
from layout_market import NOW_ROW
from xlsx import colname

TAB = "Market DCF"
Q = f"'{TAB}'"
Y = [colname(3 + t) for t in range(D.N)]               # C..AF
F_, L_ = Y[0], Y[-1]


def lay(w):
    p = D.COURSE
    c = D.course(p)
    w.sh.widths.update({2: 24, 5: 16, 8: 34})
    w.text("A1", "Your market DCF sandbox", b=True, sz=14)
    w.notes["A1"] = ("The course workbook's MARKET DCF, row for row. Changes: every input is yellow; net debt % of EV, "
                     "the interest rate and the capex share sit in I8:I10, the Gordon TV growth in F7; row 15 links "
                     "today's market NTM P/E from the Market tab; rows 61-66 split EV by period. Written once: "
                     "market-model never rewrites this tab unless run with --reset-dcf.")
    num = lambda ref, f, v, fmt=NUM0: w.formula(ref, f, fmt, v)   # noqa: E731
    # summary
    for r, t in ((2, "Discounted FCF"), (3, "Terminal Value"), (4, "Net Present Value"), (5, "Terminal Multiple"),
                 (6, "WACC"), (8, "Enterprise Value"), (9, "Less: Net Debt"), (10, "Market Cap"),
                 (11, "Diluted Shares"), (12, "Price"), (13, "EPS"), (14, "P/E"), (15, "Today's market NTM P/E")):
        w.text(f"B{r}", t)
    num("C2", f"SUM({F_}54:{L_}54)", sum(c["disc"]))
    num("C3", f"(C5*{L_}48)/(1+{L_}53)^{L_}17", c["tv"])
    w.formula("D3", "C3/C4", PCT, c["tv"] / c["ev"])
    num("C4", "C2+C3", c["ev"])
    w.input_("C5", "tvm", p["tvm"], MULT, "Terminal multiple on year-30 FCF (the course default 10x)")
    w.input_("C6", "r", p["r"], PCT, "WACC (the course default 8%)")
    num("C8", "C4", c["ev"])
    num("C9", "C8*$I$8", c["nd"])
    num("C10", "C8-C9", c["mcap"])
    num("C11", "C34", p["shares"])
    w.formula("C12", "C10/C11", EPS, c["price"])
    w.formula("C13", "C35", EPS, c["eps"][0])
    w.formula("C14", "C12/C13", MULT, c["pe"])
    w.link("C15", f"'Market'!$B${NOW_ROW['NTM P/E']}", MULT, None, check=False)
    for r, t, k, v, fmt, note in ((8, "Net debt, % of EV", "nd", p["nd"], PCT, "The course's 35% plug"),
                                  (9, "Interest rate on net debt", "rate", p["rate"], PCT, "The course's 5.5%"),
                                  (10, "Capex, share of next year's change in IC", "capex_share", p["capex_share"], PCT,
                                   "The course's 75%")):
        w.text(f"H{r}", t)
        w.input_(f"I{r}", k, v, fmt, note)
    # your additions
    w.text("E2", "Your additions", b=True)
    for r, t, f, v, note in ((3, "Terminal Value:", f"({L_}48*(1+$F$7))/({L_}53-$F$7)", c["gordon_tv"], "using FCF/(r - g)"),
                             (4, "PV of TV:", f"F3/(1+C6)^{L_}17", c["gordon_pv"], "using FCF/(1+r)^n"),
                             (5, "Baseline TV = ", f"C5*{L_}48", c["base_tv"], None),
                             (6, "Imp TV growth = ", f"(F5*C6-{L_}48)/(F5+{L_}48)", c["implied_tv_g"], None)):
        w.text(f"E{r}", t)
        w.formula(f"F{r}", f, PCT if r == 6 else NUM0, v)
        if note:
            w.text(f"G{r}", note)
    w.text("E7", "TV growth (Gordon):")
    w.input_("F7", "tv_g", p["tv_g"], PCT, "Growth for the Gordon-growth terminal value (your additions)")
    w.text("C16", "Sample Business", b=True)
    labels = {19: "Revenue", 20: "% yoy", 22: "EBITDA", 23: "% margin", 24: "bps yoy", 25: "% yoy",
              27: "Tax Rate", 28: "NOPAT", 30: "Interest Expense", 31: "Pre-Tax Income", 32: "Tax Expense",
              33: "Net Income", 34: "Diluted Shares", 35: "Diluted EPS", 36: "% yoy", 38: "Invested Capital",
              39: "YOY Change in IC", 40: "ROIC", 41: "Increase in IC", 43: "Capital Expenditure", 44: "% of revenue",
              46: "IC Plug", 48: "Free Cash Flow", 49: "FCF growth rate = ", 50: "% margin", 51: "FCF/Share",
              53: "Discount Rate", 54: "Discounted FCF", 55: "NPV = ", 56: "SUM of Discounted FCF = "}
    for r, t in labels.items():
        w.text(f"B{r}", t)
    for t, col in enumerate(Y):
        pc = Y[t - 1] if t else None
        nc = Y[t + 1] if t + 1 < D.N else None
        if t == 0:
            w.typed(f"{col}17", 1, INT, "Year")
            w.input_(f"{col}19", "rev0", p["rev0"], NUM0, "Year-1 revenue (the course's 1,000,000)")
            w.text(f"{col}20", "n.a.")
            w.input_(f"{col}23", "m0", p["m0"], PCT, "Year-1 margin (the course's 10%)")
            w.text(f"{col}24", "n.a.")
            w.text(f"{col}25", "n.a.")
            w.input_(f"{col}27", "tax", p["tax"], PCT, "Tax rate (the course's 25%)")
            num(f"{col}30", "C9*-$I$9", c["interest"])
            w.input_(f"{col}34", "shares", p["shares"], NUM0, "Diluted shares (the course's 150,000)")
            w.text(f"{col}36", "n.a.")
            num(f"{col}38", f"{col}28/{col}40", c["ic"][0])
            w.text(f"{col}39", "n.a.")
            w.input_(f"{col}40", "roic", p["roic"], PCT, "Year-1 ROIC (the course's 15%)")
            w.formula(f"{col}53", "C6", PCT, p["r"])
        else:
            w.formula(f"{col}17", f"{pc}17+1", INT, t + 1)
            num(f"{col}19", f"{pc}19*(1+{col}20)", c["rev"][t])
            if t == 1:
                w.input_(f"{col}20", "g", p["g"], PCT, "Revenue growth, year 2; later years follow it until you type one")
                w.input_(f"{col}24", "bps", p["bps"], "0", "Margin change in bps, year 2; later years follow it")
            elif t == D.N - 1:
                w.input_(f"{col}20", f"g{t}", f"={pc}20", PCT, "Follows the year before; type a number to change the path")
                w.input_(f"{col}24", f"bps{t}", 0, "0", "Year 30 holds the margin (the course's 0)")
            else:
                w.input_(f"{col}20", f"g{t}", f"={pc}20", PCT, "Follows the year before; type a number to change the path")
                w.input_(f"{col}24", f"bps{t}", f"={pc}24", "0", "Follows the year before; type a number to change it")
            w.formula(f"{col}23", f"{pc}23+({col}24/10000)", PCT2, c["margin"][t])
            w.formula(f"{col}25", f"{col}22/{pc}22-1", PCT, c["ebit"][t] / c["ebit"][t - 1] - 1)
            w.formula(f"{col}27", f"{pc}27", PCT, p["tax"])
            num(f"{col}30", f"{pc}30", c["interest"])
            num(f"{col}34", f"{pc}34", p["shares"])
            w.formula(f"{col}36", f"{col}35/{pc}35-1", PCT, c["eps"][t] / c["eps"][t - 1] - 1)
            num(f"{col}38", f"{pc}38+{col}39", c["ic"][t])
            num(f"{col}39", f"{pc}38*{col}41", c["dic"][t])
            w.formula(f"{col}40", f"{col}28/{col}38", PCT, c["nopat"][t] / c["ic"][t])
            w.formula(f"{col}41", f"{col}25", PCT, c["ebit"][t] / c["ebit"][t - 1] - 1)
            num(f"{col}46", f"{col}39+{col}43", c["dic"][t] + c["capex"][t])
            w.formula(f"{col}49", f"({col}48-{pc}48)/{pc}48", PCT, c["fcf"][t] / c["fcf"][t - 1] - 1)
            w.formula(f"{col}53", f"{pc}53", PCT, p["r"])
        num(f"{col}22", f"{col}19*{col}23", c["ebit"][t])
        num(f"{col}28", f"{col}22*(1-{col}27)", c["nopat"][t])
        num(f"{col}31", f"{col}22+{col}30", c["pretax"][t])
        num(f"{col}32", f"{col}31*-{col}27", -c["pretax"][t] * p["tax"])
        num(f"{col}33", f"{col}31+{col}32", c["ni"][t])
        w.formula(f"{col}35", f"{col}33/{col}34", EPS, c["eps"][t])
        num(f"{col}43", f"-{nc}39*$I$10" if nc else f"{pc}43", c["capex"][t])
        w.formula(f"{col}44", f"{col}43/-{col}19", PCT2, -c["capex"][t] / c["rev"][t])
        num(f"{col}48", f"{col}28+{col}43", c["fcf"][t])
        w.formula(f"{col}50", f"{col}48/{col}19", PCT, c["fcf"][t] / c["rev"][t])
        w.formula(f"{col}51", f"{col}48/{col}34", EPS, c["fcf"][t] / p["shares"])
        num(f"{col}54", f"{col}48/(1+{col}53)^{col}17", c["disc"][t])
        num(f"{col}57", f"{col}54" if t == 0 else f"{pc}57+{col}54", c["cum"][t])
        w.formula(f"{col}59", f"{col}57/$C$4", PCT, c["pct_ev"][t])
    num("C55", f"NPV(C53,{F_}48:{L_}48)", sum(c["disc"]))
    num("C56", f"SUM({F_}54:{L_}54)", sum(c["disc"]))
    w.text("B57", "Cumulative discounted FCF")
    w.text("B59", "% of EV covered by discounted FCF")
    for col, r, t in (("AJ", 2, "Three value drivers"), ("AN", 2, 'So what is "good" for a stock'),
                      ("AJ", 3, "Revenue growth"), ("AN", 3, "Profitable growth"), ("AJ", 4, "Profitability"),
                      ("AN", 4, "Capital efficient growth"), ("AJ", 5, "Invested capital"),
                      ("AJ", 6, "All drive FCF, FCF drives value"), ("AN", 6, "Growth *can* be bad"),
                      ("AJ", 9, "ROIC"), ("AJ", 10, "Disaggregated into NOPAT/IC")):
        w.text(f"{col}{r}", t)
    head(w, "B61", "Where the value sits (share of EV)")
    for r, t, f, v in ((62, "Years 1-5", "SUM(C54:G54)/$C$4", c["split"][0]),
                       (63, "Years 6-15", "SUM(H54:Q54)/$C$4", c["split"][1]),
                       (64, "Years 16-30", "SUM(R54:AF54)/$C$4", c["split"][2]),
                       (65, "Terminal value", "C3/$C$4", c["split"][3]),
                       (66, "Total", "SUM(C62:C65)", sum(c["split"]))):
        w.text(f"B{r}", t)
        w.formula(f"C{r}", f, PCT, v)
    c12 = C.chart("% of EV covered by discounted FCF, years 1-30", (f"{Q}!$C$17:$AF$17", list(range(1, D.N + 1))),
                  [{"type": "line", "series": [{"name": "% of EV covered", "ref": f"{Q}!$C$59:$AF$59",
                                                "vals": c["pct_ev"], "color": C.SUBJECT}]}], {"fmt": "0%"})
    # one category: the block's own title cell, so the label Excel reads is the one cached here
    c13 = C.chart("Where the value sits: share of EV by period", (f"{Q}!$B$61", ["Where the value sits (share of EV)"]),
                  [{"type": "bar", "grouping": "percentStacked", "series": [
                      {"name": n, "ref": f"{Q}!$C${r}", "vals": [v], "color": col} for n, r, v, col in
                      (("Years 1-5", 62, c["split"][0], C.BAR), ("Years 6-15", 63, c["split"][1], C.PEERS[0]),
                       ("Years 16-30", 64, c["split"][2], C.PEERS[1]), ("Terminal value", 65, c["split"][3], C.SUBJECT))]}],
                  {"fmt": "0%"}, cat_text=True)
    return {"charts": [(c12, 3, 67, 10, 18), (c13, 14, 67, 8, 18)]}
