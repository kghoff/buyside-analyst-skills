"""What the librarian reads next (manual/brain.md › Operations). Markdown only (the house reads Markdown before PDF),
outside every work folder: a path part starting with "_" is skipped except "_md" (converted documents) and "_web"
(saved web excerpts); "fig" and "sections" are report build folders; "(long version)" reports repeat the short one;
a file whose name starts with "_" (a manifest) is skipped. Remembers what was offered in Brain/_ingested.json
(path -> modified time): a new file, or one changed since, is offered again. A parked entry is a source the backfill
saw and chose not to read.
  python3 lib/brain/sweep.py new --ticker-dir DIR            -> {"sources": [...], "batches": [[...], ...]}
  python3 lib/brain/sweep.py backfill --ticker-dir DIR [--today D]
                                                          -> {"sources": [...], "parked": [...], "batches": [...]}
  python3 lib/brain/sweep.py mark --ticker-dir DIR --paths-file F [--parked-file F2]
(F and F2 hold JSON lists of paths relative to the ticker folder.)"""
import argparse
import datetime as dt
import json
import os
import re

KEEP_UNDERSCORE = {"_md", "_web"}
SKIP_DIRS = {"Brain", "fig", "sections", "node_modules", "Industry P&L"}   # Industry P&L: peers' filings
BATCH = 12
DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")
FISCAL_Q = re.compile(r"\b(\d{4}) Q([1-4])\b")
FISCAL_Y = re.compile(r"\b(\d{4}) 10-K\b")
# Backfill (P-2): the latest one of each research product; the last N of each document kind; the last 12 months of
# events, decks, sell-side, recasts and the user's notes. Everything else is parked.
LATEST_ONE = ["Filings Research", "Street Research", "Valuation", "Short Check", "Earnings Previews",
              "Earnings Reviews", "Pitch", "Momentum", "10-Ks/_md", "10-Qs/_md"]
LAST_N = {"Earnings Calls/_md": 4, "Press Releases/_md": 4}
LAST_12M = ["Investor Events", "Investor Decks", "Sellside Research", "Analyst Notes", "Segment Recasts",
            "Investor Letters", "SEC Correspondence"]


def _ledger_path(root):
    return os.path.join(root, "Brain", "_ingested.json")


def _ledger(root):
    p = _ledger_path(root)
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _ok(rel):
    parts = rel.split(os.sep)
    if not rel.endswith(".md") or "(long version)" in rel:
        return False
    for x in parts[:-1]:
        if x in SKIP_DIRS or (x.startswith("_") and x not in KEEP_UNDERSCORE):
            return False
    return not parts[-1].startswith("_")


def _all(root):
    out = []
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and (not x.startswith("_") or x in KEEP_UNDERSCORE)]
        for f in files:
            rel = os.path.relpath(os.path.join(d, f), root)
            if _ok(rel):
                out.append({"path": rel, "mtime": os.path.getmtime(os.path.join(root, rel))})
    return sorted(out, key=_order)


def new_sources(root):
    """Unfiled or changed sources in publication order (the librarian files oldest first)."""
    led = _ledger(root)
    return [s for s in _all(root) if s["path"] not in led or led[s["path"]]["mtime"] < s["mtime"]]


def _day(s):
    """The source's date: from its name (YYYY-MM-DD; else 'YYYY Qn' as the quarter's last month; else 'YYYY 10-K' as
    the year end), else its modified date. Converted filings are often written the same minute, so the name decides
    their order, not the file time. A fiscal label is read as calendar: close enough to rank a folder and to apply the
    12-month window, not a fact anyone cites."""
    name = os.path.basename(s["path"])
    m = DATE.search(name)
    if m:
        return m.group(1)
    m = FISCAL_Q.search(name)
    if m:
        return f"{m.group(1)}-{int(m.group(2)) * 3:02d}-28"
    m = FISCAL_Y.search(name)
    if m:
        return f"{m.group(1)}-12-31"
    return dt.date.fromtimestamp(s["mtime"]).isoformat()


def _order(s):
    return (_day(s), s["mtime"], s["path"])


def backfill(root, today=None):
    today = dt.date.fromisoformat(today) if today else dt.date.today()
    cut = (today - dt.timedelta(days=365)).isoformat()
    allx = new_sources(root)

    def under(s, pre):
        return s["path"].startswith(pre + os.sep)

    picked = []
    for pre in LATEST_ONE:
        hits = sorted((s for s in allx if under(s, pre) and os.sep + "_" not in s["path"][len(pre):]), key=_order)
        picked += hits[-1:]
    for pre, n in LAST_N.items():
        picked += sorted((s for s in allx if under(s, pre)), key=_order)[-n:]
    for pre in LAST_12M:
        picked += [s for s in allx if under(s, pre) and _day(s) >= cut]
    seen = {s["path"] for s in picked}
    picked = [s for s in allx if s["path"] in seen]
    parked = [s["path"] for s in allx if s["path"] not in seen]
    return picked, parked


def mark(root, paths, parked=()):
    led = _ledger(root)
    parked = set(parked)
    for rel in paths:
        led[rel] = {"mtime": os.path.getmtime(os.path.join(root, rel)), "parked": rel in parked}
    with open(_ledger_path(root), "w", encoding="utf-8") as f:
        json.dump(led, f, indent=1, sort_keys=True)


def batches(sources, size=BATCH):
    return [sources[i:i + size] for i in range(0, len(sources), size)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["new", "backfill", "mark"])
    ap.add_argument("--ticker-dir", required=True)
    ap.add_argument("--paths-file")
    ap.add_argument("--parked-file")
    ap.add_argument("--today")
    a = ap.parse_args()
    if a.cmd == "new":
        s = new_sources(a.ticker_dir)
        print(json.dumps({"sources": s, "batches": [[x["path"] for x in b] for b in batches(s)]}, indent=1))
    elif a.cmd == "backfill":
        s, parked = backfill(a.ticker_dir, a.today)
        print(json.dumps({"sources": s, "parked": parked, "batches": [[x["path"] for x in b] for b in batches(s)]},
                         indent=1))
    else:
        with open(a.paths_file, encoding="utf-8") as f:
            paths = json.load(f)
        parked = []
        if a.parked_file:
            with open(a.parked_file, encoding="utf-8") as f:
                parked = json.load(f)
        mark(a.ticker_dir, paths + parked, parked=parked)
        print(json.dumps({"marked": len(paths) + len(parked)}))


if __name__ == "__main__":
    main()
