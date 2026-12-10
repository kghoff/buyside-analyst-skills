"""Find the three primary financial statements in an SEC filing converted to markdown and parse their rows.

Each row becomes (label, [values...]) where values are floats in the order the columns appear.
Parentheses = negative, em-dash = 0. Values keep the filing's own sign (costs usually positive)."""
import re

HEADS = {                                              # 'combined': a carve-out's statements before its spin-off (CNXC 2020)
    "BS": r"(condensed )?(consolidated|combined)( condensed)? (balance sheets?|statements? of financial (position|condition))",   # ROL: 'Statements of Financial Position'
    "IS": r"(condensed )?(consolidated|combined)( condensed)? statements? of (operations|(\(loss\) )?(income|earnings)( \(loss\))?|(operations and |income and |earnings and )?comprehensive (\(loss\) )?(income|loss)( \(loss\))?)",   # NOW prints one combined 'Statements of Comprehensive Income'; a separate short OCI statement (< min_rows) is skipped; BURL 2020: 'Statements of (Loss) Income'; GPC: 'Statements of Income and Comprehensive Income'
    "CF": r"(condensed )?(consolidated|combined)( condensed)? statements? of (statements? of )?cash flows",   # ROL 10-Qs 2020-21: 'Statements of Statement of Cash Flows'
}
# 'UNAUDITED CONDENSED CONSOLIDATED ...', 'Acme, Inc. Consolidated ...', 'Acme, Inc. Unaudited ...' (NKE) or 'UNAUDITED INTERIM
# CONSOLIDATED ...' (CE 10-Qs): an optional prefix; a sentence is not a heading
# VVV 2017-20: the heading shares its table row with the period caption ('| Consolidated Balance Sheets | At September 30 |')
HEAD_CAP = r"( (at|as of|(for the )?(fiscal )?(years?|(three|six|nine|twelve) months|quarters?) ended)\b[\w ,]{0,40})?"
HEAD_PRE = r"([\w.,&'’ -]{1,60}?\b(inc|corp|corporation|company|co|ltd|limited|plc|llc)\.?( and subsidiaries)? )?(limited )?(unaudited )?(interim )?"   # TEVA: the name wraps, so the heading line starts 'LIMITED CONSOLIDATED ...'
NUM = re.compile(r"^\(?-?[\d,]*\.?\d+\)?$")
DASH = {"—", "-", "–", "— )", "—)"}
# a unit line, or a page footer where a statement's table runs across a page break (RH: 'PART I. FINANCIAL INFORMATION | FORM 10-Q | 7')
SYMBOLS = {"§", "*", "**", "†", "‡"}                     # TEVA: in a value column, an amount too small to print
SKIP_LABEL = re.compile(r"^\(?(in millions|in thousands|unaudited|dollars in)|^part [ivx]+\b|^form 10-[kq]\b|^\(\$?000\b", re.I)   # COHR: '($000 except per share data)' as a row
ZW = re.compile("[\u200b\u200c\u200d\ufeff]")                      # invisible characters some filings put in empty cells
# CVNA: the related-party amounts inside a label ('Cost of sales, including 14, 9, and 5, respectively, to related parties') are not part of its name
RELATED_ASIDE = re.compile(r"\s*,\s*including [\d.,\s]*(and [\d.,\s]*)?(respectively\s*,?\s*)?(due to|due from|from leases with|to|from|with) related part(y|ies)(,? respectively)?", re.I)
PER_SHARE = re.compile(r"per ((basic |diluted )?(common |ordinary ))?share|per (class [a-z] )?unit\b", re.I)   # WAT: 'Net income per basic common share'; CVNA (an LLC): 'Net loss per Class A Unit'
UNIT_COUNT = r"weighted.average.*\bunits outstanding"   # CVNA: an LLC's units are its shares ('Weighted-average Class A Units outstanding')
YEAR_HEAD = re.compile(r"(19|20)\d\d\s*(\(?\s*as (adjusted|restated|revised|recast|reported)\b[^)]*\)?)?$", re.I)   # a column header: '2017 (as adjusted)'
# CRM 10-Qs: the cash flow's column header is 'Three Months Ended July 31, | Six Months Ended July 31,' (the quarter, then the year to date)
HEAD_TAIL = r"(\s*\(.*\)|\s*[-–—]\s*unaudited)?"           # '(Unaudited)', '(in millions)'; HEI: '... – UNAUDITED'
# HEI 10-Qs: the income statement's header is 'Six months ended April 30, | Three months ended April 30,' (the year to date, then the quarter)
YTD_THEN_QTR = re.compile(r"\b((six|nine) months|(twenty|thirty|forty|\d\d)[\w-]* weeks) ended\b.*\b(three months|quarter|(twelve|thirteen|sixteen|12|13|16) weeks) ended\b", re.I)
QTR_THEN_YTD = re.compile(r"\b(three months|quarter|(twelve|thirteen|sixteen|12|13|16) weeks) ended.*\b((six|nine) months|(twenty|thirty|forty|\d\d)[\w-]* weeks) ended", re.I)   # TEVA: 'Three months endedJune 30,' (glued by the converter)
# STE: a date caption over the row of years: 'March 31, | 2025 | 2024', 'Years Ended March 31,', 'Three Months Ended June 30,', 'As of December 31,'
DATE_HEAD = re.compile(r"((for the\s+)?(fiscal\s+)?(years?|periods?|quarters?|[\w-]+\s+(months|weeks))\s+ended\s+|as of\s+|at\s+)?(jan(uary)?|feb(ruary)?|mar(ch)?|apr(il)?|may|june?|july?|aug(ust)?|sept?(ember)?|oct(ober)?|nov(ember)?|dec(ember)?)\.?\s+\d{1,2},?$", re.I)


def parse_row(line):
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    label, vals = None, []
    for c in cells:
        c2 = ZW.sub("", c.replace("$", "").replace("\\", "")).strip()
        if label is None:
            if c2 and not NUM.match(c2) and c2 not in DASH:
                label = c2
                if re.search(r"[A-Za-z]", c2): vals = []   # CRM: a number left of the label ('| 4 | Fiscal Year Ended January 31, |',
                continue                               # '| | 2019 | | 2018 (as adjusted) |') is a stray cell or a column header, not this line's value
            if not c2:
                continue
        if c2 in ("", ")", "%", ")%"):
            continue
        if c2 in DASH:
            vals.append(0.0)
            continue
        if NUM.match(c2):
            v = float(c2.strip("()").replace(",", ""))
            vals.append(-v if c2.startswith("(") else v)
    return label, vals


def _scales(head):
    """(dollar scale, share scale) to $ millions / millions of shares. ABT 10-Qs say 'dollars in millions ...; shares in
    thousands', so the dollar unit is read with the shares phrase removed, and share rows get their own unit. Apple says
    'in millions, except number of shares, which are reflected in thousands'; THC 'dollars in millions, share amounts in
    thousands'."""
    head = re.sub(r"\s+", " ", head)   # GPC: '(In\xa0Thousands,\xa0Except ...)'
    SH = r"(?:shares|share amounts)(,? which are reflected)? in (thousands|millions)"
    dollars = re.sub(SH, "", head)
    if not re.search(r"in\s+(thousands|millions|billions)", dollars): dollars = head   # CNXC: 'currency and share amounts in thousands' is the unit of both
    scale = 0.001 if "in thousands" in dollars else (1000.0 if "in billions" in dollars else 1.0)
    if scale == 1.0 and "in millions" not in dollars and re.search(r"\(\$?000\b", dollars): scale = 0.001   # COHR: '($000, except per share data)', '(000, ...)'
    m = re.search(SH, head)
    shares = (0.001 if m.group(2) == "thousands" else 1.0) if m else scale
    if not m and re.search(r"except (number of )?(shares?|units?)\b(?! (are|which))", head) and scale != 1.0:
        shares = 1e-6                                  # NOW to 2019: '(in thousands, except share and per share data)' = share counts printed in units; CVNA: 'except unit and per unit amounts'
    return scale, shares


def _rows(lines, j, scale, shares, min_rows):
    """rows of the table starting at line j; an unlabeled row keeps label "" (ABT prints total assets with no label);
    a row of years (a column header) is dropped"""
    rows, blanks, hd, hd0 = [], 0, None, None           # hd: the factor a valueless heading sets for the rows under it (hd0: the one before)
    sym = []                                           # rows holding a lone footnote symbol in a value cell: (row index, label, line, factor)
    while j < len(lines):
        L = lines[j]
        if L.lstrip().startswith("|"):
            blanks = 0
            lab, vals = parse_row(L)
            if lab is None and vals and not all(v == int(v) and 1990 <= v <= 2100 for v in vals):
                lab = ""
            if lab is not None and vals and YEAR_HEAD.match(lab.strip()) and all(v == int(v) and 1990 <= v <= 2100 for v in vals):
                vals = []                              # CRM 2019 10-Qs: '| | 2018 | | 2017 (as adjusted) | | 2018 | ...' is the row of years too
            if lab is not None and vals and DATE_HEAD.match(lab.strip()) and all(v == int(v) and 1990 <= v <= 2100 for v in vals):
                vals = []                              # STE: '| Years Ended March 31, | | 2025 | | 2024 |' is the row of years under its date caption
            if lab is not None and not SKIP_LABEL.match(lab.strip()) and lab.strip() != "---":
                lab = RELATED_ASIDE.sub("", re.sub(r"\s+", " ", lab)).strip()
                if vals and lab[:1].islower() and rows and rows[-1][0] and not rows[-1][1] and not rows[-1][0].endswith(":"):
                    lab, hd = rows.pop()[0] + " " + lab, hd0   # WAT: a label wrapped onto the next row ('... and other current' / 'liabilities') is one line
                low = lab.lower()
                per_sh = PER_SHARE.search(low) and "shares" not in low and "par value" not in low   # GPC 10-Qs 2016-18: 'Common stock, par value – $1 per share' heads the equity rows; a par value is not a per-share amount
                if lab and (not vals or low.endswith(":") and all(v == 0 for v in vals)):   # a heading: 'Net income per share:'
                    hd0, hd = hd, 1.0 if per_sh else (shares if re.search(r"shares|weighted.average", low) else None)
                    own = re.search(r"\(in (thousands|millions)\)", low)   # THC: 'Weighted average shares ... outstanding (in thousands):'
                    if own and hd == shares: hd = 0.001 if own.group(1) == "thousands" else 1.0   # under a 'dollars in millions' statement
                f = 1.0 if per_sh else (shares if "shares" in low or re.search(UNIT_COUNT, low) else hd if hd is not None else scale)
                if any(c.strip() in SYMBOLS for c in L.split("|")): sym.append((len(rows), lab, L, f))
                rows.append((lab, vals if f == 1.0 else [round(v * f, 4) for v in vals]))
        elif ZW.sub("", L).strip() == "":                  # a line holding only an invisible character is blank too
            blanks += 1
        elif len(rows) > min_rows:
            break
        if blanks > 3 and len(rows) > min_rows:
            break
        j += 1
    if sym:                                            # TEVA: '§' / '*' in a value column is an amount too small to print: 0.0 in its place,
        cnt = {}                                       # only where the row is otherwise short of the table's usual number of values
        for _, v in rows:
            if v: cnt[len(v)] = cnt.get(len(v), 0) + 1
        n = max(cnt, key=cnt.get) if cnt else 0
        for i, lab, L, f in sym:
            if i < len(rows) and rows[i][0] == lab and len(rows[i][1]) < n:
                z = _symbol_zeros(L, n)
                if z: rows[i] = (lab, z if f == 1.0 else [round(v * f, 4) for v in z])
    return rows, j


def _symbol_zeros(line, n):
    """the values of a row when each lone footnote symbol after the label counts as 0.0 in its place, if that gives the
    table's usual n values; else None. TEVA: 'Share in (profits) losses ... | § | (21)' is 0 this year, (21) last year"""
    cells = [ZW.sub("", c.replace("$", "").replace("\\", "")).strip() for c in line.strip().strip("|").split("|")]
    k = next((i for i, c in enumerate(cells) if c and not NUM.match(c) and c not in DASH), None)
    if k is None or not any(c in SYMBOLS for c in cells[k + 1:]): return None
    _, vals = parse_row("|" + "|".join([cells[k]] + ["—" if c in SYMBOLS else c for c in cells[k + 1:]]) + "|")
    return vals if len(vals) == n else None


def is_heading(line, pat):
    """a statement's heading line: its name alone, or (VVV) with the period caption beside it in the same table row. A
    contents row that ends in a page number is not one (DXCM: '... for the three months ended March 31, 2020 and 2019 | 7 |')"""
    s = re.sub(r"[|*\s]+", " ", line).strip()
    if re.fullmatch(HEAD_PRE + pat + HEAD_TAIL, s, re.I): return True
    cells = [c.strip() for c in line.strip().strip("|").split("|") if c.strip()]
    return bool(cells) and not re.fullmatch(r"\d{1,3}", cells[-1]) and bool(re.fullmatch(HEAD_PRE + pat + HEAD_TAIL + HEAD_CAP, s, re.I))


def find_tables(text, min_rows=12):
    """Return {"IS"|"BS"|"CF": [(label, values), ...]} for the first real statement of each kind. A balance sheet whose
    first table has no liabilities continues under the next heading of the same kind (ABT prints one per page)."""
    lines = text.split("\n")
    out = {}
    for key, pat in HEADS.items():
        flat = lambda l: re.sub(r"[|*\s]+", " ", l).strip()
        heads = []
        for i, l in enumerate(lines):
            if is_heading(l, pat): heads.append(i)
            elif re.search(r"\bstatements? of$", flat(l), re.I):   # WEX 2016 10-Qs: 'CONDENSED CONSOLIDATED STATEMENTS OF' and, two lines down, 'INCOME'
                k = next((k for k in range(i + 1, min(i + 4, len(lines))) if flat(lines[k])), None)
                if k is not None and re.fullmatch(HEAD_PRE + pat + HEAD_TAIL, flat(l) + " " + flat(lines[k]), re.I): heads.append(k)
            elif re.match(HEAD_PRE + r"(condensed )?(consolidated|combined) (statements? of|balance)\b", flat(l), re.I) and not l.lstrip().startswith("|"):
                # TEVA 2026 Q1: the heading is cut mid-word over three lines ('... STATEMENTS OF CASH F', 'L', 'OWS')
                ks, got = [k for k in range(i + 1, min(i + 8, len(lines))) if flat(lines[k])][:2], flat(l)
                for k in ks:
                    if not re.fullmatch(r"[A-Za-z]{1,20}", flat(lines[k])): break
                    got += flat(lines[k])
                    if re.fullmatch(HEAD_PRE + pat + HEAD_TAIL, got, re.I): heads.append(k); break
        # ESI: the table of contents is a markdown table whose rows are statement names ('|  | Condensed Consolidated
        # Balance Sheets |  |'), and the page numbers parse as values. Try headings outside a table first.
        heads = [i for i in heads if not lines[i].lstrip().startswith("|")] + [i for i in heads if lines[i].lstrip().startswith("|")]
        spare = None                                   # an income-statement table with no cost line, kept in case nothing better follows
        for n, i in enumerate(heads):
            j = i + 1
            while j < len(lines) and not lines[j].lstrip().startswith("|"):
                j += 1
            if j == i + 1 and j < len(lines) and re.fullmatch(r"\|\s*-+\s*\|", lines[j].strip()):
                j += 1                                 # COLM from the 2021 10-K: the heading is a one-cell table of its own; the
                while j < len(lines) and not lines[j].lstrip().startswith("|"):   # statement (and its unit line) is the next table
                    j += 1
            h = j                                      # RH from 2022: '(in thousands)' is the last of five header rows: read on
            while h < len(lines) and h < j + 12 and lines[h].lstrip().startswith("|") and \
                    all(v == int(v) and 1990 <= v <= 2100 for v in parse_row(lines[h])[1]):   # to the first row with a value (a year is a header)
                h += 1
            head = " ".join(lines[i:max(j + 4, h)]).lower()
            scale, shares = _scales(head)
            if key == "BS": shares = scale             # SNDR Q1 17: a balance sheet's share counts sit in its labels ('Redeemable common
                                                       # shares ... outstanding: 83,029,500 | 630,471'); every value is dollars
            if key == "BS" and not any(v for _, vals in _rows(lines, j, scale, shares, 0)[0] for v in vals):
                continue                               # CVNA's pre-IPO 10-Q: an empty shell company's balance sheet (every value a dash) comes first; the real one has its own heading and unit line
            rows, end = _rows(lines, j, scale, shares, min_rows)
            if len(rows) <= min_rows:
                continue
            if key == "IS" and not any(re.search(r"\bcosts?\b|expense", r[0], re.I) for r in rows):
                spare = spare or (rows, scale)         # CE 10-Ks 2016-20: the selected quarterly data (sales, gross profit, operating
                continue                               # profit, earnings) sits under the statement's own heading; a statement lists its costs
            if key == "IS" and re.match(r"net \(?(income|loss|earnings)", next((r[0] for r in rows if r[1]), ""), re.I):
                spare = spare or (rows, scale)         # WAT 2018: a table that starts at net income is the statement of comprehensive
                continue                               # income; the income statement under another heading wins
            need = key == "BS" and not any("liabilit" in r[0].lower() for r in rows) or \
                key == "CF" and not any("financing activities" in r[0].lower() for r in rows)   # ESI Q2 16: the cash flow runs onto a second page
            for nxt in heads[n + 1:]:                  # RH 10-Ks: three pages, the second and third headed '... (continued)'
                if nxt < end: continue
                if not (need or re.search(r"\(continued\)$", re.sub(r"[|*\s]+", " ", lines[nxt]).strip(), re.I)): break
                k = nxt + 1
                while k < len(lines) and not lines[k].lstrip().startswith("|"):
                    k += 1
                more, end = _rows(lines, k, scale, shares, 0)
                rows += more; need = False
            end_cash = lambda lab: lab.lower().startswith("cash") and re.search(r"end of|ending", lab.lower())
            if key == "CF" and any("financing activities" in r[0].lower() for r in rows) and not any(end_cash(r[0]) for r in rows):
                k = end                                # WEX 2016 10-K: the statement stops at the exchange-rate line and the next page opens,
                while k < min(len(lines), end + 40) and not lines[k].lstrip().startswith("|"):   # with no heading, on 'Net change in cash' ... 'end of year'
                    if any(re.fullmatch(HEAD_PRE + p2 + HEAD_TAIL, flat(lines[k]), re.I) for p2 in HEADS.values()): k = len(lines)
                    k += 1
                more = _rows(lines, k, scale, shares, 0)[0] if k < min(len(lines), end + 40) else []
                if any(end_cash(lab) for lab, _ in more[:6]): rows += more
            if key == "IS" and any(YTD_THEN_QTR.search(l) for l in lines[j:j + 3]):
                rows = [(lab, v[2:] + v[:2] if len(v) == 4 else v) for lab, v in rows]   # the model reads the first two columns as the quarter
            if key == "CF" and any(QTR_THEN_YTD.search(l) for l in lines[j:j + 3]):
                rows = [(lab, v[2:] if len(v) == 4 else v) for lab, v in rows]   # the model's cash flow is year to date: keep those two columns
            out[key] = rows
            out.setdefault("_units", {})[key] = {0.001: "thousands", 1.0: "millions", 1000.0: "billions"}[scale]
            break
        if key not in out and spare:
            out[key] = spare[0]
            out.setdefault("_units", {})[key] = {0.001: "thousands", 1.0: "millions", 1000.0: "billions"}[spare[1]]
    return out


_MONTH_CELL = re.compile(r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? \d{1,2},?( ((19|20)\d\d))?$", re.I)


def _year_ago_col(tbl):
    """COHR: a release table whose dated header shows this quarter, the PRIOR QUARTER, then the year-ago quarter
    ('June 30, | March 31, | June 30,' over '2019 | 2019 | 2018'): the index of the year-ago column when it is not the
    second one; None when there is no dated header or the second column already is the year-ago period"""
    cells = lambda x: [c.strip() for c in x.strip().strip("|").split("|") if c.strip()]
    for k, x in enumerate(tbl):
        ms = [_MONTH_CELL.match(c) for c in cells(x)]
        ms = [m for m in ms if m]
        if len(ms) < 3: continue
        ys = [m.group(3) for m in ms]
        if not all(ys):
            ys = [c for c in cells(tbl[k + 1]) if re.fullmatch(r"(19|20)\d\d", c)] if k + 1 < len(tbl) else []
            if len(ys) != len(ms): return None
        cols = [(m.group(1).lower(), int(y)) for m, y in zip(ms, ys)]
        want = (cols[0][0], cols[0][1] - 1)
        if cols[1] == want: return None
        return next((j for j in range(2, len(cols)) if cols[j] == want), None)
    return None


def shares_from_release(text):
    """Q4 press release: first-column basic/diluted share counts and net income (3 months)."""
    sb = sd = ni = ni_cont = ni_par = None
    pair = None                                        # GGG: the first table that prints both counts (so both are in one unit)
    tsb = tsd = None
    share_hd = False                                   # under a 'Weighted average shares outstanding:' heading
    tbl, ya, bridge = [], False, False                 # the current table's lines; its year-ago column (False = not looked up yet); a restatement walk
    for line in text.split("\n") + [""]:
        if not line.startswith("|"):
            if tsb and tsd: pair = pair or (tsb, tsd)
            tsb = tsd = None; tbl, ya, bridge = [], False, False
            continue
        tbl.append(line)
        if len(tbl) <= 6 and re.search(r"previously\s*reported", line, re.I) and re.search(r"adjust|revis|restat", line, re.I):
            bridge = True                              # TEVA: 'As previously reported | Adjustment | As revised': a walk of an earlier period, not this quarter
        if bridge: continue
        lab, v = parse_row(line)
        if not lab:
            continue
        l = lab.lower()
        if v and l.rstrip().endswith(":"):             # TEVA: the heading and its first sub-label share a row:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]   # '| Weighted average number of shares (in millions): | Basic | 1,149 | ...'
            sub = next((c for c in cells[cells.index(lab) + 1:] if re.match(r"(basic|diluted)\b", c, re.I)), None) if lab in cells else None
            if sub:
                share_hd = bool(re.search(r"weighted.average|\bshares\b", l)) and not re.search(r"non-gaap|adjusted|per share", l)
                if not share_hd: continue              # the per-share heading ('... per share: | Basic ($) | 0.42') and the non-GAAP count
                l = sub.lower()
        if not v or l.rstrip().endswith(":") and all(x == 0 for x in v):   # a heading (a stray '-' parses as 0)
            share_hd = bool(re.search(r"weighted.average|\bshares\b", l))
            continue
        if ya is False: ya = _year_ago_col(tbl)
        if ya and len(v) > ya: v = [v[0], v[ya]] + [x for k, x in enumerate(v) if k not in (0, ya)]   # COHR: the year-ago column to index 1
        if share_hd and (l.startswith("basic") or l.startswith("diluted")):   # bare 'Basic' / 'Diluted' share counts
            if "basic and diluted" in l: sb = sb or v; sd = sd or v; tsb = tsb or v; tsd = tsd or v
            elif "dilut" in l: sd = sd or v; tsd = tsd or v
            else: sb = sb or v; tsb = tsb or v
            continue
        # "Shares used in ... basic", "Weighted average shares - basic", or MDT's "Basic weighted average shares outstanding"
        share_row = "shares used" in l or re.search(r"weighted.average", l) or "average number of shares" in l or "average shares outstanding" in l or re.search(r"\bshares outstanding\s*[–—-]\s*(basic|diluted)\b", l)   # TILE: 'Common Shares Outstanding – Basic' / '– Diluted' (ABT's 'Average Number of Common Shares Outstanding Plus Dilutive ...' in the full-year block is not it); FMC: 'Average number of shares outstanding used in basic ...'; WAT: 'Weighted-average number of basic common shares'
        if share_row and "basic and diluted" in l:
            sb = sb or v; sd = sd or v; tsb = tsb or v; tsd = tsd or v
        elif share_row and "basic" in l:
            sb = sb or v; tsb = tsb or v
        elif share_row and "dilut" in l:
            sd = sd or v; tsd = tsd or v
        elif re.fullmatch(r"weighted[- ]average (number of )?(common )?shares outstanding", l):
            sb = sb or v; tsb = tsb or v               # SNDR: the basic count, named without 'basic'; a diluted line follows
        elif re.match(r"net \(?(income|loss|earnings)\b", l) and "per share" not in l and not re.search(r" before .*(tax|provision)", l) \
                and not re.search(r"from (discontinued )?operations", l) and not re.match(r"net \(?(loss|gain)\)? on\b", l):   # THC: 'Net losses (gains) on sales ...' and the
            # discontinued block's 'Net loss from operations' are not net income; VVV: nor is 'Net loss on acquisition'
            # CVNA Q4 25: nor is 'Net (loss) income before income taxes', the pre-tax line
            # AVNT: a highlights table prints 'Net income from continuing operations attributable to ...' before the
            # income statement's own 'Net income'; the total is the one the model's Q4 is checked against
            if "continuing operations" in l: ni_cont = ni_cont or v
            elif "attributable to" in l and "noncontrolling" not in l and "non-controlling" not in l: ni_par = ni_par or v   # COHR: a highlights table prints the parent's share first; the model's Q4 is consolidated
            else: ni = ni or v
    if pair: sb, sd = pair
    return sb, sd, ni or ni_par or ni_cont
