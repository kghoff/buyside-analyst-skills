"""Where the forecast differs from the Street, by driver: the table the write-up explains (R-160, R-163, R-154).

Reads model-street's compare.json (our MOD lines mapped to each vendor's lines and the vendor's values per period),
our own values from the BUILT copy of the model (never the user's file), and the approved plan (each plan row's
`source` is the reason behind our number). Writes one Markdown table per period group (the forecast quarters, then
the forecast years): line, period, ours, each vendor with its kind in the header, the gap against the consensus
column and against each other vendor, the R-154 mark, and the plan's reason. Rows are sorted by the size of the gap to
consensus (lines no vendor carries go last). With no vendor export the file is one line saying so, and the write-up
skips its Street section.

Levels and per-share lines: gap = ours / vendor - 1 (≥ 5% "interesting", > 20% "needs the most backup"). Growth and
margin lines (fractions on both sides): gap in bps (≥ 50 bps "interesting"; R-154 sets no margin band, 50 bps is the
write-up's attention line, not a rule).

usage: python3 street_variance.py --compare W/street_compare.json --plan W/forecast_plan.json --model BUILT.xlsx --out W/street_variance.md"""
import argparse
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)

NO_EXPORT = "No vendor model export was filed in the ticker's Sellside Research/_Street Data folder: no Street comparison this run."
BAND, FLAG, BPS_BAND = 0.05, 0.20, 50
KIND = {"consensus": "consensus mean", "estimate": "one house's estimate"}


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def our_values(model, lines, periods):
    """{(line id, period): value} from the built copy's cached values; a copy is recalculated once if any is missing."""
    import openpyxl

    def read(path):
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            ws = wb["MOD"]
            out, missing = {}, False
            for ln in lines:
                r = ln["mod"]["row"]
                for p in periods:
                    c = ln["mod"].get("col_of", {}).get(p)
                    if not c:
                        continue
                    v = ws[f"{c}{r}"].value
                    if v is None:
                        missing = True
                    out[(ln["id"], p)] = v if _num(v) else None
            return out, missing
        finally:
            wb.close()

    vals, missing = read(model)
    if missing:
        import lo
        tmp = tempfile.mkdtemp(prefix="street_variance_")
        try:
            vals, _ = read(lo.recalc(model, tmp))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return vals


def gap(unit, ours, theirs):
    if not (_num(ours) and _num(theirs)):
        return None
    if unit == "pct":
        return (ours - theirs) * 10000
    return None if theirs == 0 else ours / theirs - 1


def mark(unit, g):
    if g is None:
        return ""
    if unit == "pct":
        return "interesting" if abs(g) >= BPS_BAND else ""
    if abs(g) > FLAG:
        return "needs the most backup"
    return "interesting" if abs(g) >= BAND else ""


def fmt_v(unit, v):
    if not _num(v):
        return "n/a"
    if unit == "pct":
        return f"{v * 100:.1f}%"
    if unit == "per_share":
        return f"{v:.2f}"
    return f"{v:,.0f}"


def fmt_gap(unit, g):
    if g is None:
        return ""
    return f"{g:+.0f} bps" if unit == "pct" else f"{g * 100:+.1f}%"


def plan_sources(plan):
    if not plan:
        return {}
    return {r["key"]: (r.get("source") or "").strip() for r in plan.get("rows", []) if r.get("key")}


def reason(sources, key):
    s = sources.get(key)
    if not s:
        return "no reason in the plan: review"
    return s if len(s) <= 300 else s[:297].rstrip() + "..."


def build(C, ours, plan):
    vendors = [v for v in C.get("vendors", []) if any(ln["vendors"].get(v["id"], {}).get("values") for ln in C["lines"])]
    if not vendors:
        return NO_EXPORT + "\n"
    cons = next((v["id"] for v in vendors if v.get("kind") == "consensus"), None)
    others = [v for v in vendors if v["id"] != cons]
    src = plan_sources(plan)
    out = [f"# {C.get('ticker', '')} forecast vs the Street, by driver", "",
           "Our number against each vendor model filed in Sellside Research/_Street Data. "
           + "; ".join(f"**{v['name']}** = {KIND.get(v.get('kind'), v.get('kind'))} (as of {v.get('asof')})" for v in vendors)
           + ". Consensus is the bar; a house's estimate is one view; guidance is management's. Levels and per-share lines gap in %, "
           "growth and margin lines in bps (fractions on both sides). Marks: at or beyond 5% \"interesting\", beyond 20% \"needs the "
           "most backup\" (R-154); growth / margin lines 50 bps. Nothing here moves a number: the write-up explains, the user decides.", ""]
    groups = [("Forecast quarters", C["periods"].get("quarters", [])), ("Forecast years", C["periods"].get("years", []))]
    counts = {"interesting": 0, "needs the most backup": 0}
    for title, periods in groups:
        rows = []
        for ln in C["lines"]:
            for p in periods:
                o = ours.get((ln["id"], p))
                vals = {v["id"]: ln["vendors"].get(v["id"], {}).get("values", {}).get(p) for v in vendors}
                if o is None and all(x is None for x in vals.values()):
                    continue
                g_cons = gap(ln["unit"], o, vals.get(cons)) if cons else None
                g_oth = {v["id"]: gap(ln["unit"], o, vals[v["id"]]) for v in others}
                m = mark(ln["unit"], g_cons) if cons else mark(ln["unit"], next(iter(g_oth.values()), None))
                if m:
                    counts[m] += 1
                # one sort scale for both families: a bps gap counts as its fraction (200 bps = 0.02)
                key = (abs(g_cons) / 10000 if ln["unit"] == "pct" else abs(g_cons)) if g_cons is not None else None
                rows.append((key, ln, p, o, vals, g_cons, g_oth, m))
        rows.sort(key=lambda r: (r[0] is None, -(r[0] or 0)))
        hdr = ["Line", "Period", "Ours"] + [f"{v['name']} ({KIND.get(v.get('kind'), v.get('kind'))})" for v in vendors]
        if cons:
            hdr.append("Gap vs consensus")
        hdr += [f"Gap vs {v['name']}" for v in others] + ["Mark", "Plan reason"]
        out += [f"## {title}", "", "| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
        for key, ln, p, o, vals, g_cons, g_oth, m in rows:
            cells = [ln["label"], p, fmt_v(ln["unit"], o)] + [fmt_v(ln["unit"], vals[v["id"]]) for v in vendors]
            if cons:
                cells.append(fmt_gap(ln["unit"], g_cons))
            cells += [fmt_gap(ln["unit"], g_oth[v["id"]]) for v in others] + [m, reason(src, ln["mod"]["key"]).replace("|", "/")]
            out.append("| " + " | ".join(cells) + " |")
        out.append("")
    out.insert(3, f"Lines at or beyond the band: {counts['interesting']} interesting, {counts['needs the most backup']} needing the most backup.")
    out.insert(4, "")
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--compare", required=True)
    ap.add_argument("--plan")
    ap.add_argument("--model", required=True, help="the BUILT copy of the model (never the user's file)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    if not os.path.exists(a.compare):
        open(a.out, "w", encoding="utf-8").write(NO_EXPORT + "\n")
        print(json.dumps({"out": a.out, "vendors": [], "note": NO_EXPORT}))
        return
    C = json.load(open(a.compare, encoding="utf-8"))
    plan = json.load(open(a.plan, encoding="utf-8")) if a.plan and os.path.exists(a.plan) else None
    periods = C["periods"].get("quarters", []) + C["periods"].get("years", [])
    ours = our_values(a.model, C["lines"], periods) if C.get("vendors") else {}
    text = build(C, ours, plan)
    open(a.out, "w", encoding="utf-8").write(text)
    print(json.dumps({"out": a.out, "vendors": [v["id"] for v in C.get("vendors", [])], "lines": len(C["lines"]),
                      "no_export": text.startswith(NO_EXPORT)}))


if __name__ == "__main__":
    main()
