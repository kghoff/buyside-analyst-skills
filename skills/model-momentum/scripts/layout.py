# skills/model-momentum/scripts/layout.py
"""The Momentum tab (spec 4.3, the layout the user approved 2026-11-29). Bands 1-8 down columns A:G; the hidden data
block in Z:AA (typed numbers, blue, each with a source note); the chart series from column AM (build.py). Every number
on bands 2-5 is a formula on the data block, so a reader can see where it came from; the verdict cells are formulas
of the measures, so the rule is visible. The short-side interface (SHORT_CELLS) is fixed: model-short links to it.

A missing value is the text "n/a" in the data block; every formula that shows one tests ISNUMBER first, so n/a never
reaches a comparison (text > 0 is TRUE in Excel).

lay_out(w, R, users_text) takes the tabkit writer and the result dict from compute.py and returns {name: cell ref}."""
PCT, MULT, NUM, COUNT, GEN = "0.0%", '0.0"x"', "0.00", "0", "General"
DATA_COL, VAL_COL = "Z", "AA"           # data block labels in Z, values in AA (hidden); chart series from AM (build.py)
TITLE = "Momentum (the neighborhood check)"   # verify.py finds the tab's PDF page by this
# The cells model-short reads (stage 3). Never move them without changing model-short/scripts/context.py too.
SHORT_CELLS = {"quadrant": "B6", "label": "B7", "level": "B8", "short": "B10", "rolling_over": "B11", "as_of": "B12"}
DECOUPLE = ("What decouples the stock from its group", "The stock-specific catalyst", "Its date")
NOTE_SRC = "lib/marketdata universe snapshot {as_of} ({universe}; benchmark {benchmark}); computed by model-momentum"
NA = "n/a"


def _n(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def label_text(q):
    """The Label cell's value, as its formula writes it."""
    if q["quadrant"] == "unknown":
        return "unknown"
    return f"{q['tape'] or 'tape n/a'} · revisions {q['revisions']}"


def verdict_formulas(g3, g12, up, dn, agg):
    """The verdict cells' formulas on the data block's refs, written to match momentum.quadrant / overlay exactly
    (B6 = the quadrant cell, B10 = the short overlay). {quadrant, label, long, short, rolling_over}."""
    revs = f'IF(AND({up}>{dn},{agg}>0),"improving",IF(AND({dn}>{up},{agg}<=0),"deteriorating","mixed"))'
    good = f'IF({revs}="mixed",{agg}>0,{revs}="improving")'
    tape = f'IF({g3}>0,IF({g12}>0,"in favor","turning"),IF({g12}>0,"rolling over","out of favor"))'
    return {
        "quadrant": f'IF(OR(NOT(ISNUMBER({g3})),NOT(ISNUMBER({agg}))),"unknown",'
                    f'IF({g3}>0,IF({good},"confirmed","peak on peak"),IF({good},"early","off menu")))',
        "label": f'IF(B6="unknown","unknown",IF(ISNUMBER({g12}),{tape},"tape n/a")&" · revisions "&{revs})',
        "long": f'IF(B6="unknown","unknown",IF(AND(B6="confirmed",{revs}<>"mixed"),'
                f'"full",IF(AND(B6="off menu",ISNUMBER({g12}),{g12}<0),"wait or pair","half")))',
        "short": 'IF(B6="off menu","rolling over",IF(B6="confirmed","confirmed",IF(B6="unknown","unknown","mixed")))',
        "rolling_over": 'IF(B10="rolling over","yes",IF(B10="confirmed","no",B10))'}


def rolling_text(short):
    return {"rolling over": "yes", "confirmed": "no"}.get(short, short)


class Data:
    """The hidden data block: one labelled typed value per row in Z:AA."""

    def __init__(self, w, src):
        self.w, self.src, self.row, self.at, self.val = w, src, 2, {}, {}

    def put(self, key, label, v, fmt):
        r = self.row
        self.w.text(f"{DATA_COL}{r}", label)
        self.w.typed(f"{VAL_COL}{r}", v, fmt, self.src)       # a missing value is written as the text n/a
        if not _n(v):
            self.w.notes[f"{VAL_COL}{r}"] = self.src          # n/a is the snapshot's answer too: it keeps the source
        self.at[key], self.val[key] = f"${VAL_COL}${r}", v if _n(v) else None
        self.row += 1
        return self.at[key]

    def show(self, ref, key, fmt, b=False):
        """A visible cell that is a formula on the data block: the number, or n/a."""
        a = self.at[key]
        self.w.formula(ref, f'IF(ISNUMBER({a}),{a},"{NA}")', fmt, self.val[key] if self.val[key] is not None else NA, b=b)


def lay_out(w, R, users_text):
    """R = compute.result() (+ 'run_date'); users_text = {label: value} typed in the yellow boxes (kept on reruns)."""
    src = NOTE_SRC.format(**R["snapshot"])
    d = Data(w, src)
    G, S, T, rv = R["group"], R["stock"], R["trade_wind"], R["group"]["revisions"]
    refs = {}
    for k, lab in (("m12_1", "12-1 relative return"), ("m3", "3-month relative return")):
        d.put(f"g_{k}", f"Group {lab}", G[k], PCT)
        d.put(f"t_{k}", f"Industry group {lab}", T[k], PCT)
        d.put(f"s_{k}", f"Stock {lab}", S[k], PCT)
    for k, lab, fmt in (("up", "Names revised up", COUNT), ("down", "Names revised down", COUNT),
                        ("unchanged", "Names unchanged", COUNT), ("breadth", "Revision breadth", PCT),
                        ("agg_ntm_change", "Group NTM earnings, 3-month change", PCT)):
        d.put(f"g_{k}", lab, rv[k], fmt)
    d.put("g_pe", "Group forward P/E now (median)", G["pe_now"], MULT)
    d.put("g_pe90", "Group forward P/E 90 days ago (median)", G["pe_90d"], MULT)
    d.put("g_pechg", "Group forward P/E, median name's 3-month change", G.get("pe_change"), PCT)
    d.put("g_n", "Group members (ex-stock)", G["n"], COUNT)
    d.put("g_left12", "Left out of the 12-1 (no full window)", G["m12_1_left_out"], COUNT)
    d.put("g_left3", "Left out of the 3-month (no full window)", G["m3_left_out"], COUNT)
    d.put("g_noest", "Left out of the revisions (no estimates)", G["n"] - rv["counted"], COUNT)
    d.put("g_nopx", "Left out of the returns (no prices)", G["prices_left_out"], COUNT)
    for k, lab, fmt in (("beta", "Beta to the group (104 weeks)", NUM), ("r2", "R² to the group (104 weeks)", NUM),
                        ("beta_tw", "Beta to the industry group", NUM), ("r2_tw", "R² to the industry group", NUM),
                        ("ntm_rev", "Stock NTM revision, 3 months", PCT), ("pe", "Stock forward P/E", MULT)):
        d.put(f"s_{k}", lab, S[k], fmt)
    for nb in R["neighbors"]:
        for k, lab, fmt in (("m12_1", "12-1", PCT), ("m3", "3-month", PCT), ("ntm_rev", "NTM revision", PCT),
                            ("pe", "forward P/E", MULT), ("pe_90d", "forward P/E 90 days ago", MULT)):
            d.put(f"n_{nb['ticker']}_{k}", f"{nb['ticker']} {lab}", nb[k], fmt)

    # 1 header
    snap, rk = R["snapshot"], R["ranks"]
    w.text("A1", f"{R['ticker']} {TITLE}", b=True, sz=14)
    w.text("A2", f"Run {R.get('run_date', snap['as_of'])} · universe snapshot {snap['as_of']} ({snap['universe']}"
                 f"{', STALE' if snap.get('stale') else ''}) · GICS {R['gics_path']} · measured at the "
                 f"{G['level'].replace('_', ' ')} ({G['name']}, {G['n']} members"
                 f"{', ' + str(len(G['extras'])) + ' extras' if G['extras'] else ''})", i=True)
    rank = lambda x: f"#{x}" if x else NA   # noqa: E731
    w.text("A3", ("; ".join(G["why"]) or f"Measured at the sub-industry ({G['n']} members besides the stock).")
           + f" Ranks among {rk['of']} groups at this level (this group ranked as measured here, ex-stock; other "
           f"groups with all members): 12-1 {rank(rk['m12_1'])}, 3-month {rank(rk['m3'])}, "
           f"breadth {rank(rk['breadth'])}.", i=True)
    w.text("A4", snap["survivorship"], i=True)

    # 2 verdict (formulas on the measures: the rule is visible)
    F = verdict_formulas(*(d.at[k] for k in ("g_m3", "g_m12_1", "g_up", "g_down", "g_agg_ntm_change")))
    w.text("A5", "VERDICT", b=True)
    q, ov = R["quadrant"], R["overlay"]
    rows = [
        ("quadrant", "Quadrant", F["quadrant"], q["quadrant"], GEN),
        ("label", "Label", F["label"], label_text(q), GEN),
        ("level", "Level measured at", None, G["level"].replace("_", " "), GEN),
        ("long", "Overlay, long side (R-055)", F["long"], ov["long"], GEN),
        ("short", "Overlay, short side (R-056)", F["short"], ov["short"], GEN),
        ("rolling_over", "Group rolling over? (yes / no / mixed)", F["rolling_over"], rolling_text(ov["short"]), GEN),
        ("as_of", "As of (universe snapshot)", None, snap["as_of"], GEN),
        ("fall15", "The stock if the group falls 15%", f'IF(ISNUMBER({d.at["s_beta"]}),-0.15*{d.at["s_beta"]},"{NA}")',
         R["fall15"] if _n(R["fall15"]) else NA, PCT),
        ("flip", "Since the last run", None, R["flip"] or "no flip", GEN),
        ("stage", "Stage", None, R["stage"]["line"], GEN),
    ]
    for i, (key, lab, f, v, fmt) in enumerate(rows):
        r = 6 + i
        w.text(f"A{r}", lab)
        if f:
            w.formula(f"B{r}", f, fmt, v, b=key == "quadrant")
        else:
            w.typed_text(f"B{r}", str(v), src if key in ("level", "as_of") else "model-momentum: "
                         + ("the last run's History row vs this one" if key == "flip" else "stage.py (sheet names, the "
                            "ticker folder)"))
        refs[key] = f"B{r}"
    assert {k: refs[k] for k in SHORT_CELLS} == SHORT_CELLS, "the short-side interface moved"
    r = 6 + len(rows)
    for flag in R["stage"]["flags"]:
        w.text(f"A{r}", "Check", color="FFC00000", b=True)
        w.text(f"B{r}", flag, color="FFC00000")
        refs.setdefault("flags", []).append(f"B{r}")
        r += 1

    # 3 measures
    r += 1
    w.text(f"A{r}", "MEASURES (vs the S&P 500)", b=True)
    for col, h in zip("BC", ("12-1", "3-month")):
        w.text(f"{col}{r}", h, b=True)
    for who, pre in ((f"Group ({G['name']})", "g"), (f"Industry group, the trade wind ({T['name']})", "t"),
                     ("Stock", "s")):
        r += 1
        w.text(f"A{r}", who)
        for col, k in zip("BC", ("m12_1", "m3")):
            d.show(f"{col}{r}", f"{pre}_{k}", PCT)
    r += 1
    w.text(f"A{r}", "Names revised up / down / unchanged (±1% NTM)")
    for col, k in zip("BCD", ("g_up", "g_down", "g_unchanged")):
        d.show(f"{col}{r}", k, COUNT)
    r += 1
    w.text(f"A{r}", "Revision breadth (up / names with a revision)")
    d.show(f"B{r}", "g_breadth", PCT)
    r += 1
    w.text(f"A{r}", "Group NTM earnings, 3-month change")
    d.show(f"B{r}", "g_agg_ntm_change", PCT)
    r += 1
    w.text(f"A{r}", "Group forward P/E now / 90 days ago (median); direction / median name's change")
    d.show(f"B{r}", "g_pe", MULT)
    d.show(f"C{r}", "g_pe90", MULT)
    d.show(f"E{r}", "g_pechg", PCT)
    chg = d.at["g_pechg"]                     # the direction is the median name's change, not the medians' (momentum.forward_pe)
    pv = NA if d.val["g_pechg"] is None else "expanding" if d.val["g_pechg"] > 0 else "compressing"
    w.formula(f"D{r}", f'IF(ISNUMBER({chg}),IF({chg}>0,"expanding","compressing"),"{NA}")', GEN, pv)
    r += 1
    w.text(f"A{r}", "Left out: 12-1 / 3-month (no full window) / revisions (no estimates) / returns (no prices)")
    for col, k in zip("BCDE", ("g_left12", "g_left3", "g_noest", "g_nopx")):
        d.show(f"{col}{r}", k, COUNT)

    # 4 the stock
    r += 2
    w.text(f"A{r}", "THE STOCK AND ITS GROUP", b=True)
    w.text(f"B{r}", "Stock", b=True)
    w.text(f"C{r}", "Group", b=True)
    for key, lab, fmt, grp_key in (("s_beta", "Beta to the group (104 weeks)", NUM, None),
                                   ("s_r2", "R² to the group", NUM, None),
                                   ("s_beta_tw", "Beta to the industry group", NUM, None),
                                   ("s_r2_tw", "R² to the industry group", NUM, None),
                                   ("s_ntm_rev", "NTM EPS revision, 3 months (group: NTM earnings change)", PCT,
                                    "g_agg_ntm_change"),
                                   ("s_pe", "Forward P/E (group: median)", MULT, "g_pe")):
        r += 1
        w.text(f"A{r}", lab)
        d.show(f"B{r}", key, fmt)
        if grp_key:
            d.show(f"C{r}", grp_key, fmt)

    # 5 neighbors (formulas on the data block, one row per member)
    r += 2
    w.text(f"A{r}", "NEIGHBORS (relative to the S&P 500)", b=True)
    for col, h in zip("BCDEFG", ("12-1", "3-month", "NTM revision", "Fwd P/E", "Fwd P/E 90d ago", "Source")):
        w.text(f"{col}{r}", h, b=True)
    for nb in R["neighbors"]:
        r += 1
        w.text(f"A{r}", nb["ticker"])
        for col, (k, fmt) in zip("BCDEF", (("m12_1", PCT), ("m3", PCT), ("ntm_rev", PCT), ("pe", MULT),
                                           ("pe_90d", MULT))):
            d.show(f"{col}{r}", f"n_{nb['ticker']}_{k}", fmt)
        w.text(f"G{r}", "extra (outside the universe)" if nb["extra"] else "universe", i=True)

    # 6 charts: build.py anchors them from column J
    # 7 decoupling: yellow boxes, the user's or the downstream agents' (kept on reruns, found by label)
    r += 2
    w.text(f"A{r}", "DECOUPLING (R-053 / R-054): yours or the agents'", b=True)
    for lab in DECOUPLE:
        r += 1
        w.text(f"A{r}", lab)
        w.input_(f"B{r}", lab, users_text.get(lab) or "", GEN, "Yours: what makes this stock move apart from its "
                 "group, the catalyst and its date. Against the group with no dated catalyst = not quite yet (R-054).")
        refs[lab] = f"B{r}"

    # 8 history: one row per universe snapshot (a rerun on the same snapshot replaces its row)
    r += 2
    w.text(f"A{r}", "HISTORY (one row per universe snapshot)", b=True)
    for col, h in zip("BCDEF", ("Quadrant", "Label", "Long", "Short", "Group 3-month")):
        w.text(f"{col}{r}", h, b=True)
    for h in R["history"]:
        r += 1
        note = f"model-momentum run on the {h['as_of']} universe snapshot"
        w.typed_text(f"A{r}", h["as_of"], note)
        for col, k in zip("BCDE", ("quadrant", "label", "long", "short")):
            w.typed_text(f"{col}{r}", h[k], note)
        w.typed(f"F{r}", h["m3"], PCT, note)
    refs["history_end"] = f"A{r}"
    refs["data"] = d.at
    return refs
