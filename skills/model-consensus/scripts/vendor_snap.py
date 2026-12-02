"""Vendor consensus by line, one snapshot per export date, so the revision history grows line by line (R-152: track
the direction of revisions) and not only for Yahoo's EPS. Read from the exports the user filed in
<Sellside Research>/_Street Data/*.xlsx with the copied vendors.py (consensus vendors only: an estimate vendor is one
house, not the Street). Saved under W/vendor_snapshots/ (W/snapshots/ holds Yahoo's shape, which build.py loads whole).

  python3 vendor_snap.py save --work W --sellside "<Sellside Research>"     -> the files written
table(snaps, lines, periods) -> the two most recent snapshots side by side for the given lines and periods."""
import argparse
import glob
import json
import os
import re

import vendors as VD

DIR = "vendor_snapshots"
STREET = "_Street Data"
DEFAULT_LINES = re.compile(r"revenue|sales|\beps\b|earnings per share", re.I)


def save(work, sellside):
    folder = os.path.join(sellside, STREET)
    out = []
    by = {}
    for p in sorted(glob.glob(os.path.join(folder, "*.xlsx")) + glob.glob(os.path.join(folder, "*.xlsm"))):
        try:
            v = VD.read(p)
        except Exception as e:                 # a file the reader cannot open is reported, never fatal
            out.append({"file": p, "skipped": str(e)})
            continue
        if not v or v.get("kind") != "consensus":
            continue
        key = (v["id"], v.get("asof") or "undated")
        cur = by.get(key)
        by[key] = VD.merge(cur, v) if cur else v
        by[key].setdefault("files", []).append(os.path.basename(p))
    os.makedirs(os.path.join(work, DIR), exist_ok=True)
    for (vid, asof), v in by.items():
        snap = {"vendor": v["name"], "id": vid, "asof": asof, "files": v.get("files", []),
                "lines": {lab: dict(s.get("values") or {}) for lab, s in (v.get("series") or {}).items()}}
        path = os.path.join(work, DIR, f"{vid}-{asof}.json")
        json.dump(snap, open(path, "w", encoding="utf-8"), indent=0)
        out.append({"file": path, "vendor": v["name"], "asof": asof, "lines": len(snap["lines"])})
    return out


def load(work):
    snaps = [json.load(open(p, encoding="utf-8")) for p in glob.glob(os.path.join(work, DIR, "*.json"))]
    return sorted(snaps, key=lambda s: (s.get("id", ""), s.get("asof", "")))


def table(snaps, lines=None, periods=None, max_periods=6):
    """{"vendor", "dates": [older or None, newer], "rows": [{"label", "period", "old", "new", "chg"}]} for the newest
    vendor; `lines`: the labels wanted (default: revenue, sales and EPS lines); `periods`: the labels wanted (default:
    those the newer snapshot has, at most max_periods, forecast-looking first). None without snapshots."""
    if not snaps:
        return None
    vid = snaps[-1]["id"]
    mine = [s for s in snaps if s["id"] == vid]
    new = mine[-1]
    old = mine[-2] if len(mine) > 1 else None
    labels = [l for l in new["lines"] if (l in lines if lines else DEFAULT_LINES.search(l))]
    rows = []
    for lab in labels:
        nv = new["lines"].get(lab) or {}
        ov = (old or {}).get("lines", {}).get(lab) or {} if old else {}
        bare = {q[:-1] if q.endswith("E") else q: q for q in nv}          # MOD labels carry an E on forecasts; vendors do not
        wanted = periods or sorted(nv, key=lambda q: (len(q) < 5, q))
        ps = [bare[w[:-1] if w.endswith("E") else w] for w in wanted if (w[:-1] if w.endswith("E") else w) in bare][:max_periods]
        for p in ps:
            o, n = ov.get(p), nv.get(p)
            chg = (n / o - 1) if (o not in (None, 0) and n is not None) else None
            rows.append({"label": lab, "period": p, "old": o, "new": n, "chg": chg})
    return {"vendor": new["vendor"], "dates": [old["asof"] if old else None, new["asof"]], "rows": rows,
            "files": {"new": new.get("files", []), "old": (old or {}).get("files", [])}}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["save"])
    ap.add_argument("--work", required=True)
    ap.add_argument("--sellside", required=True)
    a = ap.parse_args()
    print(json.dumps(save(a.work, a.sellside), indent=1))


if __name__ == "__main__":
    main()
