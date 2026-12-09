"""Reconciliations whose GAAP line carries the tag as a suffix ('Gross margin - GAAP', 'Operating income - GAAP',
'Net income - GAAP') and whose net-income walk prints dollars and EPS side by side ('$ | EPS | $ | EPS'), as Avient
(PolyOne) does. Added 2026-12-08 on the AVNT run; ng_extract calls it first and, when a document is in this layout,
uses these candidates instead of the row-wise reader (which read only 3 AVNT periods).

Each table's columns are assigned from its own caption ('Three Months Ended' / 'Nine Months Ended' / 'Year Ended' and
the year row), never from position alone: these releases also print single-column full-year tables in a Q3 document.
"""
import re
from mdtable import row_vals, page_of

SUFFIX = re.compile(r"\s[-–—]\s*gaap$")
GATE = re.compile(r"\|\s*(gross margin|operating income)\s[-–—]\s*GAAP\s*\|", re.I)
CAP = re.compile(r"(three|six|nine|twelve)\s*months\s*ended|year\s*ended", re.I)
FOOT = re.compile(r"\s*\(\d+\)\s*")
NI_START = re.compile(r"^net (\(loss\) )?(income|loss)( \(loss\))?\b")


def low(lab): return re.sub(r"\s+", " ", FOOT.sub(" ", lab)).strip().lower()


def tables(text):
    """-> [(header text, [years in header order], [(line no, label, values)])] for each Markdown table"""
    L = text.split("\n"); out = []; i = 0
    while i < len(L):
        if not L[i].lstrip().startswith("|"): i += 1; continue
        j = i
        while j + 1 < len(L) and L[j + 1].lstrip().startswith("|"): j += 1
        head, rows = [], []
        for k in range(i, j + 1):
            lab, v = row_vals(L[k])
            if lab and lab.strip() != "---" and v and not (len(rows) == 0 and all(1990 < x < 2100 and float(x).is_integer() for x in v)):
                rows.append((k + 1, re.sub(r"\s+", " ", lab).strip(), v))
            elif not rows: head.append(L[k])
        out.append((" ".join(head), rows, i + 1))
        i = j + 1
    return out


def columns(head, n, P):
    """periods of n value columns from the table caption -> [(period or None, basis)]"""
    bases = [("FY" if m.group(0).lower().startswith("year") else {"three": "3M", "twelve": "TTM"}.get(m.group(1).lower(), "YTD")) for m in CAP.finditer(head)]
    years = [int(y) for y in re.findall(r"\b(20\d\d)\b", head)]
    if not bases or n % len(bases): return None
    per = n // len(bases)
    yy = 2000 + int(P[3:])
    out = []
    for i in range(n):
        b = bases[i // per]
        if len(years) == n: y = years[i]
        elif len(years) == per: y = years[i % per]
        elif len(years) == len(bases) and per == 1: y = years[i]
        elif not years: y = yy - (i % per)
        else: return None
        if b == "3M":
            if P.startswith("FY"): out.append((None, b)); continue
            out.append((f"{P[:2]} {y % 100:02d}", b))
        elif b == "FY": out.append((f"FY {y % 100:02d}", b))
        else: out.append((None, b))
    return out


def caption_candidates(text, s, P, model_val):
    """-> (candidates, unresolved), or (None, None) when the document is not in this layout"""
    if not GATE.search(text): return None, None
    cands, unresolved = [], []
    yy = int(P[3:])
    def vintage(per): return "current" if per == P or (P.startswith("Q4") and per == f"FY {yy:02d}") else "comparative"
    def base(per, basis, ln, i, n):
        return {"period": per, "basis": basis, "vintage": vintage(per), "source": s["path"], "type": s["type"], "line": ln,
                "page": page_of(text, ln), "col": i, "ncols": n}
    def bridge(key, start_metric, rows, cols, pick=lambda v: v, ni_kind=None):
        first, last = rows[0], rows[-1]
        for i, (per, basis) in enumerate(cols):
            if per is None: continue
            vs = [(ln, lab, pick(v)) for ln, lab, v in rows]
            if any(len(v) <= i for _, _, v in (vs[0], vs[-1])): continue
            start, end = vs[0][2][i], vs[-1][2][i]
            items = [(FOOT.sub(" ", lab).strip(), v[i], ln) for ln, lab, v in vs[1:-1] if len(v) > i and v[i] != 0
                     and not low(lab).startswith(("ebitda", "income before income taxes", "income from continuing operations before"))]
            if abs(start + sum(x for _, x, _ in items) - end) > 0.15:
                unresolved.append((s["path"], key, per, "items do not add up")); continue
            mv = model_val(start_metric, per)
            ok = mv is not None and abs(mv - start) < 0.15
            if ni_kind and mv is not None and not ok:
                # the walk starts from continuing operations (and, for adjusted net income, the shareholders' share); the
                # model's net income is the consolidated total: start there and take the model's own rows out first
                dv = model_val("discontinued operations", per) or 0.0
                rest = round(start - (mv - dv), 6)
                pre = [("Discontinued operations, net of tax (the walk starts from continuing operations)", -dv, first[0])] if abs(dv) > 0.049 else []
                if ni_kind == "common" and 0.049 < abs(rest) <= 3:
                    pre.append(("Net income attributable to noncontrolling interests (the walk starts from the shareholders' share)", rest, first[0])); rest = 0
                if abs(rest) <= 0.15: items = pre + items; start = mv; ok = True
            cands.append({**base(per, basis, first[0], i, len(cols)), "metric": key, "start": start, "end": end, "items": items,
                          "start_label": FOOT.sub(" ", first[1]).strip(), "end_label": FOOT.sub(" ", last[1]).strip(), "start_metric": start_metric,
                          "model_start": mv, "start_matches_model": ok if mv is not None else None})
    # a release can carry another quarter's table (AVNT's Q4 release reprints Q1 for the guidance comparison): a
    # three-month table whose month is not the document's usual one is not this quarter's
    M3 = re.compile(r"three\s*months\s*ended\s*([A-Za-z]+)", re.I)
    months = [m.lower() for h, r, _ in tables(text) if r for m in M3.findall(h)]
    usual = max(set(months), key=months.count) if months else None
    for head, rows, tline in tables(text):
        if not rows: continue
        if usual and any(m.lower() != usual for m in M3.findall(head)): continue
        eps_table = bool(re.search(r"\|\s*EPS(\s*\(\d\))?\s*\|", head)) and "pro forma" not in head.lower()
        n = max(len(v) for _, _, v in rows)
        if eps_table:
            if n % 2: continue
            cols = columns(head, n // 2, P)
            end_i = next((k for k, r in enumerate(rows) if low(r[1]).startswith("adjusted net income")), None)
            start_i = next((k for k, r in enumerate(rows) if NI_START.match(low(r[1]))), None)
            if cols is None or end_i is None or start_i is None or start_i >= end_i: continue
            blk = [r for r in rows[start_i:end_i + 1] if len(r[2]) == n]
            if len(blk) < 2 or blk[-1] is not rows[end_i]: continue
            bridge("non-gaap net income", "net income", blk, cols, pick=lambda v: v[0::2], ni_kind="common")
            ln, lab, v = rows[end_i]
            for i, (per, basis) in enumerate(cols):
                if per is None: continue
                cands.append({**base(per, basis, ln, i, len(cols)), "metric": "reported non-gaap eps", "label": FOOT.sub(" ", lab).strip() + " (EPS column)", "value": v[1::2][i]})
            continue
        cols = columns(head, n, P)
        if cols is None: continue
        cur = None
        for k, (ln, lab, v) in enumerate(rows):
            l = low(lab)
            if len(v) != n:
                if cur and not v: continue
                if len(v) != n: continue
            if SUFFIX.search(l) and l.startswith("gross margin"): cur = ("non-gaap gross profit", "gross profit", [(ln, lab, v)]); continue
            if SUFFIX.search(l) and l.startswith("operating income"): cur = ("non-gaap operating income", "operating income", [(ln, lab, v)]); continue
            if (SUFFIX.search(l) and NI_START.match(l) and "percent" not in l) or (l in ("net income", "net income (loss)", "net (loss) income") and "ebitda" in head.lower() + " ".join(low(r[1]) for r in rows)
                                                                                  and any(low(r[1]).startswith("adjusted ebitda") for r in rows[k:])
                                                                                  and not any(SUFFIX.search(low(r[1])) for r in rows)):
                cur = ("adjusted ebitda", "net income", [(ln, lab, v)]); continue
            if cur is None: continue
            cur[2].append((ln, lab, v))
            done = (cur[0] == "non-gaap gross profit" and re.match(r"^(adjusted gross margin|gross margin,? before special items)$", l)) or \
                   (cur[0] == "non-gaap operating income" and re.match(r"^(adjusted operating income|operating income adjusted|operating income,? before special items)$", l)) or \
                   (cur[0] == "adjusted ebitda" and re.match(r"^adjusted ebitda$", l))
            if done:
                bridge(cur[0], cur[1], cur[2], cols, ni_kind="total" if cur[0] == "adjusted ebitda" else None); cur = None
        # the diluted count the company divides adjusted EPS by, printed under the special-items summary
        for k, (ln, lab, v) in enumerate(rows):
            if low(lab) == "diluted" and len(v) == n and tline <= ln:
                L = text.split("\n")
                prev = next((L[j] for j in range(ln - 2, max(ln - 5, 0), -1) if L[j].lstrip().startswith("|")), "")
                if re.search(r"shares used to compute adjusted earnings per share", prev, re.I):
                    for i, (per, basis) in enumerate(cols):
                        if per is None: continue
                        cands.append({**base(per, basis, ln, i, len(cols)), "metric": "non-gaap diluted shares", "value": v[i],
                                      "label": "Diluted (weighted average shares used to compute adjusted earnings per share)"})
    return cands, unresolved
