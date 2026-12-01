"""What the librarian reads next (manual/brain.md › Operations). Markdown only (the house reads Markdown before PDF),
outside every work folder: a path part starting with "_" is skipped except "_md" (converted documents) and "_web"
(saved web excerpts); "fig" and "sections" are report build folders; "(long version)" reports repeat the short one;
a file whose name starts with "_" (a manifest) is skipped, and so is an iCloud copy ("<name> 2.md" beside
"<name>.md"). Remembers what was offered in Brain/_ingested.json (path -> modified time): a new file, or one changed
since, is offered again. A parked entry is a source the backfill saw and chose not to read.
  python3 lib/brain/sweep.py new --ticker-dir DIR            -> {"sources": [...], "batches": [[...], ...]}
  python3 lib/brain/sweep.py backfill --ticker-dir DIR [--today D]
                                                          -> {"sources": [...], "parked": [...], "batches": [...]}
  python3 lib/brain/sweep.py mark --ticker-dir DIR --paths-file F [--parked-file F2]
(F and F2 hold JSON lists of paths relative to the ticker folder, with "/" on every platform: the brain's anchors use it.)"""
import argparse
import calendar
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
RELEASE = re.compile(r"^(\d{4}) Q([1-4]) .*\brelease (\d{4}-\d{2}-\d{2})\.md$")
COPY = re.compile(r"^(.+) [2-9]\.md$")   # iCloud's "<name> 2.md" copy; a copy only when "<name>.md" sits beside it
# Backfill (P-2): the latest one of each research product; the last N of each document kind; the last 12 months of
# events, decks, sell-side, recasts, the company's other news and the user's notes. Everything else is parked.
LATEST_ONE = ["Filings Research", "Street Research", "Valuation", "Short Check", "Earnings Previews",
              "Earnings Reviews", "Pitch", "Momentum", "Forecast", "Model Updates", "10-Ks/_md", "10-Qs/_md"]
LAST_N = {"Earnings Calls/_md": 4, "Press Releases/_md": 4}
LAST_12M = ["Investor Events", "Investor Decks", "Sellside Research", "Analyst Notes", "Segment Recasts",
            "Investor Letters", "SEC Correspondence", "News Releases"]


def _ledger_path(root):
    return os.path.join(root, "Brain", "_ingested.json")


def _ledger(root):
    p = _ledger_path(root)
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _ok(rel):
    parts = rel.split("/")
    if not rel.endswith(".md") or "(long version)" in rel:
        return False
    for x in parts[:-1]:
        if x in SKIP_DIRS or (x.startswith("_") and x not in KEEP_UNDERSCORE):
            return False
    return not parts[-1].startswith("_")


DRAFT_MARK = "<!-- draft: track-review -->"


def _draft(path):
    """A /track-review draft note (its first line is the marker): not a source until the full note replaces it."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.readline().strip() == DRAFT_MARK
    except OSError:
        return False


def _all(root):
    cal = _calendar(root)
    out = []
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and (not x.startswith("_") or x in KEEP_UNDERSCORE)]
        for f in files:
            m = COPY.match(f)
            if m and m.group(1) + ".md" in files:
                continue
            rel = os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/")   # "/" on every platform: anchors use it
            if _ok(rel) and not _draft(os.path.join(root, rel)):
                mtime = os.path.getmtime(os.path.join(root, rel))
                out.append({"path": rel, "mtime": mtime, "day": _date_of(rel, mtime, cal)})
    return sorted(out, key=_order)


def new_sources(root):
    """Unfiled or changed sources in publication order (the librarian files oldest first)."""
    led = _ledger(root)
    return [s for s in _all(root) if s["path"] not in led or led[s["path"]]["mtime"] < s["mtime"]]


def _calendar(root):
    """The company's own calendar: each fiscal quarter's release date (the earliest release named '<YYYY> Q<n> ...
    release <YYYY-MM-DD>' in Press Releases/_md) and the fiscal year end (_manifest.json fiscalYearEnd, MMDD; else
    December 31)."""
    rel = {}
    d = os.path.join(root, "Press Releases", "_md")
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        m = RELEASE.match(f)
        if m:
            k = (int(m.group(1)), int(m.group(2)))
            rel[k] = min(rel.get(k, m.group(3)), m.group(3))
    fye = (12, 31)
    try:
        with open(os.path.join(root, "_manifest.json"), encoding="utf-8") as f:
            v = str(json.load(f).get("fiscalYearEnd") or "")
        if re.fullmatch(r"\d{4}", v) and 1 <= int(v[:2]) <= 12:
            fye = (int(v[:2]), int(v[2:]))
    except (OSError, ValueError, AttributeError):
        pass
    return {"releases": rel, "fye": fye}


def _period_end_plus(year, q, fye, days=35):
    """Fiscal year `year` ends in fye's month of `year`; quarter q ends (4 - q) * 3 months before it."""
    idx = year * 12 + (fye[0] - 1) - (4 - q) * 3
    y, m = divmod(idx, 12)
    day = min(fye[1], calendar.monthrange(y, m + 1)[1])
    return (dt.date(y, m + 1, day) + dt.timedelta(days=days)).isoformat()


def _date_of(rel, mtime, cal):
    """A source's publication date, for ordering and the backfill's 12-month window: the YYYY-MM-DD in its name;
    else, for 'YYYY Qn' or 'YYYY 10-K', the date of that fiscal quarter's release (Q4's for a 10-K), else the fiscal
    period end plus 35 days; else its modified date. Converted filings are written in the same minute, so the
    company's calendar decides their order, not the file time."""
    name = os.path.basename(rel)
    m = DATE.search(name)
    if m:
        return m.group(1)
    m = FISCAL_Q.search(name) or FISCAL_Y.search(name)
    if m:
        y, q = int(m.group(1)), int(m.group(2)) if m.re is FISCAL_Q else 4
        return cal["releases"].get((y, q)) or _period_end_plus(y, q, cal["fye"])
    return dt.date.fromtimestamp(mtime).isoformat()


def _day(s):
    return s["day"]


def _order(s):
    return (s["day"], s["mtime"], s["path"])


def backfill(root, today=None):
    today = dt.date.fromisoformat(today) if today else dt.date.today()
    cut = (today - dt.timedelta(days=365)).isoformat()
    allx = new_sources(root)

    def under(s, pre):
        return s["path"].startswith(pre + "/")

    picked = []
    for pre in LATEST_ONE:
        hits = sorted((s for s in allx if under(s, pre) and "/_" not in s["path"][len(pre):]), key=_order)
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
