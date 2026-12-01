"""Build /track-book's tabs into a copy of <research_dir>/_book.xlsx (spec 5, 7): the pitched names (names.py), each
gathered (gather.py), today's last prices (fetch_prices.mjs), what the rebuild keeps (keep.py), the tabs (layout.py),
written by book.write (our tabs only). Writes W/layout.json (tabs + verify's expected values) and prints the report.

usage: python3 build.py --work W --out W/out.xlsx"""
import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "lib"))
import book  # noqa: E402
import bookmath  # noqa: E402
import gather  # noqa: E402
import keep  # noqa: E402
import layout  # noqa: E402
import names  # noqa: E402
from tabkit import W  # noqa: E402

WORKBOOK, LOCK = "_book.xlsx", "~$_book.xlsx"
FETCH = os.path.join(HERE, "fetch_prices.mjs")


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def node_prices(tickers, frm):
    if not tickers:
        return {"prices": {}, "failed": {}}
    try:
        p = subprocess.run(["node", FETCH, "--from", frm, *tickers], capture_output=True, text=True, timeout=900)
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:   # every price blank and named, never a stop
        return {"prices": {}, "failed": {t: f"fetch_prices.mjs did not run: {e}" for t in tickers}}
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"prices": {}, "failed": {t: p.stderr.strip()[-300:] or "no answer" for t in tickers}}


def run(rd, work, out, today, values=gather.model_values, gics=None, locate=names.locate, prices=node_prices):
    """gics: a per-ticker lookup (tests inject one); None asks gics-cli once for every name."""
    os.makedirs(work, exist_ok=True)
    path = os.path.join(rd, WORKBOOK)
    if os.path.exists(os.path.join(rd, LOCK)):
        raise SystemExit("track-book: Excel has _book.xlsx open. Close it, then rerun.")
    if not os.path.exists(path):
        book.create(path)
    sha = sha256(path)
    day = today.isoformat()
    tickers = names.pitched(rd)
    models = names.models(rd, tickers, locate)
    import lo
    if values is gather.model_values and lo.SOFFICE is None and any(m["model"] for m in models.values()):
        raise SystemExit("LibreOffice not found. Install it once with: brew install --cask libreoffice")
    if gics is None:
        found = gather.gics_many(tickers)
        gics = lambda t: found.get(t, {})                                          # noqa: E731
    rows = [gather.name(rd, t, models[t]["model"], today, values=values, gics=gics) for t in tickers]
    px = prices(tickers, (today - dt.timedelta(days=10)).isoformat())
    kept = keep.read(path)
    order = {"long": 0, "short": 1}
    book_rows = sorted((n for n in rows if n["status"] in order), key=lambda n: (order[n["status"]], n["ticker"]))
    pipe_rows = [n for n in rows if n["status"] not in order and n["status"] != "closed"]
    st = book.styles(path)
    tabs, results = {}, {}
    for tab, rs in (("Book", book_rows), ("Pipeline", pipe_rows)):
        w = W(st)
        results.update(layout.name_table(w, tab, rs, px["prices"], kept["user"], day))
        tabs[tab] = w
    span = (layout.R0, layout.R0 + max(len(book_rows), 1) - 1)
    for tab, fn in (("Coverage", lambda w: layout.coverage(w, rows)),
                    ("Exposure", lambda w: layout.exposure(w, book_rows, span)),
                    ("Wedge", lambda w: layout.wedge(w, [results[n["ticker"]]["irr"] for n in book_rows if n["status"] == "long"],
                                                     [results[n["ticker"]]["irr"] for n in book_rows if n["status"] == "short"], span)),
                    ("Calendar", lambda w: layout.calendar(w, rows, day))):
        w = W(st)
        fn(w)
        tabs[tab] = w
    new_hist = [{"date": day, "ticker": n["ticker"], "status": n["status"], "call": n["version"]["call"],
                 **{k: results.get(n["ticker"], {}).get(k) for k in ("price", "irr", "rr", "rung")}}
                for n in book_rows + pipe_rows]
    w = W(st)
    layout.history(w, keep.history(kept["history"], new_hist, day))
    tabs["History"] = w
    # a name not written on Book or Pipeline now (closed, or no longer pitched) has its cells archived (P-7)
    written = {n["ticker"] for n in book_rows + pipe_rows}
    keep.archive(os.path.join(rd, "_book", "archive.json"), kept["user"], written, day)
    book.write(path, out, {k: (v, []) for k, v in tabs.items()})
    with open(os.path.join(work, "layout.json"), "w") as f:
        json.dump({"tabs": list(tabs), "expected": {k: v.expected for k, v in tabs.items()}}, f, indent=1, default=str)
    left_out = sorted(t for t in os.listdir(rd) if os.path.isfile(os.path.join(rd, t, "Brain", "thesis.md"))
                      and t not in tickers)
    rep = {"sha": sha, "names": tickers, "book": [n["ticker"] for n in book_rows],
           "pipeline": [n["ticker"] for n in pipe_rows], "closed": [n["ticker"] for n in rows if n["status"] == "closed"],
           "left_out_no_pitch": left_out, "models": models, "failed_prices": px["failed"],
           "problems": {n["ticker"]: n["problems"] for n in rows if n["problems"]},
           "archived": sorted(set(kept["user"]) - written),
           "stale": [n["ticker"] for n in rows if n["ticker"] in results and
                     bookmath.stale(results[n["ticker"]]["price"], n["sum"]["price_then"], n["valuation_old"])]}
    with open(os.path.join(work, "report.json"), "w") as f:
        json.dump(rep, f, indent=1)
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    import settings
    print(json.dumps(run(settings.research_dir(), a.work, a.out, dt.date.today()), indent=1))


if __name__ == "__main__":
    main()
