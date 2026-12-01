"""One name's facts for the workbook (spec 4): the newest thesis version (call, action, levels, catalysts), the trade
log (shares held, house average cost of the open round trip), the newest Monitor/monitor.csv row (quadrant, next
earnings, Street FY1 / FY2 EPS), GICS, and the model's SUM and Short Check numbers from a recalculated copy that is
deleted at once. Anything missing is None and named in "problems"."""
import csv
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from decimal import Decimal

HERE = os.path.dirname(os.path.realpath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(REPO, "lib", "brain"))
import bookmath  # noqa: E402
import pages  # noqa: E402
import reads  # noqa: E402

GICS = os.path.join(REPO, "lib", "marketdata", "gics-cli.mjs")
PRICE = re.compile(r"^\$?\s*(\d[\d,]*(?:\.\d+)?)")
CAT = re.compile(r"^- (\d{4}-\d{2}-\d{2}) (.+?)\s*$")


def _line(text, key):
    m = re.search(rf"^{key}:[ \t]*(.*)$", text, re.M)
    return m.group(1).strip() if m else None


def _catalysts(text):
    sec = text.split("\n### Catalysts\n", 1)
    body = sec[1].split("\n### ", 1)[0] if len(sec) > 1 else ""
    return [{"date": m.group(1), "text": m.group(2)} for ln in body.splitlines() if (m := CAT.match(ln.strip()))]


def _monitor(td, problems):
    """The newest row by as_of (a rerun can append an older week); a value that is not a number is None and named."""
    p = os.path.join(td, "Monitor", "monitor.csv")
    if not os.path.exists(p):
        return None
    rows = list(csv.DictReader(open(p)))
    if not rows:
        return None
    r = max(rows, key=lambda x: x.get("as_of") or "")

    def num(k):
        v = r.get(k)
        if v in (None, ""):
            return None
        try:
            return float(v)
        except ValueError:
            problems.append(f"monitor row {r.get('as_of')}: {k} is not a number ({v!r}): left blank")
            return None
    return {"as_of": r.get("as_of"), "quadrant": r.get("quadrant") or None,
            "next_earnings": r.get("next_earnings") or None,
            "eps_fy1": num("eps_fy1"), "eps_fy2": num("eps_fy2"), "short_pct_float": num("short_pct_float")}


def _avg_cost(trip):
    """P-12: the running average cost of the shares still held. An opening fill (buy on a long, short on a short)
    re-weights it; a closing fill (sell, cover) leaves it. Exact (Decimal) until the end."""
    held, avg = Decimal(0), Decimal(0)
    opening = trip["trades"][0]["side"]
    for x in trip["trades"]:
        n = pages._sh(x)
        if x["side"] == opening:
            avg = (held * avg + n * pages._dec(x.get("price_text", x["price"]))) / (held + n)
            held += n
        else:
            held -= n
    return float(avg)


def _position(trades):
    if not trades:
        return {"shares": None, "avg_cost": None}
    held = pages.shares_held(trades, "9999-12-31")
    trips = pages.round_trips(trades)
    open_trip = trips[-1] if trips and not trips[-1]["closed"] else None
    return {"shares": int(held) if held == int(held) else float(held),
            "avg_cost": _avg_cost(open_trip) if open_trip else None}


def _classification(r):
    if not isinstance(r, dict) or r.get("status") not in ("official", "user"):
        return {}
    return {"industry_group": (r.get("industry_group") or {}).get("name"),
            "sub_industry": (r.get("sub_industry") or {}).get("name")}


def gics_many(tickers):
    """{T: {industry_group, sub_industry}} from one gics-cli call for every ticker; {} for a ticker not classified,
    and {} for all when the call fails (each name then says "no GICS classification")."""
    if not tickers:
        return {}
    try:
        p = subprocess.run(["node", GICS, "lookup", *tickers], capture_output=True, text=True, timeout=300)
        ans = json.loads(p.stdout)
    except (subprocess.SubprocessError, OSError, json.JSONDecodeError):
        return {}
    if not isinstance(ans, dict):
        return {}
    return {t: _classification(ans.get(t.upper())) for t in tickers}


def gics_lookup(t):
    return gics_many([t]).get(t, {})


def model_values(model):
    """{"SUM": grid, "Short Check": grid or None} from a recalculated copy, deleted before returning."""
    import lo
    import openpyxl
    out = tempfile.mkdtemp(prefix="track_book_")
    try:
        wb = openpyxl.load_workbook(lo.recalc(model, out), read_only=True, data_only=True)
        g = {n: ([list(r) for r in wb[n].iter_rows(values_only=True)] if n in wb.sheetnames else None)
             for n in ("SUM", "Short Check")}
        wb.close()
        return g
    finally:
        shutil.rmtree(out, ignore_errors=True)


def name(rd, t, model, today, values=model_values, gics=gics_lookup, why_no_model=None):
    """why_no_model: the reason there is no model when names.models knows a better one than "no model found"."""
    td, b = os.path.join(rd, t), os.path.join(rd, t, "Brain")
    problems = []
    try:
        pos = pages.read_position(b)                            # read once: status, since and the trades
    except ValueError as e:                                     # the row stays; its position cells are blank
        pos = {"status": None, "since": None, "trades": []}
        problems.append(f"trade log unreadable ({e}): fix Brain/thesis.md")
    else:
        if not pos["status"]:
            problems.append(f"status not set: run /track-monitor {t} or pages.py position")
        elif pos["status"] not in pages.STATUSES:              # never matched loosely: the user hears about it
            problems.append(f"status {pos['status']!r} is not one of {'/'.join(pages.STATUSES)}: shown on Pipeline; "
                            "fix Brain/thesis.md")
    v = pages.versions(b)[0]
    px = PRICE.match(_line(v["text"], "Price") or "")
    version = {"n": v["n"], "date": v["date"], "kind": v["kind"], "call": _line(v["text"], "Call"),
               "action": _line(v["text"], "Action"), "price": float(px.group(1).replace(",", "")) if px else None}
    if not version["call"]:
        problems.append(f"thesis v{v['n']} has no 'Call:' line")
    if pos["status"] == "watch" and (version["call"] or "").strip().lower() == "short":
        problems.append("call is Short but status is watch: long formulas shown (P-6)")
    if version["price"] is None:
        problems.append(f"thesis v{v['n']} has no 'Price:' line: the stale flag's price half is blank")
    try:                                                        # P-11: the age is the call's, not SUM's
        old = (today - dt.date.fromisoformat(v["date"])).days > bookmath.STALE_DAYS
    except ValueError:
        old = False
        problems.append(f"thesis v{v['n']} date {v['date']!r} is not a date: the stale flag's age half is off")
    try:
        levels = pages.latest_levels(b)
    except ValueError as e:
        levels = {"buy": None, "no_brainer": None, "trim": None}
        problems.append(f"levels unreadable ({e}): buy, no-brainer and trim are blank; fix Brain/thesis.md v{v['n']}")
    grids = {}
    if not model:
        problems.append(why_no_model or "no model found: its numbers are blank")
    else:
        try:
            grids = values(model) or {}
        except (Exception, SystemExit) as e:                    # lo raises SystemExit when LibreOffice is missing
            problems.append(f"could not read the model ({e}): its numbers are blank")
    if model and grids and not grids.get("SUM"):
        problems.append("the model has no SUM tab: run /model-summary")
    short = pos["status"] == "short"
    if short and grids and not grids.get("Short Check"):
        problems.append("the model has no Short Check tab: run /model-short")
    s = reads.sum_values(grids.get("SUM"))
    if grids.get("SUM") and not s["price_date"]:
        problems.append("SUM has no price date beside 'Price (date beside it)': the Valuation date is blank")
    mon = _monitor(td, problems)
    if mon is None:
        problems.append(f"no monitor row: run /track-monitor {t}")
    last_mon = pages.last_log(b, ("monitor",)) if os.path.exists(os.path.join(b, "log.md")) else None
    g = gics(t) or {}
    if not g:
        problems.append(f"no GICS classification (run: node lib/marketdata/gics-cli.mjs override {t} <sub-industry code>)")
    return {"ticker": t, "status": pos["status"], "since": pos["since"], "version": version,
            "levels": levels, "catalysts": _catalysts(v["text"]), "position": _position(pos["trades"]),
            "model": model, "sum": s, "short": reads.short_values(grids.get("Short Check")) if short else None,
            "monitor": mon, "gics": g, "version_old": old, "last_monitor": last_mon,
            "problems": problems}
