"""Broker actions and consensus figures from aggregator pages the user filed in Sellside Research, for any stock.

Yahoo's rating feed misses some covering brokers and can lag a downgrade by months. A Google Finance or Koyfin page
printed to PDF (or screenshotted) and dropped into Sellside Research is converted by collect-documents into Markdown
tables; this script reads those tables and writes W/supplement.json so build.py can fill the broker table from them
and show their consensus beside Yahoo's. Only firms of type `aggregator` in firms.json are read; only the newest page
per firm, dated within AGE_DAYS of the snapshot. Nothing is guessed: a broker name firms.json cannot match is skipped
and reported.

usage: python3 supplement.py --work W --sellside "<Sellside Research dir>"
"""
import argparse
import glob
import json
import os
import re
import sys
from datetime import date, timedelta

import firms as FM
import snapshots

AGE_DAYS = 90
KIND = {"initiated": "Initiation", "initiates": "Initiation", "upgraded": "Upgrade", "upgrades": "Upgrade",
        "downgraded": "Downgrade", "downgrades": "Downgrade", "reiterated": "Reiterate", "reiterates": "Reiterate",
        "maintained": "Maintains", "maintains": "Maintains", "resumed": "Initiation", "assumed": "Initiation"}
# consensus keys: (regex on the label cell, key)
PT_KEYS = [(r"^(12-month )?average( target)?$|^price target - average$|^average \(callout\)$|^mean( target)?$", "mean"),
           (r"^highest$|^price target - highest$|^high( \(callout\))?$|^high( target)?$", "high"),
           (r"^lowest$|^price target - lowest$|^low( \(callout\))?$|^low( target)?$", "low"),
           (r"^number of (covering )?analysts$|^# ?(of )?analysts$", "n")]
FILE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2}) (.+?) (?:" + "|".join([
    "initiation", "deep dive", "industry", "preview", "flash note", "earnings recap", "rating change", "event takeaways",
    "survey", "company report", "quant rating", "article", "investor letter", "short report", "news", "consensus data",
    "expert call"]) + r") - ")


def _num(s):
    m = re.search(r"-?\d[\d,]*\.?\d*", str(s).replace("$", ""))
    return float(m.group().replace(",", "")) if m else None


def _date(s):
    s = str(s).strip()
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m:
        return date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s)
    return date(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def _cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def pages(sellside, F, asof):
    """[(firm, date, label, path)]: every aggregator page per firm within AGE_DAYS, newest first; plus the skipped
    ones. All pages, not the newest one: a vendor's export arrives as several documents the same day (a targets
    table, a consensus by line, a valuation grid) and only one of them holds the broker table (2026-12-02)."""
    found, skipped = [], []
    for p in sorted(glob.glob(os.path.join(sellside, "**", "_md", "*.md"), recursive=True)):
        label = os.path.basename(p)[:-3]
        m = FILE_RE.match(label)
        if not m:
            continue
        f = F.match(m.group(2))
        if not f or f["type"] != "aggregator":
            continue
        d = date.fromisoformat(m.group(1))
        if (asof - d).days > AGE_DAYS or d > asof:
            skipped.append({"file": p, "why": f"page dated {d}, more than {AGE_DAYS} days before the snapshot or after it"})
            continue
        found.append((f["name"], d, label, p))
    return sorted(found, key=lambda x: (x[0], -x[1].toordinal(), x[2])), skipped


def parse_actions(text, label, F):
    """Broker rows from every analyst table on the page (header has Firm, Recommendation or Rating, and Date).
    Returns (rows newest-first, skipped). Row shape = ratings.actions plus `source`; duplicates keep the newest."""
    lines = text.splitlines()
    cols = None
    seen, skipped = {}, []
    for i, line in enumerate(lines, 1):
        if not line.strip().startswith("|"):
            cols = None
            continue
        cells = _cells(line)
        low = [c.lower() for c in cells]
        if "firm" in low and "date" in low and any(c in low for c in ("recommendation", "rating")):
            cols = {name: low.index(name) for name in low if name}
            continue
        if cols is None or set(line.strip()) <= set("|-: "):
            continue
        if len(cells) < len(cols):
            continue
        raw_firm = cells[cols["firm"]]
        f = F.match(raw_firm)
        d = _date(cells[cols["date"]])
        if not f:
            skipped.append({"line": i, "firm": raw_firm, "why": "firm not in firms.json"})
            continue
        if d is None:
            skipped.append({"line": i, "firm": raw_firm, "why": "date unreadable"})
            continue
        to = cells[cols.get("recommendation", cols.get("rating"))]
        act = cells[cols["action"]].lower() if "action" in cols else ""
        ptc = next((cols[k] for k in cols if k.startswith("price target") or k == "target" or k == "pt"), None)
        pt = _num(cells[ptc]) if ptc is not None else None
        row = {"date": d, "raw": raw_firm, "firm": f["name"], "type": f["type"], "from": "", "to": to,
               "bucket": F.bucket(to), "kind": KIND.get(act, "Maintains"), "pt_from": None, "pt_to": pt,
               "split_adj": False, "source": f"{label}, line {i}"}
        if f["name"] not in seen or d > seen[f["name"]]["date"]:
            seen[f["name"]] = row
    rows = sorted(seen.values(), key=lambda r: (r["date"], r["firm"]), reverse=True)
    return rows, skipped


def parse_consensus(text, label, labels):
    """{'pt': {mean/high/low/n: {'value', 'line', 'raw'}}, 'eps': {label: {...}}} from two-column tables and
    'Based on N analysts' sentences. labels: the run's period labels {'q','fy','fy1'} -> 'FY 26' etc.; an EPS
    row labelled by fiscal year ('FY 2026') maps to the label ending in the same two digits."""
    out = {"pt": {}, "eps": {}}
    fy = {v[-2:]: v for k, v in labels.items() if v and k in ("fy", "fy1") and str(v).upper().startswith("FY")}
    for i, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith("|"):
            cells = _cells(line)
            if len(cells) < 2 or set(line.strip()) <= set("|-: "):
                continue
            key, val = cells[0].lower(), cells[1]
            for pat, k in PT_KEYS:
                if re.fullmatch(pat, key) and k not in out["pt"] and _num(val) is not None:
                    out["pt"][k] = {"value": _num(val) if k != "n" else int(_num(val)), "line": i, "raw": val}
            m = re.fullmatch(r"(?:fy ?)?(\d{4})(?:e)?", key)
            if m and m.group(1)[-2:] in fy and _num(val) is not None and fy[m.group(1)[-2:]] not in out["eps"]:
                out["eps"][fy[m.group(1)[-2:]]] = {"value": _num(val), "line": i, "raw": val}
            if re.fullmatch(r"eps \(ntm\)( \(callout\))?", key) and "NTM" not in out["eps"] and _num(val) is not None:
                out["eps"]["NTM"] = {"value": _num(val), "line": i, "raw": val}
        else:
            m = re.search(r"based on (\d+) (?:wall street )?analysts", line, re.I)
            if m and "n" not in out["pt"]:
                out["pt"]["n"] = {"value": int(m.group(1)), "line": i, "raw": m.group(0)}
    return out


def merge_rows(rows, dropped, supp, asof, cover_days=365):
    """Fold supplement actions into Yahoo's latest-per-firm rows. A firm with no Yahoo action in the window is added;
    a newer supplement action replaces Yahoo's row (its target comes with it); an older one is ignored. Firms the
    supplement covers leave `dropped`. Returns (rows, dropped, used) where used lists {firm, how, source}."""
    by = {r["firm"]: r for r in rows}
    used = []
    for s in sorted(supp, key=lambda r: r["date"], reverse=True):
        if (asof - s["date"]).days > cover_days or s["date"] > asof or s["firm"] in {u["firm"] for u in used}:
            continue
        row = {**s, "pt": s["pt_to"], "pt_date": s["date"] if s["pt_to"] else None}
        cur = by.get(s["firm"])
        if cur is None:
            by[s["firm"]] = row
            used.append({"firm": s["firm"], "how": "added", "source": s["source"]})
        elif s["date"] > cur["date"]:
            if row["pt"] is None and cur.get("pt"):          # keep Yahoo's last target when the page prints none
                row["pt"], row["pt_date"] = cur["pt"], cur["pt_date"]
            by[s["firm"]] = row
            used.append({"firm": s["firm"], "how": f"replaced Yahoo's {cur['date']} action", "source": s["source"]})
    covered = {u["firm"] for u in used}
    return list(by.values()), [d for d in dropped if d["firm"] not in covered], used


def run(work, sellside):
    F = FM.Firms()
    snap = snapshots.load_all(work)[-1]
    asof = date.fromisoformat(snap["asof"])
    try:
        import periods
        labels = snapshots.consensus(snap, periods.fye_month(snap))["labels"]
    except Exception:
        labels = {}
    pg, skipped = pages(sellside, F, asof)
    out = {"asof": snap["asof"], "actions": [], "consensus": [], "pages": [], "skipped": skipped}
    for firm, d, label, p in pg:
        text = open(p, errors="ignore").read()
        rows, sk = parse_actions(text, label, F)
        cons = parse_consensus(text, label, labels)
        out["actions"] += [{**r, "date": r["date"].isoformat()} for r in rows]
        out["skipped"] += [{"file": p, **s} for s in sk]
        out["pages"].append({"firm": firm, "date": d.isoformat(), "label": label, "file": p, "actions": len(rows),
                             "consensus_keys": sorted(cons["pt"]) + sorted(cons["eps"])})
        if cons["pt"] or cons["eps"]:
            out["consensus"].append({"firm": firm, "date": d.isoformat(), "label": label, "file": p, **cons})
    # one row per firm across pages: newest wins
    best = {}
    for a in sorted(out["actions"], key=lambda a: a["date"], reverse=True):
        best.setdefault(a["firm"], a)
    out["actions"] = sorted(best.values(), key=lambda a: (a["date"], a["firm"]), reverse=True)
    json.dump(out, open(os.path.join(work, "supplement.json"), "w"), indent=1, default=str)
    return out


def load(work):
    """supplement.json with dates parsed, or None."""
    p = os.path.join(work, "supplement.json")
    if not os.path.exists(p):
        return None
    d = json.load(open(p))
    for a in d["actions"]:
        a["date"] = date.fromisoformat(a["date"])
    return d


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--sellside", required=True)
    a = ap.parse_args()
    res = run(a.work, a.sellside)
    print(json.dumps({"pages": res["pages"], "actions": [(x["firm"], x["date"], x["to"], x["pt_to"], x["source"]) for x in res["actions"]],
                      "consensus": [(c["firm"], c["date"], {k: v["value"] for k, v in c["pt"].items()},
                                     {k: v["value"] for k, v in c["eps"].items()}) for c in res["consensus"]],
                      "skipped": res["skipped"]}, indent=1, default=str))
