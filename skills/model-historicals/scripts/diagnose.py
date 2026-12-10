"""Step 2 - look for the things that must never be handled silently.

usage: python3 diagnose.py --src <source folder> --work <work_dir>

Reads <work>/filings.json (from extract.py) and the 10-K markdown, writes <work>/diagnostics.md with:
  A. SEGMENT CHANGES      -> STOP and ask the user (always)
  B. STOCK SPLITS         -> detected from restated share counts; suggests a decisions.json entry
  C. RESTATEMENTS         -> later filings showing different numbers for an already-reported period
  D. ACCOUNTING CHANGES   -> ASUs each 10-K says were adopted (read the note for any flagged in C)
  E. STATEMENT STRUCTURE  -> income-statement lines that appear / disappear between 10-Ks"""
import math, argparse, json, os, re
from extract import map_is, map_bs, map_cf, tot, discover, norm


def shifted(rows, k):
    return [(lab, v[k:]) for lab, v in rows]


def prev_key(key):
    if key.startswith("FY"):
        return {"IS": f"FY {int(key[3:]) - 1:02d}", "BS": f"FY {int(key[3:]) - 1:02d}", "CF": f"FY {int(key[3:]) - 1:02d}"}
    q, yy = key[:2], int(key[3:])
    return {"IS": f"{q} {yy - 1:02d}", "BS": f"FY {yy - 1:02d}", "CF": f"{q} {yy - 1:02d}"}


def summary(t, k=0):
    I, Ic = map_is(shifted(t["IS"], k), []); B, Bc = map_bs(shifted(t["BS"], k), []); C, Cc = map_cf(shifted(t["CF"], k), [])
    # GGG: no share counts on the income statement (they are in the EPS note), so a split would go unseen; net income
    # over basic EPS stands in for the count, which is exact enough for a split's ratio
    sb = Ic.get("SB") or (Ic["NI"] / Ic["EPSB"] if Ic.get("NI") and Ic.get("EPSB") else None)
    return {"IS": {"Revenue": tot(I, "REV"), "Cost of sales": tot(I, "COGS"), "Operating income": Ic.get("OI"),
                   "Net income": Ic.get("NI"), "Shares basic": sb, "Shares diluted": Ic.get("SD")},
            "BS": {"Total assets": Bc.get("TA"), "Total liabilities": Bc.get("TL"), "Equity": tot(B, "EQ"), "Cash": tot(B, "CASH")},
            "CF": {"CFO": Cc.get("CFO"), "CFI": Cc.get("CFI"), "CFF": Cc.get("CFF")}}


SEG_SYN = {"single": "one", "1": "one", "2": "two", "3": "three", "4": "four"}
# 'reportable operating segments for the NIKE Brand are: A; B; and C' / 'two reportable segments: A and B'
SEG_LIST = re.compile(r"\b(?:reportable|operating) segments?\b(?:[^.:|]{0,60}?\b(?:are|were|will be|consist of|comprise)\b)?\s*:\s*([^.|]{3,300})", re.I)


def seg_names(s):
    """the normalized names in one listed-segments phrase: parentheticals, quotes and '&' vs 'and' don't count"""
    s = re.split(r",? and (?:include|includes|are|is|were)\b|,? (?:which|each of which)\b", s, flags=re.I)[0]
    s = re.sub(r"\([^)]*\)|[\"“”'’]", "", s)
    parts = s.split(";") if ";" in s else re.split(r",|\band\b", s)     # '&' is inside a name ('Central & Eastern Europe')
    names = {re.sub(r"\s+", " ", re.sub(r"^\s*and\s+", "", p).replace("&", " and ")).strip().lower() for p in parts}
    names = frozenset(n for n in names if n)
    # a year or a sentence is not a segment name ('Fiscal 2019 compared to fiscal 2018 ...'): not a segment list
    return frozenset() if any(re.search(r"\d", n) or len(n.split()) > 8 for n in names) else names


def segments_in(txt):
    """(stated counts, set of named segment lists, first mention) from one 10-K's text"""
    txt = re.sub(r"\b([A-Z])\.([A-Z])\.", r"\1\2", txt)      # 'U.S.' would end the sentence
    hits = re.findall(r"[^.|]{0,120}\b(?:reportable|operating) segments?\b[^.|]{0,80}", txt, re.I)
    nums = sorted({SEG_SYN.get(m.lower(), m.lower()) for h in hits for m in re.findall(r"(?<![-\u2013\d])\b(one|single|two|three|four|five|six|seven|\d+)\s+(?:reportable\s+|operating\s+)?segments?\b", h, re.I)})
    lists = {n for m in SEG_LIST.finditer(txt) if len(n := seg_names(m.group(1))) >= 2}
    return nums, lists, (hits[0].strip()[:160] if hits else "(no segment language found)")


def segment_change(seg):
    """seg: [(year, counts, lists)]. A change = the stated counts or the named lists differ between 10-Ks (a 10-K
    naming both the old and the announced new segments differs from the years either side of it)"""
    return len({tuple(n) for _, n, _ in seg if n}) > 1 or len({frozenset(l) for _, _, l in seg if l}) > 1


def split_ratio(ov, nv):
    """a share count as first filed (ov) against a later filing's comparative (nv): the split factor, or None. USFD prints
    counts in thousands in one filing and in units or millions in the next, so the units are taken out first (the
    nearest power of 1,000); what is left is a split only when it is clear of ordinary drift"""
    if not ov or not nv or ov < 0 or nv < 0: return None
    r = nv / ov
    r /= 1000 ** round(math.log(r, 1000))
    if r > 1.5 or r < 0.67: return r
    # HEI: a single 5-for-4. Between 1.15 and 1.5 only a common split fraction counts (6-for-5, 5-for-4, 4-for-3); ROL: a
    # 3-for-2 whose comparative count drifted just under 1.5x (0.3273 / 0.2182 = 1.49995) was missed
    return next((f for f in (1.2, 1.25, 4 / 3, 1.5) if abs(r / f - 1) <= 0.015), None)


def split_steps(keys, own):
    """share_splits entries from each period's own restatement ratio (own: period -> the next year's comparative over the
    count as filed). A period's factor to today's basis is its own ratio times the factor of the filing that restated it
    (HEI: three 5-for-4 splits in 15 months, so Q1 17 needs 1.5625 x 1.25); a step is where that product changes."""
    nxt = lambda k: f"{k[:3]}{int(k[3:]) + 1:02d}"
    cum = {}
    for k in sorted(keys, key=order, reverse=True):
        cum[k] = own.get(k, 1.0) * cum.get(nxt(k), 1.0)
    ks, steps = sorted(keys, key=order), []
    for a, b in zip(ks, ks[1:] + [None]):
        f = cum[a] / (cum[b] if b else 1.0)
        if abs(f - 1) > 0.015: steps.append({"through_period": a, "factor": round(f) if abs(f - round(f)) < 0.015 else round(f, 4)})
    return steps


def order(key):
    return (int(key[3:]), 5 if key.startswith("FY") else int(key[1]))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--src", required=True); ap.add_argument("--work", required=True)
    a = ap.parse_args()
    raw = json.load(open(os.path.join(a.work, "filings.json")))
    orig = {k: summary(v["tables"]) for k, v in raw.items() if set(v["tables"]) == {"IS", "BS", "CF"}}
    restate, splits = [], []
    for key in sorted(raw, key=order):
        t = raw[key]["tables"]
        if set(t) != {"IS", "BS", "CF"}: continue
        try: comp = summary(t, 1)
        except Exception: continue
        pk = prev_key(key)
        for st in ("IS", "BS", "CF"):
            o = orig.get(pk[st], {}).get(st)
            if not o: continue
            for item, nv in comp[st].items():
                ov = o.get(item)
                if nv is None or ov is None: continue
                if item.startswith("Shares"):
                    r = split_ratio(ov, nv)
                    if r: splits.append((key, pk[st], item, ov, nv, r))
                    continue
                if abs(nv - ov) > max(0.2, 0.005 * abs(ov)):
                    restate.append((pk[st], item, ov, nv, key))
    # segments: what each 10-K says about reportable segments
    files = discover(a.src)
    seg = []
    for k in sorted(x for x in files if x[0] == "10-K"):
        nums, lists, first = segments_in(open(files[k][0], encoding="utf-8", errors="ignore").read())
        seg.append((k[1], nums, lists, first))
    seg_change = segment_change([s[:3] for s in seg])
    recasts = os.path.isdir(os.path.join(a.src, "Segment Recasts")) and any(
        f.endswith(".md") for _, _, fs in os.walk(os.path.join(a.src, "Segment Recasts")) for f in fs)
    # accounting standards each 10-K says were adopted
    asu = {}
    for k in sorted(x for x in files if x[0] == "10-K"):
        txt = open(files[k][0], encoding="utf-8", errors="ignore").read()
        for m in re.finditer(r"[^.]{0,200}ASU (?:No\. )?(20\d\d-\d\d)[^.]{0,200}", txt):
            s = m.group(0)
            if re.search(r"\bwe adopted|\bour adoption|upon (the )?adoption|adopted (ASU|the|this|on|as of|in|effective|using)|adoption of ASU[^.]{0,60}\b(on|as of|in the|effective)\b", s, re.I) \
                    and not re.search(r"not yet|will adopt|evaluating|considering|is effective for|early adoption is permitted|may adopt", s, re.I):
                asu.setdefault(m.group(1), {}).setdefault(k[1], re.sub(r"\s+", " ", s.strip())[:220])
    # income-statement structure changes between 10-Ks
    labels = {}
    for key, v in raw.items():
        if key.startswith("FY") and "IS" in v["tables"]:
            labels[int(key[3:])] = {norm(l) for l, vals in v["tables"]["IS"] if vals and "per share" not in norm(l) and not norm(l).startswith("shares")}
    struct = []
    ys = sorted(labels)
    for y0, y1 in zip(ys, ys[1:]):
        add, rem = labels[y1] - labels[y0], labels[y0] - labels[y1]
        if add or rem: struct.append((y1, sorted(add), sorted(rem)))

    with open(os.path.join(a.work, "diagnostics.md"), "w") as f:
        f.write("# Diagnostics\n\n## A. Segments (any change = STOP and ask the user)\n\n")
        f.write(f"**{'POSSIBLE SEGMENT CHANGE - STOP AND ASK' if seg_change or recasts else 'No change detected'}**"
                + (" (Segment Recasts folder has files)" if recasts else "") + "\n\n| 10-K | segment counts mentioned | segments named | first mention |\n|---|---|---|---|\n")
        for y, n, l, h in seg:
            named = " / ".join("; ".join(sorted(x)) for x in sorted(l, key=sorted)) or "-"
            f.write(f"| {y} | {', '.join(n) or '-'} | {named} | {h} |\n")
        f.write("\n## B. Stock splits (share counts restated in later filings)\n\n")
        if not splits: f.write("None detected.\n")
        else:
            first = min(splits, key=lambda s: order(s[0]))
            f.write("| Restated in | Period | Item | Originally | Restated | Ratio |\n|---|---|---|---|---|---|\n")
            for s in sorted(splits, key=lambda s: order(s[0]))[:12]:
                f.write(f"| {s[0]} | {s[1]} | {s[2]} | {s[3]} | {s[4]} | {s[5]:.2f}x |\n")
            prior = sorted([k for k in raw if order(k) < order(first[0])], key=order)
            through = [k for k in prior if not k.startswith("FY")][-1] if prior else "?"
            own = {}
            for s in sorted(splits, key=lambda s: s[2] != "Shares basic"): own.setdefault(s[1], s[5])
            steps = split_steps([k for k in raw if set(raw[k]["tables"]) == {"IS", "BS", "CF"}], own)
            for st in steps: st["note"] = "stock split; pre-split share counts multiplied so EPS is comparable (name the split and its date)"
            f.write(f"\nFirst filing with split-adjusted comparatives: **{first[0]}** (ratio {first[5]:.2f}x). Every period whose own filing came "
                    f"before a split needs its share counts multiplied; factors compound (a period before two splits gets both). "
                    f"Check each `through_period` is the last period whose own filing came before that split. Suggested decisions.json entry:\n\n"
                    f"```json\n\"share_splits\": {json.dumps(steps)}\n```\n")
        f.write("\n## C. Restatements / reclassifications (a later filing shows different numbers for a period)\n\n")
        if not restate: f.write("None detected.\n")
        else:
            f.write("Default policy: keep each period **as originally filed** (internally consistent quarters). Decide case by case and log it.\n\n"
                    "| Period | Item | As originally filed | In later filing | Later filing |\n|---|---|---|---|---|\n")
            for r in restate: f.write(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} |\n")
        f.write("\n## D. Accounting standards each 10-K says were adopted\n\nRead the 'Recently adopted' note for any ASU that lines up with a restatement in C.\n\n| ASU | 10-K years mentioning adoption | snippet |\n|---|---|---|\n")
        for k, v in sorted(asu.items()):
            y0 = min(v); f.write(f"| {k} | {', '.join(map(str, sorted(v)))} | {v[y0]} |\n")
        f.write("\n## E. Income-statement line changes between 10-Ks\n\n")
        for y, add, rem in struct: f.write(f"- **{y}**: added {add or '-'}; removed {rem or '-'}\n")
    print(f"segment change: {seg_change or recasts} | splits flagged: {len(splits)} | restated items: {len(restate)} | ASUs: {len(asu)} | IS structure changes: {len(struct)}")


if __name__ == "__main__":
    main()
