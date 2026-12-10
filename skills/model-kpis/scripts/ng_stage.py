"""'Stage' reconciliations (PODD 2022-26): one table per period, the period in a caption row just above the header
('|  | Three Months Ended September 30, 2026 |'), the header names the metrics across the columns (Gross Profit | Gross
Margin | Operating Income | Operating Margin | Income before income taxes | Net Income | Diluted EPS | Effective Tax
Rate), and the rows are stages: GAAP, each adjustment, Non-GAAP. Unlike Medtronic's wide tables there is no net-sales
column, so the period comes from the caption's own date (December fiscal year end assumed unless fy_end_month says
otherwise). Six- / nine-month tables are skipped (a quarter comes from its own three-month table)."""
import re

CAP = re.compile(r"\b(three|six|nine|twelve) months ended\s+([a-z]+)\s+\d{1,2},\s*(\d{4})|\byear ended\s+([a-z]+)\s+\d{1,2},\s*(\d{4})", re.I)
MONTHS = {m: i + 1 for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                          "september", "october", "november", "december"])}
FOOT = re.compile(r"\s*\(\d+\)\s*")
DASH = ("—", "-", "–", "--")
# the stage rows: 'GAAP' ... 'Non-GAAP' (PODD), or 'Reported (GAAP)' ... 'Adjusted (non-GAAP)' (ONTO 2026)
G_ROW = re.compile(r"^(reported\s*\(gaap\)|(u\.s\. )?gaap|reported)$", re.I)
N_ROW = re.compile(r"^(adjusted\s*\(non-gaap\)|non-gaap|adjusted)$", re.I)
TOTAL_ADJ = re.compile(r"^total (non-gaap )?adjustments?$", re.I)      # ONTO: the adjustments' own subtotal row


def _table_scale(L, i):
    """$ scale to millions for the table holding line i: 0.001 when the table's first rows, or the lines just above
    it, say 'in thousands' (ONTO); 1 otherwise (PODD prints millions)"""
    top = i
    while top > 0 and L[top - 1].lstrip().startswith("|"): top -= 1
    above = [l for l in L[max(0, top - 8):top] if l.strip()][-4:]
    return 0.001 if re.search(r"\bin thousands\b", " ".join(above + L[top:top + 3]), re.I) else 1.0


def _hnorm(h):
    h = FOOT.sub(" ", h).replace("’", "'").lower().strip()
    h = h.replace("(loss) ", "").replace("net loss", "net income")
    return re.sub(r"\s+", " ", h)


def _cells(line):
    cells = [c.strip().replace("\\", "") for c in line.strip().strip("|").split("|")]
    label = FOOT.sub(" ", cells[0]).strip() if cells else ""
    vals, open_neg = [], False
    for c in cells[1:]:
        c = c.replace("$", "").replace(" ", "").strip()
        if not c: continue
        if c == "%":
            if vals: vals[-1] = (vals[-1][0], True)
            continue
        if c == ")":
            if open_neg and vals: vals[-1] = (-abs(vals[-1][0]), vals[-1][1]); open_neg = False
            continue
        if c in DASH: vals.append((0.0, False)); continue
        pct = c.endswith("%"); c = c.rstrip("%")
        neg = c.startswith("(")
        num = c.strip("()").replace(",", "")
        if not re.fullmatch(r"-?\d*\.?\d+", num): continue
        v = float(num)
        if neg: v = -v
        if neg and not c.endswith(")"): open_neg = True
        vals.append((v, pct))
    return label, vals


def _period(m, fy_end_month=12):
    if m.group(1):
        kind, mon, yr = m.group(1).lower(), MONTHS.get(m.group(2).lower()), int(m.group(3))
    else:
        kind, mon, yr = "twelve", MONTHS.get(m.group(4).lower()), int(m.group(5))
    if not mon: return None
    if kind in ("six", "nine"): return None
    q = ((mon - fy_end_month - 1) % 12) // 3 + 1
    fy = yr if mon <= fy_end_month else yr + 1
    if kind == "twelve": return (f"FY {fy % 100:02d}", "FY") if mon == fy_end_month else None
    return (f"Q{q} {fy % 100:02d}", "3M")


def stage_tables(text, fy_end_month=12):
    L = text.split("\n"); out = []
    for i, line in enumerate(L):
        if not line.lstrip().startswith("|"): continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        heads = [_hnorm(c) for c in cells[1:] if c.strip()]
        if not heads or not any(h.startswith("operating income") or h.startswith("net income") for h in heads): continue
        nxt = next((L[k] for k in range(i + 1, min(i + 3, len(L))) if L[k].strip() and not set(L[k].strip()) <= set("|- ")), "")
        if not G_ROW.match(_cells(nxt)[0]) if nxt else True: continue
        cap = next((L[k] for k in range(i - 1, max(-1, i - 5), -1) if CAP.search(L[k])), "")   # the nearest caption row only
        caps = list(CAP.finditer(cap))
        if not caps: continue
        groups = len(caps)
        if len(heads) % groups: continue
        per_group = len(heads) // groups
        rows = []
        for k in range(i + 1, len(L)):
            s = L[k].strip()
            if not s: break
            if not s.startswith("|"): break
            if set(s) <= set("|- "): continue
            lab, vals = _cells(L[k])
            if not vals: continue                        # an empty row, or a heading ('Non-GAAP adjustments:')
            rows.append((k + 1, lab, vals))
            if N_ROW.match(lab.strip()): break
        if not rows or not G_ROW.match(rows[0][1].strip()) or not N_ROW.match(rows[-1][1].strip()): continue
        g_vals = rows[0][2]
        if len(g_vals) != len(heads): continue
        pct = [p for _, p in g_vals]
        for gi, m in enumerate(caps):
            per = _period(m, fy_end_month)
            if not per: continue
            lo, hi = gi * per_group, (gi + 1) * per_group
            hs = heads[lo:hi]
            tbl = {"period": per[0], "basis": per[1], "caption": re.sub(r"[|\s]+", " ", m.group(0)).strip(), "line": i + 1,
                   "rows": [], "unresolved": [], "scale": _table_scale(L, i)}
            for ln, lab, vals in rows:
                # by column position: a two-period table repeats its headers (Net Income | EPS | Net Income | EPS)
                if len(vals) == len(heads): pos = list(range(len(heads)))
                elif len(vals) == len([p for p in pct if not p]): pos = [j for j, p in enumerate(pct) if not p]
                else:
                    tbl["unresolved"].append((ln, lab, len(vals), len(heads))); continue
                row = {heads[j]: v for j, (v, _) in zip(pos, vals) if lo <= j < hi}
                tbl["rows"].append((ln, lab, row))
            out.append(tbl)
    return out


def stage_candidates(text, s, P, page_of):
    cands, unresolved = [], []
    for t in stage_tables(text):
        rows = t["rows"]
        unresolved += [(s["path"], "stage table", t["caption"], f"md line {ln}: '{lab}' has {k} values for {h} columns") for ln, lab, k, h in t["unresolved"]]
        if len(rows) < 2: continue
        g, n = rows[0], rows[-1]
        adj = [r for r in rows[1:-1] if not TOTAL_ADJ.match(r[1].strip())]
        sc = t.get("scale", 1.0); f = (lambda v: round(v * sc, 6)) if sc != 1.0 else (lambda v: v)
        yy = int(P[3:]); py = int(t["period"][3:])
        vint = "current" if py == yy else "comparative"
        base = {"period": t["period"], "basis": t["basis"], "vintage": vint, "source": s["path"], "type": s["type"], "line": g[0],
                "page": page_of(text, g[0]), "col": 0, "ncols": 1, "table": t["caption"]}
        for h in g[2]:
            if "margin" in h or "rate" in h or "percent" in h: continue
            if h == "gross profit": key = "gross profit"
            elif h.startswith("operating income"): key = "operating income"
            elif h == "net income": key = "net income"
            else: key = None
            if key and h in n[2]:
                items = [(lab, f(v.get(h, 0.0)), ln) for ln, lab, v in adj if v.get(h)]
                cands.append({**base, "metric": "non-gaap " + key, "start": f(g[2][h]), "end": f(n[2][h]), "items": items,
                              "start_label": f"GAAP {h}", "end_label": f"Non-GAAP {h}", "start_metric": key,
                              **({"scale": sc} if sc != 1.0 else {})})
        eps = next((h for h in n[2] if "earnings per share" in h or h.endswith("eps")), None)
        if eps:
            cands.append({**base, "metric": "reported non-gaap eps", "line": n[0], "label": f"Non-GAAP {eps}", "value": n[2][eps]})
    return cands, unresolved


def _roles(P, n):
    yy = int(P[3:])
    if P.startswith("Q4"): r = [(f"Q4 {yy:02d}", "3M", "current"), (f"Q4 {yy - 1:02d}", "3M", "comparative"),
                               (f"FY {yy:02d}", "FY", "current"), (f"FY {yy - 1:02d}", "FY", "comparative")]
    elif P.startswith("FY"): r = [(f"FY {yy - i:02d}", "FY", "current" if i == 0 else "comparative") for i in range(n)]
    else: r = [(P, "3M", "current"), (f"{P[:2]} {yy - 1:02d}", "3M", "comparative"), None, None]
    return r[:n]


def stage_eps_inputs(text, s, P, page_of):
    """PODD: the share count adjusted EPS divides by and the if-converted add-back.
    - 'DILUTED SHARES' table (2024-26): 'Non-GAAP weighted average number of common shares outstanding, diluted', the
      periods named in its header row (three / six months), in thousands -> millions;
    - otherwise the income statement's diluted weighted-average count (the company uses the GAAP count), in thousands;
    - 'Add back interest expense ... assumed conversion of convertible senior notes' from the diluted net income table."""
    L = text.split("\n"); out = []
    ng = [i for i, l in enumerate(L) if re.match(r"^\|\s*non-gaap weighted average number of common shares outstanding, diluted", l, re.I)]
    def num_cells(line):
        return _cells(line)[1]
    if ng:
        for i in ng:
            hdr = next((L[k] for k in range(i - 1, max(-1, i - 6), -1) if CAP.search(L[k])), "")
            caps = list(CAP.finditer(hdr)); vals = num_cells(L[i])
            thousands = "thousand" in " ".join(L[max(0, i - 6):i]).lower()
            for m, (v, _) in zip(caps, vals):
                per = _period(m)
                if not per: continue
                out.append({"metric": "non-gaap diluted shares", "period": per[0], "basis": per[1],
                            "vintage": "current" if int(per[0][3:]) == int(P[3:]) else "comparative", "source": s["path"], "type": s["type"],
                            "line": i + 1, "page": page_of(text, i + 1), "label": FOOT.sub(" ", L[i].split("|")[1]).strip(),
                            "value": v * (0.001 if thousands else 1), "col": 0, "ncols": 1, "start_matches_model": None,
                            **({"scale": 0.001} if thousands else {})})
    covered = {x["period"] for x in out}                     # PODD Q2 26: the DILUTED SHARES table covers only the 2025 comparatives
    if True:
        hd = next((i for i, l in enumerate(L) if re.search(r"weighted.average number of (common )?shares outstanding", l, re.I)), None)
        if hd is not None:
            k = next((j for j in range(hd + 1, min(hd + 4, len(L))) if re.match(r"^\|\s*diluted\s*\|", L[j], re.I)), None)
            if k is not None:
                vals = num_cells(L[k]); thousands = "thousand" in L[hd].lower() or _table_scale(L, k) == 0.001
                for role, (v, _) in zip(_roles(P, len(vals)), vals):
                    if not role or role[0] in covered: continue
                    out.append({"metric": "non-gaap diluted shares", "period": role[0], "basis": role[1], "vintage": role[2],
                                "source": s["path"], "type": s["type"], "line": k + 1, "page": page_of(text, k + 1),
                                "label": "Diluted weighted-average shares (GAAP count; the company uses it for adjusted EPS)",
                                "value": v * (0.001 if thousands else 1), "col": 0, "ncols": 1, "start_matches_model": None,
                                **({"scale": 0.001} if thousands else {})})
    staged = set()                 # 2024-25: the adjusted table's own 'Net Income, Diluted' column carries the add-back
    for t in stage_tables(text):
        if not t["rows"] or "net income, diluted" not in t["rows"][0][2]: continue
        conv = next(((ln, lab, v) for ln, lab, v in t["rows"][1:-1] if re.search(r"assumed conversion", lab, re.I)), None)
        n = t["rows"][-1]
        val = conv[2].get("net income, diluted", 0.0) if conv else 0.0
        if not conv and abs(n[2].get("net income, diluted", 0) - n[2].get("net income", 0)) > 0.05: continue
        staged.add(t["period"])
        ln = conv[0] if conv else n[0]
        out.append({"metric": "if-converted add-back", "period": t["period"], "basis": t["basis"],
                    "vintage": "current" if int(t["period"][3:]) == int(P[3:]) else "comparative", "source": s["path"], "type": s["type"],
                    "line": ln, "page": page_of(text, ln),
                    "label": (conv[1] if conv else "Non-GAAP net income, diluted = non-GAAP net income (no add-back)") + " (adjusted table)",
                    "value": val, "col": 0, "ncols": 1, "start_matches_model": None})
    for i, l in enumerate(L):
        if not re.match(r"^\|\s*add back interest expense.*assumed conversion", l, re.I): continue
        vals = num_cells(l)
        for role, (v, _) in zip(_roles(P, len(vals)), vals):
            if not role or role[0] in staged: continue
            out.append({"metric": "if-converted add-back", "period": role[0], "basis": role[1], "vintage": role[2], "source": s["path"],
                        "type": s["type"], "line": i + 1, "page": page_of(text, i + 1), "label": FOOT.sub(" ", l.split("|")[1]).strip(),
                        "value": v, "col": 0, "ncols": 1, "start_matches_model": None})
        break
    return out
