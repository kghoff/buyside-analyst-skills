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

HERE = os.path.dirname(os.path.realpath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "lib", "brain"))
import bookmath  # noqa: E402
import pages  # noqa: E402
import reads  # noqa: E402

GICS = os.path.join(REPO, "lib", "marketdata", "gics-cli.mjs")
CAT = re.compile(r"^- (\d{4}-\d{2}-\d{2}) (.+?)\s*$")


def _line(text, key):
    m = re.search(rf"^{key}:[ \t]*(.*)$", text, re.M)
    return m.group(1).strip() if m else None


def _catalysts(text):
    sec = text.split("\n### Catalysts\n", 1)
    body = sec[1].split("\n### ", 1)[0] if len(sec) > 1 else ""
    return [{"date": m.group(1), "text": m.group(2)} for ln in body.splitlines() if (m := CAT.match(ln.strip()))]


def _monitor(td):
    p = os.path.join(td, "Monitor", "monitor.csv")
    if not os.path.exists(p):
        return None
    rows = list(csv.DictReader(open(p)))
    if not rows:
        return None
    r = rows[-1]
    num = lambda k: float(r[k]) if r.get(k) not in (None, "") else None   # noqa: E731
    return {"as_of": r["as_of"], "quadrant": r.get("quadrant") or None, "next_earnings": r.get("next_earnings") or None,
            "eps_fy1": num("eps_fy1"), "eps_fy2": num("eps_fy2"), "short_pct_float": num("short_pct_float")}


def _position(b):
    trades = pages.read_position(b)["trades"]
    if not trades:
        return {"shares": None, "avg_cost": None}
    held = pages.shares_held(trades, "9999-12-31")
    trips = pages.round_trips(trades)
    open_trip = trips[-1] if trips and not trips[-1]["closed"] else None
    return {"shares": int(held) if held == int(held) else float(held),
            "avg_cost": pages.trip_summary(open_trip)["avg_cost"] if open_trip else None}


def gics_lookup(t):
    p = subprocess.run(["node", GICS, "lookup", t], capture_output=True, text=True, timeout=300)
    try:
        r = json.loads(p.stdout).get(t) or {}
    except (json.JSONDecodeError, AttributeError):
        return {}
    if r.get("status") not in ("official", "user"):
        return {}
    return {"industry_group": (r.get("industry_group") or {}).get("name"),
            "sub_industry": (r.get("sub_industry") or {}).get("name")}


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


def name(rd, t, model, today, values=model_values, gics=gics_lookup):
    td, b = os.path.join(rd, t), os.path.join(rd, t, "Brain")
    problems = []
    pos = pages.read_position(b)
    v = pages.versions(b)[0]
    version = {"n": v["n"], "date": v["date"], "kind": v["kind"], "call": _line(v["text"], "Call"),
               "action": _line(v["text"], "Action")}
    grids = {}
    if not model:
        problems.append("no model found: its numbers are blank")
    else:
        try:
            grids = values(model) or {}
        except Exception as e:                                  # the row stays; its model cells are blank
            problems.append(f"could not read the model ({e}): its numbers are blank")
    if model and grids and not grids.get("SUM"):
        problems.append("the model has no SUM tab: run /model-summary")
    short = pos["status"] == "short"
    if short and grids and not grids.get("Short Check"):
        problems.append("the model has no Short Check tab: run /model-short")
    s = reads.sum_values(grids.get("SUM"))
    mon = _monitor(td)
    if mon is None:
        problems.append(f"no monitor row: run /track-monitor {t}")
    old = bool(s["price_date"]) and (today - dt.date.fromisoformat(s["price_date"])).days > bookmath.STALE_DAYS
    last_mon = pages.last_log(b, ("monitor",)) if os.path.exists(os.path.join(b, "log.md")) else None
    return {"ticker": t, "status": pos["status"], "since": pos["since"], "version": version,
            "levels": pages.latest_levels(b), "catalysts": _catalysts(v["text"]), "position": _position(b),
            "model": model, "sum": s, "short": reads.short_values(grids.get("Short Check")) if short else None,
            "monitor": mon, "gics": gics(t) or {}, "valuation_old": old, "last_monitor": last_mon,
            "problems": problems}
