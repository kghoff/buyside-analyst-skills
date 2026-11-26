"""Fill what edgar-xbrl-financials left out, from the SEC's companyfacts for the same company (fetch.py caches it as
peers/<T>/companyfacts.json). Two cases:
1. a whole fiscal year the tool dropped: the SEC tags some 10-Ks alike (Kroger's years ending Feb 2025 and Jan 2026
   are both tagged 2025; Albertsons likewise) and the tool keeps one year per tag. The 10-K list gives the period end;
   the year is rebuilt from the facts at that end with the tags the tool used in the neighbouring years.
2. a field the tool's map misses for a company, from a short list of alternate tags (Kroger's merchandise costs
   exclude D&A; its inventory is FIFO inventory less the LIFO reserve; payables).
Every filled value is a fact the company filed; the cell note names the tag(s) and the period end."""
import datetime as dt

import lines

DURATION = {"income", "cashFlow"}
ANNUAL_FORMS = {"10-K", "10-K/A", "20-F", "40-F"}
ALT = {  # engine field -> alternative tag groups, tried in order; a group sums its tags ("?" optional, "-" subtracted)
    "revenues": [["Revenues"], ["RevenueFromContractWithCustomerExcludingAssessedTax"], ["SalesRevenueNet"],
                 ["SalesRevenueGoodsNet"]],
    "cost_of_revenue": [["CostOfGoodsAndServicesSold"], ["CostOfRevenue"], ["CostOfGoodsSold"],
                        ["CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization"]],
    "inventory": [["InventoryNet"], ["FIFOInventoryAmount", "-InventoryLIFOReserve"]],
    "payables_and_accrued": [["AccountsPayableCurrent", "?AccruedLiabilitiesCurrent", "?AccruedSalariesCurrent"],
                             ["AccountsPayableTradeCurrent", "?AccruedLiabilitiesCurrent", "?AccruedSalariesCurrent"]],
}
FIELDS = sorted({(st, f) for parts in lines.XBRL.values() for st, f, _ in parts})


def fact(cf, tag, end, duration):
    """The filed value of `tag` for the period ending `end` (annual filings; a duration of about a year; the latest
    filing wins, as in the tool)."""
    best = None
    for e in (cf.get("facts", {}).get("us-gaap", {}).get(tag, {}).get("units", {}).get("USD")) or []:
        if e.get("form") not in ANNUAL_FORMS or e.get("end") != end:
            continue
        if duration:
            if not e.get("start"):
                continue
            days = (dt.date.fromisoformat(end) - dt.date.fromisoformat(e["start"])).days
            if not 350 <= days <= 380:
                continue
        elif e.get("start"):
            continue
        if best is None or e.get("filed", "") > best.get("filed", ""):
            best = e
    return None if best is None else best["val"]


def group_value(cf, group, end, duration):
    """Sum of a tag group at `end`, and its text ("FIFOInventoryAmount - InventoryLIFOReserve"); (None, None) if a
    required tag is missing."""
    total, text = 0.0, []
    for spec in group:
        tag = spec.lstrip("?-")
        v = fact(cf, tag, end, duration)
        if v is None:
            if spec.startswith("?"):
                continue
            return None, None
        total += -v if spec.startswith("-") else v
        text.append(("- " if spec.startswith("-") else "+ " if text else "") + tag)
    return total, " ".join(text)


def _tag_near(d, st, field, label):
    P = d.get("provenance", {}).get(st, {})
    for y in sorted(P, key=lambda y: abs(int(y) - label)):
        t = (P[y].get(field) or {}).get("tag")
        if t:
            return t
    return None


def fill_years(d, cf, gap_ends):
    """Case 1. Adds each period end as a new year label (an integer the tool does not use; the caller maps it to the
    end). Returns {label: end} for the years that got at least one value."""
    A, P = d["annual"], d.setdefault("provenance", {})
    used = {int(y) for st in A for y in A[st]}
    out = {}
    for end in sorted(gap_ends):
        label = int(end[:4])
        while label in used:
            label += 1
        got = {}
        for st, field in FIELDS:
            dur = st in DURATION
            tag = _tag_near(d, st, field, label)
            v, text = (fact(cf, tag, end, dur), tag) if tag else (None, None)
            if v is None:
                for group in ALT.get(field, []):
                    v, text = group_value(cf, group, end, dur)
                    if v is not None:
                        break
            if v is not None:
                got[(st, field)] = (v, text)
        if not got:
            continue
        used.add(label)
        for st in ("income", "balance", "cashFlow"):
            A.setdefault(st, {}).setdefault(str(label), {})
            P.setdefault(st, {}).setdefault(str(label), {})
        for (st, field), (v, text) in got.items():
            A[st][str(label)][field] = v
            P[st][str(label)][field] = {"tag": text, "filled": "year missing from the XBRL tool"}
        out[label] = end
    return out


def fill_fields(d, cf, ends):
    """Case 2. Fills a field the tool left empty in an existing year from the alternate tags. Returns
    [(label, field, tag text)]."""
    A, P = d["annual"], d.setdefault("provenance", {})
    done = []
    for st, field in FIELDS:
        if field not in ALT:
            continue
        for label, end in ends.items():
            row = A.get(st, {}).get(str(label))
            if row is None or row.get(field) is not None:
                continue
            for group in ALT[field]:
                v, text = group_value(cf, group, end, st in DURATION)
                if v is not None:
                    row[field] = v
                    P.setdefault(st, {}).setdefault(str(label), {})[field] = {"tag": text,
                                                                              "filled": "field missing from the XBRL tool"}
                    done.append((label, field, text))
                    break
    return done
