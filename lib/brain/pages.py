"""The per-ticker brain's files (manual/brain.md). Stdlib only; skills call it by path:
  python3 lib/brain/pages.py ensure --ticker-dir DIR --ticker T
  python3 lib/brain/pages.py position --brain B [--set-status S --since D]
  python3 lib/brain/pages.py trade --brain B --date D --side buy|sell|short|cover --shares N --price P
  python3 lib/brain/pages.py summary --brain B
  python3 lib/brain/pages.py add-version --brain B --file version.md
  python3 lib/brain/pages.py versions --brain B
  python3 lib/brain/pages.py levels --brain B
  python3 lib/brain/pages.py log --brain B --kind K --title TEXT [--day D]
  python3 lib/brain/pages.py last-log --brain B --kinds ingest,backfill
  python3 lib/brain/pages.py snapshot --brain B --out DIR
  python3 lib/brain/pages.py restore --brain B --snapshot DIR
  python3 lib/brain/pages.py plate-written --file PLATE
  python3 lib/brain/pages.py points --brain B
  python3 lib/brain/pages.py drivers --ticker-dir DIR
Prints JSON. Shared exception (CLAUDE.md): one copy, used by every skill."""
import argparse
import datetime as dt
from decimal import Decimal, InvalidOperation
import json
import os
import re
import shutil
import sys

PAGES = ["plate.md", "thesis.md", "debate.md", "guidance.md", "management.md", "catalysts.md", "assumptions.md",
         "lessons.md", "index.md", "log.md"]
DIRS = ["drivers", "sources"]
STATUSES = ("long", "short", "watch", "closed")
LOG_KINDS = ("ingest", "backfill", "review", "lint", "monitor", "postmortem")
SIDES = {"buy": 1, "sell": -1, "short": -1, "cover": 1}     # signed share change (all share sums are Decimal)
TRADE = re.compile(r"^- (\d{4}-\d{2}-\d{2}) (\w+) ([0-9][0-9,]*(?:\.\d+)?) @ (\$?[0-9][0-9,]*(?:\.\d+)?)\s*$")
VERSION = re.compile(r"^## v(\d+) (\d{4}-\d{2}-\d{2}) \((pitch|review)\)\s*$", re.M)
LOG = re.compile(r"^## \[(\d{4}-\d{2}-\d{2})\] (\w+) \| (.*)$", re.M)
POS_HEAD = "## Position (yours)"
SEED = "(none yet)"           # the skeleton plate's Current conclusions
POINT = re.compile(r"^(\d+)\. (.+?)\s*$")
# An older thesis.py wrote "<n>. <head> — <status> (reviewer: <status>): <reason>"; that tail is not part of the head.
# Anchored at the end, so a head's own " — intact despite X" is kept.
STATUS_TAIL = re.compile(r"\s+\u2014\s+(?:intact|weakened|broken)"
                         r"(?:\s+\(reviewer: (?:intact|weakened|broken)\)(?::\s.*)?)?$")
DRIVER_HEAD = re.compile(r"^### Driver \d+\s*[:.\u2014\u2013-]?\s*(.+?)\s*$", re.M)


def _read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def _write(p, text):
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def ensure(ticker_dir, ticker):
    """Create the skeleton; never touch a page that already exists."""
    b = os.path.join(ticker_dir, "Brain")
    os.makedirs(b, exist_ok=True)
    for d in DIRS:
        os.makedirs(os.path.join(b, d), exist_ok=True)
    seeds = {
        "plate.md": f"# {ticker} plate\n\n## Current conclusions\n(none yet)\n\n## Links\n",
        "thesis.md": f"# {ticker} thesis\n\n{POS_HEAD}\nstatus:\nsince:\ntrades:\n\n",
        "index.md": f"# {ticker} brain index\n",
        "log.md": f"# {ticker} brain log\n",
    }
    for p in PAGES:
        f = os.path.join(b, p)
        if not os.path.exists(f):
            _write(f, seeds.get(p, f"# {ticker} {p[:-3].capitalize()}\n\n## Timeline\n"))
    return b


def _thesis(b):
    return os.path.join(b, "thesis.md")


def _position_block(text):
    if POS_HEAD not in text:
        raise ValueError(f"thesis.md has no '{POS_HEAD}' section")
    return text.split(POS_HEAD, 1)[1].split("\n## ", 1)[0]


POS_KEYS = ("status", "since", "trades")


def _leading_number(value, what):
    """'$1,082.06 (avg)' -> 1082.06; blank -> None; text with no leading number -> a clear error naming the line."""
    if value is None or not value.strip():
        return None
    m = re.match(r"\$?\s*([0-9][0-9,]*(?:\.[0-9]+)?)", value.strip())
    if not m:
        raise ValueError(f"'{what}: {value.strip()}' has no number to read")
    return float(m.group(1).replace(",", ""))


def _dec(text):
    return Decimal(str(text).replace("$", "").replace(",", ""))


def _num(d):
    """A Decimal as the plain number readers use: an int when whole, else a float."""
    return int(d) if d == d.to_integral_value() else float(d)


def _text_of(x):
    """What the user (or the CLI) gave, written back as given: strings untouched; a float with two decimals or fewer
    is written to the cent (58.9 -> 58.90), any other number as itself."""
    if isinstance(x, str):
        return x.strip()
    if isinstance(x, float):
        return f"{x:.2f}" if round(x, 2) == x else repr(x)
    return str(x)


def _where(t):
    return f"thesis.md line {t['line']}: '{t['raw']}': " if t.get("line") else ""


def _trades(blk, first_line=0):
    """The trade lines under 'trades:' (one '- YYYY-MM-DD side shares @ price' per fill), oldest first. The shares
    and price keep the user's own text (shares_text, price_text). The log ends at the first blank line."""
    out, inside = [], False
    for i, ln in enumerate(blk.splitlines()):
        if ln.startswith("trades:"):
            inside = True
            continue
        if not inside:
            continue
        if not ln.startswith("- "):
            break                        # a blank line or the user's own note ends the log
        where = f"thesis.md line {first_line + i}: " if first_line else ""
        m = TRADE.match(ln.strip())
        if not m or m.group(2) not in SIDES:
            raise ValueError(f"{where}trade line '{ln.strip()}' is not '- YYYY-MM-DD buy|sell|short|cover <shares> @ "
                             f"<price>'")
        try:
            dt.date.fromisoformat(m.group(1))
        except ValueError:
            raise ValueError(f"{where}trade line '{ln.strip()}' has a date that is not a date")
        sh, pr = _dec(m.group(3)), _dec(m.group(4))
        out.append({"date": m.group(1), "side": m.group(2), "shares": _num(sh), "price": _num(pr),
                    "shares_text": m.group(3), "price_text": m.group(4), "line": first_line + i if first_line else 0,
                    "raw": ln.strip()})
    return sorted(out, key=lambda x: x["date"])


def read_position(b):
    """The user's block, its ladder checked. An old 'entry price:' line is read and ignored."""
    t = _read(_thesis(b))
    blk = _position_block(t)
    first = t[:t.index(POS_HEAD) + len(POS_HEAD)].count("\n") + 1

    def val(k):
        m = re.search(rf"^{k}:[ \t]*(.*)$", blk, re.M)
        return (m.group(1).strip() or None) if m else None

    trades = _trades(blk, first)
    _check_ladder(trades)
    return {"status": val("status"), "since": val("since"),
            "trades": [{k: v for k, v in x.items() if k not in ("line", "raw")} for x in trades]}


def _sh(t):
    return _dec(t["shares_text"]) if "shares_text" in t else Decimal(str(t["shares"]))


def shares_held(trades, day):
    """Signed shares held at the close of `day` (long > 0, short < 0), exact (Decimal)."""
    return sum((SIDES[t["side"]] * _sh(t) for t in trades if t["date"] <= day), Decimal(0))


def _check_ladder(trades):
    held = Decimal(0)
    for t in trades:
        n = _sh(t)
        new = held + SIDES[t["side"]] * n
        w = _where(t)
        if held > 0 and t["side"] in ("short", "cover"):
            raise ValueError(f"{w}{t['date']} {t['side']}: a long and a short cannot overlap in one log")
        if held < 0 and t["side"] in ("buy", "sell"):
            raise ValueError(f"{w}{t['date']} {t['side']}: a long and a short cannot overlap in one log")
        if (t["side"] == "sell" and new < 0) or (t["side"] == "cover" and new > 0):
            raise ValueError(f"{w}{t['date']} {t['side']} {n:g}: more than the {abs(held):g} shares held")
        held = new


def write_position(b, status, since=None, trades=None):
    """The user's block: only the skill's confirm step (the user's answer) or the user calls this, never an agent.
    `closed` needs the trade log to net to zero (an empty log is a pass, which needs its date); its `since` defaults
    to the last trade's date and may not be earlier. The user's own extra lines stay where they were, and the shares
    and prices stay exactly as typed."""
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}, not {status!r}")
    t = _read(_thesis(b))
    blk = _position_block(t)
    first = t[:t.index(POS_HEAD) + len(POS_HEAD)].count("\n") + 1
    trades = _trades(blk, first) if trades is None else sorted(trades, key=lambda x: x["date"])
    _check_ladder(trades)
    if status == "closed":
        if trades and shares_held(trades, "9999-12-31") != 0:
            raise ValueError(f"closed needs the trade log to net to zero; it nets to "
                             f"{shares_held(trades, '9999-12-31'):g} shares")
        if since is None:
            if not trades:
                raise ValueError("a pass (closed with no trades) needs its date: give --since")
            since = trades[-1]["date"]
        if trades and since < trades[-1]["date"]:
            raise ValueError(f"since {since} is earlier than the last trade ({trades[-1]['date']})")
    if since is None:
        raise ValueError("since (a date) is required")
    dt.date.fromisoformat(since)
    head, rest = t.split(POS_HEAD, 1)
    after = rest.split("\n## ", 1)
    tail = ("\n## " + after[1]) if len(after) > 1 else "\n"
    pre, post, seen = [], [], False
    for ln in after[0].splitlines():
        if not ln.strip():
            continue
        if ln.startswith("trades:"):
            seen = True
        elif TRADE.match(ln.strip()) or ln.startswith(("status:", "since:")):
            pass
        elif ln.startswith("entry price:") and not ln[len("entry price:"):].strip():
            pass                                  # a blank retired field may go; a typed one is the user's, kept
        else:
            (post if seen else pre).append(ln)
    lines = [f"status: {status}", f"since: {since}"] + pre + ["trades:"]
    lines += [f"- {x['date']} {x['side']} {x.get('shares_text', _text_of(x['shares']))} @ "
              f"{x.get('price_text', _text_of(x['price']))}" for x in trades]
    if post:
        lines += [""] + post                      # a blank line keeps the user's lines out of the log on the next read
    _write(_thesis(b), head + POS_HEAD + "\n" + "\n".join(lines) + "\n" + tail)


def add_trade(b, date, side, shares, price):
    """Add one fill, its numbers written as given. A fill that opens from zero shares (a first buy, or a re-entry after
    a close) sets the status to long / short by its side and `since` to its date; returns a note saying so, else None."""
    if side not in SIDES:
        raise ValueError(f"side must be one of {tuple(SIDES)}, not {side!r}")
    dt.date.fromisoformat(date)
    st, pt = _text_of(shares), _text_of(price)
    if not re.fullmatch(r"[0-9][0-9,]*(?:\.\d+)?", st):
        raise ValueError(f"shares '{st}' is not a plain number (digits, commas, one decimal point)")
    if not re.fullmatch(r"\$?[0-9][0-9,]*(?:\.\d+)?", pt):
        raise ValueError(f"price '{pt}' is not a plain number (digits, commas, one decimal point, optional $)")
    if _dec(st) <= 0 or _dec(pt) <= 0:
        raise ValueError("shares and price must be positive")
    p = read_position(b)
    new = {"date": date, "side": side, "shares": _num(_dec(st)), "price": _num(_dec(pt)),
           "shares_text": st, "price_text": pt}
    trades = sorted(p["trades"] + [new], key=lambda x: x["date"])
    _check_ladder(trades)
    status, since, note = p["status"], p["since"], None
    latest = not p["trades"] or date >= p["trades"][-1]["date"]       # a backdated fill leaves status and since alone
    if side in ("buy", "short") and latest and shares_held(p["trades"], date) == 0:
        want = "long" if side == "buy" else "short"
        if (status, since) != (want, date):
            note = f"opening from zero shares: status {status or 'blank'} -> {want}, since {since or 'blank'} -> {date}"
        status, since = want, date
    status = status or ("short" if side == "short" else "long")
    write_position(b, status, since or date, trades)
    return note


def round_trips(trades):
    """Split the log where the shares net to zero: [{"trades": [...], "closed": bool}], oldest first."""
    out, cur, held = [], [], Decimal(0)
    for t in trades:
        cur.append(t)
        held += SIDES[t["side"]] * _sh(t)
        if held == 0:
            out.append({"trades": cur, "closed": True})
            cur = []
    if cur:
        out.append({"trades": cur, "closed": False})
    return out


def _xirr(flows):
    """Annual money-weighted return of dated cash flows [(date, amount)] by bisection; None when it has no root."""
    if len({d for d, _ in flows}) < 2:
        return None                          # every flow on one date: no annual rate exists
    d0 = dt.date.fromisoformat(flows[0][0])

    def npv(r):
        return sum(a / (1 + r) ** ((dt.date.fromisoformat(d) - d0).days / 365.0) for d, a in flows)

    lo, hi = -0.9999, 1e6
    try:
        if npv(lo) * npv(hi) > 0:
            return None
    except OverflowError:
        return None
    for _ in range(300):
        mid = (lo + hi) / 2
        if npv(lo) * npv(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def trip_summary(trip):
    """Average cost and exit, P&L in dollars and per share, money-weighted return, first and last trade. A long's
    capital is what it paid; a short's is the proceeds it took in, so each short fill is -(shares x price) and each
    cover returns shares x (2 x the average short price - the cover price). Money outputs are floats; share sums
    are exact."""
    ts = trip["trades"]
    side = "short" if ts[0]["side"] == "short" else "long"
    opens = [t for t in ts if t["side"] in ("buy", "short")]
    closes = [t for t in ts if t["side"] in ("sell", "cover")]
    n_open = sum((_sh(t) for t in opens), Decimal(0))
    n_close = sum((_sh(t) for t in closes), Decimal(0))
    cost = sum((_sh(t) * _dec(t.get("price_text", t["price"])) for t in opens), Decimal(0))
    proceeds = sum((_sh(t) * _dec(t.get("price_text", t["price"])) for t in closes), Decimal(0))
    sign = 1 if side == "long" else -1
    avg_open = cost / n_open
    if side == "long":
        flows = [(t["date"], float((-1 if t["side"] == "buy" else 1) * _sh(t) * _dec(t.get("price_text", t["price"]))))
                 for t in ts]
    else:
        flows = [(t["date"], float(-_sh(t) * _dec(t.get("price_text", t["price"])) if t["side"] == "short"
                                   else _sh(t) * (2 * avg_open - _dec(t.get("price_text", t["price"])))))
                 for t in ts]
    mwr = _xirr(flows) if trip["closed"] else None
    out = {"side": side, "shares": _num(n_open), "first": ts[0]["date"], "last": ts[-1]["date"],
           "avg_cost": float(avg_open), "avg_exit": float(proceeds / n_close) if n_close else None,
           "pnl": float(sign * (proceeds - cost)) if trip["closed"] else None,
           "pnl_per_share": float(sign * (proceeds / n_close - avg_open)) if trip["closed"] else None,
           "mwr": mwr}
    if trip["closed"] and mwr is None:
        out["mwr_note"] = "no annual rate solves these cash flows (for example a same-day round trip)"
    return out


def versions(b):
    """Every thesis version, newest first: n, date, kind and its full text."""
    t = _read(_thesis(b))
    ms = list(VERSION.finditer(t))
    out = []
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(t)
        out.append({"n": int(m.group(1)), "date": m.group(2), "kind": m.group(3), "text": t[m.start():end]})
    return sorted(out, key=lambda v: -v["n"])


def add_version(b, text):
    """Append-only: the next number, inserted above the previous newest; earlier versions are left byte for byte."""
    m = VERSION.match(text)
    if not m:
        raise ValueError("a version must start with '## v<n> <YYYY-MM-DD> (pitch|review)'")
    if len(VERSION.findall(text)) != 1:
        raise ValueError("add one version at a time")
    have = versions(b)
    want = (have[0]["n"] + 1) if have else 1
    if int(m.group(1)) != want:
        raise ValueError(f"next version is v{want}, not v{m.group(1)}")
    t = _read(_thesis(b))
    first = VERSION.search(t)
    cut = first.start() if first else len(t)
    _write(_thesis(b), t[:cut].rstrip("\n") + "\n\n" + text.rstrip("\n") + "\n\n" + t[cut:])
    return want


def latest_levels(b):
    """Buy, no-brainer and trim from the newest version (None when blank or no version yet)."""
    v = versions(b)
    if not v:
        return {"buy": None, "no_brainer": None, "trim": None}

    def num(k):
        m = re.search(rf"^{k}:[ \t]*(.*)$", v[0]["text"], re.M)
        return _leading_number(m.group(1), k) if m else None

    return {"buy": num("buy"), "no_brainer": num("no-brainer"), "trim": num("trim")}


def log(b, kind, title, day=None):
    if kind not in LOG_KINDS:
        raise ValueError(f"log kind must be one of {LOG_KINDS}, not {kind!r}")
    day = day or dt.date.today().isoformat()
    dt.date.fromisoformat(day)
    title = " ".join(str(title).split())
    with open(os.path.join(b, "log.md"), "a", encoding="utf-8") as f:
        f.write(f"\n## [{day}] {kind} | {title}\n")


def last_log(b, kinds):
    hits = [m.group(1) for m in LOG.finditer(_read(os.path.join(b, "log.md"))) if m.group(2) in kinds]
    return max(hits) if hits else None


def snapshot(b, out):
    """A copy of the brain before a writer runs, for check.py's permission diff."""
    if os.path.exists(out):
        shutil.rmtree(out)
    shutil.copytree(b, out)
    return out


def plate_written(path):
    """True when a plate holds a pitch's conclusions, not the skeleton's '(none yet)' seed (False when missing)."""
    if not os.path.isfile(path):
        return False
    t = _read(path)
    body = t.split("## Current conclusions", 1)[1].split("\n## ", 1)[0] if "## Current conclusions" in t else t
    return body.strip() != SEED


def version_points(b):
    """The newest version's numbered thesis points as printed: [{"point": n, "head": text}], [] before the first."""
    v = versions(b)
    if not v:
        return []
    sec = v[0]["text"].split("\n### Thesis points\n", 1)
    body = sec[1].split("\n### ", 1)[0] if len(sec) > 1 else ""
    return [{"point": int(m.group(1)), "head": STATUS_TAIL.sub("", m.group(2))}
            for ln in body.splitlines() if (m := POINT.match(ln))]


def _split_links(text):
    """(before, the '## Links' section with its heading, after); the section is '' when the page has none."""
    lines = text.splitlines(keepends=True)
    start = next((i for i, ln in enumerate(lines) if ln.strip() == "## Links"), None)
    if start is None:
        return text, "", ""
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "".join(lines[:start]), "".join(lines[start:end]), "".join(lines[end:])


def _files_under(d):
    return {os.path.relpath(os.path.join(r, f), d).replace(os.sep, "/")
            for r, _, fs in os.walk(d) for f in fs}


def restore(b, snap):
    """Put the brain back as the snapshot holds it, except the plate's text outside '## Links' (the pitch analyst's):
    every other file changed, added or removed since the snapshot is restored, and the plate's Links section is the
    snapshot's again. Returns the restored paths (relative, sorted)."""
    done = []
    old, new = _files_under(snap), _files_under(b)
    for rel in sorted(new - old):
        os.remove(os.path.join(b, rel))
        done.append(rel)
    for rel in sorted(old):
        src, dst = os.path.join(snap, rel), os.path.join(b, rel)
        if rel == "plate.md" and os.path.isfile(dst):
            head, links, tail = _split_links(_read(dst))
            want = _split_links(_read(src))[1]
            if links != want:
                if links:
                    text = head + want + tail
                else:
                    text = head.rstrip("\n") + "\n\n" + want if want else head
                _write(dst, text)
                done.append(rel)
            continue
        if not os.path.isfile(dst) or _read_bytes(src) != _read_bytes(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            done.append(rel)
    return sorted(done)


def _read_bytes(p):
    with open(p, "rb") as f:
        return f.read()


def _driver_name(n):
    """Drop the driver analyst's process notes from a heading (', added after the PM review' or '(added ...)'); a
    parenthetical that is part of the name, like '(volume)', stays."""
    n = re.sub(r",\s*added\b.*$", "", n)
    return re.sub(r"\s*\(added\b[^()]*\)\s*$", "", n).strip()


def key_drivers(ticker_dir):
    """The key drivers by the filings research's names (R-904): the '### Driver N: <name>' headings of its driver
    analysis; else the driver pages already in the brain; else []."""
    f = os.path.join(ticker_dir, "Filings Research", "_work", "drivers.md")
    if os.path.isfile(f):
        names = [_driver_name(n) for n in DRIVER_HEAD.findall(_read(f))]
        if names:
            return names
    d = os.path.join(ticker_dir, "Brain", "drivers")
    return sorted(x[:-3] for x in os.listdir(d) if x.endswith(".md")) if os.path.isdir(d) else []


def driver_page(name):
    """A driver's page in the brain: drivers/<slug>.md (lower case, words joined by '-', at most 60 characters), so a
    name with a slash or a colon still makes one file."""
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60].rstrip("-")
    return f"drivers/{slug or 'driver'}.md"


def _main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["ensure", "position", "add-version", "levels", "versions", "log", "last-log",
                                    "snapshot", "drivers", "restore", "plate-written", "points", "trade", "summary"])
    for a in ("ticker-dir", "ticker", "brain", "set-status", "since", "date", "side", "shares", "price", "file", "kind", "kinds", "title",
              "day", "out", "snapshot"):
        ap.add_argument(f"--{a}")
    a = ap.parse_args()
    if a.cmd == "ensure":
        r = {"brain": ensure(a.ticker_dir, a.ticker)}
    elif a.cmd == "drivers":
        r = {"drivers": [{"name": n, "page": driver_page(n)} for n in key_drivers(a.ticker_dir)]}
    elif a.cmd == "versions":
        r = [{k: v[k] for k in ("n", "date", "kind")} for v in versions(a.brain)]
    elif a.cmd == "last-log":
        r = {"date": last_log(a.brain, tuple(a.kinds.split(",")))}
    elif a.cmd == "position":
        if a.set_status:
            write_position(a.brain, a.set_status, a.since)
        r = read_position(a.brain)
    elif a.cmd == "trade":
        note = add_trade(a.brain, a.date, a.side, a.shares, a.price)
        r = dict(read_position(a.brain), **({"note": note} if note else {}))
    elif a.cmd == "summary":
        trips = round_trips(read_position(a.brain)["trades"])
        r = [dict(trip_summary(t), closed=t["closed"]) for t in trips]
    elif a.cmd == "add-version":
        r = {"version": add_version(a.brain, _read(a.file))}
    elif a.cmd == "levels":
        r = latest_levels(a.brain)
    elif a.cmd == "log":
        log(a.brain, a.kind, a.title, a.day)
        r = {"ok": True}
    elif a.cmd == "restore":
        r = {"restored": restore(a.brain, a.snapshot)}
    elif a.cmd == "plate-written":
        r = {"written": plate_written(a.file)}
    elif a.cmd == "points":
        r = version_points(a.brain)
    else:
        r = {"snapshot": snapshot(a.brain, a.out)}
    print(json.dumps(r))


def main():
    try:
        _main()
    except (ValueError, InvalidOperation) as e:
        print(json.dumps({"error": str(e)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
