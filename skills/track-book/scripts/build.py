"""Build /track-book's tabs into a copy of <research_dir>/_book.xlsx (spec 5, 7): the pitched names (names.py), each
gathered (gather.py), today's last prices (fetch_prices.mjs), what the rebuild keeps (keep.py), the tabs (layout.py),
written by book.write (our tabs only). Writes W/layout.json (tabs + verify's expected values),
W/archive_pending.json (copyover.py applies it to _book/archive.json after the copy) and prints the report.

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
import reads  # noqa: E402
from tabkit import W  # noqa: E402

WORKBOOK, LOCK = "_book.xlsx", "~$_book.xlsx"
FETCH = os.path.join(HERE, "fetch_prices.mjs")
PRICE_DAYS = 3                                         # a last price older than this many calendar days is reported


def skeleton(t, model, e):
    """The row of a name whose gathering failed in a way gather.name does not expect: blank, with the reason."""
    return {"ticker": t, "status": None, "since": None,
            "version": {"n": None, "date": None, "kind": None, "call": None, "action": None, "price": None},
            "levels": {"buy": None, "no_brainer": None, "trim": None}, "catalysts": [],
            "position": {"shares": None, "avg_cost": None}, "model": model, "sum": reads.sum_values(None),
            "short": None, "monitor": None, "gics": {}, "version_old": False, "last_monitor": None,
            "problems": [f"could not gather ({type(e).__name__}: {e})"]}


def gather_one(rd, t, m, today, values, gics):
    try:
        return gather.name(rd, t, m["model"], today, values=values, gics=gics, why_no_model=m.get("why"))
    except Exception as e:                             # one bad name never stops the refresh
        return skeleton(t, m["model"], e)


def stale_prices(prices, today, days=PRICE_DAYS):
    """{ticker: price date} for each price dated more than `days` calendar days before today (or not a date)."""
    out = {}
    for t, p in prices.items():
        try:
            old = (today - dt.date.fromisoformat(str(p.get("date")))).days > days
        except ValueError:
            old = True
        if old:
            out[t] = p.get("date")
    return out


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
    kept = keep.read(path)                             # stops before any work when one of our tabs lost its header
    archived = keep.load_archive(os.path.join(rd, "_book", "archive.json"))
    tickers = names.pitched(rd)
    models = names.models(rd, tickers, locate)
    import lo
    if values is gather.model_values and lo.SOFFICE is None and any(m["model"] for m in models.values()):
        raise SystemExit("LibreOffice not found. Install it once with: brew install --cask libreoffice")
    if gics is None:
        found = gather.gics_many(tickers)
        gics = lambda t: found.get(t, {})                                          # noqa: E731
    rows = [gather_one(rd, t, models[t], today, values, gics) for t in tickers]
    px = prices(tickers, (today - dt.timedelta(days=10)).isoformat())
    old_px = stale_prices(px["prices"], today)
    for n in rows:
        if n["ticker"] in old_px:
            n["problems"].append(f"price is from {old_px[n['ticker']]}, more than {PRICE_DAYS} days ago: check the "
                                 "ticker (halted, delisted or renamed?)")
    order = {"long": 0, "short": 1}
    book_rows = sorted((n for n in rows if n["status"] in order), key=lambda n: (order[n["status"]], n["ticker"]))
    pipe_rows = [n for n in rows if n["status"] not in order and n["status"] != "closed"]
    # a name not written on Book or Pipeline now (closed, or no longer pitched) leaves; a returning one is restored (P-7)
    written = {n["ticker"] for n in book_rows + pipe_rows}
    user, pending = keep.plan_archive(kept["user"], written, archived, day)
    st = book.styles(path)
    tabs, results = {}, {}
    for tab, rs in (("Book", book_rows), ("Pipeline", pipe_rows)):
        w = W(st)
        results.update(layout.name_table(w, tab, rs, px["prices"], user, day))
        tabs[tab] = w
    span = (layout.R0, layout.R0 + max(len(book_rows), 1) - 1)
    for tab, fn in (("Coverage", lambda w: layout.coverage(w, rows)),
                    ("Exposure", lambda w: layout.exposure(w, book_rows, span)),
                    ("Wedge", lambda w: layout.wedge(w, [results[n["ticker"]]["irr"] for n in book_rows if n["status"] == "long"],
                                                     [results[n["ticker"]]["irr"] for n in book_rows if n["status"] == "short"], span)),
                    ("Calendar", lambda w: layout.calendar(w, book_rows + pipe_rows, day))):
        w = W(st)
        fn(w)
        tabs[tab] = w
    new_hist = [{"date": day, "ticker": n["ticker"], "status": n["status"], "call": n["version"]["call"],
                 **{k: results.get(n["ticker"], {}).get(k) for k in ("price", "irr", "rr", "rung")}}
                for n in book_rows + pipe_rows]
    w = W(st)
    layout.history(w, keep.history(kept["history"], new_hist, day))
    tabs["History"] = w
    book.write(path, out, {k: (v, []) for k, v in tabs.items()})
    with open(os.path.join(work, "layout.json"), "w") as f:
        json.dump({"tabs": list(tabs), "expected": {k: v.expected for k, v in tabs.items()}}, f, indent=1, default=str)
    with open(os.path.join(work, "archive_pending.json"), "w") as f:
        json.dump(pending, f, indent=1, sort_keys=True, default=str)
    left_out = sorted(t for t in os.listdir(rd) if os.path.isfile(os.path.join(rd, t, "Brain", "thesis.md"))
                      and t not in tickers)
    rep = {"sha": sha, "names": tickers, "book": [n["ticker"] for n in book_rows],
           "pipeline": [n["ticker"] for n in pipe_rows], "closed": [n["ticker"] for n in rows if n["status"] == "closed"],
           "left_out_no_pitch": left_out, "models": models, "failed_prices": px["failed"],
           "problems": {n["ticker"]: n["problems"] for n in rows if n["problems"]},
           "archived": sorted(pending["leaving"]), "restored": pending["restored"],
           "renamed_tabs": kept["renamed"], "stale_prices": old_px,
           "stale": [n["ticker"] for n in rows if n["ticker"] in results and
                     bookmath.stale(results[n["ticker"]]["price"], n["version"]["price"], n["version_old"])]}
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
