"""The post-mortem's evidence pack (spec section 5): code measures, the agents judge. Reads only files that exist:
the brain (thesis.md, its dated pages), Monitor/monitor.csv and the weekly notes, Reviews/, price-history's
events.json, the prediction files' paths. Fetches nothing (PM-4).
  python3 evidence.py --ticker-dir <research_dir>/<T> --as-of D --out evidence.json [--events events.json]
Prints {"out", "kind", "rows", "uncovered"}, or {"stop": why} and exit 1 (a preflight stop, spec section 3)."""
import argparse
import calendar
import csv
import datetime as dt
import glob
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.append(os.path.join(REPO, "lib", "brain"))      # appended: the skill's own modules win
import pages  # noqa: E402
import sweep  # noqa: E402

PARTS = ("market", "group", "idio")
VERSION_FIELD = re.compile(r"^(Call|Action|Price|buy|no-brainer|trim):[ \t]*(.*)$", re.M)
IDIO_HEAD = "| Date | Stock | Group | Idio | Sigmas |"
NOTE_ROW = re.compile(r"^\| (\d{4}-\d{2}-\d{2}) \| ([^|]+) \| ([^|]+) \| ([^|]+) \| ([+-]?\d+(?:\.\d+)?) \|\s*$")
ISO = re.compile(r"\d{4}-\d{2}-\d{2}")
DATED = re.compile(r"^\s*- \[(\d{4}-\d{2}-\d{2})\] (.*)$")
TIMELINE = ["debate.md", "guidance.md", "management.md", "catalysts.md", "assumptions.md"]
PRED_DIRS = ["Pitch", "Earnings Previews", "Earnings Reviews", "Model Updates", "Forecast", "Valuation"]


class Stop(Exception):
    """A preflight stop (spec section 3): said to the user, never skipped."""


def _d(x):
    return dt.date.fromisoformat(x)


def _plus(day, n):
    return (_d(day) + dt.timedelta(days=n)).isoformat()


def _f(x):
    try:
        return None if x in (None, "") else float(x)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- attribution (spec 5.2)

def split_row(row):
    """One monitor period: stock r, S&P m and group g from the stored relative moves (relative = (1 + stock) /
    (1 + benchmark) - 1, R-051); idio = r - beta*g; the group's part split into beta*m (market) and beta*(g - m)
    (group beyond the market). The three add to r exactly. A row with no S&P or group move, or no beta, keeps its
    total: the missing part is taken as zero (beta as 1) and named in 'assumed'."""
    r, b = _f(row["ret_since"]), _f(row.get("beta"))
    spx, grp = _f(row.get("rel_spx_since")), _f(row.get("rel_group_since"))
    assumed = []
    if b is None:
        b = 1.0
        assumed.append("no beta: 1.0 used")
    m = (1 + r) / (1 + spx) - 1 if spx is not None else 0.0
    if spx is None:
        assumed.append("no S&P 500 move: market part taken as zero")
    if grp is None:
        g = m
        assumed.append("no group move: group part taken as zero")
    else:
        g = (1 + r) / (1 + grp) - 1
    return {"total": r, "market": b * m, "group": b * (g - m), "idio": r - b * g, "assumed": assumed}


def attribute(rows, side, trades=None):
    """Compounded, exactly: sum_k part_k * prod_{j<k}(1 + r_j) = prod(1 + r) - 1. A short earns the opposite.
    Exposure-weighted (our dollars): each row weighted by the shares held at the previous row's as_of (the first
    row: at the first trade), priced at the row's start (price / (1 + ret_since))."""
    sign = -1 if side == "short" else 1
    growth, out = 1.0, {k: 0.0 for k in ("total",) + PARTS}
    dollars = {k: 0.0 for k in ("total",) + PARTS} if trades else None
    first_trade = min(t["date"] for t in trades) if trades else None
    prev, assumed = None, []
    for row in rows:
        p = split_row(row)
        assumed += [f"{row.get('as_of')}: {a}" for a in p["assumed"]]
        for k in PARTS:
            out[k] += sign * p[k] * growth
        if dollars is not None:
            held = abs(float(pages.shares_held(trades, max(prev or first_trade, first_trade))))
            start_price = _f(row["price"]) / (1 + p["total"])
            for k in ("total",) + PARTS:
                dollars[k] += sign * held * start_price * p[k]
        growth *= 1 + p["total"]
        prev = row["as_of"]
    out["total"] = sign * (growth - 1)
    if not rows:                                  # nothing measured is not a zero return
        out, dollars = None, None
    return {"rows": len(rows), "time": out, "exposure": dollars,
            "first_row": rows[0]["as_of"] if rows else None, "last_row": rows[-1]["as_of"] if rows else None,
            "assumed": assumed}


# ---------------------------------------------------------------- the three R's (spec 5.3, plan P-3)

def _fy_end(year, fye):
    return dt.date(year, fye[0], min(fye[1], calendar.monthrange(year, fye[0])[1]))


def ntm(row, fye):
    """f*FY1 + (1-f)*FY2, f = the share of the fiscal year left at the row's date."""
    d = dt.date.fromisoformat(row["as_of"])
    end = _fy_end(d.year, fye)
    if end < d:
        end = _fy_end(d.year + 1, fye)
    f = min((end - d).days / 365.0, 1.0)
    a, b = _f(row.get("eps_fy1")), _f(row.get("eps_fy2"))
    return None if a is None or b is None else f * a + (1 - f) * b


def three_rs(first, last, fye):
    e0, e1 = ntm(first, fye), ntm(last, fye)
    p0, p1 = _f(first["price"]), _f(last["price"])
    if not (e0 and e1 and p0 and p1) or e0 <= 0 or e1 <= 0:
        return None
    return {"basis": "NTM, blended from FY1/FY2 consensus", "price_change": p1 / p0 - 1, "eps_change": e1 / e0 - 1,
            "pe_change": (p1 / e1) / (p0 / e0) - 1,
            "start": {"as_of": first["as_of"], "price": p0, "ntm": e0, "pe": p0 / e0},
            "end": {"as_of": last["as_of"], "price": p1, "ntm": e1, "pe": p1 / e1}}


# ---------------------------------------------------------------- the decision timeline (spec 5.1)

def _section(text, head):
    sec = text.split(f"\n### {head}\n", 1)
    return sec[1].split("\n### ", 1)[0] if len(sec) > 1 else ""


def _num(fields, k):
    try:
        return pages._leading_number(fields.get(k), k)
    except ValueError:
        return None


def _versions(b):
    out = []
    for v in sorted(pages.versions(b), key=lambda x: x["n"]):
        f = {k: val.strip() for k, val in VERSION_FIELD.findall(v["text"])}
        out.append({"n": v["n"], "date": v["date"], "kind": v["kind"], "call": f.get("Call") or None,
                    "action": f.get("Action") or None,
                    "price": _num(f, "Price"), "buy": _num(f, "buy"), "no_brainer": _num(f, "no-brainer"),
                    "trim": _num(f, "trim"),
                    "points": [{"point": int(m.group(1)), "head": pages.STATUS_TAIL.sub("", m.group(2))}
                               for m in map(pages.POINT.match, _section(v["text"], "Thesis points").splitlines())
                               if m],
                    "premortem": [ln[2:].strip() for ln in _section(v["text"], "Pre-mortem").splitlines()
                                  if ln.startswith("- ") and not ln[2:].startswith("(")
                                  and ln[2:].strip() != "None in the pitch plan."],
                    "tripwires": [ln[2:].strip() for ln in _section(v["text"], "Risks and tripwires").splitlines()
                                  if ln.startswith("- Tripwire:")]})
    return out


def _version_at(versions, day):
    """The thesis version standing on `day` (the newest dated on or before it)."""
    best = [v for v in versions if v["date"] <= day]
    return max(best, key=lambda v: (v["date"], v["n"]))["n"] if best else None


def _all_rows(td):
    """Every monitor.csv row, oldest first, including a row with no return (a week whose numbers were missing)."""
    p = os.path.join(td, "Monitor", "monitor.csv")
    if not os.path.isfile(p):
        return []
    with open(p, newline="", encoding="utf-8") as f:
        return sorted((r for r in csv.DictReader(f) if r.get("as_of")), key=lambda r: r["as_of"])


def _rows(td):
    """The rows that carry a return (the ones the attribution can use)."""
    return [r for r in _all_rows(td) if _f(r.get("ret_since")) is not None]


# Adjusted vs plain close and dividends make small gaps between the price move and a row's ret_since normal;
# a bigger gap means the row's period did not start at the previous row's close.
CHAIN_TOLERANCE = 0.005
CLOSE_DAYS = 7   # a closing run at most this many days after the exit is counted (its week holds the exit)


def _in_period(rows, start, end):
    """Rows whose weekly period overlaps (start, end]: the first dated after `start` (a row dated on the start day
    measures the week before it), through the first one on or after `end` (the closing run), unless that one is
    more than CLOSE_DAYS after `end`: its weeks after the exit are not ours, so it is left out (build() reports the
    stretch as not measured)."""
    out = []
    for r in rows:
        if r["as_of"] <= start:
            continue
        if r["as_of"] > end and r["as_of"] > _plus(end, CLOSE_DAYS):
            break
        out.append(r)
        if r["as_of"] >= end:
            break
    return out


def _path(rows, trades, side):
    """The weekly price path's high and low and the worst move against us from the first fill (a long: the low; a
    short: the high, as a negative)."""
    prices = [(r["as_of"], _f(r["price"])) for r in rows if _f(r["price"])]
    if not prices:
        return None
    hi = max(prices, key=lambda x: x[1])
    lo = min(prices, key=lambda x: x[1])
    first = trades[0]["price"] if trades else prices[0][1]
    dd = -(hi[1] / first - 1) if side == "short" else lo[1] / first - 1
    return {"high": hi[1], "high_date": hi[0], "low": lo[1], "low_date": lo[0],
            "drawdown_from_first_fill": min(dd, 0.0)}


# ---------------------------------------------------------------- idio days (spec 5.4)

def _pct(s):
    s = s.strip().replace("%", "")
    try:
        return float(s) / 100
    except ValueError:
        return None


def _note_rows(text):
    """The rows of the weekly note's idio-day table (track-monitor's note.py), and only that table."""
    out, inside = [], False
    for ln in text.splitlines():
        if ln.strip() == IDIO_HEAD:
            inside = True
            continue
        if inside:
            if not ln.startswith("|"):
                inside = False
                continue
            m = NOTE_ROW.match(ln.strip())
            if m:
                out.append(m)
    return out


def _sources_on(td, day, srcs):
    """Raw sources dated `day` or the day before (sweep's dating rule, plan P-7)."""
    prev = (dt.date.fromisoformat(day) - dt.timedelta(days=1)).isoformat()
    return [s["path"].replace(os.sep, "/") for s in srcs if s["day"] in (day, prev)]


def _idio_days(td, start, end, entries):
    out = []
    for note in sorted(glob.glob(os.path.join(td, "Monitor", "* monitor.md"))):
        with open(note, encoding="utf-8") as f:
            text = f.read()
        for m in _note_rows(text):
            if start <= m.group(1) <= end:
                out.append({"date": m.group(1), "move": _pct(m.group(2)), "group": _pct(m.group(3)),
                            "idio": _pct(m.group(4)), "sigmas": float(m.group(5)), "source": "monitor",
                            "note": os.path.relpath(note, td).replace(os.sep, "/")})
    srcs = sweep._all(td) if out else []
    seen, uniq = set(), []
    for d in sorted(out, key=lambda x: x["date"]):
        if d["date"] in seen:
            continue
        seen.add(d["date"])
        prev = (dt.date.fromisoformat(d["date"]) - dt.timedelta(days=1)).isoformat()
        d["sources"] = [s for s in _sources_on(td, d["date"], srcs) if not s.startswith("Monitor/")]
        d["entries"] = [e for e in entries if e["date"] in (d["date"], prev)]
        d["no_source"] = not d["sources"] and not d["entries"]
        uniq.append(d)
    return uniq


def events_file(ticker):
    """price-history's events.json beside the model (locate_model.py finds the model); '' when there is none."""
    r = subprocess.run([sys.executable, os.path.join(REPO, "skills", "model-ratios", "scripts", "locate_model.py"),
                        "--ticker", ticker], capture_output=True, text=True)
    try:
        model = json.loads(r.stdout).get("model")
    except ValueError:
        model = None
    p = os.path.join(os.path.dirname(model), "_model_work", "price_history", "events.json") if model else ""
    return p if p and os.path.isfile(p) else ""


def _events_before(path, start, end, first_ever_row):
    """Price-history's events in the period before the first monitor run's 7-day window (plan P-2): the first run
    flags idio days only in its last 7 days; every later run itemises its whole week."""
    if not path:
        return []
    cut = ((dt.date.fromisoformat(first_ever_row) - dt.timedelta(days=7)).isoformat() if first_ever_row
           else "9999-12-31")
    with open(path, encoding="utf-8") as f:
        events = json.load(f).get("events") or []
    return [{"date": e["date"], "type": e.get("type"), "name": e.get("name"), "source": e.get("source")}
            for e in events if start <= e.get("date", "") <= end and e.get("date", "") < cut]


# ---------------------------------------------------------------- the brain's dated entries (spec 5.6)

def _entries(b):
    out = []
    d = os.path.join(b, "drivers")
    drivers = [os.path.join("drivers", f) for f in sorted(os.listdir(d)) if f.endswith(".md")] if os.path.isdir(d) else []
    for page in TIMELINE + drivers:
        p = os.path.join(b, page)
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                for ln in f:
                    m = DATED.match(ln.rstrip("\n"))
                    if m:
                        out.append({"date": m.group(1), "page": page.replace(os.sep, "/"),
                                    "text": m.group(2).strip()})
    return sorted(out, key=lambda x: x["date"])


def _files(td, dirs):
    """Markdown under the given folders, work folders skipped (a folder starting with '_' other than _md)."""
    out = []
    for d in dirs:
        for p in sorted(glob.glob(os.path.join(td, d, "**", "*.md"), recursive=True)):
            rel = os.path.relpath(p, td).replace(os.sep, "/")
            if any(x.startswith("_") and x != "_md" for x in rel.split("/")[:-1]):
                continue
            out.append(rel)
    return out


# ---------------------------------------------------------------- discipline and execution (spec 5.7)

FIRED_WINDOW = 30          # days before a fill in which a fire counts as "after_fired"
HELD_AFTER = (7, 30)       # days after a fire at which the shares held are shown




def _note_trips(text):
    """The weekly note's conclusion lines (track-monitor's note.conclusion): '**Review suggested:** <says> (<rule>);
    ... Running `/track-review` is your call.' and 'Also: `<step>`: <says> (<rule>); ...'. The rule may hold its own
    parentheses ('house (90-day review)'), so each item's rule is its last balanced bracket. No ids in the note."""
    out = []
    for ln in text.splitlines():
        if ln.startswith("**Review suggested:** "):
            body = ln[len("**Review suggested:** "):]
            body = re.sub(r"\. Running `[^`]+` is your call\.\s*$", "", body)
            items = [(x, "/track-review") for x in body.split("; ")]
        elif ln.startswith("Also: "):
            items = []
            for x in ln[len("Also: "):].rstrip(".").split("; "):
                m = re.match(r"^`([^`]+)`: (.*)$", x)
                items.append((m.group(2), m.group(1)) if m else (x, None))
        else:
            continue
        for x, sug in items:
            x = x.strip()
            if not x.endswith(")"):
                continue
            depth, i = 0, len(x) - 1
            while i >= 0:
                depth += {")": 1, "(": -1}.get(x[i], 0)
                if depth == 0:
                    break
                i -= 1
            out.append({"says": x[:i].strip(), "rule": x[i + 1:-1], "suggests": sug})
    return out


def _fired(td, start, end):
    """Every tripwire, exit-plan hit and sell signal dated in the period: track-monitor's trips.json per run (else
    the weekly note's conclusion lines, when the work file is gone) and track-review's review_plan.json."""
    out, have_work = [], set()
    for p in sorted(glob.glob(os.path.join(td, "Monitor", "_work", "*", "trips.json"))):
        day = os.path.basename(os.path.dirname(p))[:10]          # a folder may carry a suffix (2026-11-30-run1)
        if not ISO.fullmatch(day):
            continue
        have_work.add(day)
        if not start <= day <= end:
            continue
        with open(p, encoding="utf-8") as f:
            trips = json.load(f)
        out += [{"id": x.get("id"), "date": day, "source": os.path.relpath(p, td).replace(os.sep, "/"),
                 "says": x.get("says"), "rule": x.get("rule")} for x in trips]
    for p in sorted(glob.glob(os.path.join(td, "Monitor", "* monitor.md"))):
        day = os.path.basename(p)[:10]
        if day in have_work or not start <= day <= end:
            continue
        with open(p, encoding="utf-8") as f:
            trips = _note_trips(f.read())
        out += [{"id": f"note_{i}", "date": day, "source": os.path.relpath(p, td).replace(os.sep, "/"),
                 "says": x["says"], "rule": x["rule"]} for i, x in enumerate(trips, 1)]
    for p in sorted(glob.glob(os.path.join(td, "Reviews", "_work", "*", "review_plan.json"))):
        day = os.path.basename(os.path.dirname(p))[:10]
        if not ISO.fullmatch(day) or not start <= day <= end:
            continue
        with open(p, encoding="utf-8") as f:
            plan = json.load(f)
        src = os.path.relpath(p, td).replace(os.sep, "/")
        for i, x in enumerate(plan.get("exit_plan") or [], 1):
            if x.get("hit") is True:
                out.append({"id": f"exit_{i}", "date": day, "source": src,
                            "says": f"exit plan: {x.get('trigger')}: {x.get('why')}", "rule": "R-301"})
        for k, x in (plan.get("sell_signals") or {}).items():
            if isinstance(x, dict) and x.get("fires") is True:
                out.append({"id": k, "date": day, "source": src, "says": f"sell signal {k.replace('_', ' ')}: "
                            f"{x.get('why')}", "rule": "R-300"})
    seen, uniq = set(), []
    for x in out:                                 # two runs on one day (suffixed folders) fire once
        x["fired_id"] = f"{x['id']}@{x['date']}"
        if x["fired_id"] not in seen:
            seen.add(x["fired_id"])
            uniq.append(x)
    return sorted(uniq, key=lambda x: x["date"])


def discipline(td, versions, trades, side, start, end):
    fired = _fired(td, start, end)
    for x in fired:
        nxt = [v for v in versions if v["date"] >= x["date"]]
        v = min(nxt, key=lambda v: (v["date"], v["n"])) if nxt else None
        x["next_call"] = {k: v[k] for k in ("n", "date", "call", "action")} if v else None
        x["held_after"] = ({f"{n}d": float(pages.shares_held(trades, _plus(x["date"], n))) for n in HELD_AFTER}
                           if trades else None)
    byn = {v["n"]: v for v in versions}
    execution = []
    for i, t in enumerate(trades, 1):
        v = byn.get(_version_at(versions, t["date"])) or {}
        opening = t["side"] in ("buy", "short")
        lv = {k: v.get(k) for k in ("buy", "no_brainer", "trim")}

        def cmp(level, below):
            if level is None:
                return None
            return t["price"] <= level if below else t["price"] >= level
        execution.append({"id": f"t{i}", "date": t["date"], "side": t["side"], "price": t["price"],
                          "version": v.get("n"), **lv,
                          "at_or_below_buy": cmp(lv["buy"], True) if opening else None,
                          "at_or_below_no_brainer": cmp(lv["no_brainer"], True) if opening else None,
                          "at_or_above_trim": cmp(lv["trim"], False) if not opening else None,
                          "after_fired": [x["fired_id"] for x in fired
                                          if _plus(t["date"], -FIRED_WINDOW) <= x["date"] <= t["date"]]})
    ladder = None
    if trades:
        opens = [t for t in trades if t["side"] in ("buy", "short")]
        closes = [t for t in trades if t["side"] in ("sell", "cover")]
        n_open = sum(t["shares"] for t in opens)
        proceeds = sum(t["shares"] * t["price"] for t in closes)
        cost = sum(t["shares"] * t["price"] for t in opens)
        sign = -1 if side == "short" else 1
        actual, first = sign * (proceeds - cost), sign * (proceeds - n_open * opens[0]["price"])
        ladder = {"actual": actual, "first_fill": first, "difference": actual - first,
                  "first_fill_price": opens[0]["price"], "shares": n_open}
    return {"fired": fired, "execution": execution, "ladder_vs_first_fill": ladder}


def _fye(td):
    return sweep._calendar(td)["fye"]


def build(td, as_of, events_path=None):
    """events_path: price-history's events.json; None = find it beside the model; '' = none (tests)."""
    b = os.path.join(td, "Brain")
    if not os.path.isdir(b):
        raise Stop("no Brain/: run /track-monitor first")
    pos = pages.read_position(b)
    versions = _versions(b)
    if not versions:
        raise Stop("no thesis version to judge: the brain has none")
    if pos["status"] != "closed":
        raise Stop(f"status is {pos['status']!r}, not closed: record the trades and set closed first")
    trips = pages.round_trips(pos["trades"])
    caveats = ["Group membership before the first universe snapshot (2026-11) is today's GICS list (survivorship).",
               "Returns are per share and in dollars, not % of the book (sizing is N6)."]
    if trips:
        trip = trips[-1]
        if not trip["closed"]:
            raise Stop("the trade log does not net to zero")
        trades, kind = trip["trades"], "position"
        summ = pages.trip_summary(trip)
        start, end, side = summ["first"], summ["last"], summ["side"]
        if _version_at(versions, start) is None:
            raise Stop(f"no thesis version dated on or before the first trade ({start}): no recorded thesis to "
                       f"judge")
        decisions = [{"id": f"t{i}", "date": t["date"], "kind": t["side"], "shares": t["shares"],
                      "price": t["price"], "version": _version_at(versions, t["date"])}
                     for i, t in enumerate(trades, 1)]
        caveats.append("Our dollars weight each weekly period by the shares held at its start, priced at its start: "
                       "a trade inside a week is an approximation.")
    else:
        trades, kind, summ, side = [], "pass", None, "long"
        watch = [v for v in versions if (v["call"] or "").lower().startswith("watch")]
        if not watch:
            raise Stop("a pass (closed with no trades) needs a thesis version whose call was Watch")
        start, end = watch[0]["date"], pos["since"]
        if not end:
            raise Stop("a pass needs the date it was closed: set it with pages.py position --set-status closed "
                       "--since <date>")
        decisions = [{"id": f"w{v['n']}", "date": v["date"], "kind": "watch", "shares": None, "price": v["price"],
                      "version": v["n"]} for v in watch]
    raw = _all_rows(td)
    all_rows = [r for r in raw if _f(r.get("ret_since")) is not None]
    rows = _in_period(all_rows, start, end)
    att = attribute(rows, side, trades or None)
    caveats += [f"Monitor row {a}." for a in att.pop("assumed")]
    uncovered = []
    if not rows:
        uncovered.append({"from": start, "to": end, "why": "no monitor row in the period"})
    else:
        if rows[-1]["as_of"] < end:
            later = next((r for r in all_rows if r["as_of"] > end), None)
            why = (f"closing run {(_d(later['as_of']) - _d(end)).days} days after the exit: not measured" if later
                   else "no closing monitor run (PM-5)")
            uncovered.append({"from": rows[-1]["as_of"], "to": end, "why": why})
        last = rows[-1]["as_of"]
        for i, r in enumerate(raw):               # a row with no return: the next row runs from it, so its week is lost
            if _f(r.get("ret_since")) is None and start < r["as_of"] <= last:
                prev = max(raw[i - 1]["as_of"], start) if i else start
                uncovered.append({"from": prev, "to": r["as_of"],
                                  "why": "monitor row with no return (that week's numbers were missing): not measured"})
                caveats.append(f"The monitor row of {r['as_of']} has no return: {prev} to {r['as_of']} is not in the "
                               f"attribution, the three R's or the chart.")
        ordered = sorted(rows, key=lambda r: r["as_of"])
        for a, r in zip(ordered, ordered[1:]):    # rows must chain: a row's period starts at the previous close
            pa, pr, rs = _f(a.get("price")), _f(r.get("price")), _f(r["ret_since"])
            if not pa or pr is None:
                continue
            implied = pr / pa - 1
            if abs((1 + implied) / (1 + rs) - 1) > CHAIN_TOLERANCE:
                uncovered.append({"from": a["as_of"], "to": r["as_of"],
                                  "why": f"monitor rows do not chain: the price moved {implied:+.1%} but the row "
                                         f"measured {rs:+.1%} (its period did not start at the previous row's close)"})
                caveats.append(f"The monitor row of {r['as_of']} does not chain from {a['as_of']} (price {implied:+.1%}, "
                               f"row {rs:+.1%}): the attribution misses that move.")
        uncovered.sort(key=lambda u: u["from"])
        if rows[0] is all_rows[0]:
            caveats.append(f"The first monitor row ({rows[0]['as_of']}) is the first run: its period starts at its "
                           f"own since date (the thesis version, else seven days before), not at {start}.")
        if rows[-1]["as_of"] > end:
            caveats.append(f"The last monitor row ({rows[-1]['as_of']}) runs past {end}: its week is counted whole "
                           f"in the stock's return.")
    att["uncovered"] = uncovered
    if kind == "pass":
        att["exposure"] = None
    ticker = os.path.basename(os.path.normpath(td))
    if events_path is None:
        events_path = events_file(ticker)
    if not events_path:
        caveats.append("No price-history events file: the stretch before the first monitor run is not itemised.")
    entries = _entries(b)
    for d in decisions:                           # spec 5.6, the hindsight split: known at the decision, or after
        d["known_until"] = d["date"]
        d["known_entries"] = sum(e["date"] <= d["date"] for e in entries)
    for e in entries:
        e["known_at"] = [d["id"] for d in decisions if e["date"] <= d["date"]]
    disc = discipline(td, versions, trades, side, start, end)
    if kind == "position" and side == "short":
        caveats.append("The buy, no-brainer and trim levels are written for a long: for this short the execution "
                       "flags (at or below buy, at or above trim) read the other way round.")
    first_ever = all_rows[0]["as_of"] if all_rows else None
    before = [r for r in all_rows if r["as_of"] <= start]
    base = before[-1] if before else None       # the three R's start at the last look before the period, when any
    backed_out = rows and base is None
    if backed_out:                               # else at the first row's start, so they agree with the attribution
        base = dict(rows[0], as_of=rows[0]["as_of"], price=_f(rows[0]["price"]) / (1 + _f(rows[0]["ret_since"])))
    rs = three_rs(base, rows[-1], _fye(td)) if rows else None
    if rs is None and rows:
        caveats.append("Three R's not measured: no consensus EPS on the monitor rows (missing, or zero or below; no TTM "
                        "fallback in this build).")
    elif backed_out:
        caveats.append(f"The three R's start at the first monitor row's price backed out by its week's return, with "
                       f"that row's consensus EPS ({rows[0]['as_of']}): no monitor row precedes the period.")
    return {"ticker": ticker, "as_of": as_of, "kind": kind,
            "side": side if kind == "position" else None, "period": {"start": start, "end": end},
            "trip": summ, "trades": trades, "versions": versions, "decisions": decisions, "attribution": att,
            "three_rs": rs,
            "path": _path(rows, trades, side),
            "idio_days": _idio_days(td, start, end, entries),
            "events_before_monitor": _events_before(events_path, start, end, first_ever),
            "monitor_notes": [p for p in _files(td, ["Monitor"]) if start <= p.split("/")[-1][:10] <= max(
                end, rows[-1]["as_of"] if rows else end)],
            "reviews": [p for p in _files(td, ["Reviews"]) if start <= p.split("/")[-1][:10] <= end],
            "prediction_files": _files(td, PRED_DIRS), "entries": entries, "discipline": disc,
            "caveats": caveats}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticker-dir", required=True)
    ap.add_argument("--as-of", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--events", help="price-history's events.json ('' = none); default: found beside the model")
    a = ap.parse_args()
    try:
        e = build(a.ticker_dir, a.as_of, a.events)
    except Stop as s:
        print(json.dumps({"stop": str(s)}))
        return 1
    except (ValueError, OSError) as s:           # a bad trade line names its line; a missing thesis.md or file
        print(json.dumps({"stop": str(s)}))
        return 1
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(e, f, indent=1)
    print(json.dumps({"out": a.out, "kind": e["kind"], "rows": e["attribution"]["rows"],
                      "uncovered": e["attribution"]["uncovered"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
