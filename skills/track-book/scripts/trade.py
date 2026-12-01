"""One fill into a name's trade log (spec 6). Claude reads the user's sentence into the fields; this checks them and
writes with lib/brain/pages.py (N8's checks stand). No brain: a skeleton (pages.ensure), no backfill, no agents.
Opening from zero sets the status by the side (pages.add_trade, P-1); netting to zero is reported so the skill asks
whether to set `closed` (never set here).

usage: python3 trade.py --ticker T --date today|yesterday|YYYY-MM-DD --side buy|sell|short|cover --shares N --price P
Prints JSON {ticker, fill, note, status, held, nets_to_zero, in_book, created_brain} or {error} with exit 1."""
import argparse
import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "lib", "brain"))
sys.path.insert(0, os.path.join(REPO, "lib"))
import pages  # noqa: E402


def day(text, today):
    t = text.strip().lower()
    d = {"today": today, "yesterday": today - dt.timedelta(days=1)}.get(t)
    if d is None:
        try:
            d = dt.date.fromisoformat(t)
        except ValueError:
            raise ValueError(f"date '{text}': say today, yesterday or YYYY-MM-DD")
    if d > today:
        raise ValueError(f"date {d} is in the future")
    return d.isoformat()


def log(rd, ticker, date, side, shares, price, today):
    t = ticker.upper()
    td, b = os.path.join(rd, t), os.path.join(rd, t, "Brain")
    created = not os.path.isfile(os.path.join(b, "thesis.md"))
    if created:
        os.makedirs(td, exist_ok=True)
        pages.ensure(td, t)
    d = day(date, today)
    note = pages.add_trade(b, d, side, shares, price)
    pos = pages.read_position(b)
    held = pages.shares_held(pos["trades"], "9999-12-31")
    return {"ticker": t, "fill": {"date": d, "side": side, "shares": shares, "price": price}, "note": note,
            "status": pos["status"], "held": int(held) if held == int(held) else float(held),
            "nets_to_zero": held == 0, "in_book": bool(pages.versions(b)), "created_brain": created}


def main():
    ap = argparse.ArgumentParser()
    for k in ("ticker", "date", "side", "shares", "price"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args()
    import settings
    try:
        r = log(settings.research_dir(), a.ticker, a.date, a.side, a.shares, a.price, dt.date.today())
    except ValueError as e:
        print(json.dumps({"error": str(e)}))
        sys.exit(1)
    print(json.dumps(r))


if __name__ == "__main__":
    main()
