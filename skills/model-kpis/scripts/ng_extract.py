"""Step 1 - find every non-GAAP reconciliation in the company's source folder and turn it into candidates.

usage: python3 ng_extract.py --src "<TICKER>/<source folder>" --model <model.xlsx> --work <work_dir>

- Walks the WHOLE source folder (its name varies). Uses .md files; lists PDFs that have no .md twin.
- Every file is grepped for 'non-gaap' / 'adjusted'; files with hits are parsed for reconciliation blocks:
    a row 'GAAP <metric>' ... adjustment rows ... 'Non-GAAP <metric>' / 'Adjusted <metric>' (or 'Adjusted EBITDA' after 'GAAP net income')
  plus non-GAAP share counts and the convertible-note if-converted add-back.
- Each block column is assigned to a period by matching its GAAP starting value to the model's GAAP row
  (quarter, full year), so we never rely on column order alone.
Writes <work>/sources.json, <work>/candidates.json, <work>/inventory.md"""
import argparse, json, os, re, glob
import openpyxl
from mdtable import table_rows, page_of, restatement_bridges, row_vals
from ng_caption import caption_candidates
from ng_stage import stage_candidates, stage_eps_inputs
from xlmodel import mod_sheet, PeriodMap, Evaluator, find_row, norm

FOOT = re.compile(r"\s*(\(\d+\)|\*+|\(\d+\)\s*\(\d+\)|\([a-z]\))\s*")   # VVV from 2023: lettered marks, 'Adjusted EBITDA ... (b) (c)'; a word '(income)' stays


def clean(lab): return FOOT.sub(" ", lab).replace("’", "'").strip()


def metric_of(text):
    t = norm(clean(text))
    gaap = bool(re.match(r"(gaap|u\.s\. gaap) ", t))
    t = re.sub(r"^((gaap|u\.s\. gaap|reported|as reported|non-gaap|adjusted)\s+)+", "", t)   # JKHY: 'Non-GAAP Adjusted Operating Income', both words
    t = re.sub(r"^consolidated (?=net (income|loss|\())", "", t)   # CHTR: 'Consolidated net income' is net income before noncontrolling interests
    t = t.replace("income (loss)", "income").replace("net loss", "net income").replace("operating loss", "operating income").replace("loss from operations", "income from operations") \
         .replace("(loss)", "").replace("gross margin", "gross profit")
    t = re.sub(r"\s+", " ", t).strip()
    # VVV from 2023: the walk starts from continuing operations (the whole label, not '... per share' / '... before income
    # taxes'). Not THC's 'Net loss from continuing operations, net of tax': that is the shareholders' share, after minorities.
    # GPC 2020: 'GAAP net income from continuing operations' too, only with the GAAP tag (THC's plain row is not a walk start)
    return re.sub(r"^(net )?income from continuing operations$" if gaap else r"^income from continuing operations$", "net income", t)


DOC_TYPES = [("call", r"\bcalls?\b|transcript"), ("release", r"release|press|earnings"), ("deck", r"deck|presentation|slides"),
             ("event", r"event|conference|investor day"), ("10-K", r"10-k"), ("10-Q", r"10-q")]


# /collect-documents's category folders (the Markdown sits in <Category>/_md/)
CATEGORY_TYPES = {"press releases": "release", "investor decks": "deck", "investor events": "event", "earnings calls": "call",
                  "10-ks": "10-K", "10-qs": "10-Q", "segment recasts": "recast",
                  "sellside research": "sellside"}


def classify_doc(path):
    parts = [x.lower() for x in os.path.normpath(path).split(os.sep)]
    for x in reversed(parts[:-1]):
        if x in CATEGORY_TYPES: return CATEGORY_TYPES[x]
    p = path.lower()
    for where in (os.path.basename(p), os.path.dirname(p)):           # file name first: 'Earnings Calls/x call.md' is a call
        for t, pat in DOC_TYPES:
            if re.search(pat, where): return t
    return "other"


def period_of(path):
    b = os.path.basename(path)
    m = re.search(r"\b20(\d\d) Q([1-4])\b", b)          # /collect-documents: "2024 Q3 DXCM release", "DXCM 2024 Q3 10-Q"
    if m: return f"Q{m.group(2)} {m.group(1)}"
    m = re.search(r"\bQ([1-4]) ?(\d{2})(?![\d-])", b) or re.search(r"\b([1-4])Q ?(\d{2})\b", b)   # older "Q3 24 ..."
    if m: return f"Q{m.group(1)} {m.group(2)}"
    m = re.search(r"\b(20\d\d) 10-K\b", b)
    if m: return f"FY {int(m.group(1)) % 100:02d}"
    return None


def discover(src):
    md = sorted(glob.glob(os.path.join(src, "**", "*.md"), recursive=True))
    stems = {os.path.splitext(os.path.basename(p))[0] for p in md}
    pdf_only = [p for p in glob.glob(os.path.join(src, "**", "*.pdf"), recursive=True) if os.path.splitext(os.path.basename(p))[0] not in stems]
    out = []
    for p in md:
        if os.path.basename(p).startswith("_"): continue
        t = open(p, encoding="utf-8", errors="ignore").read()
        hits = len(re.findall(r"non-gaap|adjusted ebitda|adjusted (operating|net|gross|eps|diluted)", t, re.I))
        out.append({"path": p, "type": classify_doc(p), "period": period_of(p), "hits": hits, "bytes": len(t)})
    return out, pdf_only


NG_ROW = re.compile(r"^\|(\s*\|)*\s*[^|]*\b(non-gaap|adjusted)\b[^|]*\|.*\d", re.I)   # a table row labelled non-GAAP / adjusted, with a number


def not_read(srcs, cands):
    """releases that print a non-GAAP / adjusted figure in a table but gave no candidate: a reconciliation in a layout
    no reader knows (STE: metrics across the columns, a row of years beneath). The run must say so; 'candidates: 0'
    alone reads as 'the company publishes none'."""
    read = {c["source"] for c in cands}
    return [s["path"] for s in srcs if s["type"] == "release" and s["hits"] and s["path"] not in read
            and any(NG_ROW.match(l) for l in open(s["path"], encoding="utf-8", errors="ignore").read().split("\n"))]


EXTRAS = ("non-gaap diluted shares", "if-converted add-back", "reported non-gaap eps")
PER_SHARE = re.compile(r"per (diluted |basic )?(common |ordinary )?share|\beps\b")
UNITS = re.compile(r"\bin (thousands|millions|billions)\b", re.I)


def _scales(head):
    """(dollar scale, share scale) to $ millions / millions of shares, as /model-historicals reads a statement's units
    ('dollars in millions ...; shares in thousands': the shares phrase is removed before the dollar unit is read)"""
    dollars = re.sub(r"shares in (thousands|millions)", "", head)
    scale = 0.001 if "in thousands" in dollars else (1000.0 if "in billions" in dollars else 1.0)
    shares = 0.001 if "shares in thousands" in head else (1.0 if "shares in millions" in head else scale)
    if not re.search(r"shares in (thousands|millions)", head) and re.search(r"except (number of )?shares?\b(?! (are|which))", head) and scale != 1.0:
        shares = 1e-6                                  # NOW to 2019: '(in thousands, except share and per share data)' = share counts in units
    return scale, shares


def scale_rows(rows, text):
    """Tables printed under '(in thousands ...' go to $ millions like the model: each table takes the nearest units
    statement above it (outside a table). Per-share rows are never scaled; share rows take the share unit, and so do
    bare 'Basic' / 'Diluted' rows under a shares heading. -> (rows, {line: scale used})"""
    L = text.split("\n"); unit, top, units_at, table_of, t0 = (1.0, 1.0), 0, {}, {}, 0
    for i, line in enumerate(L):
        if not line.lstrip().startswith("|"):
            if UNITS.search(line): unit = _scales(line.lower())
            continue
        if i == 0 or not L[i - 1].lstrip().startswith("|"): top, t0 = unit, i   # a table starts: it keeps the unit above it
        ucell = next((c for c in line.split("|") if UNITS.search(c)), None) if i - t0 <= 6 else None
        if ucell and not re.search(r"\d", re.sub(r"\(\d\)", "", ucell)):   # SNDR: the cell beside it holds 'Three Months Ended June 30,' or the years
            unit = top = _scales(ucell.lower())      # NOW 2016-18: the units line is one of the table's own title rows
        units_at[i + 1], table_of[i + 1] = top, t0
    out, used, hd, tbl = [], {}, None, None
    for ln, lab, v in rows:
        scale, shares = units_at.get(ln, (1.0, 1.0))
        if table_of.get(ln) != tbl: hd, tbl = None, table_of.get(ln)          # a heading only reaches the rows of its own table
        low = norm(clean(lab))
        if UNITS.search(low) and not v: pass                               # SNDR: the units note '(in thousands, except per share amounts)' is no heading
        elif not v or low.endswith(":") and all(x == 0 for x in v):        # a heading: 'Weighted average shares outstanding:'
            hd = 1.0 if PER_SHARE.search(low) and "shares" not in low else (shares if re.search(r"shares|weighted.average", low) else None)
        f = 1.0 if PER_SHARE.search(low) and "shares" not in low else (shares if "shares" in low else hd if hd is not None else scale)
        used[ln] = f
        out.append((ln, lab, v if f == 1.0 else [round(x * f, 6) for x in v]))
    return out, used


NCI = re.compile(r"non-?controlling|minority")
PLAIN_GAAP = ("net income", "operating income", "income from operations", "gross profit")
EBITDA_LONG = "earnings before interest, taxes, depreciation and amortization (ebitda)"
GUIDE = re.compile(r"\b(guidance|outlook|forecast(ed)?|projected|next quarter)\b", re.I)
RANGE = re.compile(r"\|\s*\(?\$?\(?\d+\.\d+\)?\s*(-|–|—|to)\s*\(?\$?\(?\d+\.\d+\)?\s*\|")
# FMC: the basis is a tag at the end of the label ('Net income (loss) (GAAP)' ... 'Adjusted EBITDA (Non-GAAP)'), EBITDA is
# spelled out ('Adjusted earnings ..., before interest, income taxes, depreciation and amortization, ...') and adjusted
# net income is 'Adjusted after-tax earnings ...'
TAG = re.compile(r"\s*(?:\(|on (?:a )?)(non-gaap|gaap)(?:\)| basis)$")   # COHR: also the phrase 'Operating income on GAAP basis' ... 'on non-GAAP basis'
MONTH_DATE = re.compile(r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?\s*(\d{1,2})\s*,?\s*((?:19|20)\d\d)?(?!\d)", re.I)


def dated_roles(lines, first_line, P, n):
    """COHR: the table's own dated header ('Jun 30,2026 | Mar 31,2026 | Jun 30,2025 | Jun 30,2026 | Jun 30,2025', the
    years on the same cells or the row below) says the second column is the PRIOR quarter, not the year-ago one. ->
    [(period, basis, vintage)] per value column, placed by its date: the leading run of distinct dates are three-month
    columns (P, then quarters back by the months between), the columns after the first repeated date are the full
    years in a Q4 document and year to date otherwise. None when the header cannot be read for all n columns, or when
    the usual order (this period, the year-ago period) holds"""
    if not P or P.startswith("FY") or n < 3: return None
    top = first_line - 1
    while top > 0 and lines[top - 1].lstrip().startswith("|"): top -= 1
    dates = None
    for j in range(first_line - 2, top - 1, -1):
        ms = MONTH_DATE.findall(lines[j])
        if len(ms) != n: continue
        ys = [y for _, _, y in ms]
        if not all(ys): ys = re.findall(r"\b((?:19|20)\d\d)\b", lines[j + 1]) if j + 1 < first_line - 1 else []
        if len(ys) != n: return None
        mon = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
        dates = [int(y) * 12 + mon.index(m.lower()[:3]) for (m, _, _), y in zip(ms, ys)]; break
    if not dates or dates[1] == dates[0] - 12: return None
    k = next((j for j in range(1, n) if dates[j] in dates[:j]), n)
    t0 = int(P[3:]) * 4 + int(P[1]) - 1; out = []
    for j, d in enumerate(dates):
        back = dates[0] - d
        if back < 0 or back % 3: return None
        if j < k: t = t0 - back // 3; out.append((f"Q{t % 4 + 1} {t // 4:02d}", "3M", "current" if j == 0 else "comparative"))
        elif P.startswith("Q4") and back % 12 == 0: out.append((f"FY {int(P[3:]) - back // 12:02d}", "FY", "current" if back == 0 else "comparative"))
        elif P.startswith("Q4"): return None
        else: t = t0 - back // 3; out.append((f"Q{t % 4 + 1} {t // 4:02d}", "YTD", "current" if back == 0 else "comparative"))
    return out
EBITDA_WORDS = re.compile(r"before interest, (income )?taxes,? depreciation and amortization")
PCT_CELL = re.compile(r"\|\s*%\)?\s*(?=\||$)")


def growth_row(line):
    """a highlights row: results beside two or more growth-rate columns (VVV: '| 0.45 | 0.46 | 0.43 | (2 %) | 5 % |').
    One percent column is a row's own year-on-year change (USFD, SCL) and the row is still the period's"""
    return len(PCT_CELL.findall(line)) >= 2


RANGE_CELLS = re.compile(r"\|\s*\$?\d+\.\d+\s*\|(\s*\|)?\s*(-|–|—|to)\s*\|(\s*\|)?\s*\$?\d+\.\d+")   # VVV: '| $2.06 | — | $2.18 |', the two ends in separate cells


def start_metric_of(label):
    """the GAAP metric a walk starts from, as the model names it: USFD's 'Net income (GAAP)' and 'Net income and Net
    income margin (GAAP)' are the model's net income (the basis tag and the margin shown beside it are not part of it)"""
    l = norm(clean(label)); m = metric_of(TAG.sub("", l))
    if TAG.search(l): m = re.sub(r"^net earnings\b", "net income", m)      # COHR: 'Net earnings attributable to X on GAAP basis'
    m = re.sub(r",? as reported$", "", m)                                  # TILE: 'Net Income (Loss) as Reported (GAAP)'
    return re.sub(r"^(.+?) and \1 margin$", r"\1", m)


def trailing_only(above):
    """the lines above a walk's first row say it is a trailing-twelve-month / net-debt table, not a period's bridge
    (ESI). TILE: a table whose header also names a quarter ('Second Quarter 2023 | ... | Last Twelve Months (LTM)') is
    the quarter's bridge with an LTM column beside it"""
    if not any(re.search(r"trailing twelve months|\bLTM\b|net debt to adjusted ebitda", l, re.I) for l in above): return False
    return not any(l.lstrip().startswith("|") and re.search(r"\bquarter\b|\b(three|3) months\b|\b1[2-4] weeks\b", l, re.I) for l in above)


def guidance_lines(text):
    """1-based line numbers of the tables that reconcile guidance, not results. CRM FY21-23: 'The following is a per
    share reconciliation of ... non-GAAP diluted earnings per share guidance for the next quarter and the full year:'
    with 'Shares used in computing diluted Non-GAAP net income per share (millions) | 1,006 | 978', the PROJECTED
    counts. A table is guidance when the sentence that introduces it (ends with ':'; past blank lines and '* * *') or
    a header cell in its first three rows ('Q3 FY23 Guidance'; a short cell, not a sentence) says so, or when it prints
    a per-share row as a range ('$0.91 - $0.92'): a reported figure is never a range. A paragraph that only mentions
    guidance does not count (AVNT: '... our forecasted results ... the Company does not provide a reconciliation ...'
    sits right above the ACTUAL reconciliation)."""
    L = text.split("\n"); out, i = set(), 0
    while i < len(L):
        if not L[i].lstrip().startswith("|"): i += 1; continue
        j = i
        while j + 1 < len(L) and L[j + 1].lstrip().startswith("|"): j += 1
        lead = next((L[k] for k in range(i - 1, -1, -1) if re.search(r"\w", L[k])), "")
        if lead.rstrip().endswith(":") and GUIDE.search(lead) or any(GUIDE.search(c) for x in L[i:min(i + 3, j + 1)] for c in x.split("|") if len(c.strip()) <= 60) \
                or any(PER_SHARE.search(x.lower()) and RANGE.search(x) for x in L[i:j + 1]):
            out.update(range(i + 1, j + 2))
        i = j + 1
    return out


def low_high_lines(text):
    """1-based line numbers of the tables whose columns are 'Low' and 'High' (THC's outlook reconciliation: no sentence
    introduces it and no header cell says outlook). A reported figure is never a range, so the whole table is guidance."""
    L = text.split("\n"); out, i = set(), 0
    while i < len(L):
        if not L[i].lstrip().startswith("|"): i += 1; continue
        j = i
        while j + 1 < len(L) and L[j + 1].lstrip().startswith("|"): j += 1
        if any({"low", "high"} <= {c.strip().lower() for c in x.split("|")} for x in L[i:min(i + 8, j + 1)]):   # UHS: the forecast table's title rows sit above its 'Low | High' header
            out.update(range(i + 1, j + 2))
        i = j + 1
    return out


def blocks(rows, guidance=(), outlook=()):
    """yield (metric, rows) for each reconciliation block, plus share rows and if-converted add-backs. `guidance`:
    the line numbers of guidance tables (guidance_lines); a share row there is not the period's share count.
    `outlook`: the lines of 'Low | High' tables (low_high_lines); a bridge does not start there"""
    out, cur = [], None
    def is_start(l, v):                 # 'GAAP net income', or a plain GAAP metric row ('Net income') with values
        return v and (re.match(r"^(gaap|u\.s\. gaap|reported|as reported) ", l) and "per share" not in l and "used for diluted" not in l
                      and "shares" not in l and "margin" not in l or l in PLAIN_GAAP or l.replace(" (loss)", "") in PLAIN_GAAP   # TEVA: 'Operating income (loss)', 'Gross profit (loss)'
                      or not re.match(r"^(non-gaap|adjusted) ", l) and metric_of(l) in ("net income", "net income attributable to common stockholders"))   # ESI to 2020: 'Net (loss) income attributable to common stockholders' 
    def adjusted_ebitda_follows(i):     # a plain EBITDA row is a subtotal when the block goes on to 'Adjusted EBITDA'
        for _, lab2, v2 in rows[i + 1:]:
            l2 = norm(clean(lab2))
            if is_start(l2, v2): return False
            if re.match(r"^(non-gaap|adjusted) ", l2) and "ebitda" in l2: return True
        return False
    def holders_ebitda_start(i, l, v):  # UHS: the EBITDA walk starts again from a plain 'Net income attributable to <the company>' row (the share main() can
        if not (v and metric_of(l).startswith("net income attributable to ") and not re.match(r"^(non-gaap|adjusted) ", l)   # bridge to the model: not the minority's, nor
                and not NCI.search(l) and "common" not in l and not PER_SHARE.search(l)): return False                       # the common holders' after preferred dividends)
        return next(("ebitda" in l2 for l2, v2 in ((norm(clean(r[1])), r[2]) for r in rows[i + 1:])
                     if v2 and (re.match(r"^(non-gaap|adjusted) ", l2) or l2 in ("ebitda", EBITDA_LONG))), False)   # HEI: the total is plain 'EBITDA'   # only when the next adjusted total is EBITDA (WEX, SCL: such a row before 'Adjusted net income' is read elsewhere)
    NUMERATOR = r"\bfor diluted\b|used for diluted"      # TEVA: 'Non-GAAP net income ... for diluted earnings per share' is dollars, a numerator
    def holders_ni_start(i, l, v):      # TEVA: plain columns, 'Net income (loss) attributable to Teva' ... 'Non-GAAP net income attributable to Teva'
        if not (v and metric_of(l).startswith("net income attributable to ") and not re.match(r"^(non-gaap|adjusted) ", l)
                and not NCI.search(l) and "common" not in l and not PER_SHARE.search(l)): return False
        for l2, v2 in ((norm(clean(r[1])), r[2]) for r in rows[i + 1:]):
            if not v2: continue
            if is_start(l2, v2): return False
            if re.match(r"^(non-gaap|adjusted) ", l2):       # the next adjusted total decides
                return metric_of(l2) == metric_of(l) and not PER_SHARE.search(l2) and not re.search(NUMERATOR, l2)   # the same holders' share (UHS: not a bare 'Adjusted net income')
        return False
    for i, (ln, lab, v) in enumerate(rows):
        l = norm(clean(lab)); tag = TAG.search(l); bare = TAG.sub("", l)
        nm = re.sub(r"^net earnings\b", "net income", metric_of(bare)) if tag else metric_of(bare)   # COHR: 'Net earnings ... on GAAP basis' is net income
        phrase = bool(tag) and "basis" in tag.group(0)             # COHR: under the phrase tag, gross margin and operating income start walks too
        start = is_start(l, v) or holders_ebitda_start(i, l, v) or holders_ni_start(i, l, v) or bool(v and tag and tag.group(1) == "gaap" and "per share" not in l and
                                       (nm.startswith("net income") or nm in OI_STARTS or phrase and nm == "gross profit"))   # FMC; JKHY 2022: 'Operating income (GAAP)'
        if not start and v and phrase and tag.group(1) == "gaap":   # COHR: 'Research & development on GAAP basis' opens an expense
            cur = None; continue                                    # walk, not an earnings one: the walk above it is over
        if start and ln in outlook:     # THC: the outlook table is laid out like the results table; it is not a period's bridge
            cur = None; continue
        if start:
            cur = {"start_metric": nm, "rows": [(ln, lab, v)]}; continue
        if cur is None: continue
        if l.startswith("gaap") and ("used for diluted" in l or "per share" in l):
            cur = None; continue                                    # if-converted / per-share sub-tables are handled separately
        if len(cur["rows"]) == 1 and re.match(r"(gaap|u\.s\. gaap) ", norm(clean(cur["rows"][0][1]))) and PER_SHARE.search(l) and not re.match(r"^(non-gaap|adjusted) ", l) and not (tag and tag.group(1) == "non-gaap"):
            continue                                                # GPC 2017-19: 'Diluted net income per common share' right under 'GAAP net income' is the GAAP EPS, not an adjustment (BLCO: a per-share row further down is kept; SCL's untagged highlights table is left as it was)
        cur["rows"].append((ln, lab, v))
        # USFD: 'EBITDA (Non-GAAP)' / 'EBITDA and EBITDA margin (Non-GAAP)' is a tagged subtotal on the way to 'Adjusted EBITDA (Non-GAAP)'
        plain_ebitda = l in ("ebitda", EBITDA_LONG) or bare in ("ebitda", "ebitda and ebitda margin")
        end_m = plain_ebitda and not adjusted_ebitda_follows(i) or not plain_ebitda and (re.match(r"^(non-gaap|adjusted) ", l) or (tag and tag.group(1) == "non-gaap"))
        if end_m and v and re.search(NUMERATOR, l) and PER_SHARE.search(l):   # TEVA: the statement table's numerator row ends no walk
            cur = None; continue
        if end_m and v:
            m = metric_of(bare)
            if EBITDA_WORDS.search(m): m = "ebitda"                  # FMC: EBITDA in words
            elif re.match(r"(after-tax |net )?earnings\b", m) and "before interest" not in m: m = "net income"   # FMC: 'Adjusted after-tax earnings ...'
            # THC: 'Operating income' restarts the walk, so its last leg is operating income -> Adjusted EBITDA (kept only
            # when it starts at the model's operating income: company_walk)
            if m == cur["start_metric"] or ("ebitda" in m and (cur["start_metric"].startswith("net income") or cur["start_metric"] in OI_STARTS)) \
                    or (m.startswith("net income") and cur["start_metric"].startswith("net income")):   # ESI: to common -> 'Adjusted net income'
                key = ("adjusted ebitda" if "ebitda" in m else "non-gaap " + ("net income" if m.startswith("net income") else m))
                out.append((key, cur["rows"])); cur = None
            elif "used for diluted" in l or PER_SHARE.search(l):   # VVV from 2023: a highlights table, 'Income from continuing operations | EPS | Adjusted EPS | Adjusted EBITDA', is not a walk
                cur = None
    extras = []
    last_eps = shares_at = ng_hd = -99
    above = None                        # BURL: the count printed just above the adjusted EPS line, used only when none follows it
    def flush():                        # one count per EPS line: a count taken below it (SFM) wins
        nonlocal above
        if above and shares_at < last_eps: extras.append(("non-gaap diluted shares", [above]))
        above = None
    for i, (ln, lab, v) in enumerate(rows):
        l = norm(clean(lab))
        t2 = TAG.search(l)                         # COHR: the heading 'Net earnings on non-GAAP basis', then 'Diluted Earnings Per Share'
        if t2 and not v: ng_hd = i if t2.group(1) == "non-gaap" and re.match(r"net (earnings|income)", l) else -99
        if v and 0 < i - ng_hd <= 3 and re.match(r"diluted (earnings|income|loss|\(loss\)| )+per (common )?share", l):
            extras.append(("reported non-gaap eps", [(ln, lab, v)])); last_eps = i
        sv = v if ln not in guidance else None     # CRM FY21-23: the guidance table's projected share count
        if above and i - last_eps > 3: flush()
        # older layout (DXCM 2015-18): a 'Shares used to compute ... per share' heading, then 'Basic' / 'Diluted'
        # rows, right below the non-GAAP EPS line
        if l == "diluted" and sv and i - last_eps <= 3 and any("shares used" in norm(rows[k][1]) for k in (i - 1, i - 2) if k >= 0):
            head = next(rows[k][1] for k in (i - 1, i - 2) if "shares used" in norm(rows[k][1]))
            extras.append(("non-gaap diluted shares", [(ln, f"Diluted ({clean(head).rstrip(':')})", v)])); shares_at = i
        if sv and ("shares" in l) and ("non-gaap" in l or l.startswith("adjusted common shares")) and "reconciliation" not in l:   # ESI: 'Adjusted common shares outstanding' 
            extras.append(("non-gaap diluted shares", [(ln, lab, v)])); shares_at = i
        # SFM: 'Diluted weighted average shares outstanding' right under 'Adjusted diluted earnings per share'
        elif sv and re.search(r"\bdilut(ed|ion)\b", l) and "shares" in l and "per share" not in l and not l.startswith(("gaap", "u.s. gaap")) and 0 < i - last_eps <= 3 and shares_at < last_eps:   # GPC: '... - assuming dilution'
            extras.append(("non-gaap diluted shares", [(ln, lab, v)])); shares_at = i
        # NOW from 2024: 'Weighted-average shares used to compute net income per share - diluted' (GAAP = non-GAAP count) under the non-GAAP EPS line
        elif sv and re.match(r"weighted.average shares used to compute .*per share - diluted", l) and 0 < i - last_eps <= 3 and shares_at < last_eps:
            extras.append(("non-gaap diluted shares", [(ln, lab, v)])); shares_at = i
        # FMC: 'Average number of shares outstanding used in diluted adjusted ... per share computations' under the adjusted EPS line
        elif sv and "shares" in l and "diluted adjusted" in l and 0 < i - last_eps <= 3 and shares_at < last_eps:
            extras.append(("non-gaap diluted shares", [(ln, lab, v)])); shares_at = i
        if v and l.startswith("non-gaap net income used for diluted") and i and "convertible" in norm(rows[i - 1][1]):
            extras.append(("if-converted add-back", [rows[i - 1]]))
        if v and re.match(r"non-gaap (diluted )?net (income|loss).*per (diluted |basic )?share|non-gaap diluted net income.*per share"
                          r"|adjusted (diluted earnings per share|diluted eps|earnings per diluted share|earnings per share( from continuing operations)?$|eps$)"
                          r"|diluted adjusted .*earnings.* per share"
                          r"|continuing operations adjusted (diluted )?earnings per share$"
                          r"|non-gaap diluted eps\b|non-gaap earnings per share\b"
                          r"|adjusted diluted net (income|earnings) per (common )?share$", l) \
                and not re.search(r"\bfor diluted\b|used for diluted", l) \
                and not (re.search(r"\bbasic\b", l) and "diluted" not in l):     # NOW prints '... per share - basic' above '- diluted'
            flush(); extras.append(("reported non-gaap eps", [(ln, lab, v)]))
            # BURL: 'Diluted weighted average shares outstanding (f)' one row above 'Adjusted Earnings per Share'
            above = next((rows[k] for k in (i - 1, i - 2) if k > max(shares_at, last_eps, -1) and rows[k][2] and rows[k][0] not in guidance
                          and "diluted" in (u := norm(clean(rows[k][1]))) and "shares" in u and "per share" not in u and not u.startswith(("gaap", "u.s. gaap"))), None)
            last_eps = i
    flush()
    return out + extras


# ---------------------------------------------------------------- "wide" reconciliations (Medtronic)
# One table per period: the header row names the metrics across the columns (Net Sales | Cost of Products Sold |
# Gross Margin Percent | Operating Profit | ...), the rows are stages: GAAP, each adjustment, Non-GAAP. A caption row
# above says the period ("Three months ended July 28, 2023", "Fiscal year ended April 26, 2024").
WIDE_CAPTION = re.compile(r"\b(three|six|nine|twelve) months ended|fiscal year ended", re.I)
WIDE_METRICS = {"operating profit": "operating income", "net income": "net income", "net income attributable": "net income"}


def wide_cells(line):
    """'| GAAP | $ | 7,166 |  | (10 | ) | 68.4 | % |' -> (label, [(value, is_percent)]). Dashes are 0; '(10 | )' is -10."""
    cells = [c.strip().replace("\\", "") for c in line.strip().strip("|").split("|")]
    label = cells[0] if cells else ""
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
        if c in DASH_CELLS: vals.append((0.0, False)); continue
        pct = c.endswith("%"); c = c.rstrip("%")
        neg = c.startswith("(")
        num = c.strip("()").replace(",", "")
        if not re.fullmatch(r"-?\d*\.?\d+", num): continue
        v = float(num)
        if neg and c.endswith(")"): v = -v
        elif neg: v = -v; open_neg = True         # '(10' with its ')' in the next cell
        vals.append((v, pct))
    return clean(label), vals


DASH_CELLS = ("—", "-", "–", "--")


def wide_tables(text):
    """-> [{caption, basis, line, metrics, rows: [(line, label, {metric: value})], unresolved: [...]}]"""
    L = text.split("\n"); out = []
    for i, line in enumerate(L):
        if not line.lstrip().startswith("|"): continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        heads = [c for c in cells[1:] if c]
        # 'Net (Loss) Income attributable to Medtronic', 'Diluted (LPS) EPS' in loss quarters (Q3 FY18, U.S. Tax Act)
        hn = [re.sub(r"\((loss|lps)\)\s*", "", norm(clean(h))) for h in heads]
        if not (any(h == "net sales" for h in hn) and any(h.startswith("operating profit") for h in hn)): continue
        cap = next((L[k] for k in range(i - 1, max(-1, i - 5), -1) if WIDE_CAPTION.search(L[k])), "")
        m = WIDE_CAPTION.search(cap)
        if not m: continue
        basis = {"three": "3M", "twelve": "FY"}.get(m.group(1).lower() if m.group(1) else "twelve", "YTD")
        pct = [("percent" in h or "rate" in h) for h in hn]
        tbl = {"caption": re.sub(r"[|\s]+", " ", cap).strip(), "basis": basis, "line": i + 1, "metrics": hn, "rows": [], "unresolved": []}
        for k in range(i + 1, len(L)):
            if not L[k].lstrip().startswith("|") or WIDE_CAPTION.search(L[k]) or "net sales" in L[k].lower(): break
            lab, vals = wide_cells(L[k])
            if not vals or set(L[k]) <= set("|- "): continue
            # adjustment rows may leave the margin-% columns (and sometimes the tax-rate column) empty
            fits = [hn, [h for h in hn if "percent" not in h], [h for h, p in zip(hn, pct) if not p]]
            cols = next((f for f in fits if len(f) == len(vals)), None)
            if cols: row = dict(zip(cols, (v for v, _ in vals)))
            else:
                tbl["unresolved"].append((k + 1, lab, len(vals), len(hn))); continue
            tbl["rows"].append((k + 1, lab, row))
        out.append(tbl)
    return out


def drop_subtotals(start, items):
    """printed subtotals inside a walk are not adjustments: a row equal to the running total (start + items so far) or to
    the items since the last subtotal (at least one) is dropped. Used only when the rows as printed do not add up."""
    out, run, since, sub = [], start, [], None
    whole = all(float(v).is_integer() for v in [start] + [it[1] for it in items])
    for it in items:
        x = it[1]
        if since and sub is not None and abs(x - sub - sum(since)) <= 0.15:   # VVV from 2023: 'Total adjustments, after tax' = 'Total adjustments, pre-tax' + the tax line after it
            since = []; sub = x; continue
        # a subtotal of the lines since the last one. After a lone line it must repeat it exactly (SFM: 'Total special
        # items' under one special item); ESI Q4 21: 6.5 after a lone 6.4 is another item, not a subtotal
        if since and (abs(x - run) <= 0.15 or abs(x - sum(since)) <= (0.15 if len(since) >= 2 else 0.005)):
            since = []; sub = x; continue
        # TEVA: a row NAMED as a subtotal ('EBITDA') in a whole-million table sits a unit or two off its lines' own sum
        if len(since) >= 2 and whole and re.fullmatch(r"ebitda|ebit|(sub)?total\b.*", norm(clean(it[0]))) and abs(x - run) <= 3:
            since = []; sub = x; continue
        out.append(it); run += x; since.append(x)
    return out


OI_STARTS = ("operating income", "income from operations")


def company_walk(key, start_metric, start, model_start):
    """a walk from operating income to Adjusted EBITDA is the company's bridge only when it starts at the model's own
    operating income for the period. SCL and VVV print the same walk per segment, and a restated comparative starts
    elsewhere: those are not candidates at all (they would mark the period's real figures as restated)."""
    if key != "adjusted ebitda" or start_metric not in OI_STARTS: return True
    return model_start is not None and abs(model_start - start) < (3 if float(start).is_integer() else 0.15)


def with_aliases(gaap, label_of):
    """the model's GAAP rows by the other names a reconciliation starts from: STX's 'GAAP Income From Operations' is the
    model's operating income, so its columns can be checked against the model like any other bridge. Only when the row
    found is the model's own 'Operating Income' line (label_of: row -> its label); a hand-built model may have another
    row that merely starts with those words (NOW: 'Operating income after stock pay')."""
    out = dict(gaap)
    r = out.get("operating income")
    if r is not None and re.sub(r"[^a-z ]", "", str(label_of.get(r, "")).lower()).strip() == "operating income":
        out.setdefault("income from operations", r)
    return out


def less_walk(start, items):
    """THC: 'Net income ... Less: <lines> ... Adjusted EBITDA' lists the amounts taken OUT, each in its income-statement
    sign (interest expense (203), a gain 10), so the total is start - lines, and a row equal to where the walk stands
    ('Net income', 'Operating income') is a running subtotal. Each line comes back with its sign reversed, as the
    add-back the model's bridge sums. Used only when the rows as printed do not add up."""
    out, run = [], start
    for lab, x, ln in items:
        if out and abs(x - run) <= 0.15: continue
        out.append((lab, -x, ln)); run -= x
    return out


def is_less_walk(start, items, end):
    """the rows tie as start - lines, exactly, over at least two lines (one line landing near the total is a coincidence)"""
    w = less_walk(start, items)
    return len(w) >= 2 and abs(start + sum(x for _, x, _ in w) - end) <= 0.05


def from_continuing(label, start, mv, dv, line, tol):
    """-> (start, [items to put first]). A walk that starts from income from continuing operations, in a model whose
    net income includes discontinued operations: start from the model's net income (mv) and take the model's
    discontinued-operations row (dv) out first, when mv - dv equals the printed start within tol. Otherwise (start, [])."""
    if "continuing operations" in label.lower() and mv is not None and dv and abs(mv - start) > tol and abs(mv - dv - start) <= tol:
        return mv, [("Discontinued operations, net of tax (the walk starts from continuing operations)", -dv, line)]
    return start, []


def rounding_item(start, items, end, values):
    """Tables in whole millions don't foot exactly: each line is rounded on its own. A gap of up to 3 units goes on its
    own line (as /model-historicals does), so the bridge equals the reported total."""
    whole = all(float(v).is_integer() for v in values)
    d = round(end - (start + sum(x for _, x, _ in items)), 6)
    if whole and 0.15 < abs(d) <= 3:
        return [("Rounding (each line is rounded to whole millions)", d, 0)]
    if not whole and 0.05 < abs(d) <= 0.3 + 1e-9:     # PODD: one-decimal tables miss their own total by $0.1-0.2M ("columns may not add due to rounding")
        return [("Rounding (each line is rounded to one decimal)", d, 0)]
    return []


def wide_candidates(text, s, P, rev_of):
    """Turn each wide table into the same candidates the row-wise reader makes. The period of a table is found by
    matching its GAAP net sales to the model's revenue (current or prior-year column), never by position."""
    cands, unresolved = [], []
    yy = int(P[3:])
    for t in wide_tables(text):
        if t["basis"] == "YTD": continue
        rows = t["rows"]
        g = next((r for r in rows if norm(r[1]) == "gaap"), None)
        n = next((r for r in rows if norm(r[1]) == "non-gaap"), None)
        unresolved += [(s["path"], "wide table", t["caption"], f"md line {ln}: '{lab}' has {k} values for {h} columns") for ln, lab, k, h in t["unresolved"]]
        if not g or not n or "net sales" not in g[2]:
            continue
        adj = [r for r in rows if g[0] < r[0] < n[0] and abs(r[2].get("net sales", 0.0) - g[2]["net sales"]) > 0.5]
        if t["basis"] == "3M": opts = [(P, "current"), (f"{P[:2]} {yy - 1:02d}", "comparative")]
        else: opts = [(f"FY {yy:02d}", "current"), (f"FY {yy - 1:02d}", "comparative")]
        tol = 3 if float(g[2]["net sales"]).is_integer() else 0.5
        fit = sorted((abs(rev_of(p) - g[2]["net sales"]), p, v) for p, v in opts if rev_of(p) is not None)
        per = next(((p, v) for d, p, v in fit if d <= tol), None)        # closest: Q4 FY18 and Q4 FY19 were $2M apart
        if not per and (all(rev_of(p) is None for p, _ in opts) or rev_of(opts[-1][0]) is None):
            continue                                       # a period before the model starts (e.g. FY16 comparatives)
        if not per:
            unresolved.append((s["path"], "wide table", t["caption"], f"GAAP net sales {g[2]['net sales']} matches no model revenue in {[p for p, _ in opts]}"))
            continue
        per, vint = per
        base = {"period": per, "basis": t["basis"], "vintage": vint, "source": s["path"], "type": s["type"], "line": g[0],
                "page": page_of(text, g[0]), "col": 0, "ncols": 1, "table": t["caption"]}
        cogs = next((h for h in g[2] if h.startswith("cost of")), None)
        if cogs:                       # gross profit = net sales - cost; a cost adjustment of (16) raises gross profit by 16
            st, en = g[2]["net sales"] - g[2][cogs], n[2].get("net sales", g[2]["net sales"]) - n[2][cogs]
            items = [(clean(lab), v.get("net sales", 0.0) - v.get(cogs, 0.0), ln) for ln, lab, v in adj
                     if v.get(cogs) or v.get("net sales")]
            cands.append({**base, "metric": "non-gaap gross profit", "start": st, "end": en, "items": items,
                          "start_label": "GAAP Net Sales - Cost of Products Sold", "end_label": "Non-GAAP Net Sales - Cost of Products Sold",
                          "start_metric": "gross profit"})
        for h in g[2]:
            if "percent" in h or "rate" in h: continue             # margin / tax-rate columns, not amounts
            key = next((m for p, m in WIDE_METRICS.items() if h == p or h.startswith(p + " ")), None)
            if not key or h not in n[2]: continue
            items = [(clean(lab), v.get(h, 0.0), ln) for ln, lab, v in adj if v.get(h)]
            cands.append({**base, "metric": "non-gaap " + key, "start": g[2][h], "end": n[2][h], "items": items,
                          "start_label": f"GAAP {h}", "end_label": f"Non-GAAP {h}", "start_metric": key})
        eps = next((h for h in n[2] if "eps" in h), None)
        if eps:
            cands.append({**base, "metric": "reported non-gaap eps", "line": n[0], "label": f"Non-GAAP {eps}", "value": n[2][eps]})
    return cands, unresolved


def wide_shares(text, s, P):
    """Medtronic prints no non-GAAP share count: its non-GAAP EPS divides by the GAAP diluted weighted-average count from
    the income statement in the same release. Columns are [quarter, prior-year quarter, (year-to-date | full year) x2]."""
    yy = int(P[3:]); out = []
    # In a GAAP loss quarter the GAAP diluted count equals basic; the footnote then states the count non-GAAP EPS used
    # (Q3 FY18: "Non-GAAP diluted EPS ... calculated using diluted weighted average shares of 1,364.5 million").
    fn = None
    rows = {norm(clean(lab)): v for _, lab, v in table_rows(text) if v}
    basic = next((v for k, v in rows.items() if k.startswith("basic weighted average shares")), None)
    dil = next((v for k, v in rows.items() if k.startswith("diluted weighted average shares")), None)
    loss_quarter = bool(basic and dil and basic[0] == dil[0])   # only then is the footnote about this quarter
    for i, line in enumerate(text.split("\n") if loss_quarter else []):
        m = re.search(r"non-gaap diluted eps[^|]{0,200}?weighted average shares of ([\d,]+\.?\d*) million", line, re.I)
        if m:
            fn = (i + 1, float(m.group(1).replace(",", "")))
            out.append({"metric": "non-gaap diluted shares", "period": P, "basis": "3M", "vintage": "current", "source": s["path"],
                        "type": s["type"], "line": fn[0], "page": page_of(text, fn[0]), "value": fn[1], "col": 0, "ncols": 1,
                        "label": "Diluted shares for non-GAAP EPS (footnote: GAAP used basic shares in a loss quarter)",
                        "start_matches_model": None})
            break
    for ln, lab, v in table_rows(text):
        if not re.match(r"^diluted weighted average shares", norm(clean(lab))) or not v: continue
        roles = ([(P, "3M", "current"), (f"Q4 {yy - 1:02d}", "3M", "comparative"), (f"FY {yy:02d}", "FY", "current"), (f"FY {yy - 1:02d}", "FY", "comparative")]
                 if P.startswith("Q4") else [(P, "3M", "current"), (f"{P[:2]} {yy - 1:02d}", "3M", "comparative")])
        for i, (per, basis, vint) in enumerate(roles[:len(v)]):
            if fn and i == 0: continue                  # the footnote count above replaces the loss quarter's GAAP count
            out.append({"metric": "non-gaap diluted shares", "period": per, "basis": basis, "vintage": vint, "source": s["path"], "type": s["type"],
                        "line": ln, "page": page_of(text, ln), "label": f"{clean(lab)} (GAAP count; the company uses it for non-GAAP EPS)",
                        "value": v[i], "col": i, "ncols": len(v), "start_matches_model": None})
        break
    return out


# ---------------------------------------------------------------- "specified items" reconciliations (Abbott)
# One table per period, headed by a period token (3Q26, 12M24; 9M26 is year-to-date and skipped). The line items run
# down the rows (Gross Margin, R&D, ..., Earnings before taxes, Taxes, Net Earnings, Diluted EPS) and three columns run
# across: As Reported (GAAP) | Specified Items | As Adjusted. A separate 'Details of Specified Items' table (captioned
# with its quarter or year) splits each line's specified items by category.
SPEC_TOKEN = re.compile(r"^([1-4])Q(\d\d)$|^(\d{1,2})M(\d\d)$")
SPEC_CAPTION = re.compile(r"\b(first|second|third|fourth) quarter ended\b.*?(\d{4})|\b(?:twelve months|year) ended\b.*?(\d{4})", re.I)
QWORD = {"first": 1, "second": 2, "third": 3, "fourth": 4}


def _squash(s): return re.sub(r"[\s|]+", "", s).lower()


def spec_tables(text):
    """-> summaries [(period, basis, header line, {line label: (gaap, specified, adjusted, md line)})],
          details {period: (categories, {line label: ([category values] or [total], md line)})}"""
    L = text.split("\n"); summaries, details = [], {}
    for i, line in enumerate(L):
        if not line.lstrip().startswith("|"): continue
        toks = [c.strip() for c in line.strip().strip("|").split("|") if c.strip()]
        if len(toks) == 1 and SPEC_TOKEN.match(toks[0]):
            sub = " ".join(L[i + 1:i + 4])
            if not ("asreported" in _squash(sub) and "specifieditems" in _squash(sub) and "asadjusted" in _squash(sub)): continue
            m = SPEC_TOKEN.match(toks[0])
            if m.group(1): per, basis = f"Q{m.group(1)} {m.group(2)}", "3M"
            elif m.group(3) == "12": per, basis = f"FY {m.group(4)}", "FY"
            else: continue                                                  # 6M / 9M: year to date
            rows = {}
            for k in range(i + 1, len(L)):
                if not L[k].lstrip().startswith("|"): break
                lab, vals = wide_cells(L[k])
                nums = [v for v, pct in vals if not pct]
                if lab and len(nums) >= 3: rows.setdefault(re.sub(r" \((loss|benefit)\)", "", norm(lab)), (nums[0], nums[1], nums[2], k + 1))
            summaries.append((per, basis, i + 1, rows))
        elif "total" in _squash(line) and "specifieds" in _squash(line):
            cap = next((SPEC_CAPTION.search(L[k]) for k in range(i - 1, max(-1, i - 12), -1) if SPEC_CAPTION.search(L[k])), None)
            if not cap: continue
            per = f"Q{QWORD[cap.group(1).lower()]} {cap.group(2)[2:]}" if cap.group(1) else f"FY {cap.group(3)[2:]}"
            cats = [re.sub(r"\s*\([a-z]\)\s*$", "", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", c)).replace("- ", "-").strip()
                    for c in toks[:-1]]
            rows = {}
            for k in range(i + 1, len(L)):
                if not L[k].lstrip().startswith("|"): break
                lab, vals = wide_cells(L[k])
                if lab and vals: rows.setdefault(norm(re.sub(r"\s*\([a-z]\)\s*$", "", lab)), ([v for v, _ in vals], k + 1))
            details.setdefault(per, (cats, rows))
    return summaries, details


def _spec_row(rows, pat, avoid=None):
    return next((v for k, v in rows.items() if re.search(pat, k) and not (avoid and re.search(avoid, k))), None)


def specified_candidates(text, s, P, model_of):
    """Turn each specified-items table into the candidates the row-wise reader makes. model_of(metric, period) is
    the model's GAAP value: it decides whether the company's gross margin is the model's gross profit as printed, or
    only after adding back the intangible-amortization line the company deducts inside gross margin."""
    cands, unresolved = [], []
    summaries, details = spec_tables(text)
    yy = int(P[3:])
    for per, basis, hline, rows in summaries:
        cur = per == P or (P.startswith("Q4") and per == f"FY {yy:02d}")
        base = {"period": per, "basis": basis, "vintage": "current" if cur else "comparative", "source": s["path"], "type": s["type"],
                "page": page_of(text, hline), "col": 0, "ncols": 1, "table": f"specified items {per}"}
        det_cats, det = details.get(per, ([], {}))
        def by_category(pat, avoid=None):
            d = _spec_row(det, pat, avoid)
            if d and len(d[0]) == len(det_cats) + 1 and abs(sum(d[0][:-1]) - d[0][-1]) <= 0.5:
                return [(c, v, d[1]) for c, v in zip(det_cats, d[0][:-1]) if v], d[0][-1]
            return None, None
        amort = _spec_row(rows, r"^intangible amortization")
        gm = _spec_row(rows, r"^gross margin")
        if gm:
            g, sp, ad, ln = gm
            mv = model_of("gross profit", per)
            inside = bool(amort) and abs(amort[2]) < 0.5 and mv is not None and abs(mv - (g + amort[0])) <= 3 < abs(mv - g)
            start = g + amort[0] if inside else g
            items, tot = by_category(r"^gross margin")
            if items is not None and abs(tot - sp) <= 0.5:
                if inside: items = [x for x in items if not re.search(r"amortization", x[0], re.I)]
            else:
                items = [("Specified items", sp - (amort[0] if inside else 0), ln)]
            cands.append({**base, "metric": "non-gaap gross profit", "line": ln, "start": start, "end": ad, "items": items,
                          "start_label": "GAAP Gross Margin" + (" + Intangible Amortization (the company deducts it in gross margin)" if inside else ""),
                          "end_label": "As Adjusted Gross Margin", "start_metric": "gross profit"})
        ebt = _spec_row(rows, r"before taxes")
        tax = _spec_row(rows, r"^(taxes|tax expense) on earnings")
        ni = _spec_row(rows, r"^(net earnings|(net )?earnings from continuing operations)$")
        if ebt and tax and ni:
            items, tot = by_category(r"before taxes")
            if items is None or abs(tot - ebt[1]) > 0.5: items = [("Specified items before tax", ebt[1], ebt[3])]
            items = items + [("Tax effect of specified items", -tax[1], tax[3])]
            start = ni[0]
            # the table starts from earnings from continuing operations; the model's net income includes discontinued
            # operations. Start from the model's net income and take its discontinued-operations row out first.
            mv, dv = model_of("net income", per), model_of("discontinued operations", per)
            if mv is not None and dv and abs(mv - ni[0]) > 0.15 and abs(mv - dv - ni[0]) <= 3:
                start = mv; items = [("Discontinued operations, net of tax", -dv, ni[3])] + items
                if abs(mv - dv - ni[0]) > 0.15: items.append(("Rounding (each line is rounded to whole millions)", ni[0] - (mv - dv), ni[3]))
            if abs(start + sum(v for _, v, _ in items) - ni[2]) > 0.5:
                unresolved.append((s["path"], "non-gaap net income", per, "specified items do not add up")); continue
            cands.append({**base, "metric": "non-gaap net income", "line": ni[3], "start": start, "end": ni[2], "items": items,
                          "start_label": "As Reported (GAAP) " + next(k for k, v in rows.items() if v is ni),
                          "end_label": "As Adjusted " + next(k for k, v in rows.items() if v is ni), "start_metric": "net income"})
        eps = _spec_row(rows, r"^diluted earnings per (common )?share")
        if eps: cands.append({**base, "metric": "reported non-gaap eps", "line": eps[3], "label": "As Adjusted diluted EPS", "value": eps[2]})
    return cands, unresolved


def spec_shares(text, s, P):
    """The company prints no separate count for adjusted EPS: its release's GAAP diluted count (the line under the
    EPS summary, one column per period token in the table header) is the one adjusted EPS divides by."""
    out, toks, prev = [], [], ""
    for i, line in enumerate(text.split("\n")):
        if not line.lstrip().startswith("|"): toks = []; continue
        cells = [c.strip() for c in line.strip().strip("|").split("|") if c.strip()]
        t = [c for c in cells if SPEC_TOKEN.match(c)]
        if t: toks = t; continue
        lab, vals = wide_cells(line)
        lab, prev = (f"{prev} {lab}" if prev and vals else lab), ("" if vals else lab)   # a label split over two rows
        if not toks or not re.match(r"^average number of common shares outstanding ?plus dilutive", norm(lab)): continue
        for k, (tok, (v, _)) in enumerate(zip(toks, vals)):
            m = SPEC_TOKEN.match(tok)
            if m.group(1): per, basis = f"Q{m.group(1)} {m.group(2)}", "3M"
            elif m.group(3) == "12": per, basis = f"FY {m.group(4)}", "FY"
            else: continue
            out.append({"metric": "non-gaap diluted shares", "period": per, "basis": basis, "vintage": "current" if k == 0 else "comparative",
                        "source": s["path"], "type": s["type"], "line": i + 1, "page": page_of(text, i + 1), "value": v, "col": k, "ncols": len(toks),
                        "label": f"{lab} (GAAP diluted count; the company's adjusted EPS uses it)"})
    return out


# ---------------------------------------------------------------- interleaved "$ | EPS" reconciliations (Stepan)
# 'Net Income Reported | $ 5,004 | $ 0.22 | $ 3,350 | $ 0.15 | ...' ... 'Adjusted Net Income': every period has a dollar
# column and an EPS column, the units line is the table's own header row, and the GAAP line's qualifier comes last.
# Adjusted EBITDA is a second layout: one table per period (a caption row names it), columns are the segments and
# 'Consolidated' is the last one; the walk starts from operating income and prints EBITDA as a subtotal.
def _tables(text):
    """[(first_line, last_line)] of every markdown table, 1-based inclusive"""
    L = text.split("\n"); out = []; i = 0
    while i < len(L):
        if not L[i].lstrip().startswith("|"): i += 1; continue
        j = i
        while j + 1 < len(L) and L[j + 1].lstrip().startswith("|"): j += 1
        out.append((i + 1, j + 1)); i = j + 1
    return out


PER_DILUTED = re.compile(r"\|\s*(per\s*diluted\s*share|earnings\s*per\s*share\s*impact)(\s*\([a-z\d]\))?\s*(?=\|)", re.I)   # WEX: '$ | per diluted share' columns ('per dilutedshare' in older releases); BLCO: 'Income (Expense) | Earnings per Share Impact' (2022-23: '... Impact (b)')
PERIOD_CAPTION = re.compile(r"\b(three|six|nine|twelve) months ended|\b(quarter|year) ended", re.I)
WEEKS_CAPTION = re.compile(r"\b(13|26|39|52|53)[- ]?weeks?\s*ended", re.I)   # USFD: '13-WeeksEnded', '26-Weeks Ended'


def first_caption_word(text):
    """the first period length a caption names, months or weeks ('three' for '13 Weeks Ended'); None if none"""
    ms = sorted([(m.start(), m.group(0).lower().split()[0]) for m in PERIOD_CAPTION.finditer(text)] +
                [(m.start(), {"13": "three", "26": "six", "39": "nine"}.get(m.group(1), "twelve")) for m in WEEKS_CAPTION.finditer(text)])
    return ms[0][1] if ms else None


def caption_words(text):
    """the period lengths a table's caption names: three / six / nine / twelve / quarter / year (weeks as months)"""
    w = {m.group(0).lower().split()[0] for m in PERIOD_CAPTION.finditer(text)}
    return w | {{"13": "three", "26": "six", "39": "nine"}.get(m.group(1), "twelve") for m in WEEKS_CAPTION.finditer(text)}


def _per_split(x, y):
    """UHS: the 'Amount | Per Diluted Share' header over two rows, '| Per |' above '| Amount | Diluted Share |'"""
    return len(re.findall(r"\|\s*per\s*(?=\|)", x, re.I)) >= 2 and len(re.findall(r"\|\s*diluted\s*share\s*(?=\|)", y, re.I)) >= 2


def interleaved_tables(text):
    """tables whose header has two or more 'EPS' (or, WEX, 'per diluted share'; UHS, 'Per' above 'Diluted Share') cells -> [(first_line, last_line, dollar scale)]"""
    L = text.split("\n"); out = []
    for a, b in _tables(text):
        head = [x for x in L[a - 1:min(b, a + 3)] if len(re.findall(r"\|\s*EPS\s*(?=\|)", x)) >= 2]
        if head: out.append((a, b, 0.001 if "in thousands" in head[0].lower() else 1.0)); continue
        if any(len(PER_DILUTED.findall(x)) >= 2 for x in L[a - 1:min(b, a + 7)]):   # the exhibit's title rows can sit above the header row
            # WEX: the unit is in the table's first rows or on the nearest units line above it ('(in thousands, except per share data)')
            # (a later table of the same exhibit keeps the units stated above the first one)
            unit = next((x for x in L[a - 1:min(b, a + 7)] + L[:a - 1][::-1] if UNITS.search(x)), "")
            out.append((a, b, 0.001 if "in thousands" in unit.lower() else 1.0)); continue
        k = next((k for k in range(a, b) if _per_split(L[k - 1], L[k])), None)
        if k:                                          # UHS: the walk is the lower part of a table (an EBITDA walk in plain columns sits above it): from its header down
            unit = next((x for x in L[:k][::-1] if UNITS.search(x)), "")
            out.append((k, b, 0.001 if "in thousands" in unit.lower() else 1.0))
    return out


def _roles(P, n):
    yy = int(P[3:])
    if P.startswith("Q4"): r = [(f"Q4 {yy:02d}", "3M", "current"), (f"Q4 {yy - 1:02d}", "3M", "comparative"),
                                (f"FY {yy:02d}", "FY", "current"), (f"FY {yy - 1:02d}", "FY", "comparative")]
    else: r = [(P, "3M", "current"), (f"{P[:2]} {yy - 1:02d}", "3M", "comparative"), (P, "YTD", "current"), (f"{P[:2]} {yy - 1:02d}", "YTD", "comparative")]
    return r[:n]


def _cells(line): return [c.strip().replace("$", "").replace("\\", "").strip() for c in line.strip().strip("|").split("|")]


def _num(c):
    c = c.replace(" ", "")
    if not c or c in ("—", "-", "–"): return 0.0
    if not re.fullmatch(r"\(?-?[\d,]*\.?\d+\)?", c): return None
    v = float(c.strip("()").replace(",", "")); return -v if c.startswith("(") else v


def interleaved_candidates(text, s, P):
    """values are read by cell position against the 'Net Income Reported' row, because a blank cell (no dash) in an
    adjustment row would otherwise shift every later column"""
    cands, unresolved = [], []
    if not P or P.startswith("FY"): return cands, unresolved
    L = text.split("\n")
    for a, b, scale in interleaved_tables(text):
        pds = any(len(PER_DILUTED.findall(x)) >= 2 for x in L[a - 1:min(b, a + 7)]) or _per_split(L[a - 1], L[a])   # WEX's layout; UHS: the header on two rows
        rows = [(ln, _cells(L[ln - 1])) for ln in range(a, b + 1)]
        if pds:                                        # WEX: a negative printed over two cells, '(2,565 | )': close it in place
            rows = [(ln, [x + ")" if x.startswith("(") and not x.endswith(")") and k + 1 < len(c) and c[k + 1] == ")" else "" if x == ")" and k and c[k - 1].startswith("(") and not c[k - 1].endswith(")") else x
                          for k, x in enumerate(c)]) for ln, c in rows]
        rows = [(ln, c[0], c) for ln, c in rows if c and c[0] and not set(c[0]) <= set("-: ")]
        i0 = next((k for k, (_, lab, c) in enumerate(rows) if re.fullmatch(r"net (income|earnings)( \(loss\))? (as )?reported", norm(clean(lab))) or pds and re.sub(r" and diluted \S+ per share", "", metric_of(lab)).replace("net earnings", "net income").startswith("net income attributable to ") and not NCI.search(norm(lab)) and not norm(clean(lab)).startswith("adjusted")), None)   # WEX: 'Net loss / Net (loss) income attributable to shareholders'; UHS: '... attributable to <the company>'; BLCO: 'Net loss and Diluted loss per share attributable to ...'
        i1 = next((k for k, (_, lab, c) in enumerate(rows) if re.sub(r" and adjusted earnings( \(loss\))? per share$", "", norm(clean(lab)).replace(" (non-gaap)", "")) in ("adjusted net income", "adjusted net income (loss)", "adjusted net income attributable to shareholders") or pds and norm(clean(lab)).startswith("adjusted net income attributable to ") and not NCI.search(norm(lab))), None)   # BLCO: 'Adjusted net income (non-GAAP) and Adjusted earnings per share (non-GAAP)' (a loss quarter: '... (loss) ...')
        if i0 is None or i1 is None or i1 <= i0: continue
        slots = [j for j, c in enumerate(rows[i0][2]) if j and c and _num(c) is not None]
        n = len(slots)
        vals = lambda c: [(_num(c[j]) if j < len(c) else 0.0) for j in slots]
        if pds:                                        # WEX: an adjustment row has no '$' cells, so its numbers sit in other cells than the
            pos = vals                                 # start row's: read them in order when the row prints every column (a dash counts)
            def vals(c):
                seq = [_num(x) for x in c[1:] if x.replace(" ", "") and _num(x) is not None]
                return seq if len(seq) == n else pos(c)
        blk = [(ln, lab, vals(c)) for ln, lab, c in rows[i0:i1 + 1] if not pds or any(x.replace(" ", "") for x in c[1:])]   # UHS: 'Plus/minus after-tax adjustments:' is a heading
        if n % 2 or n < 4 or any(x is None for _, _, v in blk for x in v):
            unresolved.append((s["path"], "non-gaap net income", P, "interleaved $ / EPS columns could not be read by position")); continue
        roles = _roles(P, n // 2)
        if pds and n // 2 == 2:                        # WEX: one table per period length; its caption says which
            lead = [x for x in L[max(a - 8, 0):a - 1] if x.strip()][::-1][:4]
            cap = next((m for x in L[a - 1:rows[i0][0] - 1][::-1] + lead for m in [PERIOD_CAPTION.search(x)] if m), None)   # BLCO: nearest first, under a title 'For the Three and Nine Months Ended'
            w = cap.group(0).lower() if cap else ""; yy = int(P[3:])
            if "six" in w or "nine" in w: continue      # year to date
            if "year" in w or "twelve" in w:
                if not P.startswith("Q4"): continue
                roles = [(f"FY {yy:02d}", "FY", "current"), (f"FY {yy - 1:02d}", "FY", "comparative")]
            elif cap: roles = [(P, "3M", "current"), (f"{P[:2]} {yy - 1:02d}", "3M", "comparative")]
        for i, (per, basis, vint) in enumerate(roles):
            if basis == "YTD": continue
            if pds:                                    # WEX: the total's per-share cell is the reported adjusted EPS (never scaled)
                cands.append({"metric": "reported non-gaap eps", "period": per, "basis": basis, "vintage": vint, "source": s["path"], "type": s["type"],
                              "line": blk[-1][0], "page": page_of(text, blk[-1][0]), "label": clean(blk[-1][1]), "value": blk[-1][2][2 * i + 1],
                              "col": i, "ncols": n // 2})
            d = lambda v: round(v[2 * i] * scale, 6)
            items = [(clean(lab), d(v), ln) for ln, lab, v in blk[1:-1]]
            adds = lambda it: abs(d(blk[0][2]) + sum(x for _, x, _ in it) - d(blk[-1][2])) <= 0.15
            named = [t for t in items if not re.match(r"(sub)?total\b", norm(t[0]))]   # BLCO: a row named as a total goes first, before one that equals the running total by chance
            if pds and not adds(items) and adds(named): items = named
            elif pds and not adds(items) and adds(drop_subtotals(d(blk[0][2]), items)):
                items = drop_subtotals(d(blk[0][2]), items)   # UHS: a printed 'Subtotal adjustments' (2016: 'After-tax impact of ...') is not an adjustment
            cands.append({"metric": "non-gaap net income", "period": per, "basis": basis, "vintage": vint, "source": s["path"], "type": s["type"],
                          "line": blk[0][0], "page": page_of(text, blk[0][0]), "start": d(blk[0][2]), "end": d(blk[-1][2]), "items": items,
                          "start_label": clean(blk[0][1]), "end_label": clean(blk[-1][1]), "start_metric": "net income", "col": i, "ncols": n // 2,
                          **({"scale": scale} if scale != 1.0 else {}), **({"shareholders": True} if pds and "attributable to" in norm(blk[0][1]) else {})})
    return cands, unresolved


SEG_CAPTION = re.compile(r"\b(three|six|nine|twelve) months ended\s*[a-z]+ \d{1,2}, (20\d\d)", re.I)


def segment_ebitda_candidates(text, s, P):
    """'Operating Income ... EBITDA ... Adjusted EBITDA' with segment columns: the last value of a row is Consolidated"""
    cands = []
    if not P or P.startswith("FY"): return cands
    yy = 2000 + int(P[3:]); L = text.split("\n"); cap = cur = None
    for ln, line in enumerate(L, 1):
        if not line.lstrip().startswith("|"): cap = cur = None if not line.strip() and cur is None else cur; continue
        m = SEG_CAPTION.search(line)
        if m and not re.search(r"\d[\d,]*\.\d", line): cap = (m.group(1).lower(), int(m.group(2))); cur = None; continue
        lab, v = row_vals(line)
        if not lab or cap is None: continue
        l = norm(clean(lab))
        if l == "operating income" and len(v) >= 3: cur = [(ln, lab, v)]; continue
        if cur is None: continue
        if l == "ebitda": continue                       # the printed subtotal
        if not v: continue
        cur.append((ln, lab, v))
        if l == "adjusted ebitda":
            months, year = cap
            per = (P if months == "three" else f"FY {P[3:]}" if months == "twelve" and P.startswith("Q4") else None)
            if per and year in (yy, yy - 1):
                if year == yy - 1: per = f"{per[:2]} {(yy - 1) % 100:02d}"
                cands.append({"metric": "adjusted ebitda", "period": per, "basis": "FY" if per.startswith("FY") else "3M",
                              "vintage": "current" if year == yy else "comparative", "source": s["path"], "type": s["type"],
                              "line": cur[0][0], "page": page_of(text, cur[0][0]), "start": cur[0][2][-1], "end": v[-1],
                              "items": [(clean(a), x[-1], n) for n, a, x in cur[1:-1]], "start_label": clean(cur[0][1]) + " (Consolidated)",
                              "end_label": clean(lab) + " (Consolidated)", "start_metric": "operating income", "col": 0, "ncols": 1})
            cur = None
    return cands


def interleaved_shares(text, s, P):
    """the release's GAAP diluted count ('Shares Used to Compute Net Income Per Common Share' / Diluted): the company
    prints no separate count for adjusted EPS, and its adjusted EPS divides by this one"""
    out = []; rows = table_rows(text)
    for i, (ln, lab, v) in enumerate(rows):
        own = bool(v) and re.search(r"^weighted.average number of (common )?shares\b.* - diluted$|^(basic and )?diluted weighted.average (number of )?(common )?shares\b", norm(clean(lab)))   # UHS: 'Weighted average number of common shares and equiv. - diluted', the count on its own row; BLCO: 'Diluted weighted-average common shares' (2022-23, the counts equal: 'Basic and diluted ...')
        if "shares used to compute" not in norm(lab) and not (not v and re.search(r"weighted.average\b.*\bshares outstanding", norm(lab))) and not own: continue   # WEX: 'Weighted average common shares outstanding:'
        for ln2, lab2, v2 in ([rows[i]] if own else rows[i + 1:i + 4]):
            if (own or norm(clean(lab2)) == "diluted") and v2:
                f = 0.001 if max(v2) > 1000 else 1.0
                for k, (per, basis, vint) in enumerate(_roles(P, len(v2))):
                    if basis == "YTD": continue
                    out.append({"metric": "non-gaap diluted shares", "period": per, "basis": basis, "vintage": vint, "source": s["path"], "type": s["type"],
                                "line": ln2, "page": page_of(text, ln2), "label": "Diluted shares (GAAP diluted count; the company's adjusted EPS uses it)",
                                "value": round(v2[k] * f, 6), "col": k, "ncols": len(v2), **({"scale": f} if f != 1.0 else {})})
                return out
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True); ap.add_argument("--model", required=True); ap.add_argument("--work", required=True)
    ap.add_argument("--gaap-rows", default='{"gross profit": "^gross profit", "operating income": "^operating income", "net income": "^net income", "discontinued operations": "discontinued operations", "noncontrolling interests": "noncontrolling interests"}',
                    help="JSON: block start metric -> regex of the model's GAAP row label (income statement section)")
    a = ap.parse_args(); os.makedirs(a.work, exist_ok=True)
    srcs, pdf_only = discover(a.src)
    json.dump({"sources": srcs, "pdf_only": pdf_only}, open(os.path.join(a.work, "sources.json"), "w"), indent=1)
    wb = openpyxl.load_workbook(a.model); ws = mod_sheet(wb); ev = Evaluator(ws); pm = PeriodMap(ws)
    gaap = {}
    for m, pat in json.loads(a.gaap_rows).items():
        r = find_row(ws, pat, "INCOME STATEMENT")
        if r: gaap[m] = r
    gaap = with_aliases(gaap, {r: next((ws.cell(r, c).value for c in (1, 2) if ws.cell(r, c).value), "") for r in gaap.values()})
    def model_val(metric, key):
        r = gaap.get(metric.replace("net income", "net income")); c = pm.by_key(key)
        if not r or not c: return None
        v = ev.v(ws.cell(r, c).coordinate)
        return v if isinstance(v, (int, float)) else None
    def ytd(metric, key):
        q, yy = int(key[1]), key[3:]
        vs = [model_val(metric, f"Q{k} {yy}") for k in range(1, q + 1)]
        return sum(vs) if all(v is not None for v in vs) else None
    rev_row = find_row(ws, "^revenue", "INCOME STATEMENT")
    def rev_of(key):
        c = pm.by_key(key)
        if not rev_row or not c: return None
        v = ev.v(ws.cell(rev_row, c).coordinate)
        return v if isinstance(v, (int, float)) else None
    def from_shareholders(start, items, per, line, tol=0.15):
        """FMC: a walk that starts from the shareholders' net income ('Net income (loss) attributable to FMC stockholders
        (GAAP)'); the built bridge starts at the model's consolidated Net Income row, so the minority holders' share becomes
        the first line. -> (start, items, True tied to the model | False the model has the period and it does not tie | None)"""
        mvn, nci = model_val("net income", per), (model_val("noncontrolling interests", per) if "noncontrolling interests" in gaap else None) or 0.0
        if mvn is None: return start, items, None
        if abs(mvn + nci - start) > tol: return start, items, False   # TEVA: tol 3 for a whole-million walk (the model's Q4 is the year less three rounded quarters)
        if abs(start - mvn) > 0.049:
            items = [("Net income attributable to noncontrolling interests (the walk starts from the shareholders' share)", round(start - mvn, 6), line)] + items
        return mvn, items, True
    cands, unresolved, bridges = [], [], []
    for s in sorted(srcs, key=lambda s: (s["type"] != "release", s["path"])):
        if not s["hits"] or not s["period"] or s["type"] == "call": continue
        text = open(s["path"], encoding="utf-8", errors="ignore").read()
        P = s["period"]; yy = int(P[3:])
        fy_only_doc = False
        off_basis = set()          # (period, basis) columns of THIS document whose GAAP start differs from the model
        foreign = []               # (first line, last line) of one-column tables that belong to another period
        on_basis = set()           # ... whose net income walk starts at the model's net income: EPS and shares belong to that walk (VVV 2020-22: a segment's 'Operating income' walk in the same release is not the model's row)
        off_ni = set()             # ... raised by a net income walk itself (ESI decks: an EBITDA walk on other columns): never cleared
        br = restatement_bridges(text)
        bridges += [{"source": s["path"], "lines": [a, b], "header": h, "page": page_of(text, a)} for a, b, h in br]
        il = interleaved_tables(text)              # Stepan's '$ | EPS' tables are read by interleaved_candidates, not as plain columns
        rows_s, scale_of = scale_rows([r for r in table_rows(text) if not any(a <= r[0] <= b for a, b, _ in br + il)], text)
        cc, cu = caption_candidates(text, s, P, model_val)     # AVNT: 'X - GAAP' suffix rows, '$ | EPS' net-income walk
        if cc is not None:
            cands += cc; unresolved += cu; continue
        lh = low_high_lines(text)
        bl = blocks(rows_s, guidance_lines(text) | lh, lh)
        bl = [b for b in bl if b[0] not in EXTRAS] + [b for b in bl if b[0] in EXTRAS]     # bridges first: they tell us the column layout
        plain_eps = any(k == "reported non-gaap eps" and not growth_row(text.split("\n")[r[0][0] - 1]) for k, r in bl)
        for key, rows in bl:
            first = rows[0]; n = len(first[2])
            # candidate periods for each column position, in the order filings print them
            if P.startswith("FY"): roles = [(f"FY {yy - i:02d}", "FY", "current" if i == 0 else "comparative") for i in range(n)]
            elif P.startswith("Q4"): roles = [(f"Q4 {yy:02d}", "3M", "current"), (f"Q4 {yy - 1:02d}", "3M", "comparative"),
                                             (f"FY {yy:02d}", "FY", "current"), (f"FY {yy - 1:02d}", "FY", "comparative")]
            else: roles = [(P, "3M", "current"), (f"{P[:2]} {yy - 1:02d}", "3M", "comparative"),
                           (P, "YTD", "current"), (f"{P[:2]} {yy - 1:02d}", "YTD", "comparative")]
            lines0 = text.split("\n")
            if trailing_only(lines0[max(first[0] - 9, 0):first[0] - 1]):
                continue                                                   # ESI: the net-debt / trailing-twelve-month table is not a period's bridge
            if P[:2] in ("Q1", "Q2", "Q3"):                                # BURL from Q2 22: a Q1-Q3 document has no full-year column of its own; a table headed
                top = first[0] - 1                                         # 'Three Months Ended | Fiscal Year Ended' restates prior-period figures for the outlook:
                while top > 0 and lines0[top - 1].lstrip().startswith("|"): top -= 1   # no bridge, shares or EPS from it (header rows only, not a row label)
                if any(re.search(r"\b(?:year|twelve months) ended\b", lines0[j], re.I) for j in range(top, min(top + 4, first[0] - 1))):
                    continue
            if P.startswith("Q4") and n == 1 and key not in EXTRAS:
                mfy = model_val(metric_of(first[1]), f"FY {yy:02d}") if metric_of(first[1]) in gaap else None
                if mfy is not None and abs(mfy - first[2][0]) < 0.15 or re.search(r"twelve months|year ended", " ".join(lines0[max(first[0] - 6, 0):first[0] - 1]), re.I):
                    roles = [(f"FY {yy:02d}", "FY", "current")]            # ESI Q4 21-22: a full-year-only table
            # ESI Q4 2019-2022 releases: one year across, '| Q1 | Q2 | Q3 | Q4 | FY |' (Q1-Q3 are comparatives here)
            lines_ = text.split("\n")
            hdr = next((j for j in range(first[0] - 2, max(first[0] - 8, -1), -1) if lines_[j].lstrip().startswith("|")
                        and [c.strip().lower() for c in lines_[j].strip().strip("|").split("|") if c.strip()][-5:] == ["q1", "q2", "q3", "q4", "fy"]), None)
            if hdr is not None and P.startswith("Q4") and n >= 5:
                hj = hdr                                                   # its own position: ESI prints two tables with the same header
                ym = next((re.search(r"\b(20\d\d)\b", lines_[j]) for j in range(hj - 1, max(hj - 4, -1), -1) if re.search(r"\b(20\d\d)\b", lines_[j])), None)
                ty = int(ym.group(1)) % 100 if ym else yy                 # ESI Q4 21: a second table holds the prior year
                vint = "current" if ty == yy else "comparative"
                roles = [(f"Q{q} {ty:02d}", "3M", vint if q == 4 else "comparative") for q in (1, 2, 3, 4)] + [(f"FY {ty:02d}", "FY", vint)]
            roles = dated_roles(lines_, first[0], P, n) or roles         # COHR: this quarter, the prior quarter, the year-ago quarter, then the years
            if key == "reported non-gaap eps" and RANGE_CELLS.search(lines0[first[0] - 1]):
                continue                                                   # VVV 2021-24: an outlook row, the range's two ends in separate cells ('| $2.06 | — | $2.18 |')
            if key == "reported non-gaap eps" and growth_row(lines0[first[0] - 1]) and plain_eps:
                continue                                                   # VVV: a highlights row ('Adjusted EPS | 0.45 | 0.46 | (2 %) | 5 %': results and growth rates) when the
                                                                           # document also prints the reconciliation's own EPS row; SCL prints only rows with a % change column
            if key in EXTRAS and any(lo <= first[0] <= hi for lo, hi in foreign): continue   # BURL: the EPS / shares of another period's one-column table
            if key in EXTRAS:
                if n == 2 and P.startswith("Q4") and fy_only_doc: roles = roles[2:]
                vals = first[2]
                top = first[0] - 1                                         # SNDR: '| 2025 | 2024 | Change | 2025 | 2024 | Change |': on a share-count
                while top > 0 and lines_[top - 1].lstrip().startswith("|"): top -= 1   # row the change is a plain number, not a period's count
                if n % 3 == 0 and any(len(re.findall(r"\|\s*change\s*(?=\|)", lines_[j], re.I)) == n // 3 for j in range(top, min(top + 4, len(lines_)))):
                    vals = [v for i, v in enumerate(vals) if i % 3 != 2]
                for i, v in enumerate(vals[:len(roles)]):
                    per, basis, vint = roles[i]
                    if basis == "YTD": continue                          # a six/nine-month figure is not the quarter's
                    # shares / add-backs / EPS have no GAAP start of their own: a column whose reconciliation in the same
                    # document starts from a different GAAP figure (restated comparatives) is on that other basis too
                    cands.append({"metric": key, "period": per, "basis": basis, "vintage": vint, "source": s["path"], "type": s["type"],
                                  "line": first[0], "page": page_of(text, first[0]), "label": clean(first[1]), "value": v, "col": i, "ncols": n,
                                  "start_matches_model": False if (per, basis) in off_basis - (on_basis - off_ni) else None,
                                  **({"scale": scale_of[first[0]]} if scale_of.get(first[0], 1.0) != 1.0 else {})})
                continue
            start_metric = start_metric_of(first[1])
            # resolve 2-column tables in Q4 documents (Q4-only vs full-year) by matching the model
            if n == 2 and P.startswith("Q4") and start_metric in gaap:
                if model_val(start_metric, f"FY {yy:02d}") is not None and abs(model_val(start_metric, f"FY {yy:02d}") - first[2][0]) < 0.15:
                    roles = roles[2:]; fy_only_doc = True
            top = first[0] - 1                                             # UHS: one table per period length; its own title rows say which
            while top > max(first[0] - 11, 0) and lines0[top - 1].lstrip().startswith("|"): top -= 1
            capl = next((x for x in lines0[top:first[0] - 1][::-1] if caption_words(x)), "")
            w = caption_words(capl)
            if w and w <= {"six", "nine"}: continue                        # year to date: not the quarter's (USFD: a 26-week table with a Change column)
            if n == 2 and w and w <= {"twelve", "year"} and P.startswith("Q4"): roles = roles[2:] if len(roles) == 4 else roles
            if n == 2 and P.startswith("Q4") and w & {"three", "quarter"} and w & {"twelve", "year"}:   # PODD Q4 20: 'Three Months Ended | Year Ended',
                q = (f"Q4 {yy:02d}", "3M", "current"); fy = (f"FY {yy:02d}", "FY", "current")         # one column each: the quarter and the year,
                roles = [q, fy] if first_caption_word(capl) in ("three", "quarter") else [fy, q]   # in the caption's order
            for i in range(min(n, len(roles))):
                per, basis, vint = roles[i]
                if basis == "YTD": continue
                start, end = first[2][i], rows[-1][2][i] if len(rows[-1][2]) > i else None
                if end is None: continue
                if not company_walk(key, start_metric, start, model_val(start_metric, per) if start_metric in gaap else None): continue
                items = [(clean(lab), v[i], ln) for ln, lab, v in rows[1:-1] if len(v) > i]
                # ESI 2018-21: 'Net income from discontinued operations ...' printed positive but subtracted, then the
                # 'Net income from continuing operations ...' subtotal = start - that line: flip it, drop the subtotal
                if len(items) >= 2 and re.search(r"discontinued", items[0][0], re.I) and re.search(r"continuing operations", items[1][0], re.I) \
                        and abs(start - items[0][1] - items[1][1]) <= 0.15 and abs(start + items[0][1] - items[1][1]) > 0.15:
                    items = [(items[0][0], -items[0][1], items[0][2])] + items[2:]
                if abs(start - end) < 0.05: items = []                    # nothing adjusted in this column (blank cells)
                elif abs(start + sum(x for _, x, _ in items) - end) > 0.15 and \
                        abs(start + sum(x for _, x, _ in drop_subtotals(start, items)) - end) <= 0.15:
                    items = drop_subtotals(start, items)                  # printed EBIT / EBITDA / 'Total special items' rows
                elif abs(start + sum(x for _, x, _ in items) - end) > 0.15 and is_less_walk(start, items, end):
                    items = less_walk(start, items)                       # THC: a 'Less:' table, the lines are taken out
                elif abs(start + sum(x for _, x, _ in items) - end) > 0.15 and \
                        rounding_item(start, items, end, [start, end] + [x for _, x, _ in items]):
                    items = items + rounding_item(start, items, end, [start, end] + [x for _, x, _ in items])   # NOW Q3 24: 418+426+23+4 = 871 vs 872 printed
                elif abs(start + sum(x for _, x, _ in items) - end) > 0.15 and len(drop_subtotals(start, items)) < len(items) and \
                        rounding_item(start, drop_subtotals(start, items), end, [start, end] + [x for _, x, _ in items]):
                    items = drop_subtotals(start, items)                  # TEVA: the 'EBITDA' subtotal out, then a unit of whole-million rounding
                    items = items + rounding_item(start, items, end, [start, end] + [x for _, x, _ in items])
                elif abs(start + sum(x for _, x, _ in items) - end) > 0.15:
                    unresolved.append((s["path"], key, per, "items do not add up")); continue
                if 0.05 < abs(start + sum(x for _, x, _ in items) - end) <= 0.15:      # PODD: a one-decimal table a unit off its own total
                    items = items + rounding_item(start, items, end, [start, end] + [x for _, x, _ in items])
                sm = start_metric
                off = False
                if sm.startswith("net income attributable to") and "common" not in sm and sm not in gaap and "net income" in gaap:
                    start, items, tied = from_shareholders(start, items, per, first[0],
                                                           3 if all(float(x).is_integer() for x in [start, end] + [x for _, x, _ in items]) else 0.15)
                    if tied: sm = "net income"
                    elif tied is False: off = True       # WEX: a column the model cannot tie to its own net income is off its basis, not unchecked
                mv = model_val(sm, per) if sm in gaap else None
                btol = 3 if all(float(x).is_integer() for x in [start, end] + [x for _, x, _ in items]) else 0.15   # whole millions: Q4 = FY - 9M is a unit or two off
                if start_metric == "net income":      # VVV from 2023: the walk starts from continuing operations, the model's net income includes the sold business
                    vals = [start, end] + [x for _, x, _ in items]
                    start, pre = from_continuing(first[1], start, mv, model_val("discontinued operations", per), first[0], btol)
                    if pre: items = pre + items; items = items + rounding_item(start, items, end, vals)
                if mv is not None and abs(mv - start) < btol and start_metric == "net income" and not off: on_basis.add((per, basis))
                if (mv is not None and abs(mv - start) >= btol or off) and n == 1 and not off:
                    lo = hi = first[0]                                     # TEVA Q3 22: a one-column walk whose period is named only in a footnote (another
                    while lo > 1 and lines0[lo - 2].lstrip().startswith("|"): lo -= 1   # period's table) is dropped, with the EPS and shares printed
                    while hi < len(lines0) and lines0[hi].lstrip().startswith("|"): hi += 1   # in the same table; it says nothing about the release's own columns
                    foreign.append((lo, hi)); continue
                if mv is not None and abs(mv - start) >= btol or off:
                    off_basis.add((per, basis))
                    if start_metric == "net income": off_ni.add((per, basis))
                elif mv is not None and btol == 3 and abs(mv - start) > 0.15:      # the bridge starts from the model's figure: put the unit of rounding on its own line
                    items = items + rounding_item(mv, items, end, [start, end] + [x for _, x, _ in items])
                cands.append({"metric": key, "period": per, "basis": basis, "vintage": vint, "source": s["path"], "type": s["type"],
                              "line": first[0], "page": page_of(text, first[0]), "start": start, "end": end, "items": items,
                              "start_label": clean(first[1]), "end_label": clean(rows[-1][1]), "start_metric": sm,
                              "model_start": mv, "start_matches_model": False if off else (mv is not None and abs(mv - start) < btol) if sm in gaap else None,
                              "col": i, "ncols": n, **({"scale": scale_of[first[0]]} if scale_of.get(first[0], 1.0) != 1.0 else {})})
        off_basis -= on_basis - off_ni
        wc, wu = wide_candidates(text, s, P, rev_of)
        stc, stu = stage_candidates(text, s, P, page_of) if s["type"] == "release" else ([], [])   # PODD: GAAP / adjustments / Non-GAAP rows, metrics across
        wc += stc; wu += stu
        if s["type"] == "release" and stc:          # PODD: share counts / if-converted add-back for adjusted EPS replace the row reader's
            cands = [x for x in cands if not (x["source"] == s["path"] and x["metric"] in ("non-gaap diluted shares", "if-converted add-back"))]
            wc += stage_eps_inputs(text, s, P, page_of)
        sc, su = specified_candidates(text, s, P, model_val)
        ic, iu = interleaved_candidates(text, s, P) if s["type"] == "release" else ([], [])
        ic += segment_ebitda_candidates(text, s, P) if s["type"] == "release" else []
        wc += sc + ic; unresolved += wu + su + iu
        for c in wc:
            if c.pop("shareholders", None) and "net income" in gaap:   # WEX: the '$ | per diluted share' walk starts after the minority share
                c["start"], c["items"], _ = from_shareholders(c["start"], c["items"], c["period"], c["line"])
            if "start" in c:
                mv = model_val(c["start_metric"], c["period"]) if c["start_metric"] in gaap else None
                whole = all(float(x).is_integer() for x in [c["start"], c["end"]] + [v for _, v, _ in c["items"]])
                tol = 3 if whole else 0.15
                ok = mv is not None and abs(mv - c["start"]) <= tol
                c["model_start"] = mv
                c["start_matches_model"] = ok if c["start_metric"] in gaap else None
                if mv is not None and not ok: off_basis.add((c["period"], c["basis"]))
                c["items"] += rounding_item(mv if ok else c["start"], c["items"], c["end"], [c["start"], c["end"]] + [v for _, v, _ in c["items"]])
                if abs((mv if ok else c["start"]) + sum(x for _, x, _ in c["items"]) - c["end"]) > 0.15:
                    unresolved.append((s["path"], c["metric"], c["period"], "items do not add up")); continue
            else:
                c["start_matches_model"] = False if (c["period"], c["basis"]) in off_basis else None
            cands.append(c)
        for x in cands:                            # EPS / shares rows read before this document's bridge showed a column is off the model's basis (SCL 2016)
            if x["source"] == s["path"] and x["metric"] in EXTRAS and (x["period"], x["basis"]) in off_basis: x["start_matches_model"] = False
        if wc and s["type"] == "release":
            cands += [dict(x, start_matches_model=False if (x["period"], x["basis"]) in off_basis else None)
                      for x in (interleaved_shares(text, s, P) if ic else spec_shares(text, s, P) if sc else wide_shares(text, s, P))]
    unread = not_read(srcs, cands)
    json.dump({"candidates": cands, "unresolved": unresolved, "gaap_rows": gaap, "restatement_bridges": bridges, "not_read": unread}, open(os.path.join(a.work, "candidates.json"), "w"), indent=1)
    # ---------------- inventory report
    by = {}
    for c in cands: by.setdefault(c["metric"], []).append(c)
    order = lambda k: (int(k[3:]), 5 if k.startswith("FY") else int(k[1]))
    with open(os.path.join(a.work, "inventory.md"), "w") as f:
        f.write(f"# Non-GAAP inventory\n\nFiles searched: {len(srcs)} ({sum(1 for s in srcs if s['hits'])} mention non-GAAP / adjusted). "
                f"PDFs with no markdown twin: {len(pdf_only)}\n\n")
        for m, cs in sorted(by.items()):
            pers = sorted({c["period"] for c in cs}, key=order)
            f.write(f"## {m}\n\nPeriods: {len(pers)} ({pers[0]} .. {pers[-1]})\n\n")
            if "items" in cs[0]:
                labs = {}
                for c in cs:
                    for lab, v, _ in c["items"]: labs.setdefault(lab, []).append((c["period"], v))
                f.write("| adjustment line | # | periods | example values |\n|---|---|---|---|\n")
                for lab, xs in sorted(labs.items(), key=lambda kv: -len(kv[1])):
                    ps = sorted({p for p, _ in xs}, key=order)
                    f.write(f"| {lab} | {len(xs)} | {ps[0]} .. {ps[-1]} | {', '.join(f'{p}: {v}' for p, v in xs[:3])} |\n")
                # conflicts: same period, different reported totals -> restatement / definition change
                conf = {}
                for c in cs: conf.setdefault(c["period"], set()).add((round(c["end"], 1)))
                bad = {p: sorted(v) for p, v in conf.items() if len(v) > 1}
                if bad:
                    f.write("\n**Different totals for the same period across documents (restated / redefined):** " +
                            "; ".join(f"{p}: {v}" for p, v in sorted(bad.items(), key=lambda kv: order(kv[0]))) + "\n")
                mism = sorted({c["period"] for c in cs if c.get("start_matches_model") is False}, key=order)
                if mism: f.write(f"\n**GAAP starting value differs from the model:** {mism}\n")
            f.write("\n")
        if bridges:
            f.write("## Restatement bridges (not used as data)\n\nThese tables walk previously reported figures to restated ones. "
                    "Their columns are bases, not periods. They show which periods were restated and why; the restated "
                    "comparatives themselves are read from the regular tables.\n\n")
            f.write("".join(f"- {os.path.basename(b['source'])}" + (f", page {b['page']}" if b['page'] else "") + f" (md lines {b['lines'][0]}-{b['lines'][1]}): {b['header']}\n" for b in bridges) + "\n")
        if unread:
            f.write("## Releases with non-GAAP figures in a table that were not read\n\nThese releases print a non-GAAP / adjusted "
                    "figure in a table, but no reconciliation was read from them: the layout is one the reader does not know. "
                    "Nothing from them is in the model. Say so in the report, with the periods.\n\n" +
                    "".join(f"- {os.path.basename(u)}\n" for u in unread) + "\n")
        if unresolved: f.write("## Blocks that did not add up (check the table by hand)\n\n" + "\n".join(f"- {u}" for u in unresolved) + "\n")
    print(f"files: {len(srcs)}, with hits: {sum(1 for s in srcs if s['hits'])}, pdf-only: {len(pdf_only)}, candidates: {len(cands)}, "
          f"unresolved: {len(unresolved)}, restatement bridges skipped: {len(bridges)}")
    if unread:
        nrel = sum(1 for s in srcs if s["type"] == "release")
        print(f"NOT READ: {len(unread)} of {nrel} release{'s' if nrel != 1 else ''} print non-GAAP / adjusted figures in a table but gave no "
              f"reconciliation (a layout the reader does not know): {os.path.basename(unread[0])} .. {os.path.basename(unread[-1])}. See inventory.md.")
    for m, cs in sorted(by.items()): print(f"  {m}: {len({c['period'] for c in cs})} periods")


if __name__ == "__main__":
    main()
