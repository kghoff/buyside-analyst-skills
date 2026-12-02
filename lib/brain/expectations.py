# lib/brain/expectations.py
"""The brain's expectations page: a point-in-time record of what we and the Street expected, written by code after
each /model-street build (never by an agent). One section per run date:

  ## [YYYY-MM-DD] model-street run (vendors: <name> <as-of> <kind>; ...)
  | Line | Unit | Period | Ours | Consensus | High | Low | <estimate vendor> ... | Yahoo EPS |

Append only across dates; a second run on the same date replaces that date's section (the newer build is the better
record of that day). Nothing older is ever edited: the post-mortem judges a call against what the Street believed on
the day it was made, so the page must hold what was known then. The librarian may cite the page, never write it.

usage: python3 lib/brain/expectations.py append --brain B --compare W/compare.json [--model M.xlsx]
                                               [--yahoo W/snapshots/<date>.json] [--date YYYY-MM-DD]
Ours comes from the model's MOD cells named in compare.json (cached values, the file is only read); without --model
the Ours column stays blank. Yahoo EPS comes from model-consensus's snapshot (earnings-trend periods matched to the
compared periods by their end dates)."""
import argparse
import datetime as dt
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import pages  # noqa: E402

PAGE = "expectations.md"
HEAD = re.compile(r"^## \[(\d{4}-\d{2}-\d{2})\] model-street run \(.*\)\s*$", re.M)
PERIOD_Q = re.compile(r"^Q([1-4]) (\d{2})E?$")
PERIOD_Y = re.compile(r"^(\d{4})E?$")


def _fmt(v, unit):
    if v is None:
        return ""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return str(v)
    if unit == "pct":
        return f"{v * 100:.1f}%"
    if unit == "per_share":
        return f"{v:.2f}"
    return f"{v:,.1f}" if abs(v) < 1000 else f"{v:,.0f}"


def _mod_values(model, compare):
    """{(line id, period): value} from MOD's cached values for the cells compare.json names. A formula cell with no
    cached value (a file never saved by Excel) reads None and the Ours cell stays blank."""
    if not model:
        return {}
    import openpyxl
    wb = openpyxl.load_workbook(model, read_only=True, data_only=True)
    try:
        if "MOD" not in wb.sheetnames:
            return {}
        ws = wb["MOD"]
        out = {}
        for line in compare.get("lines", []):
            mod = line.get("mod") or {}
            for period, col in (mod.get("col_of") or {}).items():
                v = ws[f"{col}{mod['row']}"].value
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    out[(line["id"], period)] = v
        return out
    finally:
        wb.close()


def _yahoo_eps(snapshot):
    """{period label: EPS mean} from a model-consensus snapshot: its earnings-trend entries, labelled by end date in
    MOD's form ('Q4 26', '2026'); the fiscal year end comes from the current-year entry, so a June year-end company
    labels its quarters by fiscal year like MOD does."""
    if not snapshot:
        return {}
    snap = json.load(open(snapshot, encoding="utf-8"))
    trend = [t for t in ((snap.get("yahoo") or {}).get("trend") or []) if t.get("endDate")]
    if not trend:
        return {}

    def end(t):
        s = str(t["endDate"])[:10]
        return dt.date.fromisoformat(s)

    fy = next((t for t in trend if t.get("period") == "0y"), None)
    fye = end(fy).month if fy else 12
    out = {}
    for t in trend:
        avg = (t.get("earningsEstimate") or {}).get("avg")
        if avg is None:
            continue
        d = end(t)
        if str(t.get("period", "")).endswith("q"):
            fyear = d.year if d.month <= fye else d.year + 1
            q = ((d.month - fye - 1) % 12) // 3 + 1
            out[f"Q{q} {fyear % 100:02d}"] = float(avg)
        else:
            out[str(d.year)] = float(avg)
    return out


def _bare(period):
    return period[:-1] if period.endswith("E") else period


def render(compare, ours, yahoo, date):
    vendors = compare.get("vendors") or []
    cons = [v for v in vendors if v.get("kind") == "consensus"]
    ests = [v for v in vendors if v.get("kind") != "consensus"]
    head = "; ".join(f"{v['name']} {v.get('asof') or '?'} {v.get('kind')}" for v in vendors) or "none"
    cols = ["Line", "Unit", "Period", "Ours", "Consensus", "High", "Low"] + [v["name"] for v in ests] + ["Yahoo EPS"]
    lines = [f"## [{date}] model-street run (vendors: {head})", "",
             "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    periods = (compare.get("periods") or {})
    plist = list(periods.get("quarters") or []) + list(periods.get("years") or [])
    n = 0
    for line in compare.get("lines", []):
        unit = line.get("unit", "level")
        vend = line.get("vendors") or {}
        for p in plist:
            c = next((vend[v["id"]] for v in cons if vend.get(v["id"], {}).get("label")), {})
            cval = (c.get("values") or {}).get(p)
            hi, lo = (c.get("high") or {}).get(p), (c.get("low") or {}).get(p)
            evals = [((vend.get(v["id"]) or {}).get("values") or {}).get(p) for v in ests]
            y = yahoo.get(_bare(p)) if line["id"] in ("eps_ng", "eps", "eps_gaap") or "eps" in line["id"] else None
            o = ours.get((line["id"], p))
            if all(x is None for x in [o, cval] + evals) and y is None:
                continue
            row = [line["label"], unit, p, _fmt(o, unit), _fmt(cval, unit), _fmt(hi, unit), _fmt(lo, unit)]
            row += [_fmt(e, unit) for e in evals] + [_fmt(y, "per_share")]
            lines.append("| " + " | ".join(row) + " |")
            n += 1
    lines.append("")
    return "\n".join(lines), n


def append(brain_dir, compare_json_path, yahoo_snapshot=None, date=None, model=None):
    date = date or dt.date.today().isoformat()
    dt.date.fromisoformat(date)
    compare = json.load(open(compare_json_path, encoding="utf-8"))
    section, n = render(compare, _mod_values(model, compare), _yahoo_eps(yahoo_snapshot), date)
    path = os.path.join(brain_dir, PAGE)
    ticker = compare.get("ticker") or os.path.basename(os.path.dirname(os.path.abspath(brain_dir)))
    if os.path.exists(path):
        text = open(path, encoding="utf-8").read()
    else:
        text = (f"# {ticker} expectations\n\nPoint-in-time record, written by code after each /model-street build: what our "
                "model, the consensus and each vendor model expected on that date. Append only; nothing here is edited, "
                "so a call can be judged against what the Street believed when it was made. The librarian cites this "
                "page and never writes it.\n\n")
    replaced = False
    heads = list(HEAD.finditer(text))
    same = [m for m in heads if m.group(1) == date]
    if same:
        m = same[0]
        nxt = next((h.start() for h in heads if h.start() > m.start()), len(text))
        text = text[:m.start()] + section + "\n" + text[nxt:]
        replaced = True
    else:
        text = text.rstrip("\n") + "\n\n" + section + "\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    pages.log(brain_dir, "ingest", f"expectations: model-street run ({n} rows{'; replaced the same-day section' if replaced else ''})", day=date)
    return {"file": path, "date": date, "rows": n, "replaced": replaced,
            "vendors": [v.get("name") for v in compare.get("vendors") or []]}


def sections(brain_dir):
    """[(date, header line)] oldest first, as the page holds them."""
    path = os.path.join(brain_dir, PAGE)
    if not os.path.exists(path):
        return []
    return [(m.group(1), m.group(0)) for m in HEAD.finditer(open(path, encoding="utf-8").read())]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["append"])
    ap.add_argument("--brain", required=True)
    ap.add_argument("--compare", required=True)
    ap.add_argument("--model")
    ap.add_argument("--yahoo")
    ap.add_argument("--date")
    a = ap.parse_args()
    print(json.dumps(append(a.brain, a.compare, a.yahoo, a.date, a.model)))


if __name__ == "__main__":
    main()
