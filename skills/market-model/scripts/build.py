"""Build market-model's tabs into a copy of <research_dir>/_market.xlsx (spec 5, 8). The universe snapshot (S&P 500
members, bottom-up) and ^GSPC / ^TNX closes, both through lib/marketdata's CLIs -> this run's history rows -> the
Market and Earnings vs Multiple tabs (and Market DCF when the workbook has none, or with --reset-dcf) as raw XML
parts, every other part byte-identical. The first run needs --seed (seed.py's read of the user's FE file).

usage: python3 build.py --work W --out W/out.xlsx [--seed W/seed.json] [--reset-dcf] [--scheduled]
--scheduled (the monthly job): Excel has the workbook open -> {"skipped": why}, nothing fetched or written, exit 0.
Prints the report as JSON; writes W/layout.json (the tabs written and verify's expected values), W/market_now.json
(the reading copyover publishes) and W/market.json (the note's section)."""
import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "lib"))
import book  # noqa: E402
import history  # noqa: E402
import layout_dcf  # noqa: E402
import layout_decomp  # noqa: E402
import layout_market  # noqa: E402
import marketmath  # noqa: E402
import state  # noqa: E402
from tabkit import W  # noqa: E402

WORKBOOK, LOCK = "_market.xlsx", "~$_market.xlsx"
UNIV = os.path.join(HERE, "..", "..", "..", "lib", "marketdata", "universe-cli.mjs")
FETCH = os.path.join(HERE, "fetch_market.mjs")
STALE_LEVEL_DAYS = 7
MIN_COVERAGE = 0.95
FIELD_NAMES = {"date": "year-end date", "price": "price", "ntm": "NTM EPS", "trailing": "trailing GAAP EPS", "tnx": "10-year yield"}


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def node(script, *args, timeout=900):
    """(exit code, stdout JSON or None, stderr). Copied from model-momentum's group.node."""
    try:
        p = subprocess.run(["node", script, *args], capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        raise SystemExit("market-model: node was not found; the data layers need Node.js on the PATH")
    except subprocess.TimeoutExpired:
        raise SystemExit(f"market-model: {os.path.basename(script)} did not answer within {timeout // 60} minutes")
    try:
        out = json.loads(p.stdout) if p.stdout.strip() else None
    except json.JSONDecodeError:
        out = None
    return p.returncode, out, p.stderr.strip()


def check_years(years, where, tnx=True):
    """Every year-end row needs its date, price, NTM EPS, trailing EPS and 10-year yield before any tab is laid out (a hole
    would surface as an error deep in a tab, or a gap in a chart). Stops naming the year, the field and the source."""
    for y in years:
        for k, label in FIELD_NAMES.items():
            if k == "tnx" and not tnx:
                continue
            v = y.get(k)
            if k == "date":
                try:
                    ok = bool(dt.date.fromisoformat(str(v)))
                except ValueError:
                    ok = False
            else:
                ok = isinstance(v, (int, float)) and not isinstance(v, bool)
            if not ok:
                raise SystemExit(f"market-model: the {y['year']} year-end row has no {label} (from {where}; row "
                                 f"source: {y.get('source') or 'not given'}). Fill it in there, then rerun.")


def build(work, out, research_dir, run=node, seed=None, reset_dcf=False, scheduled=False):
    P = os.path.join(research_dir, WORKBOOK)
    if os.path.abspath(out) == os.path.abspath(P):
        raise SystemExit("market-model: --out must be a copy, not the workbook itself")
    if os.path.exists(os.path.join(research_dir, LOCK)):
        why = f"Excel has {P} open ({LOCK} exists); nothing was built or written"
        if scheduled:
            return {"skipped": why, "workbook": P}
        raise SystemExit(f"market-model: {why}. Close Excel, then rerun.")
    created = not os.path.exists(P)
    sha = None if created else sha256(P)                 # before anything is read (house rule)
    st = state.empty() if created else state.read(P)
    warnings = []
    if st["has"]["Earnings vs Multiple"]:
        years = [y for y in st["years"] if isinstance(y["year"], int)]
        fe_point, seeded, where = st["fe_point"], False, f"'Earnings vs Multiple' in {P}"
        if seed:
            warnings.append(f"--seed {seed} was not used: the workbook's Earnings vs Multiple tab already holds the "
                            "history.")
        if not years:
            raise SystemExit("market-model: the Earnings vs Multiple tab has no year rows under its 'Year' header; "
                             "put them back (or delete the tab and seed again)")
    elif seed:
        sd = json.load(open(seed))
        years, fe_point, seeded, where = sd["years"], sd["fe_point"], True, f"the seed file {seed}"
    else:
        raise SystemExit("market-model: the workbook has no Earnings vs Multiple tab, which holds the history. First "
                         "run: seed it from your FE file (python3 seed.py --fe <file> --out W/seed.json), then build "
                         "with --seed W/seed.json. If you renamed or deleted the tab, rename it back.")
    check_years(years, where, tnx=not seeded)            # a seed's yields come from ^TNX: checked after seed_tnx

    rc, snap, err = run(UNIV, "read", "--no-prices")
    if rc != 0 or not snap:
        raise SystemExit(f"market-model: no universe snapshot: {err or 'no output'}")
    as_of = snap["as_of"]
    if snap.get("stale_reason") or snap.get("stale"):
        warnings.append(f"The universe snapshot ({as_of}) is stale: {snap.get('stale_reason') or 'over 35 days old'}.")
    history.merge_monthly(st["monthly"], {"date": as_of})   # an older snapshot stops before anything is fetched
    last_year = max(y["year"] for y in years)
    start = years[0]["date"] if seeded else min(next(y["date"] for y in years if y["year"] == last_year),
                                                f"{int(as_of[:4]) - 1}-12-01")
    frm = (dt.date.fromisoformat(min(start, as_of)) - dt.timedelta(days=10)).isoformat()
    rc, px, err = run(FETCH, "--from", frm)
    if rc != 0 or not px or px.get("error"):
        raise SystemExit(f"market-model: the ^GSPC / ^TNX fetch failed: {(px or {}).get('error') or err or 'no output'}")
    lvl = marketmath.close_on_or_before(px["gspc"], as_of)
    if not lvl or (dt.date.fromisoformat(as_of) - dt.date.fromisoformat(lvl[0])).days > STALE_LEVEL_DAYS:
        raise SystemExit(f"market-model: no ^GSPC close within {STALE_LEVEL_DAYS} days before {as_of}")
    agg = marketmath.aggregate(snap, lvl[1])
    if agg["coverage"] < MIN_COVERAGE:
        warnings.append(f"NTM estimates cover {agg['coverage']:.1%} of the S&P 500's market cap (under "
                        f"{MIN_COVERAGE:.0%}).")
    if seeded:
        history.seed_tnx(years, px["tnx"])
        check_years(years, where)
    monthly = history.merge_monthly(st["monthly"], history.monthly_row(agg, px["tnx"]))
    years, added = history.add_years(years, monthly, px["gspc"], px["tnx"], as_of)
    check_years(years, where)
    rows = years + [history.ytd_row(agg, px["tnx"])]

    os.makedirs(work, exist_ok=True)
    if created:
        book.create(P)
        sha = sha256(P)
    sty = book.styles(P)
    wd, wm = W(sty), W(sty)
    dec = layout_decomp.lay(wd, rows, layout_decomp.resolve_inputs(st["evm_inputs"]))
    mk = layout_market.lay(wm, monthly, dec, layout_market.resolve_inputs(st["inputs"]), fe_point)
    tabs = {"Earnings vs Multiple": (wd, dec["charts"]), "Market": (wm, mk["charts"])}
    dcf_written = reset_dcf or not st["has"]["Market DCF"]
    if dcf_written:
        wf = W(sty)
        tabs["Market DCF"] = (wf, layout_dcf.lay(wf)["charts"])
    book.write(P, out, tabs)
    # verify compares only the tabs written this run; links and formulas (Excel works them out) with a value
    expected = {n: {ref: w.expected[ref] for ref, k in w.kinds.items() if k in ("formula", "link") and ref in w.expected}
                for n, (w, _) in tabs.items()}
    json.dump({"tabs": [n for n in book.TABS if n in tabs], "expected": expected},
              open(os.path.join(work, "layout.json"), "w"), indent=1, default=str)
    now = mk["now"]
    json.dump(now, open(os.path.join(work, "market_now.json"), "w"), indent=1)
    rep = {"workbook": P, "out": out, "created": created, "sha": sha, "as_of": as_of, "level": agg["level"],
           "members": agg["members"], "left_out": agg["left_out"], "coverage": agg["coverage"],
           "years_added": added, "seeded": seeded, "monthly_rows": len(monthly), "dcf_written": dcf_written,
           "regime": now["regime"], "pe_ntm": now["pe_ntm"], "implied_wacc": now["implied_wacc"], "erp": now["erp"],
           "splice_gap": now["splice_gap"], "warnings": warnings}
    json.dump({**rep, "now": now}, open(os.path.join(work, "market.json"), "w"), indent=1, default=str)
    return rep


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed")
    ap.add_argument("--reset-dcf", action="store_true")
    ap.add_argument("--scheduled", action="store_true")
    a = ap.parse_args()
    import settings
    print(json.dumps(build(a.work, a.out, settings.research_dir(), seed=a.seed, reset_dcf=a.reset_dcf,
                           scheduled=a.scheduled), indent=1, default=str))


if __name__ == "__main__":
    main()
