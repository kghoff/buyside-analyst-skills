"""Step 1 - extract the three statements from every 10-K / 10-Q (markdown) and map each line to a model role.

usage: python3 extract.py --src <source folder> --work <work_dir> [--decisions decisions.json]

Writes <work>/periods.json      every period's mapped values (with filing labels, so nothing is anonymous)
       <work>/filings.json      raw parsed rows (all columns) per filing - used by diagnose.py
       <work>/extract_report.md tie-out of every filing to its own subtotals + every non-obvious mapping
Exit code 1 if any filing fails to tie to its own subtotals (fix that before building)."""
import argparse, glob, json, os, re, sys
from mdtables import find_tables, shares_from_release, parse_row, PER_SHARE

TOL = 0.15  # $M; filings round to 0.1
NI_RE = r"(consolidated )?net \(?(income|loss|earnings)\)?( \(?(loss|income)\)?)?( attributable to [a-z .,'&-]+| from consolidated operations)?"   # HEI: 'Net income from consolidated operations'
NI_START = r"(consolidated )?net \(?(income|earnings|loss)"   # CHTR: 'Consolidated net income'
BY_CLASS = r"\b(basic|diluted)\)?$"                     # BURL: 'Common stock - basic' under a per-share or a share-count heading


def norm(s):
    s = re.sub(r"\s+", " ", (s or "").replace("’", "'")).strip().lower()
    s = s.replace("non-controlling", "noncontrolling")   # ESI: 'Net income attributable to non-controlling interests'
    s = re.sub(r"\s*\((\d|[a-z])\)", "", s).strip()   # footnote markers: 'net income (1)', 'retained earnings(1)(2)' (SCL)
    return s if re.search(r"[a-z0-9]", s) else ""       # ')' left from an unlabeled subtotal row (SCL) is no label


# ------------------------------------------------------------------ locate filings
def discover(src):
    """-> {("10-K", fy) | ("10-Q", fy, q) | ("Q4PR", fy): [md paths]} ; fy is 4-digit fiscal year from the file label"""
    found = {}
    man = os.path.join(src, "_manifest.json")
    paths = []
    if os.path.exists(man):
        m = json.load(open(man))
        for it in m.get("items", {}).values():
            for f in it.get("files", []):
                if f.endswith(".md"):
                    paths.append(os.path.join(src, f))
    paths += glob.glob(os.path.join(src, "**", "_md", "*.md"), recursive=True)
    for p in sorted(set(paths)):
        if not os.path.exists(p):
            continue
        b = os.path.basename(p)
        m = re.search(r"\b(\d{4}) 10-K\b", b)
        if m:
            found.setdefault(("10-K", int(m.group(1))), []).append(p); continue
        # /collect-documents names: "DXCM 2024 Q1 10-Q", "2024 Q4 DXCM release ..."; folders gathered before 2026-11: "Q1 24 ..."
        m = re.search(r"\b(?:Q([1-3]) (\d{2})|(\d{4}) Q([1-3])) 10-Q\b", b)
        if m:
            fy = 2000 + int(m.group(2)) if m.group(2) else int(m.group(3))
            found.setdefault(("10-Q", fy, int(m.group(1) or m.group(4))), []).append(p); continue
        m = re.search(r"\b(?:Q4 (\d{2})|(\d{4}) Q4) .*release", b, re.I)
        if m:
            found.setdefault(("Q4PR", 2000 + int(m.group(1)) if m.group(1) else int(m.group(2))), []).append(p)
    return found


# ------------------------------------------------------------------ mapping rules
# Each mapper returns {role: [[filing label, value, tag], ...]}; tag = "primary" | "fold" | "fallback".
# "fold" = a separately reported line deliberately folded into a broader model row (logged as a judgment call).
# "fallback" = the line didn't match any rule and was put in the section's catch-all row (logged; review it).

def apply_overrides(stmt, label, overrides):
    for o in overrides:
        if o.get("statement", stmt) == stmt and re.search(o["pattern"], label, re.I):
            return o["role"]
    return None


# ------------------------------------------------------------------ income statement
# Opex lines, in order (first match wins). Each one gets its own model row (house default: one row per common
# item); a line no rule knows goes to Other Operating Expense as a logged fallback.
OPEX_RULES = [
    (r"in-process research", "RD", "fold"), (r"research and development|research, development|^r&d|^product development", "RD", "primary"),
    (r"selling, general|sales, general|^sg&a|selling, administrative|selling and administrative", "SGA", "primary"),
    (r"sales and marketing|selling and marketing|marketing and sales|^marketing|^selling|^sales$", "SM", "primary"),
    (r"general and administrative|general, and administrative|^administrative", "GA", "primary"),
    (r"amortization of (acquired |purchased |acquisition-related )?(intangible|developed technology)|^amortization|(purchased|acquired) intangibles? amortization", "AMORT", "primary"),
    (r"^depreciation", "ISDA", "primary"),
    (r"restructuring|severance|reorganization|exit costs", "RESTR", "primary"),
    (r"impairment|write-down|write-off|writedown", "IMPAIR", "primary"),
    (r"acquisition|integration|transaction|merger|separation|divestiture-related", "ACQEXP", "primary"),
    (r"litigation|legal settlement|legal (charges|costs|reserve)|settlement", "LITIG", "primary"),
    (r"(gain|loss).*(sale|disposal|divestiture)|(sale|disposal) of (assets|business|property)", "GAINOP", "primary"),
    (r"other operating|other (expense|income|charges|costs)|^other, net|^other$|special (charge|item)", "OTHOPEX", "primary"),
]
COST_RE = r"^(total )?costs? of |^cost of"
OI_RE = r"(operating \(?(income|loss|profit|earnings)\)?( \(?(income|loss|profit)\)?)?)|(income \(loss\) from operations)|(loss from operations)|(income from operations)|((loss|income) from operations)|(\(?(loss|income)\)? \(?(loss|income)\)? from operations)"   # NTRA: '(Loss) income from operations'; 2018 misprints it 'Loss income from operations'
# FMC: no line is called operating income; 'Income (loss) from continuing operations before non-operating pension ...,
# interest expense, net and income taxes' is income before interest and taxes (one year's filings drop the word 'before')
EBIT_RE = r"(net )?\(?(income|earnings|loss)\b.*\b(?<!noncontrolling )(?<!minority )interest\b.*\band (income )?taxes$"
TOPEX_RE = r"total operating (costs?|expenses)|total costs?,? (and )?(operating )?expenses|total expenses"   # COHR: 'Total Costs, Expenses and Other Expense'
REV_TOTAL_RE = r"(total |net )*(sales|revenues?) and (other )?(operating )?revenues?(,? net)?"   # CVNA: 'Net sales and operating revenues'
OTHER_NET_RE = r"other (non-?operating )?\(?(income|expense)s?\)?( \(?(income|expense)s?\)?)?(,| -| –| —)? ?net$"   # 'Other income - net', 'Other (income) expense, net'
NONOP_RULES = [
    (r"^financ(e|ial|ing) (expenses?|costs?)\b|^interest expense|interest expense, net|^interest and debt expense|^interest, net|^interest \((income|expense)\) ?/? ?(expense|income)|^net interest (and other financing )?expenses?|^interest and (other )?financing (expenses?|costs?)", "INTEXP"),   # NKE: a net line; VVV: 'Net interest and other financing expenses'
    (r"^interest income(?!.*other)|^interest \(income\)$|^investment income|^interest and investment income", "INTINC"),
    (r"extinguishment", "DEBTEXT"),
    (r"equity in (net )?(earnings|income|loss|losses)|equity method|equity income|(earnings|income) (from|of) (equity|unconsolidated|affiliates)", "EQAFF"),
    (r"(gain|loss).*(investment|securities|equity interests)|investment (gains|losses)|unrealized", "GAININV"),
]


def opex_role(l):
    for pat, role, tag in OPEX_RULES:
        if re.search(pat, l): return role, tag
    return None


def expense_first(l):
    """'other non-operating expense (income), net' -> True: a positive number is a cost"""
    pe = min([x for x in (l.find("expense"), l.find("loss"), l.find("charge")) if x >= 0], default=-1)
    pi = min([x for x in (l.find("income"), l.find("gain"), l.find("benefit")) if x >= 0], default=-1)
    return pe >= 0 and (pi < 0 or pe < pi)


def solve_signs(items, base, target, tol, exact=TOL):
    """items [[lab, value, tag]] with default signs already applied: flip the fewest so base + sum == target"""
    from itertools import combinations
    n = len(items)
    if target is None or n == 0: return items
    hint = [(-1 if expense_first(norm(a)) else 1 if re.search(r"income|gain|benefit", norm(a)) else 0) for a, _, _ in items]
    for t in (exact, tol):                        # an exact tie first (at the filing's precision); a rounding-sized one only if nothing ties exactly
        for k in range(0, min(n, 4) + 1):
            ok = []
            for flip in combinations(range(n), k):
                vals = [-v if i in flip else v for i, (_, v, _) in enumerate(items)]
                if abs(base + sum(vals) - target) <= t:     # several ways to tie: the one that agrees with the labels
                    ok.append((sum(1 for h, v in zip(hint, vals) if h and v and (v > 0) == (h > 0)), vals))
            if ok:
                vals = max(ok, key=lambda o: o[0])[1]
                return [[a, v, tg] for (a, _, tg), v in zip(items, vals)]
    return items


def is_pretax(l):
    return "before income tax" in l or "before provision for income taxes" in l or "before taxes" in l or "before tax" in l or "pretax" in l or "pre-tax" in l \
        or bool(re.search(r"before (\(?(benefit|provision)\)?( from| for)?\)? )+income tax", l))   # CRM: 'Income before benefit from (provision for) income taxes'; NVDA: 'Income before income tax'


def next_label(rows, n):
    return next((norm(l2) for l2, _ in rows[n + 1:] if norm(l2)), "")


def map_is(rows, ov, tol=TOL, exact=TOL):
    out, state, chk, sub, share_hd = {}, "REV", {}, None, False
    add = lambda role, lab, v, tag="primary": out.setdefault(role, []).append([lab, v, tag])
    rev_parts, cost_parts, opex, nonop, post, nonop_raw = [], [], [], [], [], []
    seg = []                                           # opex values (overrides too) since gross profit / the last opex subtotal
    after_rev = []                                     # other lines printed after the revenue total and above the costs
    # NKE: no operating income line; what follows the opex subtotal (interest, other) is non-operating
    has_oi = any(vals and (re.match(OI_RE, norm(lab)) and "before" not in norm(lab) or re.match(EBIT_RE, norm(lab))) for lab, vals in rows)
    # BURL: no operating income line, and interest, debt extinguishment and other income sit inside 'Total costs and expenses'
    # ROL 10-Ks to 2018: the cost total is an unlabeled row straight above the pre-tax line
    # (only with no gross profit line: under gross profit an unlabeled total is the operating expenses' own, GPC 10-Qs 2016-17)
    has_gp = any(vals and re.match(r"gross (profit|margin)", norm(lab)) for lab, vals in rows)
    unl_tot = not has_oi and not has_gp and any(vals and not norm(lab) and is_pretax(next_label(rows, n)) for n, (lab, vals) in enumerate(rows))
    in_tot = not has_oi and (unl_tot or any(vals and re.match(TOPEX_RE, norm(lab)) for lab, vals in rows))
    inop = []                                          # those lines: non-operating, signed like the costs around them
    no_tot = not has_oi and not in_tot                 # CVNA: no cost total either; below gross profit the same split, down to the pre-tax line
    no_tax = no_tot and not any(vals and re.search(r"\btax", norm(lab)) for lab, vals in rows)   # CVNA as an LLC: no tax and no pre-tax line; the net loss is the pre-tax loss
    # ROL 10-Qs: no gross profit line either; the cost list runs from revenue straight to the pre-tax line
    no_gp = no_tot and not has_gp
    # CE: every cost is printed as a negative in parentheses ('Cost of sales (7,592)'), so each line already carries its
    # sign; read from the first cost-of-sales line. The subtotals still decide (solve_signs) where a line disagrees.
    neg = next((vals[0] < 0 for lab, vals in rows if vals and re.search(COST_RE, norm(lab))), False)
    eps_hd = ""                                        # the per-share heading we are under, such as 'Earnings (loss) per common share - basic'
    eps_sub = None                                     # THC: under a bare 'Basic' / 'Diluted' heading inside the per-share block
    disc_hd, disc_parts = False, []                    # THC: under 'Discontinued operations:', the lines that add to its subtotal
    cost_block = False                                 # WEX: inside a 'Cost of services' heading's block that ends in its own 'Total cost of services'
    for n, (lab, vals) in enumerate(rows):
        l = norm(lab)
        if not l:                                      # an unlabeled subtotal
            if unl_tot and vals and "TOPEX" not in chk and state in ("COST", "OPEX") and is_pretax(next_label(rows, n)) \
                    and abs(abs(vals[0]) - abs(chk.get("COGS_TOTAL", sum(v for _, v in cost_parts)) - sum(seg))) <= tol:   # ROL: the lines above add to it
                chk["TOPEX"] = vals[0]; chk["TOPEX_LABEL"] = "the unlabeled cost total"; state = "NONOP"; seg = []; continue
            if eps_sub and vals: chk.setdefault(eps_sub, vals[0])   # THC: the per-share total under 'Basic', after its
            continue                                   # continuing and discontinued parts, has no label
        if not vals or l.endswith(":") and all(v == 0 for v in vals):   # a heading: 'Cost of sales:' (a stray '-' parses as 0)
            eps_sub = {"basic": "EPSB", "diluted": "EPSD"}.get(l.rstrip(":")) if eps_hd or eps_sub else None
            disc_hd = l.startswith("discontinued operations")
            share_hd = bool(re.search(r"weighted.average|\bshares\b", l))   # 'Weighted average shares outstanding:'
            eps_hd = l if re.search(r"per (common |ordinary )?share", l) else ""
            cost_block = bool(re.search(COST_RE, l)) and any(v2 and norm(l2).startswith("total cost") for l2, v2 in rows[n + 1:])
            if re.search(COST_RE, l): sub = "COST"
            elif re.search(r"revenue|sales", l) and state == "REV": sub = "REV"
            elif re.search(r"operating expenses|costs and expenses|expenses", l): sub = "OPEX"
            continue
        x = vals[0]
        r = apply_overrides("IS", lab, ov)
        if r:
            add(r, lab, (x if neg else -x) if r in OPEX_ROLES + ["COGS"] else x, "override")
            if r in OPEX_ROLES: seg.append(-x)
            continue
        if l.startswith("shares used") or l.startswith("weighted average") or "shares outstanding" in l or "weighted-average" in l:
            if "basic and diluted" in l:
                chk.setdefault("SB", x); chk.setdefault("SD", x)
            elif "basic" in l: chk.setdefault("SB", x)
            elif "dilut" in l: chk.setdefault("SD", x)
            elif re.fullmatch(r"weighted[- ]average (number of )?(common )?shares outstanding", l): chk.setdefault("SB", x)   # SNDR 2017: the basic count, named without 'basic'; a diluted line follows
            elif "per share" in l and ("loss" in l or "income" in l or "earnings" in l):   # PODD 2016-18: one 'shares used in calculating net loss per share' line = basic and diluted
                chk.setdefault("SB", x); chk.setdefault("SD", x)
            continue
        if share_hd and (l.startswith("basic") or l.startswith("diluted") or re.search(BY_CLASS, l) and not PER_SHARE.search(l)):   # bare 'Basic' / 'Diluted' share counts; BURL: 'Common stock - basic'
            if "basic and diluted" in l: chk.setdefault("SB", x); chk.setdefault("SD", x)
            elif "dilut" in l: chk.setdefault("SD", x)
            else: chk.setdefault("SB", x)
            continue
        if eps_hd and re.match(NI_START, l) and re.search(r"basic|dilut", l + " " + eps_hd):   # CE: under the heading 'Earnings (loss) per common share - basic'
            k = l if re.search(r"basic|dilut", l) else eps_hd                  # the total is 'Net earnings (loss) - basic': EPS, not net income
            if "basic" in k: chk.setdefault("EPSB", x)                         # FMC: only the heading says basic / diluted; the line is
            if "dilut" in k: chk.setdefault("EPSD", x)                         # 'Net income (loss) attributable to ... stockholders'
            continue
        if PER_SHARE.search(l) or l.startswith("basic") or l.startswith("diluted") or eps_hd and re.search(BY_CLASS, l):   # WAT: 'Net income per basic common share'; BURL: 'Common stock - diluted' under 'Net income per common share:'
            if "dividend" not in l and "continuing" not in l and "discontinued" not in l:
                if "basic and diluted" in l: chk.setdefault("EPSB", x); chk.setdefault("EPSD", x)
                elif "dilut" in l: chk.setdefault("EPSD", x)
                elif "basic" in l: chk.setdefault("EPSB", x)
            continue
        if l.startswith("gross profit") or l.startswith("gross margin"):
            chk["GP"] = x; state = "OPEX"; seg = []; continue
        if re.match(TOPEX_RE, l) \
                or state == "OPEX" and l.startswith("total") and seg and abs(x + sum(seg)) <= tol:   # ABT: 'Total Operating Cost and Expenses'; NKE: 'Total selling and administrative expense' = the lines above; WAT: 'Total costs and operating expenses'
            chk["TOPEX"] = x; chk["TOPEX_LABEL"] = lab; state = "OPEX" if has_oi else "NONOP"; seg = []; continue
        if is_pretax(l):
            chk["PRETAX"] = x; state = "TAX"; continue
        if (re.match(OI_RE, l) or re.match(EBIT_RE, l)) and state not in ("TAX", "POST", "DONE"):   # THC: 'Income (loss) from operations' under
            chk["OI"] = x; state = "NONOP"; continue                      # 'Discontinued operations:' is not operating income
        if state == "OPEX" and no_tax and "GP" in chk and re.fullmatch(NI_RE, l):   # CVNA as an LLC: net loss straight after the cost lines
            chk["NI"] = x; state = "DONE"
            if len(vals) >= 4: chk["NI_YTD"] = vals[2]
            continue
        if state in ("REV", "COST", "OPEX"):
            if cost_block:                             # WEX: every line down to the block's total is part of it, 'Depreciation and
                state = "COST" if state == "REV" else state   # amortization' included: the total carries it, so it is not an operating expense too
                if l.startswith("total cost"): chk["COGS_TOTAL"] = x; cost_block = False; sub = None
                else: cost_parts.append([lab, x])
                continue
            if sub == "COST" and not re.search(COST_RE, l) and not opex_role(l) or re.search(COST_RE, l):
                state = "COST" if state == "REV" else state
                if l.startswith("total cost") or l in ("cost of sales", "cost of revenue", "cost of revenues", "cost of goods sold", "cost of products sold"):
                    chk["COGS_TOTAL"] = x
                else: cost_parts.append([lab, x])
                continue
            nr = next((rl for pat, rl in NONOP_RULES if re.search(pat, l)), "OTHINC" if re.match(OTHER_NET_RE, l) else None) if (in_tot or no_tot and ("GP" in chk or no_gp)) and state != "REV" else None
            if nr:                                     # BURL: inside the cost total, so a positive number is a cost
                inop.append([nr, lab, x if neg else -x, "primary"]); seg.append(-x); continue
            o = opex_role(l)
            if state == "REV" and (not o or o[0] in ("OTHOPEX", "GAINOP") or l == "sales" and "REV_TOTAL" not in chk and not rev_parts) and sub != "OPEX":   # 'Other' revenue; VVV: a bare 'Sales' first line
                if l.startswith("total") or l in ("revenue", "revenues", "net revenue", "net revenues", "net sales", "total net sales", "sales",
                                                  "operating revenues", "net operating revenues") \
                        or re.fullmatch(REV_TOTAL_RE, l) and rev_parts and abs(sum(v for _, v in rev_parts) - x) <= tol:   # CVNA: the total of the revenue lines above it
                    chk["REV_TOTAL"] = x
                elif "REV_TOTAL" in chk:
                    # THC: 'Grant income', 'Equity in earnings of unconsolidated affiliates', 'Revenue from contract
                    # termination' printed after the revenue total and above the cost list: inside operating income, but
                    # not revenue. Decided below by the operating-income tie: a later total may already hold the line
                    # ('Net sales / Membership and other income / Total revenues')
                    after_rev.append([(o or ("OTHOPEX",))[0], lab, x, "fold"])
                else: rev_parts.append([lab, x])
                continue
            state = "OPEX"
            role, tag = o or ("OTHOPEX", "fallback")
            opex.append([role, lab, x if neg else -x, tag]); seg.append(-x)   # costs are positive in a cost list (unless printed negative, CE); solve_signs fixes the rest
            continue
        if state == "NONOP":
            if l.startswith("total other") or l.startswith("total non-operating") or l.startswith("total nonoperating") or l.startswith("other income (expense), net:"):
                continue
            if re.fullmatch(NI_RE, l):               # no pre-tax line (e.g. a company paying no tax)
                chk["NI"] = x; state = "DONE"
                if len(vals) >= 4: chk["NI_YTD"] = vals[2]
                continue
            raw = [(norm(a).split(" ")[0].rstrip(","), v) for _, a, v, _ in nonop_raw]   # NVDA: 'Other, net' under 'Other income (expense), net': the first word is 'other'
            raw_s = [(norm(a).split(" ")[0], -v if expense_first(norm(a)) else v) for _, a, v, _ in nonop_raw]   # PODD 2016-19: 'Interest expense' printed positive, then 'Interest expense and other income, net'
            first = l.split(" ")[0].rstrip(",")
            if re.search(r"\bnet\b|total", l) and any((abs(abs(sum(v for _, v in raw[-k:])) - abs(x)) <= exact or
                                                      abs(abs(sum(v for _, v in raw_s[-k:])) - abs(x)) <= exact) and
                                                     (l.startswith("total") or any(w == first for w, _ in raw[-k:])) for k in sorted({*range(2, min(4, len(raw)) + 1), len(raw)} - {0, 1})):   # STX: or of every line since operating income (six of them)
                continue                             # 'Interest expense, net' under interest income + interest expense; JKHY: 'Total Interest Income (Expense)' under the two
            nonop_raw.append([None, lab, x, None])
            role = next((rl for pat, rl in NONOP_RULES if re.search(pat, l)), "OTHINC")
            if role == "OTHINC" and opex_role(l) and opex_role(l)[0] in ("RESTR", "IMPAIR", "LITIG", "ACQEXP"):
                tag = "fold"
            else: tag = "primary"
            nonop.append([role, lab, -x if expense_first(l) and not neg else x, tag])
            continue
        if state == "TAX":
            if re.fullmatch(NI_RE, l):               # ROL: the tax lines under a 'Provision for income taxes' heading end in an
                chk["NI"] = x; state = "DONE"        # unlabeled or 'Total provision' row: net income follows; tax = pre-tax - net income
                if len(vals) >= 4: chk["NI_YTD"] = vals[2]
                continue
            if "tax" in l:
                chk["TAX_RAW"] = x; chk["TAX_LABEL"] = l; state = "POST"
            continue
        if state in ("POST", "DONE"):
            if "noncontrolling" in l or "minority" in l:
                if "including" in l and re.match(NI_START, l): chk.setdefault("NI", x); state = "DONE"
                elif re.fullmatch(NI_RE + " before noncontrolling interests?", l):   # CNXC 2022-23: 'Net income before non-controlling interest' is consolidated
                    if "NI" not in chk and len(vals) >= 4: chk["NI_YTD"] = vals[2]   # net income; 'Less: ...' and the parent's line follow
                    chk.setdefault("NI", x); state = "DONE"
                elif state == "DONE": chk["NCI_RAW"] = [lab, x]; chk.setdefault("NCI_RAWS", []).append([lab, x])   # WEX: two lines (the minority share, then 'Accretion of non-controlling interest')
                continue
            if "preferred" in l and "dividend" in l or "preferred stock" in l:
                chk["PREF_RAW"] = [lab, x]; chk.setdefault("PREF_RAWS", []).append([lab, x]); continue   # CVNA 2017-18: two lines (the dividends, then the accretion of the beneficial conversion feature)
            if re.search(r"available to (the )?common|attributable to (the )?common|to (the )?common (stock|share)holders", l):   # COHR: '... Available to the Common Shareholders'
                chk["NI_COMMON"] = x
                if "NI" not in chk and "NCI_RAW" not in chk and "PREF_RAW" not in chk and re.match(NI_START, l):
                    chk["NI"] = x                    # ESI Q1-Q2 21: no 'Net income' line, and no NCI or preferred: to common = consolidated
                    if len(vals) >= 4: chk["NI_YTD"] = vals[2]
                    state = "DONE"
                continue
            if re.match(NI_START, l) and ("attributable" in l or "available to" in l):   # CE 2022-25: 'Net earnings (loss) available to Celanese Corporation'
                if "NI" in chk: chk["NI_PARENT"] = x
                else: chk["NI"] = x; chk["NI_PARENT"] = x
                state = "DONE"; continue
            if re.fullmatch(NI_RE, l):
                if "NI" not in chk:
                    chk["NI"] = x
                    if len(vals) >= 4: chk["NI_YTD"] = vals[2]
                state = "DONE"; continue
            if state == "POST":
                if re.search(r"continuing operations", l) and ("discontinued" not in l or re.search(r"\bbefore (\w+ )*discontinued", l)):
                    chk["CONT"] = x; continue          # THC: 'Income from continuing operations, before discontinued operations'
                if "discontinued" in l:
                    if disc_parts:                   # THC: the heading's pre-tax and tax lines, then this, their total
                        post = [p for p in post if p not in disc_parts]; disc_parts = []
                    disc_hd = False
                    parts = [p[2] for p in post if p[0] == "DISCOPS"]
                    if len(parts) >= 2 and abs(sum(parts) - x) <= tol: continue      # the parts' own subtotal (ABT 2016-19)
                    post.append(["DISCOPS", lab, x, "primary"]); continue
                if " before " in l and re.match(r"(net )?\(?(income|earnings|loss)", l): continue   # RH: 'Income before equity method investments', a subtotal between the tax line and the equity-method line
                if disc_hd:
                    post.append(["DISCOPS", lab, x, "primary"]); disc_parts.append(post[-1]); continue
                if re.search(NONOP_RULES[3][0], l): post.append(["EQAFF_AT", lab, -x if expense_first(l) and not neg else x, "primary"]); continue
                post.append(["DISCOPS" if "discontinued" in l else "EQAFF_AT", lab, x, "fallback"])
    # revenue / cost: prefer the reported total; if there is none, sum the parts
    if "REV_TOTAL" in chk: add("REV", "Total revenue", chk["REV_TOTAL"])
    else:
        for lab, x in rev_parts: add("REV", lab, x, "fold" if len(rev_parts) > 1 else "primary")
    if "COGS_TOTAL" in chk: add("COGS", "Cost of sales", chk["COGS_TOTAL"] if neg else -chk["COGS_TOTAL"])
    else:
        for lab, x in cost_parts: add("COGS", lab, x if neg else -x, "fold" if len(cost_parts) > 1 else "primary")
    rev, cogs = tot(out, "REV"), tot(out, "COGS")
    # signs from the company's own subtotals, never from labels alone
    oi = chk.get("OI")
    if after_rev and oi is not None:                   # THC: lines under the revenue total that are not in it. Detail of the
        def fit(ops):                                  # total is left out: kept only when operating income ties better with
            base = rev + cogs + tot(out, *OPEX_ROLES)  # them, or as well with fewer printed signs reversed (THC Q2 22:
            sol = solve_signs([[lab, v, t] for _, lab, v, t in ops], base, oi, tol, exact)   # without them, three small
            return (round(abs(base + sum(v for _, v, _ in sol) - oi), 6),                    # lines reversed tie too)
                    sum(1 for (_, _, v0, _), (_, v1, _) in zip(ops, sol) if v0 != v1))
        if fit(opex + after_rev)[0] <= tol and fit(opex + after_rev) < fit(opex): opex += after_rev
    tgt = chk.get("PRETAX", chk.get("NI") if no_tax else None)   # CVNA as an LLC: no tax line at all, so net income is the pre-tax result
    if inop and no_tot and ("TOPEX" in chk or tgt is None):   # a subtotal found by its sum (NKE), or no pre-tax line: operating costs, as before
        opex += [[o[0], lab, v, o[1]] for o, lab, v in ((opex_role(norm(lab)) or ("OTHOPEX", "fallback"), lab, v) for _, lab, v, _ in inop)]; inop = []
    if oi is None and "TOPEX" in chk:                  # no operating income line (NKE): gross profit - the opex subtotal
        base = rev + cogs + tot(out, *OPEX_ROLES)       # opex placed by label overrides is already in out
        opx = solve_signs([[lab, v, t] for _, lab, v, t in opex + inop], base, chk.get("GP", rev + cogs) - abs(chk["TOPEX"]), tol, exact)
        nonop = [[r, lab, v, t] for (r, _, _, _), (lab, v, t) in zip(inop, opx[len(opex):])] + nonop; opx = opx[:len(opex)]   # BURL: the total's non-operating lines are signed with it, then left out of operating income
        oi = chk["OI"] = round(base + sum(v for _, v, _ in opx), 6); chk["OI_DERIVED"] = True
        if inop: chk["OI_NONOP_IN_TOTAL"] = [lab for _, lab, _, _ in inop]
    elif oi is None and no_tot and ("GP" in chk or no_gp) and tgt is not None:   # CVNA: no operating income line and no cost total: gross profit - the operating lines
        base = rev + cogs + tot(out, *OPEX_ROLES)       # both groups are signed against the company's own pre-tax line
        opx = solve_signs([[lab, v, t] for _, lab, v, t in opex + inop], base + tot(out, *NONOP_ROLES), tgt, tol, exact)
        tied = abs(base + tot(out, *NONOP_ROLES) + sum(v for _, v, _ in opx) - tgt) <= tol
        nonop = [[r, lab, v, t] for (r, _, _, _), (lab, v, t) in zip(inop, opx[len(opex):])] + nonop; opx = opx[:len(opex)]
        if tied:                                       # no tie: no operating income, and the filing fails loudly
            oi = chk["OI"] = round(base + sum(v for _, v, _ in opx), 6); chk["OI_DERIVED"] = True
            chk["OI_NO_TOTAL"] = [[lab for _, lab, _, _ in opex], [lab for _, lab, _, _ in inop]]
    else: opx = solve_signs([[lab, v, t] for _, lab, v, t in opex], rev + cogs + tot(out, *OPEX_ROLES), oi, tol, exact)   # as above (CE: without it an override's amount was made up by flipping another line)
    for (role, _, _, _), (lab, v, t) in zip(opex, opx): add(role, lab, v, t)
    pre = chk.get("PRETAX")
    if pre is None and "TAX_RAW" not in chk: pre = chk.get("NI")
    nop = solve_signs([[lab, v, t] for _, lab, v, t in nonop], (oi or 0) + tot(out, *NONOP_ROLES), pre, tol, exact)
    for (role, _, _, _), (lab, v, t) in zip(nonop, nop): add(role, lab, v, t)
    ni = chk.get("NI")
    if pre is not None and ni is not None:
        psum = sum(v for _, _, v, _ in post)
        tax_exp = round(pre + psum - ni, 3)              # expense positive
        if post and "TAX_RAW" in chk and abs(abs(chk["TAX_RAW"]) - abs(tax_exp)) > tol:
            for sg in (-1, 1):                           # the tax line as an expense, then as a benefit (RH Q1 22)
                pst = solve_signs([[lab, v, t] for _, lab, v, t in post], pre + sg * abs(chk["TAX_RAW"]), ni, tol, exact)
                if abs(pre + sg * abs(chk["TAX_RAW"]) + sum(v for _, v, _ in pst) - ni) <= tol: break
            post = [[r, lab, v, t] for (r, _, _, _), (lab, v, t) in zip(post, pst)]
            tax_exp = round(pre + sum(v for _, _, v, _ in post) - ni, 3)
        for role, lab, v, t in post: add(role, lab, v, t)
        raw = chk.get("TAX_RAW", 0.0)
        if abs(abs(raw) - abs(tax_exp)) > tol and "TAX_RAW" in chk:
            chk["TAX_MISMATCH"] = [raw, tax_exp]
        out["TAX"] = [["Income tax (expense) benefit", -tax_exp, "primary"]]
    # what belongs to minority holders / preferred: sign so that NI + NCI + PREF = NI to common
    target = chk.get("NI_COMMON", chk.get("NI_PARENT"))
    for key, role in (("NCI_RAW", "NCI_IS"), ("PREF_RAW", "PREFDIV")):
        if key not in chk: continue
        raws = chk.get(key + "S", [])
        raws = [r for r in raws if r[1]] if len(raws) > 1 else []      # WEX: every minority line is kept (a zero one adds nothing); CVNA: every preferred line too
        for lab, x in (raws or [chk[key]]):
            add(role, lab, -abs(x) if x > 0 or "less" in norm(lab) else x)
    if target is not None and ni is not None and len(out.get("NCI_IS", [])) > 1:   # WEX: several minority lines, each with its own sign
        fixed = solve_signs(out["NCI_IS"], ni + tot(out, "PREFDIV"), target, exact, exact)
        if abs(ni + tot(out, "PREFDIV") + sum(v for _, v, _ in fixed) - target) <= exact: out["NCI_IS"] = fixed
    if target is not None and ni is not None and (out.get("NCI_IS") or out.get("PREFDIV")):
        got = ni + tot(out, "NCI_IS", "PREFDIV")
        if abs(got - target) > exact:                  # SCL: a 0.05 minority loss printed positive is inside the rounding tolerance
            for role in ("NCI_IS", "PREFDIV"):
                if out.get(role) and abs(ni + tot(out, "NCI_IS", "PREFDIV") - 2 * tot(out, role) - target) < abs(ni + tot(out, "NCI_IS", "PREFDIV") - target) - 1e-9:
                    out[role] = [[a, -v, t] for a, v, t in out[role]]
    chk["PRETAX_USED"] = pre
    return out, chk


def shares_from_note(text):
    """(basic, diluted) first-column weighted-average shares from the first such rows anywhere in the filing (NKE prints
    them only in the EPS note); (None, None) unless both are found"""
    sb = sd = sd_at = None
    rows = [(lab, v, norm(lab)) for lab, v in (parse_row(x) for x in text.split("\n") if x.lstrip().startswith("|"))]
    for n, (lab, v, l) in enumerate(rows):
        if v and re.search(r"weighted.average\b.*\bshares\b.*\bbasic and diluted", l) and "per share" not in l:   # CNXC 2020 (carve-out):
            sb = sb if sb is not None else v[0]; sd = sd if sd is not None else v[0]; continue                  # one row, 'Weighted average common shares (basic and diluted)'
        if v and re.match(r"shares\s*[-–—]\s*diluted", l): sd = sd if sd is not None else v[0]; continue   # FMC: 'Shares – diluted basis'
        m = v and re.match(r"denominator for (basic|diluted)\b.*\bper share", l)   # COHR Q3 18: 'Denominator for basic income per share - weighted average shares'
        if m:
            if m.group(1) == "basic": sb = sb if sb is not None else v[0]
            else: sd = sd if sd is not None else v[0]
            continue
        if not v or not (re.search(r"weighted.average\b.*\bshares\b.*\boutstanding", l)   # FMC: '... number of shares of common stock outstanding - Basic'
                         or re.fullmatch(r"(basic |diluted )?weighted.average (common )?shares", l)): continue   # COHR: 'Weighted average shares', 'Diluted weighted average common shares'
        if "dilut" in l:
            if sd is None: sd, sd_at = v[0], n
        else: sb = sb if sb is not None else v[0]
    if sb is None and sd_at is not None:               # COHR loss periods: one count row, then 'Basic loss per common share' and 'Diluted loss per common share'
        after = [l for _, _, l in rows[sd_at + 1:sd_at + 5]]
        if all(any(re.match(k + r"\b.*\bper\b.*\bshare", l) for l in after) for k in ("basic", "diluted")): sb = sd
    return (sb, sd) if sb is not None and sd is not None else (None, None)


OPEX_ROLES = ["RD", "SGA", "SM", "GA", "AMORT", "RESTR", "IMPAIR", "ACQEXP", "LITIG", "GAINOP", "OTHOPEX", "ISDA"]
NONOP_ROLES = ["OTHINC", "GAININV", "DEBTEXT", "EQAFF", "INTINC", "INTEXP"]
POST_ROLES = ["EQAFF_AT", "DISCOPS"]


# ------------------------------------------------------------------ balance sheet
LT_ASSET_RE = r"property|equipment|capitalized software|goodwill|intangible|right-of-use|operating lease|deferred (income )?tax|^other assets|long-term|non-?current|equity method"
LT_LIAB_RE = r"deferred (income )?tax|long-term|non-?current|pension|retirement|^other liabilities|tax receivable"
DEBT_WORDS_RE = r"debt|borrowing|term loan|\bnotes\b|convertible|credit facilit|line[- ]of[- ]credit"
def map_bs(rows, ov):
    out, chk, sect, sub, subnet = {}, {}, "CA", None, True
    add = lambda role, lab, v, tag="primary": out.setdefault(role, []).append([lab, v, tag])
    # WEX 2016-17: a balance sheet with no current / long-term split. A line is placed by what it names.
    no_tca = not any(norm(a).startswith("total current assets") for a, _ in rows)
    no_tcl = not any(norm(a).startswith("total current liabilities") for a, _ in rows)
    if no_tca and no_tcl: chk["UNCLASSIFIED"] = True
    for n, (lab, vals) in enumerate(rows):
        l = norm(lab); x = vals[0] if vals else None
        if not l:                                      # unlabeled: total assets when liabilities follow (ABT), else a subtotal
            nxt = [norm(a) for a, _ in rows[n + 1:] if norm(a)][:3]       # a repeated 'December 31' header may sit between
            if x is not None and "TA" not in chk and any(t.startswith("liabilities") for t in nxt): chk["TA"] = x; sect = "CL"
            continue
        if x is None:                                  # a heading such as 'Inventories:' or 'Property and equipment, at cost:'
            sub, subnet = l, True                      # UHS 10-Ks: does the heading's block (up to the next heading or total assets) print a labeled net / total line?
            if "property" in l:
                end = next((k for k in range(n + 1, len(rows)) if norm(rows[k][0]) and (not rows[k][1] or rows[k][1][0] is None or norm(rows[k][0]).startswith("total assets"))), len(rows))
                subnet = any(v and v[0] is not None and re.search(r"\bnet\b|^total", norm(a)) for a, v in rows[n + 1:end])
        elif l.startswith("total") or l.startswith("net ") or sub and "property" in sub and re.search(r"\bnet$", l): sub = None   # the heading's block ends at its total / net line (SCL: 'Property, plant and equipment, net')
        if l == "total" and x is not None:             # SNDR 2017-18: both grand totals are a bare 'TOTAL'; one inside a block stays a subtotal
            nxt = [norm(a) for a, _ in rows[n + 1:] if norm(a)][:3]
            if "TA" not in chk and any(t.startswith("liabilities") for t in nxt): chk["TA"] = x; sect = "CL"; continue
            if "TA" in chk and abs(x - chk["TA"]) <= TOL: chk["TLE"] = x; continue
        if l.startswith("total current assets"): chk["TCA"] = x; sect = "NCA"; continue
        if l.startswith("total assets"): chk["TA"] = x; sect = "CL"; continue
        if l.startswith("total current liabilities"): chk["TCL"] = x; sect = "NCL"; continue
        if l.startswith("total liabilities and") or l.startswith("total liabilities, ") or l.startswith("total liabilities & "): chk["TLE"] = x; continue
        if l.startswith("total liabilities"): chk["TL"] = x; sect = "MEZZ"; continue
        if re.match(r"total (stockholders|shareholders)'? ?(\((deficit|equity)\) )?\(?(equity|deficit|investment)|total .* (stockholders|shareholders)'? ?(\((deficit|equity)\) )?\(?(equity|deficit|investment)", l) \
                or re.match(r"total (net )?parent('s)?( company)? (net )?(equity|investment)", l):   # CNXC 2020, a carve-out: 'Total Parent equity' stands in for shareholders' equity
            chk.setdefault("EQ", x); sect = "POSTEQ"; continue
        if x is not None and sect == "EQ" and re.fullmatch(r"(stockholders|shareholders)'? ?(\((deficit|equity)\) )?(equity|deficit)", l):   # VVV: the equity total printed without 'Total'
            chk.setdefault("EQ", x); sect = "POSTEQ"; continue
        if l.startswith("total equity") or l.startswith("total deficit"): chk["EQ_TOTAL"] = x; continue
        if l.startswith("total") and x is not None and (sect in ("CA", "NCA", "CL", "NCL") or sect == "MEZZ" and out.get("MEZZ")): continue   # a sub-total (e.g. "Total debt"; SNDR: 'Total temporary equity' under its lines)
        if x is None:
            if re.search(r"temporary equity|mezzanine", l) and sect == "NCL": sect = "MEZZ"   # SNDR before its IPO: a 'TEMPORARY EQUITY' block and no total-liabilities line
            if (re.search(r"(stockholders|shareholders)'? ?(\((deficit|equity)\) )?\(?(equity|deficit|investment)", l) or re.match(r"equity\b", l)) and sect in ("NCL", "MEZZ"): sect = "EQ"   # VVV: "Stockholders' (deficit) equity"; RH 2019: "Stockholders' (deficit):"; SCL: 'Equity (Note 10):', no total-liabilities line
            continue
        if sect in ("NCL", "MEZZ") and re.match(r"(common|ordinary) (stock|shares)\b", l) and not re.search(r"liabilit|warrant|redeem|redemption", l):
            sect = "EQ"                                # CE 2025: no equity heading and no total-liabilities line; equity starts at 'Common stock'
        r = apply_overrides("BS", lab, ov)
        if r: add(r, lab, x, "override"); continue
        if sub and sub.startswith("inventor") and sect == "CA": add("INV", lab, x); continue          # finished goods, materials...
        if sub and "property" in sub and sect == "NCA" and not subnet: add("PPE", lab, -abs(x) if "accumulated" in l or l.startswith("less") else x); continue   # UHS 10-Ks: classes under 'Property and Equipment', subtotals and net unlabeled: the labeled lines add up to the net
        if sub and "property" in sub and sect == "NCA" and not l.startswith("less"): continue    # gross parts of net PP&E
        s = sect
        if sect == "CA" and no_tca and re.search(LT_ASSET_RE, l): s = "NCA"
        elif sect == "CL" and no_tcl and re.search(LT_LIAB_RE + "|" + DEBT_WORDS_RE, l) and not re.search(r"short-term|\bcurrent\b", l):
            s = "NCL"
            if re.search(DEBT_WORDS_RE, l): add("LTDEBT", lab, x); continue   # 'Notes outstanding, net', '... term loans, net'
        if s == "CA":
            if l.startswith("cash and cash equivalents") or l.startswith("cash, cash equivalents") or l in ("cash", "cash and equivalents"): add("CASH", lab, x)
            elif re.match(r"short-term (marketable|investments)|marketable securities|^investments$|^short-term investments|^investments,? current", l): add("STSEC", lab, x)
            elif "receivable" in l and "tax" not in l: add("AR", lab, x)
            elif re.search(r"\binventor(y|ies)\b", l): add("INV", lab, x)   # CVNA: 'Vehicle inventory'
            elif l.startswith("prepaid"): add("PRE", lab, x)
            elif l.startswith("other current assets") or l.startswith("other current"): add("OCA", lab, x)
            elif re.search(r"tax|held for sale|restricted cash|deferred|contract assets|derivative", l): add("OCA", lab, x, "fold")
            elif sub and "receivable" in sub: add("AR", lab, x, "fold")   # SNDR Q1 17: 'Trade', 'Managed freight', 'Other' under 'Receivables:'
            else: add("OCA", lab, x, "fallback")
        elif s == "NCA":
            if ("property" in l and "equipment" in l) or l.startswith("property, plant") or "pp&e" in l: add("PPE", lab, x)
            elif "finance lease" in l: add("PPE", lab, x, "fold")
            elif "right-of-use" in l or "operating lease" in l: add("ROU", lab, x)
            elif l.startswith("goodwill"): add("GWI", lab, x)
            elif "and other assets" in l: add("OTHA", lab, x, "fallback")     # 'Intangibles and other assets' (combined)
            elif "intangible" in l or "accumulated amortization" in l or re.match(r"trade ?names?\b|trademarks?\b|franchises?\b|customer relationships\b", l): add("GWI", lab, x)   # BURL: 'Tradenames'; CHTR: 'Franchises', 'Customer relationships, net'
            elif "accumulated depreciation" in l: add("PPE", lab, x)
            elif l.startswith("deferred tax") or l.startswith("deferred income tax") or l in ("tax assets", "income tax assets"): add("DTA", lab, x)
            elif re.search(r"investment|marketable securities|equity method|affiliates", l): add("LTINV", lab, x)
            elif "held for sale" in l: add("OTHA", lab, x, "fold")
            elif l.startswith("other assets") or l.startswith("other long-term assets") or l.startswith("other non-current assets") or l.startswith("other noncurrent assets"): add("OTHA", lab, x)
            else: add("OTHA", lab, x, "fallback")
        elif s == "CL":
            if l.startswith("accounts payable") or l.startswith("trade payable") or l.startswith("trade accounts payable"): add("AP", lab, x)
            elif l.startswith("accrued payroll") or "compensation" in l or "employee" in l or "salaries" in l: add("PAY", lab, x)
            elif re.search(r"income tax|taxes payable|accrued taxes", l): add("TAXPAY", lab, x)
            elif any(k in l for k in ("debt", "borrowing", "convertible", "notes payable", "senior notes", "commercial paper", "credit facilit", "promissory note", "floor plan", "revolving", "term loan")) or re.search(r"\bloans?\b", l): add("CURDEBT", lab, x)   # CVNA: 'Floor plan facility', 'Short-term revolving facilities'
            elif "finance lease" in l or "capital lease" in l: add("CURDEBT", lab, x, "fold")   # 'capital lease': the name before 2019 (SNDR)
            elif "operating lease" in l: add("OPLLC", lab, x)
            elif re.search(r"deferred revenue|contract liabilit|unearned revenue|customer deposits|deferred income", l): add("CLOTH", lab, x)
            elif l.startswith("accrued") or l.startswith("other accrued"): add("ACCR", lab, x)
            elif l.startswith("other current liabilities") or l.startswith("other current"): add("OCL", lab, x)
            elif "held for sale" in l: add("OCL", lab, x, "fold")
            elif sub and sub.startswith("payable"): add("AP", lab, x, "fold")       # SNDR Q1 17: 'Trade' under 'Payables:'
            elif sub and sub.startswith("accrued"): add("ACCR", lab, x, "fold")     # 'Claims accruals', 'Other' under 'Accrued liabilities:'
            else: add("OCL", lab, x, "fallback")
        elif s == "NCL":
            if re.search(r"income tax|tax liabilit|deferred tax|deferred income tax", l): add("DTL", lab, x)
            elif "finance lease" in l: add("LTDEBT", lab, x, "fold")
            elif any(k in l for k in ("debt", "borrowing", "convertible", "notes payable", "credit facilit", "promissory note", "revolving", "term loan")) or re.search(r"senior (un)?secured notes|senior notes|\bloans?\b", l): add("LTDEBT", lab, x)   # CVNA: 'Senior unsecured notes'; RH: 'Term loan B—net', 'Asset based credit facility'; a loan is debt
            elif "capital lease" in l: add("LTDEBT", lab, x, "fold")   # the name before 2019 (SNDR)
            elif "operating lease" in l: add("OPLLLT", lab, x)
            elif re.search(r"deferred revenue|contract liabilit|unearned revenue", l): add("DEFREVLT", lab, x)
            elif re.search(r"pension|retirement|postretirement|post-retirement|defined benefit", l): add("PENSION", lab, x)
            elif l.startswith("other"): add("OTHLTL", lab, x)
            elif "held for sale" in l: add("OTHLTL", lab, x, "fold")
            elif l.startswith("commitments") or "stockholders" in l or "shareholders" in l: pass
            else: add("OTHLTL", lab, x, "fallback")
        elif sect == "MEZZ":                           # between total liabilities and equity: temporary equity
            if l.startswith("commitments"): continue
            add("MEZZ", lab, x)
        elif sect == "POSTEQ":
            if "noncontrolling" in l or "minority" in l: add("NCTL", lab, x)
    # gross / accumulated depreciation / net shown separately: the net line is the balance (the others are detail)
    for role in ("PPE", "GWI"):
        items = out.get(role, [])
        nets = [i for i in items if re.search(r"\bnet\b", norm(i[0]))]
        detail = [i for i in items if i not in nets and re.search(r"accumulated|^less|gross", norm(i[0]))]   # 'net of accumulated depreciation' is the net line
        if nets and detail:
            out[role] = [i for i in items if i not in detail and (i in nets or not re.match(r"property|plant|equipment", norm(i[0])))]
    if "EQ" not in chk and "EQ_TOTAL" in chk: chk["EQ"] = chk["EQ_TOTAL"] - tot(out, "NCTL")
    if "EQ_TOTAL" in chk and chk.get("EQ") is not None and not out.get("NCTL") and abs(chk["EQ_TOTAL"] - chk["EQ"]) > TOL:
        add("NCTL", "Noncontrolling interests (total equity - shareholders' equity)", round(chk["EQ_TOTAL"] - chk["EQ"], 3), "fold")
    if chk.get("EQ") is None and sect == "MEZZ" and out.get("MEZZ"): chk["EQ"] = 0.0   # SNDR before its IPO: the statement ends inside the temporary-equity block
    out["EQ"] = [["Total stockholders' equity", chk.get("EQ"), "primary"]]
    return out, chk


# ------------------------------------------------------------------ cash flow
def map_cf(rows, ov):
    out, chk, sect = {}, {}, "OPNC"
    wrapped = False                                    # inside a label that runs onto a second row
    begs, ends = [], []                                # every beginning / ending cash line after financing, in order
    add = lambda role, lab, v, tag="primary": out.setdefault(role, []).append([lab, v, tag])
    disc, beg_parts = False, []
    disc_inc = []                                      # the discontinued-operations income lines among the non-cash items
    for n, (lab, vals) in enumerate(rows):
        l = norm(lab); x = vals[0] if vals else None
        l = re.sub(r"\bat(end|beginning)of\b", r"at \1 of", l)   # TEVA: the converter glues '... restricted cash atendof period'
        if not l: continue                             # an unlabeled subtotal
        # FMC: the discontinued operations' cash is listed line by line under a heading for each activity ('Cash provided
        # (required) by operating activities of discontinued operations:'), then the block's total. Only the total counts.
        disc_tot = re.match(r"(net )?cash\b.*\b(operating|investing|financing) activities\b.*\bdiscontinued operations", l)
        if x is None: disc = bool(disc_tot)
        elif disc and not disc_tot: continue
        elif disc_tot: disc = False
        m3 = x is not None and re.match(r"(operating|investing|financing) cash flows? from (continuing|discontinued) operations", l)
        m4 = x is not None and re.match(r"(?:net )?cash\b.*\b(continuing|continued|discontinued) (operating|investing|financing) activities", l)   # TEL: 'Net cash used in discontinued investing activities'
        if m3 or m4:                                   # VVV: each activity prints a continuing-ops subtotal (skipped), then the discontinued
            act, kind = (m3.group(1), m3.group(2)) if m3 else (m4.group(2), m4.group(1))
            if kind == "discontinued":                 # cash flow, a real line already inside the printed total (so not in DISC_*)
                add({"operating": "OTHNC", "investing": "OTHINV", "financing": "OTHFIN"}[act], lab, x, "fold")
            continue
        if re.match(r"(19|20)\d\d ?as (adjusted|restated|revised)", l): continue   # SCL 2019 10-Qs: a '2018 As Adjusted' column header read as a row
        if re.match(r"changes? in (certain )?(working capital|operating assets|assets and liabilities|operating capital)", l) \
                or x is None and re.match(r"other changes? in (operating )?assets and liabilities", l):   # NKE: 'certain working capital components'; CVNA: the heading 'Other changes in assets and liabilities:'
            nxt = next((norm(a) for a, v in rows[n + 1:] if v and norm(a)), "")
            if x is not None and sect in ("OPNC", "OPWC") and re.match(r"(net )?cash\b.*\boperating|(net )?cash\b.*\boperations$", nxt):
                add("W_OTHAL", lab, x)                 # ONTO 10-Qs: the whole of working capital on this one line, the operating total next
            sect = "OPWC"; continue
        if "discontinued operations" in l and x is not None:
            # ESI: the statement starts from consolidated net income, subtracts discontinued-ops income (natural sign) to reach
            # continuing NI, and lists discontinued-ops cash flows by activity after financing. The model's CFO / CFI / CFF are
            # totals including discontinued operations: the income line is subtracted in OTHNC and each activity's
            # discontinued cash goes to its block's Other row (fold), and to the reported total it is checked against.
            m2 = re.match(r"(net )?cash\b.*\b(operating|investing|financing) activities", l)
            if m2:
                role, orow = {"operating": ("CFO", "OTHNC"), "investing": ("CFI", "OTHINV"), "financing": ("CFF", "OTHFIN")}[m2.group(2)]
                add(orow, lab, x, "fold")
                if role in chk: chk["DISC_" + role] = chk.get("DISC_" + role, 0) + x   # THC prints it above that activity's
                continue                               # total, as one of its lines: already in the reported total
            if l.startswith("net cash") or l.startswith("cash"):
                if not any(k.startswith("DISC_") for k in chk):   # ESI FY21: only the total is printed, no split by activity: operating
                    add("OTHNC", lab, x, "fold"); chk["DISC_CFO"] = x
                continue                               # 'Net cash flows used in discontinued operations': the sum of the lines above
            if sect == "OPNC" and re.search(r"(income|loss|earnings).*from discontinued", l):
                add("OTHNC", lab, -x, "fold"); disc_inc.append(out["OTHNC"][-1]); continue
        if sect == "OPNC" and re.fullmatch(r"(net )?(income|loss|earnings|\(loss\) income|income \(loss\)|loss \(income\))( \(loss\))? from continuing operations", l) \
                and (l.startswith("net ") or "NI_CF" in out):   # FMC: 'Income (loss) from continuing operations', only when net income is above it
            continue                                   # ESI: the continuing-ops subtotal under net income (counted already)
        if wrapped and re.match(r"financing activities", l): wrapped = False; continue   # ... its second row carries the value
        wrapped = False
        if re.search(r"operating, investing,? and( financing activities)?$", l):
            sect = "POST"; wrapped = x is None; continue   # TILE: 'Net cash ... provided by operating, investing and financing activities' is the change in cash (2016-17: wrapped onto two rows)
        if l.startswith("net cash") and "operating" in l or l.startswith("cash provided by operating") or l.startswith("cash generated by operating") \
                or l.startswith("cash flows from operating activities") and x is not None:
            chk["CFO"] = x; sect = "INV"; continue
        if l.startswith("net cash") and "investing" in l or l.startswith("cash used in investing") or l.startswith("cash (used in) provided by investing"):
            chk["CFI"] = x; sect = "FIN"; continue
        if l.startswith("net cash") and "financing" in l or l.startswith("cash used in financing") or l.startswith("cash provided by financing"):
            chk["CFF"] = x; sect = "POST"; continue
        m = x is not None and (re.match(r"(total )?(net )?cash\b.*\b(operating|investing|financing) activities", l)   # VVV: 'Total cash provided by operating activities'
                               or re.match(r"()net( )\(?(?:provided|used)\b.*\b(operating|investing|financing) activities", l))   # COHR: 'Net provided by financing activities' (no 'cash')
        if m:                                          # 'Cash flows used in investing activities' (a heading has no value)
            role, sect = {"operating": ("CFO", "INV"), "investing": ("CFI", "FIN"), "financing": ("CFF", "POST")}[m.group(3)]
            chk[role] = x; continue
        if x is not None and re.match(r"(net )?cash\b.*\boperations$", l) and "discontinued" not in l:   # NKE: 'Cash provided (used) by operations'
            chk["CFO"] = x; sect = "INV"; continue
        if x is None:
            continue
        if l.startswith("cash") and ("beginning of" in l or "beginning balance" in l):   # Apple opens the statement with it
            if re.search(r"of (continuing|discontinued) operations", l): beg_parts.append(x)   # FMC: the parts of the total printed below them
            else: chk.setdefault("BEG", x)
            continue
        if l.startswith("less") and "discontinued operations" in l and "end of" in l: continue   # FMC: taken off total cash to reach the ending cash line
        if l.startswith("cash") and ("end of" in l or "ending balance" in l): sect = "POST"   # the roll-forward closes the statement
        if sect == "POST":
            if l.startswith("effect of exchange") or "exchange rate" in l or re.match(r"(foreign )?currency effect|effect of (foreign )?(currency|exchange)|translation adjustments? on cash", l): chk["FX"] = x   # NOW: 'Foreign currency effect on cash...'; NEU: 'Effect of foreign exchange on cash...'
            elif "beginning of" in l or re.match(r"beginning\b.*\bcash", l): chk.setdefault("BEG", x); begs.append(x)   # NTRA: 'Beginning - cash equivalents & restricted cash'
            elif "end of" in l or "ending of" in l or "ending balance" in l or re.match(r"ending\b.*\bcash", l): chk.setdefault("END", x); chk.setdefault("END_LABEL", lab); ends.append([lab, x])
            elif l.startswith("restricted cash") and "included in" in l: chk["RC"] = chk.get("RC", 0) + x   # NOW 2026: current + non-current component lines add up
            elif re.search(r"transfer|reclassifi|released", l): pass   # USFD 2016: 'Restricted cash transferred to Cash and cash equivalents', a non-cash movement, not a balance
            elif l == "restricted cash" or l.startswith("restricted cash"): chk.setdefault("RC", x)
            continue
        r = apply_overrides("CF", lab, ov)
        if r: add(r, lab, x, "override"); continue
        if sect == "OPNC" and re.match(r"(trade |accounts )?receivables?$|inventor(y|ies)$|prepaid|(trade )?accounts payable", l):
            sect = "OPWC"                              # working-capital lines with no heading of their own (ABT)
        if sect == "OPNC":
            if "NI_CF" not in out and re.fullmatch(NI_RE + r"( (including|before) noncontrolling interests?)?", l): add("NI_CF", lab, x)
            elif "debt issuance" in l or "debt discount" in l or "non-cash interest" in l or "noncash interest" in l or "accretion of debt" in l: add("NCI", lab, x)
            elif l.startswith("depreciation") or l.startswith("amortization"): add("DA", lab, x)
            elif "share-based" in l or "stock-based" in l or "stock compensation" in l or "equity-based compensation" in l: add("SBC", lab, x)
            elif "deferred tax" in l or "deferred income tax" in l or "valuation allowance" in l: add("DT", lab, x)
            elif "equity investment" in l or "equity method" in l or "equity in (earnings" in l or re.search(r"equity in (net )?(earnings|income|loss)", l): add("EQI", lab, x)
            elif re.search(r"impairment|write-down|write-off|writedown", l): add("IMPAIR_CF", lab, x)
            elif re.search(r"(gain|loss).*(sale|disposal|divestiture)", l): add("GAIN_CF", lab, x)
            elif re.search(r"(gain|loss).*investment|investment (gain|loss)|unrealized", l): add("EQI", lab, x, "fold")
            elif re.search(r"provision for (doubtful|credit|bad debt)|allowance for|extinguishment|acquisition-related|inventory reserve", l):
                add("OTHNC", lab, x, "fold")
            elif "other" in l: add("OTHNC", lab, x)
            else: add("OTHNC", lab, x, "fallback")
        elif sect == "OPWC":
            l = re.sub(r"^(\(?(increase|decrease)\)? ?)+in ", "", l)   # NKE: '(Increase) decrease in inventories'
            if "receivable" in l and "tax" not in l: add("W_AR", lab, x)
            elif re.search(r"\binventor(y|ies)\b", l): add("W_INV", lab, x)   # CVNA: 'Vehicle inventory'
            elif l.startswith("prepaid"): add("W_PRE", lab, x)      # a combined line is named by its first item (before the lease check)
            elif l.startswith("accounts payable") or l.startswith("trade payable") or l.startswith("trade accounts payable") or l == "payables": add("W_AP", lab, x)   # SNDR: bare 'Payables'
            elif "right-of-use" in l or "lease liabilit" in l or "operating lease" in l: add("W_ROU", lab, x)
            elif l.startswith("accrued payroll") or "compensation" in l or "employee" in l: add("W_PAY", lab, x)
            elif re.search(r"income tax|taxes payable", l): add("W_TAX", lab, x)
            elif re.search(r"deferred revenue|contract liabilit|unearned revenue|deferred rent|^other liabilities", l): add("W_OTH", lab, x)
            elif re.search(r"other (operating )?assets and liabilities|^other, net|^other$|other assets and liabilities", l): add("W_OTHAL", lab, x)
            elif l.startswith("accrued"): add("W_AP", lab, x, "fold")
            elif any(k in l for k in ("liabilit", "payable")): add("W_OTH", lab, x, "fallback")
            else: add("W_OTHAL", lab, x, "fallback")
        elif sect == "INV":
            if l.startswith("purchase") and ("securities" in l or "investments" in l) and "equity" not in l: add("PURSEC", lab, x)
            elif re.search(r"capitalized software|internal-use software|software development costs|capitalized internal", l): add("CAPSW", lab, x)
            elif l.startswith("proceeds") and re.search(r"sale of (property|business|assets|equipment|operations)|sales? of facilit|divest|disposal|business disposition", l) or "divestiture" in l: add("DIVEST", lab, x)
            elif (l.startswith("proceeds") or l.startswith("sales and maturities") or l.startswith("maturities") or l.startswith("sales of")) and ("securities" in l or "investments" in l): add("SALESEC", lab, x)
            elif ("property" in l and "equipment" in l) or "capital expenditure" in l or l.startswith("purchases of property") or l.startswith("additions to property") \
                    or re.match(r"purchases? of .*\bequipment\b", l): add("CAPEX", lab, x)   # SNDR: 'Purchases of transportation equipment' (its trucks)
            elif l.startswith("acquisition") or "business combination" in l or "net of cash acquired" in l or "acquisitions" in l \
                    or re.match(r"purchases? of (a )?business(es)?\b", l): add("ACQ", lab, x)   # CHTR: 'Purchase of businesses ..., net of cash assumed'
            elif "other" in l: add("OTHINV", lab, x)
            else: add("OTHINV", lab, x, "fallback")
        elif sect == "FIN":
            if "dividend" in l and not ("noncontrolling" in l or "minority" in l): add("DIV", lab, x)
            elif "net share settlement" in l or "withholding" in l and "tax" in l: add("STOCK", lab, x, "fold")
            elif "finance lease" in l: add("DEBT", lab, x, "fold")
            elif any(k in l for k in ("debt", "borrowing", "convertible", "note hedge", "warrant", "capped call", "term loan", "credit facilit", "long-term obligations", "line of credit", "revolving credit", "floor plan", "revolving facilit", "senior notes", "commercial paper", "current debt obligations", "notes payable", " notes")) or re.search(r"\bloans?\b", l): add("DEBT", lab, x)   # RH: 'Repayments under real estate loans'
            elif re.search(r"repurchase|treasury|buyback|buy-back|^purchases?( and retirements?)? of (common|ordinary) (shares|stock)|^purchases? of (stock|shares)$", l): add("BUYBACK", lab, x)   # GPC: 'Purchase of stock'
            elif re.search(r"common stock|ordinary shares|issuance of (common|ordinary|shares)|^(proceeds from (the )?)?issuance of equity(, net)?$|stock option|employee stock|stock plans|exercise|equity-based compensation|^shares issued (from|under)\b", l) \
                    or re.match(r"((net )?proceeds from|payments? of costs related to) (the |our |planned )?(ipo|((initial|follow-on|secondary) )?(public|equity) offerings?)\b(?! of\b)", l): add("STOCK", lab, x)   # SNDR: its own IPO (CVNA: 'Net proceeds from ...', and the costs of it); a subsidiary's (MDT, FMC) names the subsidiary; GPC: 'Shares issued from employee incentive plans'
            elif "contingent consideration" in l or "noncontrolling" in l or "minority" in l: add("OTHFIN", lab, x, "fold")
            elif "other" in l: add("OTHFIN", lab, x)
            else: add("OTHFIN", lab, x, "fallback")
    if "BEG" not in chk and beg_parts: chk["BEG"] = round(sum(beg_parts), 6)
    # RH from 2018: cash, then restricted cash, then their total, for the beginning and again for the end. The total is
    # the roll-forward's cash; the restricted parts of the ending total are what the balance sheet's cash line leaves out.
    if len(begs) >= 3 and abs(sum(begs[:-1]) - begs[-1]) <= TOL and chk.get("BEG") == begs[0]: chk["BEG"] = begs[-1]
    if len(ends) >= 3 and abs(sum(v for _, v in ends[:-1]) - ends[-1][1]) <= TOL and chk.get("END") == ends[0][1] and "RC" not in chk:
        chk["END_LABEL"], chk["END"] = ends[-1]
        chk["RC"] = round(sum(v for a, v in ends[:-1] if "restricted" in norm(a)), 6)
    for role in ("CFO", "CFI", "CFF"):                 # ESI: reported continuing-ops total + discontinued = the model's total
        if "DISC_" + role in chk and role in chk and chk[role] is not None:
            chk[role] += chk.pop("DISC_" + role)
    if disc_inc and chk.get("CFO") is not None:        # THC: 'Pre-tax (income) loss from discontinued operations' is printed
        d = tot(out, *CFO_R) - chk["CFO"]              # as the adjustment itself, not as the income line: the sign that
        flip = 2 * sum(i[1] for i in disc_inc)         # ties the operating lines to their total (after ESI's discontinued cash is in it)
        if abs(d) > TOL and abs(d - flip) < abs(d):
            for i in disc_inc: i[1] = -i[1]
    return out, chk


def tot(out, *roles):
    return sum(v for r in roles for _, v, _ in out.get(r, []) if v is not None)


IS_SUM = ["REV", "COGS"] + OPEX_ROLES
CA, NCA = ["CASH", "STSEC", "AR", "INV", "PRE", "OCA"], ["PPE", "ROU", "GWI", "LTINV", "DTA", "OTHA"]
CL, NCL = ["AP", "PAY", "ACCR", "TAXPAY", "CURDEBT", "OPLLC", "CLOTH", "OCL"], ["LTDEBT", "OPLLLT", "DEFREVLT", "DTL", "PENSION", "OTHLTL"]
CFO_R = ["NI_CF", "DA", "SBC", "NCI", "DT", "EQI", "IMPAIR_CF", "GAIN_CF", "OTHNC", "W_AR", "W_INV", "W_PRE", "W_ROU", "W_AP",
         "W_PAY", "W_OTH", "W_TAX", "W_OTHAL"]
CFI_R = ["PURSEC", "SALESEC", "CAPEX", "CAPSW", "ACQ", "DIVEST", "OTHINV"]
CFF_R = ["STOCK", "BUYBACK", "DIV", "DEBT", "OTHFIN"]


def unit_of(*tables):
    """the reporting precision: 1 when every number is whole (e.g. MDT, $ millions without decimals), 0.1, 0.01..."""
    vals = [v for t in tables for lab, vs in t for v in vs[:1] if isinstance(v, (int, float)) and "share" not in lab.lower()]
    for u in (1, 0.1, 0.01):
        if all(abs(v / u - round(v / u)) < 1e-6 for v in vals): return u
    return 0.001


def plug_rounding(out, roles, plug, reported, unit, what, low=TOL):
    """a company's own subtotal can differ from the sum of its rounded lines by a unit or two: put the difference in
    the block's catch-all row (tag 'rounding', logged) so the model's subtotal equals the reported one"""
    if reported is None: return
    d = round(reported - tot(out, *roles), 6)
    if low < abs(d) <= 3 * unit + 1e-9:
        out.setdefault(plug, []).append([f"Rounding to the reported {what}", d, "rounding"])


def derive_rc(Cc, B, low=TOL):
    """restricted cash that is in the cash flow's ending cash but not a cash-flow row (it sits in another
    balance-sheet line, e.g. prepaid): ending cash less balance-sheet cash, kept as components; None if not printed"""
    if "RC" in Cc or "END" not in Cc or "restricted cash" not in norm(Cc.get("END_LABEL")): return None
    comps = [Cc["END"], round(-tot(B, "CASH"), 6)]
    return comps if sum(comps) > low else None     # low: the filing's own precision (NTRA: $55 thousand, reported in thousands)


def scale_q4(q4out, periods):
    """press releases sometimes report shares (and net income) in thousands"""
    for k, v in q4out.items():
        fy = periods.get("FY " + k[3:], {}).get("IS_chk", {})
        pr = [] if v.get("derived") is True else [r for r in ("SB", "SD") if v.get(r) and r not in v.get("derived", [])]   # the counts the release prints (BURL: only the diluted one); a derived count is already in millions
        if pr and fy.get(pr[0]) and v[pr[0]] / fy[pr[0]] > 300:
            d = 1e6 if v[pr[0]] / fy[pr[0]] > 300000 else 1000   # RH: the release prints share counts in units
            for r in pr: v[r] /= d
            v["source"] += " (shares scaled from units)" if d == 1e6 else " (shares scaled from thousands)"
        qn = [periods.get(f"Q{i} {k[3:]}", {}).get("IS_chk", {}).get("NI") for i in (1, 2, 3)]
        imp = fy["NI"] - sum(qn) if fy.get("NI") is not None and None not in qn else None   # PODD Q4 18 / Q4 22: Q4 > 3x a small year
        if imp is not None and v.get("NI") and abs(v["NI"] - imp) <= abs(v["NI"] / 1000 - imp): pass
        elif not v.get("missing") and v.get("NI") and (
                (imp is not None and "shares scaled" in v["source"])   # STE Q4 24: a quarter near zero in thousands is under 3x the year; the implied quarter says which reading is right
                or (fy.get("NI") and abs(v["NI"]) / abs(fy["NI"]) > (3 if "shares scaled" in v["source"] else 30))):   # SCL Q4 23: a small quarterly loss in thousands is under 30x the year
            v["NI"] /= 1000; v["source"] += " (net income scaled from thousands)"


def plug_ytd_net_income(periods):
    """the model's cash flow starts from the model's own quarterly net income row (the sum of each quarter's mapped
    income-statement lines, not the printed net income); when those quarters add up to a unit or two less than the cash
    flow's year-to-date net income (each filing rounds on its own, and a quarter's lines can add to a unit less than
    its printed net income), put the difference in Other non-cash so year-to-date operating cash flow still ties"""
    for key, p in periods.items():
        if key[:2] not in ("Q2", "Q3"): continue
        yy, n = key[3:], int(key[1])
        qi = [periods.get(f"Q{i} {yy}", {}).get("IS") for i in range(1, n + 1)]
        if not all(qi) or not p["CF"].get("NI_CF"): continue
        qs = [tot(I, *[r for r in I if r not in ("NCI_IS", "PREFDIV")]) for I in qi]   # STE Q2 27: lines add to 0.1 under printed NI in each quarter
        d = round(tot(p["CF"], "NI_CF") - sum(qs), 6)
        if TOL < abs(d) <= p["CF_chk"].get("_RTOL", TOL):
            p["CF"].setdefault("OTHNC", []).append(["Rounding: quarterly net income vs year-to-date cash-flow net income", d, "rounding"])


def derived_q4(yy, periods, why):
    """last resort: weighted-average shares for the year ~= the average of its four quarters, so
    Q4 ~= 4 x FY - (Q1 + Q2 + Q3). Approximate (unequal quarters, anti-dilution in loss quarters); logged."""
    q = [periods.get(f"Q{i} {yy}", {}).get("IS_chk", {}) for i in (1, 2, 3)]
    f = periods.get(f"FY {yy}", {}).get("IS_chk", {})
    if not all(x.get("SB") and x.get("SD") for x in q + [f]): return {"missing": True}
    return {"SB": round(4 * f["SB"] - sum(x["SB"] for x in q), 1), "SD": round(4 * f["SD"] - sum(x["SD"] for x in q), 1),
            "NI": None, "source": f"derived: 4 x FY {yy} - (Q1 + Q2 + Q3) ({why})",
            "source_period": f"Q4 {yy}", "fallback": True, "derived": True}


def year_only_q4(q4out, periods):
    """NTRA: the Q4 release prints a 'Year ended' income statement and no three-month column. Its net income is the
    year's, not the quarter's (the year less Q1-Q3), so its share counts are the year's too: never the Q4 count."""
    for k, v in q4out.items():
        yy = k[3:]; fy = periods.get("FY " + yy, {}).get("IS_chk", {})
        qn = [periods.get(f"Q{i} {yy}", {}).get("IS_chk", {}).get("NI") for i in (1, 2, 3)]
        if v.get("missing") or v.get("derived") is True or v.get("NI") is None or fy.get("NI") is None or None in qn: continue
        imp = fy["NI"] - sum(qn)
        if abs(v["NI"] - fy["NI"]) <= TOL < abs(v["NI"] - imp) and abs(imp - fy["NI"]) > 2 * TOL:
            q4out[k] = derived_q4(yy, periods, "the Q4 release prints the year only")


def q4_counts(q4, periods):
    """Q4 share counts for each fiscal year from its Q4 release (q4: year -> the release's SB / SD / NI columns), else the
    next year's release's prior-year column, else derived. BURL: a release that prints only the diluted count gives that
    count, and only the basic one is derived (marked "derived": ["SB"])"""
    q4out = {}
    for fy in sorted({int("20" + k[3:]) for k in periods if k.startswith("FY")}):
        yy = f"{fy % 100:02d}"; j = 0 if fy in q4 else 1
        r = q4.get(fy) or q4.get(fy + 1) or {}
        if r and len(r["SB"] or r["SD"]) > j:
            e = q4out[f"Q4 {yy}"] = {"SB": r["SB"][j] if r["SB"] else None, "SD": r["SD"][j], "NI": r["NI"][j] if r["NI"] and len(r["NI"]) > j else None,
                                    "source": r["file"] + (" (prior-year column)" if j else ""), "source_period": f"Q4 {(fy + j) % 100:02d}"}
            if j: e["fallback"] = True
            if not r["SB"]:                            # BURL: only the diluted count is printed
                d = derived_q4(yy, periods, "")
                if d.get("missing"): e["source"] += " (diluted count only; basic not printed and not derived: a 10-Q or 10-K share count is missing)"
                else: e["SB"] = d["SB"]; e["derived"] = ["SB"]; e["source"] += f" (diluted count only; basic derived: 4 x FY {yy} - (Q1 + Q2 + Q3))"
        else:
            q4out[f"Q4 {yy}"] = derived_q4(yy, periods, "no Q4 release with share counts")
    scale_q4(q4out, periods)
    year_only_q4(q4out, periods)
    return q4out


def rescale_shares(Ic):
    """PODD 2019-26: shares printed in units or thousands under an 'in millions' header; basic EPS says which"""
    ni_e = Ic.get("NI_COMMON", Ic.get("NI_PARENT", Ic.get("NI")))   # CHTR: EPS is on the parent's share, after noncontrolling interests
    if Ic.get("SB") and Ic.get("EPSB") and ni_e and abs(Ic["EPSB"]) >= 0.05:
        # ROL: 'in thousands except share data' with share counts printed in thousands, read as units: scaled up
        f = min((1.0, 1e-3, 1e-6, 1e3, 1e6), key=lambda f: abs(ni_e / (Ic["SB"] * f) - Ic["EPSB"]))
        if f != 1.0 and abs(ni_e / (Ic["SB"] * f) - Ic["EPSB"]) <= max(0.02, 0.05 * abs(Ic["EPSB"])):
            sb0 = Ic["SB"]; Ic["SB"] *= f
            if Ic.get("SD") and sb0 / 300 < Ic["SD"] < sb0 * 300: Ic["SD"] *= f   # SNDR Q1 17: diluted read elsewhere, already in millions, stays
            Ic["SHARES_RESCALED"] = f


def tie_out(key, I, Ic, B, Bc, C, Cc, TOL=TOL):
    e = []
    unit = max((Cc.get("_RTOL", 0.15) - 0.15) / 3, 0)   # TEVA: a whole-million reporter's gross profit is a unit off its two lines (16,887 - 9,351 vs 7,537)
    if "GP" in Ic and abs(tot(I, "REV", "COGS") - Ic["GP"]) > (max(TOL, 3 * unit) if unit >= 1 - 1e-9 else TOL): e.append("gross profit")
    oi_m = tot(I, *IS_SUM)
    if "OI" not in Ic: e.append("no operating income line found")
    elif abs(oi_m - Ic["OI"]) > TOL: e.append(f"operating income model {oi_m:.1f} vs reported {Ic['OI']}")
    if Ic.get("PRETAX_USED") is None: e.append("no pre-tax / net income line found")
    elif abs(Ic.get("OI", 0) + tot(I, *NONOP_ROLES) - Ic["PRETAX_USED"]) > TOL: e.append("pre-tax income")
    if "NI" not in Ic: e.append("no net income line")
    if "TAX_MISMATCH" in Ic: e.append(f"tax line {Ic['TAX_MISMATCH'][0]} vs pretax-NI {Ic['TAX_MISMATCH'][1]}")
    for k in ("SB", "SD"):
        if k not in Ic: e.append(f"no share count ({k})")
    ca = tot(B, *CA)
    if Bc.get("TCA") is not None and abs(ca - Bc["TCA"]) > TOL: e.append(f"current assets {ca:.1f} vs {Bc.get('TCA')}")   # WEX 2016-17: no current split printed, nothing to compare
    ta = ca + tot(B, *NCA)
    if abs(ta - (Bc.get("TA") or 0)) > TOL: e.append(f"total assets {ta:.1f} vs {Bc.get('TA')}")
    cl = tot(B, *CL)
    if Bc.get("TCL") is not None and abs(cl - Bc["TCL"]) > TOL: e.append(f"current liabilities {cl:.1f} vs {Bc.get('TCL')}")
    tl = cl + tot(B, *NCL)
    if Bc.get("TL") is not None and abs(tl - Bc["TL"]) > Cc.get("_RTOL", TOL): e.append(f"total liabilities {tl:.1f} vs {Bc.get('TL')}")
    if abs(tl + tot(B, "MEZZ", "EQ", "NCTL") - (Bc.get("TA") or 0)) > TOL: e.append("liabilities + equity != assets")
    cfo = tot(C, *CFO_R)
    if abs(cfo - (Cc.get("CFO") or 0)) > TOL: e.append(f"CFO {cfo:.1f} vs {Cc.get('CFO')}")
    if abs(tot(C, *CFI_R) - (Cc.get("CFI") or 0)) > TOL: e.append(f"CFI {tot(C, *CFI_R):.1f} vs {Cc.get('CFI')}")
    if abs(tot(C, *CFF_R) - (Cc.get("CFF") or 0)) > TOL: e.append(f"CFF {tot(C, *CFF_R):.1f} vs {Cc.get('CFF')}")
    if "BEG" in Cc and "END" in Cc:
        if abs(Cc["BEG"] + (Cc.get("CFO") or 0) + (Cc.get("CFI") or 0) + (Cc.get("CFF") or 0) + (Cc.get("FX") or 0) - Cc["END"]) > Cc.get("_RTOL", TOL):
            e.append("cash roll-forward")
    else: e.append("no beginning/ending cash")
    cash_bs = tot(B, "CASH") + (Cc.get("RC") or 0)
    if "END" in Cc and abs(cash_bs - Cc["END"]) > TOL:
        e.append(f"CF ending cash {Cc['END']} vs BS cash {tot(B,'CASH')} + restricted {Cc.get('RC') or 0}")
    ni_ref = Ic.get("NI_YTD") if key[:2] in ("Q2", "Q3") else Ic.get("NI")
    if ni_ref is not None and abs(tot(C, "NI_CF") - ni_ref) > TOL:
        e.append("CF net income != IS net income")
    return e


FINANCIAL = [   # (kind, statement, regex) - any hit in the latest 10-K: this template doesn't fit
    ("bank", "BS", r"^deposits$|total deposits|interest-bearing deposits"),
    ("bank", "IS", r"^net interest income|provision for (credit|loan) losses"),
    ("insurer", "IS", r"premiums earned|net premiums|policyholder benefits"),
    ("insurer", "BS", r"unpaid losses|future policy benefits|loss and loss adjustment expense reserves"),
    ("REIT", "BS", r"^investments? in real estate|rental propert|real estate, net|total real estate"),
]


ALLOC_RE = re.compile(r"net (earnings|income) allocated to common (shares|stock)[^$]{0,200}?\$\s?([\d.,]+) (billion|million)", re.I)


def allocated_to_common(text):
    """two-class EPS: the filing's own 'net earnings allocated to common shares' in $M, only when printed to the million
    ($13.351 billion, $468 million); a figure like '$1.3 billion' is too coarse to fix EPS to the cent -> None"""
    m = ALLOC_RE.search(re.sub(r"\s+", " ", text))
    if not m: return None
    num, unit = m.group(3).replace(",", ""), m.group(4).lower()
    if unit == "million": return float(num)
    return round(float(num) * 1000, 3) if re.fullmatch(r"\d+\.\d{3}", num) else None


def allocated_in_note(text, scale):
    """two-class EPS printed as a table (CNXC): the first-column 'Net income attributable to common stockholders' under a
    '... allocated to participating securities' row (FMC: '... allocable to restricted award holders'; UHS: '... attributable to
    unvested restricted share grants', then 'Net income attributable to UHS—basic and diluted') of the basic block, in $M (scale = the statements' unit); else None"""
    prev = hd = ""
    for line in text.split("\n"):
        if not line.lstrip().startswith("|"): continue
        lab, v = parse_row(line); l = norm(lab)
        if not l: continue
        if not v: hd = l
        elif re.search(r"participating securities|\b(allocable|allocated|attributable) to (restricted|unvested|non-?vested)", prev) \
                and re.match(NI_START + r".*\b(attributable|allocated|allocable|available) to (common\b|.*\bbasic\b)", l) \
                and not ("dilut" in hd and "basic" not in hd):
            return round(v[0] * scale, 6)
        prev = l
    return None


def two_class(periods):
    """add the earnings allocated to participating securities (= allocated to common - net earnings, both printed) for
    every year whose 10-K (when filed) and 10-Qs all print the allocation to the million. A year is all or nothing because the model's
    Q4 is FY - Q1 - Q2 - Q3. -> {yy: why skipped} for years with some but not all periods printed"""
    skipped = {}
    for yy in sorted({k[3:] for k in periods}):
        keys = [k for k in periods if k[3:] == yy]
        got = {k: periods[k]["IS_chk"].get("ALLOC_COMMON") for k in keys}
        if None in got.values():                      # a year with no 10-K yet has no Q4 to protect: filled when its 10-Qs all print it (CNXC 2026)
            skipped[yy] = "not printed to the million in " + ", ".join(sorted(k for k, v in got.items() if v is None))
            continue
        for k in keys:
            periods[k]["IS"]["PARTSEC"] = [["Net earnings allocated to common shares (EPS note)", got[k], "two-class"],
                                           ["Less: net earnings", -periods[k]["IS_chk"]["NI"], "two-class"]]
            less = tot(periods[k]["IS"], "NCI_IS", "PREFDIV")   # CNXC 2022: the allocation starts from the parent's net income,
            if less: periods[k]["IS"]["PARTSEC"][1][1] = -round(periods[k]["IS_chk"]["NI"] + less, 6)   # after the minority share
    if all(v.startswith("not printed to the million in") and len(v.split(", ")) == len([k for k in periods if k[3:] == y])
           for y, v in skipped.items()) and not any(p["IS"].get("PARTSEC") for p in periods.values()):
        return {}                                      # the company never prints it: not a two-class reporter
    return skipped


def financial_kind(t):
    hits = {}
    for kind, st, pat in FINANCIAL:
        if any(re.search(pat, norm(lab)) for lab, _ in t.get(st, [])): hits[kind] = hits.get(kind, 0) + 1
    return next((k for k, n in hits.items() if n >= 1 and (k != "bank" or n >= 2)), None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True); ap.add_argument("--work", required=True)
    ap.add_argument("--decisions", default=None)
    a = ap.parse_args()
    os.makedirs(a.work, exist_ok=True)
    dec = json.load(open(a.decisions)) if a.decisions and os.path.exists(a.decisions) else {}
    ov = dec.get("label_overrides", [])
    files = discover(a.src)
    periods, raw, report, fails, report_units = {}, {}, [], 0, []
    recast_log = []
    untied, unread = {}, {}       # period -> reasons: read but does not tie / statements not found (/financial-model flags them)
    keyof = lambda k: (f"FY {k[1] % 100:02d}" if k[0] == "10-K" else f"Q{k[2]} {k[1] % 100:02d}")
    tenks = sorted(x for x in files if x[0] == "10-K")
    if tenks:                                   # banks, insurers and REITs don't fit this template (house default)
        kind = financial_kind(find_tables(open(files[tenks[-1]][0], encoding="utf-8", errors="ignore").read()))
        if kind:
            print(f"STOP: this looks like a {kind} ({os.path.basename(files[tenks[-1]][0])}). /model-historicals covers commercial "
                  "and industrial companies; a {kind}'s statements need a different template.".replace("{kind}", kind))
            sys.exit(3)
    for k in sorted(x for x in files if x[0] in ("10-K", "10-Q")):
        path = files[k][0]
        text = open(path, encoding="utf-8", errors="ignore").read()
        t = find_tables(text)
        key = keyof(k)
        raw[key] = {"file": os.path.basename(path), "tables": t}
        units = t.pop("_units", {})
        rc = next((r for r in dec.get("recast_from", []) if r["period"] == key), None)
        if rc:                                      # SCL 2016: a standard adopted in Q4 back to January 1 (ASU 2016-09), so the
            src_k = next(x for x in files if x[0] in ("10-K", "10-Q") and keyof(x) == rc["from"])   # quarters as filed don't add to the year
            t2 = find_tables(open(files[src_k][0], encoding="utf-8", errors="ignore").read())
            for st in rc.get("statements", ["IS", "CF"]):
                n = max(len(v) for _, v in t2[st])
                t[st] = [[lab, ([y for i in range(0, len(v), 2) for y in (v[i + 1], v[i])] if len(v) == n and n % 2 == 0 else v)] for lab, v in t2[st]]
            recast_log.append(f"{key}: income statement and cash flow taken from the prior-year columns of {os.path.basename(files[src_k][0])} ({rc.get('note', '')}); balance sheet as filed")
        if set(t) != {"IS", "BS", "CF"}:
            why = f"could not find statements: missing {sorted({'IS','BS','CF'} - set(t))}"
            unread[key] = [why]
            fails += 1; report.append(f"| {key} | {os.path.basename(path)} | **{why}** |"); continue
        unit = max(unit_of(t["IS"]), unit_of(t["BS"]), unit_of(t["CF"])); rtol = 3 * unit + TOL
        ex = TOL if unit >= 0.1 else 1.5 * unit      # thousands reporters (SCL): $0.15M would hide a small line with the wrong sign
        I, Ic = map_is(t["IS"], ov, rtol, ex); B, Bc = map_bs(t["BS"], ov); C, Cc = map_cf(t["CF"], ov)
        Ic["ALLOC_COMMON"] = allocated_to_common(text)
        if Ic["ALLOC_COMMON"] is None:              # CNXC: the allocation is a row of the EPS note's table, in the statements' unit
            Ic["ALLOC_COMMON"] = allocated_in_note(text, {"thousands": 0.001, "billions": 1000.0}.get(units.get("IS"), 1.0))
        if "SB" not in Ic or "SD" not in Ic:          # NKE: share counts only in the EPS note
            sb, sd = shares_from_note(text)
            if sb is not None: Ic.setdefault("SB", sb); Ic.setdefault("SD", sd); Ic["SHARES_SOURCE"] = "EPS note"
        rescale_shares(Ic)
        Cc["_RTOL"] = rtol
        plug_rounding(I, IS_SUM, "OTHOPEX", Ic.get("OI"), unit, "operating income", ex)
        if Ic.get("OI") is not None:
            plug_rounding(I, IS_SUM + NONOP_ROLES, "OTHINC", Ic.get("PRETAX_USED"), unit, "pre-tax income", ex)
        exb = 0.5 * unit + 1e-9 if unit >= 0.1 else ex   # PODD 2025-26: a one-unit ($0.1M) gap on the cash flow / balance sheet compounds through linked beginning cash
        plug_rounding(B, CA, "OCA", Bc.get("TCA"), unit, "current assets", exb)
        plug_rounding(B, CA + NCA, "OTHA", Bc.get("TA"), unit, "total assets", exb)
        plug_rounding(B, CL, "OCL", Bc.get("TCL"), unit, "current liabilities", exb)
        plug_rounding(B, CL + NCL, "OTHLTL", Bc.get("TL") if Bc.get("TL") is not None else
                      (Bc.get("TA") or 0) - tot(B, "MEZZ", "EQ", "NCTL"), unit, "total liabilities", exb)
        plug_rounding(B, CL + NCL + ["MEZZ", "EQ", "NCTL"], "OTHLTL", Bc.get("TA"), unit, "total assets (the filing's own totals differ)", exb)
        plug_rounding(C, CFO_R, "OTHNC", Cc.get("CFO"), unit, "operating cash flow", exb)
        plug_rounding(C, CFI_R, "OTHINV", Cc.get("CFI"), unit, "investing cash flow", exb)
        plug_rounding(C, CFF_R, "OTHFIN", Cc.get("CFF"), unit, "financing cash flow", exb)
        if "BEG" in Cc and "END" in Cc:            # the filing's own roll-forward can be a unit off: absorb it in FX
            d = round(Cc["END"] - (Cc["BEG"] + sum(Cc.get(k) or 0 for k in ("CFO", "CFI", "CFF", "FX"))), 6)
            if exb < abs(d) <= 3 * unit + 1e-9:
                Cc["FX"] = round((Cc.get("FX") or 0) + d, 6)
                C["FX_ROUND"] = [["Cash roll-forward rounding, put in Exchange Rate Effects", d, "rounding"]]
        rc = derive_rc(Cc, B, ex)
        if rc: Cc["RC"] = round(sum(rc), 6); Cc["RC_COMPONENTS"] = rc
        e = tie_out(key, I, Ic, B, Bc, C, Cc, ex)
        if any(u != "millions" for u in units.values()): report_units.append(f"{key}: {units} (scaled to $ millions)")
        periods[key] = {"source": os.path.basename(path), "units": units, "IS": I, "IS_chk": Ic, "BS": B, "BS_chk": Bc, "CF": C, "CF_chk": Cc}
        if e: fails += 1; untied[key] = e
        report.append(f"| {key} | {os.path.basename(path)} | {'OK' if not e else '**' + '; '.join(e) + '**'} |")
    plug_ytd_net_income(periods)
    # share counts a unit off (PODD Q1 18 / Q1 20 / Q1 21: EPS too small to fix it above): scale to the other periods' level
    _sb = sorted(p["IS_chk"]["SB"] for p in periods.values() if p["IS_chk"].get("SB"))
    if _sb:
        _med = _sb[len(_sb) // 2]
        for key, p in periods.items():
            c = p["IS_chk"]
            while c.get("SB") and c["SB"] / _med > 300:
                c["SB"] /= 1000
                if c.get("SD"): c["SD"] /= 1000
                c["SHARES_RESCALED"] = c.get("SHARES_RESCALED", 1.0) / 1000
    two_class_skipped = two_class(periods)
    # Q4 share counts from Q4 press releases (3-month column); fall back to next year's release prior-year column
    q4 = {}
    for k, paths in files.items():
        if k[0] != "Q4PR": continue
        for p in sorted(paths, key=lambda s: -os.path.getsize(s)):
            sb, sd, ni = shares_from_release(open(p, encoding="utf-8", errors="ignore").read())
            if sb and sd:
                q4[k[1]] = {"SB": sb, "SD": sd, "NI": ni, "file": os.path.basename(p)}; break
            if sd and k[1] not in q4: q4[k[1]] = {"SB": None, "SD": sd, "NI": ni, "file": os.path.basename(p)}   # BURL: the release prints only the diluted count; a file with both is still preferred
    q4out = q4_counts(q4, periods)
    json.dump({"periods": periods, "q4": q4out, "untied": untied, "unread": unread}, open(os.path.join(a.work, "periods.json"), "w"), indent=1)
    json.dump(raw, open(os.path.join(a.work, "filings.json"), "w"))
    # mapping log: every fold / fallback / override, grouped by filing label
    calls = {}
    for key, p in periods.items():
        for st in ("IS", "BS", "CF"):
            for role, items in p[st].items():
                for lab, v, tag in items:
                    if tag != "primary":
                        calls.setdefault((st, lab, role, tag), []).append(key)
    with open(os.path.join(a.work, "extract_report.md"), "w") as f:
        f.write("# Extraction report\n\n## Tie-out of each filing to its own subtotals\n\n| Period | File | Result |\n|---|---|---|\n")
        f.write("\n".join(report) + "\n\n## Units\n\n" + ("\n".join("- " + u for u in report_units) or "All statements reported in $ millions.") + "\n\n## Q4 share counts (press releases)\n\n")
        for k, v in q4out.items():
            f.write(f"- {k}: " + ("**MISSING - no Q4 release with share counts**" if v.get("missing") else f"basic {'not printed' if v['SB'] is None else v['SB']}{' (derived)' if 'SB' in (v.get('derived') if isinstance(v.get('derived'), list) else []) else ''}, diluted {v['SD']} from {v['source']}") + "\n")
        filled = sorted({k[3:] for k, p in periods.items() if p["IS"].get("PARTSEC")})
        if filled or two_class_skipped:
            f.write("\n## Two-class EPS (earnings allocated to participating securities)\n\n"
                    f"- filled: {', '.join('20' + y for y in filled) or 'none'}\n")
            for yy, why in two_class_skipped.items(): f.write(f"- **20{yy} left at zero** (EPS = net income / shares): {why}\n")
        if recast_log: f.write("\n## Recast periods (decisions.json recast_from)\n\n" + "\n".join("- " + x for x in recast_log) + "\n")
        oi_keys = [k for k, p in periods.items() if p["IS_chk"].get("OI_DERIVED")]
        if oi_keys:
            f.write("\n## Operating income derived\n\n")
            for k in oi_keys:
                inside = periods[k]["IS_chk"].get("OI_NONOP_IN_TOTAL")
                if inside:                             # BURL
                    f.write(f"- {k}: no operating income line; operating income = revenue - the operating costs inside {periods[k]['IS_chk'].get('TOPEX_LABEL')}; "
                            f"the non-operating lines inside that total ({', '.join(inside)}) were taken out and treated as non-operating\n"); continue
                parts = periods[k]["IS_chk"].get("OI_NO_TOTAL")
                if parts:                              # CVNA
                    f.write(f"- {k}: no operating income line; operating income = gross profit - the operating lines ({', '.join(parts[0]) or 'none'}); "
                            f"{', '.join(parts[1]) or 'no lines'} treated as non-operating\n"); continue
                f.write(f"- {k}: no operating income line; operating income = gross profit - {periods[k]['IS_chk'].get('TOPEX_LABEL')}; "
                        "lines below it treated as non-operating\n")
        sh_keys = [k for k, p in periods.items() if p["IS_chk"].get("SHARES_SOURCE") == "EPS note"]
        if sh_keys:
            f.write("\n## Shares from the EPS note\n\n- no share counts on the income statement; basic and diluted taken from the "
                    "EPS note's first column: " + ", ".join(sh_keys) + "\n")
        rc_keys = [k for k, p in periods.items() if p["CF_chk"].get("RC_COMPONENTS")]
        if rc_keys:
            f.write("\n## Restricted cash derived (not a cash-flow row)\n\n")
            for k in rc_keys:
                end, bs = periods[k]["CF_chk"]["RC_COMPONENTS"]
                f.write(f"- {k}: ending cash {end} less balance-sheet cash {-bs}; restricted cash is held in another balance-sheet line\n")
        f.write("\n## Non-obvious mappings (each one is a judgment call to report)\n\n| Stmt | Filing line | Model role | Why | Periods |\n|---|---|---|---|---|\n")
        for (st, lab, role, tag), ks in sorted(calls.items()):
            f.write(f"| {st} | {lab} | {role} | {tag} | {', '.join(ks[:6])}{' ...' if len(ks) > 6 else ''} ({len(ks)}) |\n")
    print(f"filings: {len(report)}  failing tie-out: {fails}  non-obvious mappings: {len(calls)}  q4 share sets: {sum(1 for v in q4out.values() if not v.get('missing'))}/{len(q4out)}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
