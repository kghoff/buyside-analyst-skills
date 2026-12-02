"""The monitor's tripwires (spec 4 step 6). Each returns {id, rule, says, suggests}; none acts: the user decides.
House lines (not the book's numbers; NOTES.md): the 90-day review age, the 2.5-sigma idio line, the 14-day earnings
window around the book's "about fourteen days" (R-269), days to cover rising week on week. R-320's 10% of float is the
book's. The long group flip uses model-momentum's boundary (momentum.flip: previous > 0 >= now); the short side reads
the quadrant (R-056), not a 3-month flip, so it has no mirror here. A librarian flag sets off the driver tripwire only
when one of its entries is dated after the last thesis version (flag_is_new; undated entries count).

  python3 tripwires.py plan --brain B --csv Monitor/monitor.csv   (run or skip this name; the status to pass on)
  python3 tripwires.py [--row row.json] --previous Monitor/monitor.csv --status S [--last-version-date D]
                       --ticker-dir TD [--flags flags.json] --out trips.json
Without --row (the fetch failed) only the tripwires that need no market numbers run: a print since the version, a
driver turning, the review age."""
import argparse
import csv
import datetime as dt
import json
import os
import re
import sys

import numbers_week as nw

LIB = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", "lib", "brain")
sys.path.append(os.path.abspath(LIB))   # appended: the skill's own modules win
import pages  # noqa: E402

REVIEW_AGE_DAYS = 90
EARNINGS_DAYS = 14
IDIO_SIGMAS = nw.FLAG_SIGMAS   # one line for the flag and the tripwire
CROWDED = 0.10   # R-320: about 10% of float short is the Mendoza line
NAME_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def _f(x):
    try:
        return None if x in (None, "") else float(x)
    except (TypeError, ValueError):
        return None


def check(r, prev, ctx):
    out = []

    def add(i, rule, says, sug="/track-review"):
        out.append({"id": i, "rule": rule, "says": says, "suggests": sug})

    st, today = ctx["status"], dt.date.fromisoformat(ctx["today"])
    if st == "closed":     # the closing run only records the closing row (P-5): nothing but the way on
        add("postmortem_due", "R-256", "the position is closed: the closing row is recorded; run the post-mortem",
            "/write-postmortem")
        return out
    first_row = not prev
    prev = prev or {}
    if ctx.get("prints_since"):
        add("print_since", "R-299", f"{ctx['prints_since']} earnings release date(s) since the last thesis version: "
            "re-underwrite")
    for f in ctx.get("flags", []):
        new, undated = flag_is_new(f, ctx.get("last_version_date"))
        if f.get("kind") == "driver_turning" and new:
            add("driver_turning", "R-301", f"the librarian flagged {f.get('driver')} turning"
                + (" (undated: no entry date to compare with the thesis version, so it counts)" if undated else "")
                + f": {f.get('what')}")
        if f.get("kind") == "premise_wrong":          # counts whatever its dates: the settling file is usually older
            add("premise_wrong", "R-909", f"the librarian found the thesis version resting on a misread assumption: "
                f"{f.get('what')}", "/write-pitch")
        if f.get("kind") == "assumption_tested" and new:
            add("assumption_tested", "R-909", "the librarian flagged a forecast assumption tested"
                + (" (undated: no entry date to compare with the thesis version, so it counts)" if undated else "")
                + f": {f.get('what')}")
    if ctx.get("street_data_new"):
        add("street_data_new", "R-163", f"{ctx['street_data_new']} new vendor export(s) in Sellside Research/_Street Data "
            f"since {ctx.get('since') or 'the last thesis version'}: refresh the Street Models tab", "/model-street")
    lv = ctx.get("last_version_date")
    if lv and (today - dt.date.fromisoformat(lv)).days >= REVIEW_AGE_DAYS:
        add("review_due", "house (90-day review)", f"the last thesis version is from {lv}, {REVIEW_AGE_DAYS}+ days ago")
    ne = r.get("next_earnings")
    if ne and 0 <= (dt.date.fromisoformat(ne) - today).days <= EARNINGS_DAYS:
        add("earnings_soon", "R-269", f"the print is on {ne}, within {EARNINGS_DAYS} days: time for the preview",
            "/model-earnings-before")
    if st == "watch":
        if r.get("to_buy") is not None and r["to_buy"] >= 0:
            add("watch_buy", "R-214", f"the price {r['price']:.2f} is at or below the buy price")
        if r.get("to_no_brainer") is not None and r["to_no_brainer"] >= 0:
            add("watch_no_brainer", "R-215", f"the price {r['price']:.2f} is at or below the no-brainer price")
    if st == "long":
        if r.get("to_trim") is not None and r["to_trim"] <= 0:
            add("long_trim", "R-301", f"the price {r['price']:.2f} is at or above the trim level")
        drops = [d for d in r.get("idio_days", []) if d["sigmas"] < -IDIO_SIGMAS]
        if drops:
            add("long_idio_drop", "R-274", f"{len(drops)} idiosyncratic drop(s) beyond {IDIO_SIGMAS:g} daily sigmas, "
                f"latest {drops[-1]['date']} ({drops[-1]['sigmas']:.1f} sigma): ask why (R-302)")
        g_now, g_prev = _f(r.get("group_rel_3m")), _f(prev.get("group_rel_3m"))
        if g_prev is not None and g_now is not None and g_prev > 0 >= g_now:     # momentum.flip's boundary
            add("long_group_flip", "R-055", "the group's 3-month move relative to the S&P 500 turned negative")
    if st == "short":
        q_now, q_prev = r.get("quadrant"), prev.get("quadrant")
        if q_now == "confirmed" and q_prev != "confirmed":
            add("short_group_confirmed", "R-056", "the group is now confirmed (rising tape, rising numbers): never "
                "short a confirmed neighborhood on valuation alone"
                + (" (first monitor row: no earlier quadrant to compare)" if first_row else ""))
        sh = r.get("short") or {}
        pf = _f(sh.get("pct_float"))
        if pf is not None and pf >= CROWDED:
            add("short_crowded", "R-320", f"short interest is {pf:.0%} of float (crowded at about 10%)")
        d_now, d_prev = _f(sh.get("days_to_cover")), _f(prev.get("days_to_cover"))
        if d_now is not None and d_prev is not None and d_now > d_prev:
            add("short_dtc_rising", "R-320 (rising: house line)", f"days to cover rose from {d_prev:g} to {d_now:g}")
    return out


def flag_is_new(flag, last_version_date):
    """(counts, undated) for one librarian flag. It counts only when at least one of its entries is dated after the
    latest thesis version: a backfill flags history the thesis already knew, and that is no reason for a review. The
    date is the first YYYY-MM-DD in each entry ("<page>: <date and first words>"). An entry with no date fails open:
    the flag counts and is marked undated. No thesis version: every flag counts."""
    entries = flag.get("entries") or []
    dates = [m.group(1) if m else None for m in (NAME_DATE.search(str(e)) for e in entries)]
    undated = not entries or None in dates
    if undated:
        return True, True
    return (not last_version_date or any(d > last_version_date for d in dates)), False


def street_data_since(td, since):
    """Vendor exports (a Canalyst-style model, a Visible Alpha tear sheet) filed in Sellside Research/_Street Data after
    `since`, by the file's own modification date: a new one means the Street Models tab is stale (the as-of in the
    file name is the vendor's date, not when it was filed)."""
    d = os.path.join(td, "Sellside Research", "_Street Data")
    if not since or not os.path.isdir(d):
        return 0
    n = 0
    for f in os.listdir(d):
        p = os.path.join(d, f)
        if os.path.isfile(p) and not f.startswith(".") and not f.endswith(".md") \
                and dt.date.fromtimestamp(os.path.getmtime(p)).isoformat() > since:
            n += 1
    return n


def prints_since(td, since):
    """Distinct release dates in Press Releases/ (the date in each PDF's name) after `since`. collect-documents saves one
    file per 8-K exhibit, so two exhibits of one release are one print. A file with no date is ignored. Open question
    for the user (NOTES.md): a preliminary-revenue release counts like any other."""
    d = os.path.join(td, "Press Releases")
    if not since or not os.path.isdir(d):
        return 0
    days = set()
    for f in os.listdir(d):
        m = NAME_DATE.search(f)
        if m and f.lower().endswith(".pdf") and m.group(1) > since:
            days.add(m.group(1))
    return len(days)


def monitor_plan(status, trades, last_row, since=None):
    """Whether to run the weekly monitor on a name, and with which status for the tripwires (plan P-5).
    A log that nets to zero runs once more (the closing run) unless a monitor row is dated on or after the last
    trade; a closed name otherwise is skipped. With trades, the side follows the shares held (exact, pages.shares_held)."""
    if trades:
        held = pages.shares_held(trades, "9999-12-31")
        last = max(t["date"] for t in trades)
        if held == 0:
            if status == "watch" and since and since >= last:
                # the user went back to watching after the exit: one closing run if no row covers the exit
                if last_row is None or last_row < last:
                    return {"run": True, "status": "closed", "why": "closing run"}
                return {"run": True, "status": "watch", "why": ""}
            if last_row and last_row >= last:
                return {"run": False, "status": "closed", "why": f"closed: the closing row ({last_row}) is recorded"}
            return {"run": True, "status": "closed", "why": "closing run"}
        return {"run": True, "status": "long" if held > 0 else "short", "why": ""}
    if status == "closed":
        return {"run": False, "status": "closed", "why": "closed (a pass): nothing to monitor"}
    return {"run": True, "status": status, "why": ""}


def plan_main(argv):
    ap = argparse.ArgumentParser(prog="tripwires.py plan")
    ap.add_argument("--brain", required=True)
    ap.add_argument("--csv", required=True)
    a = ap.parse_args(argv)
    try:
        pos = pages.read_position(a.brain)
    except ValueError as e:
        print(json.dumps({"run": False, "status": None, "why": f"position block unreadable: {e}"}))
        return
    if not pos["status"] and not pos["trades"]:
        print(json.dumps({"run": False, "status": None,
                          "why": "no position status: answer the position question first"}))
        return
    last_row = None
    if os.path.exists(a.csv):
        with open(a.csv, newline="") as f:
            days = [x["as_of"] for x in csv.DictReader(f) if x.get("as_of")]
        last_row = max(days) if days else None
    print(json.dumps(monitor_plan(pos["status"], pos["trades"], last_row, pos["since"])))


def main():
    if sys.argv[1:2] == ["plan"]:
        return plan_main(sys.argv[2:])
    ap = argparse.ArgumentParser()
    ap.add_argument("--row")
    ap.add_argument("--previous", required=True)
    ap.add_argument("--status", required=True, choices=["long", "short", "watch", "closed"])
    ap.add_argument("--last-version-date")
    ap.add_argument("--ticker-dir", required=True)
    ap.add_argument("--flags")
    ap.add_argument("--today")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    today = a.today or dt.date.today().isoformat()
    r = {"as_of": today, "price": None}
    if a.row:
        with open(a.row) as f:
            r = json.load(f)
    flags = []
    if a.flags and os.path.exists(a.flags):
        with open(a.flags) as f:
            flags = json.load(f)
    since = r.get("since") or a.last_version_date
    ctx = {"status": a.status, "today": today,
           "last_version_date": a.last_version_date or None, "flags": flags,
           "prints_since": prints_since(a.ticker_dir, a.last_version_date),
           "since": since, "street_data_new": street_data_since(a.ticker_dir, since)}
    before = r["as_of"]
    if r.get("since"):            # the last completed run's row is dated on or before SINCE (its log day)
        before = min(before, (dt.date.fromisoformat(r["since"]) + dt.timedelta(days=1)).isoformat())
    trips = check(r, nw.previous(a.previous, before=before), ctx)
    with open(a.out, "w") as f:
        json.dump(trips, f, indent=1)
    print(json.dumps(trips))


if __name__ == "__main__":
    main()
