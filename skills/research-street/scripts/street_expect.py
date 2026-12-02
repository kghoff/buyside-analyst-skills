"""Step 0b - the Street's expectations by driver, from the vendor exports the user filed in Sellside Research/_Street Data.

Street data is tier 6: the expectations bar (R-163), neither a fact about the business nor a reasoned view. This script
reads every export there (a consensus export such as a Visible Alpha tear sheet or line-item monitor: the mean of the
broker models the vendor holds, with its high and low; a vendor model such as Canalyst's: one house's own estimate,
not the Street) and writes one Markdown file the synthesis agent and the writers read and cite as
`[Street data, L<n>]`, n being the line of this file. Consensus comes first; an estimate vendor only fills lines the
consensus does not carry. When /model-street has run (compare.json beside the model), a third table sets our own
forecast against the consensus line by line. Nothing here is averaged or judged: the agents do that.

usage: python3 street_expect.py --src <ticker dir> --out <W>/expectations.md [--compare <compare.json>] [--today YYYY-MM-DD]
Prints JSON {vendors: [...], lines: n, periods: [...], compare: path|null, skipped: [...]}."""
import argparse
import datetime as dt
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import periods as P  # noqa: E402
import vendors as V  # noqa: E402

STREET_DIR = os.path.join("Sellside Research", "_Street Data")
CAP = {"revenue": 3, "eps": 4, "margin": 6, "segment": 16, "organic": 14}      # about 40 lines in all
KIND_ORDER = ("revenue", "eps", "margin", "segment", "organic")
KIND_TITLE = {"revenue": "Revenue", "eps": "EPS", "margin": "Margins", "segment": "Segments and businesses",
              "organic": "Organic and constant-currency growth"}
REVENUE = re.compile(r"^(total )?(net )?(revenue|revenues|sales)( ?[-,] ?(primary|total))?$")
SKIP_LEVEL = re.compile(r"cost|impact|currency|acquisition|\bfx\b|per |consensus|rounding|error|other revenue|divest|"
                        r"reported revenue|organic revenue|comparable|covid|serology")


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _norm(label):
    return re.sub(r"\s+", " ", str(label).lower().replace(",", " ").replace("-", " ")).strip()


def kind_of(label, unit):
    """Which of the lines that matter this is, or None."""
    low = _norm(label)
    if "dividend" in low:
        return None
    if unit == "per_share" and ("eps" in low or "earnings per share" in low):
        return "eps"
    if unit == "pct":
        if re.search(r"(gross|operating|ebit|ebitda) margin", low):
            return "margin"
        if re.search(r"organic|constant currency|\bcc\b|comparable", low) and "impact" not in low:
            return "organic"
        return None
    if unit == "mm":
        if REVENUE.match(low):
            return "revenue"
        if re.search(r"\b(sales|revenue|revenues)\b", low) and not SKIP_LEVEL.search(low):
            return "segment"
    return None


def exports(src):
    """([vendor dicts, one per vendor id; a second file of the same vendor merged in], [skipped file names])."""
    folder = os.path.join(src, STREET_DIR)
    by, skipped = {}, []
    for p in sorted(glob.glob(os.path.join(folder, "*.xls[xm]"))):
        v = V.read(p)
        if v is None:
            skipped.append(os.path.basename(p))
            continue
        by[v["id"]] = V.merge(by[v["id"]], v) if v["id"] in by else v
    order = {"consensus": 0, "estimate": 1}
    return sorted(by.values(), key=lambda v: (order.get(v["kind"], 2), v["id"])), skipped


def _forward_periods(v, today):
    ps = {p for s in v["series"].values() for p in s["values"]}
    if v.get("last_actual"):
        fwd = [p for p in ps if P.after(p, v["last_actual"])]
    else:                                                        # no last actual: anything after today's quarter
        d = dt.date.fromisoformat(today)
        fwd = [p for p in ps if P.key(p) > (d.year, (d.month - 1) // 3 + 1)]
    qs = sorted((p for p in fwd if P.is_quarter(p)), key=P.key)[:2]
    ys = sorted((p for p in fwd if not P.is_quarter(p)), key=P.key)[:2]
    return qs + ys


def select(v):
    """{kind: [(label, series)]} capped per kind, in the file's order."""
    out = {k: [] for k in KIND_ORDER}
    for label, s in v["series"].items():
        k = kind_of(label, s["unit"])
        if k:
            out[k].append((label, s))
    for k in ("segment", "organic"):                          # a segment total before its pieces, then the file's order
        out[k].sort(key=lambda x: 0 if _norm(x[0]).startswith("total") else 1)
    return {k: items[:CAP[k]] for k, items in out.items()}


def fmt(v, unit):
    if not _num(v):
        return ""
    if unit == "pct":
        return f"{v:.1%}"
    if unit == "per_share":
        return f"{v:.2f}"
    return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:,.1f}"


def cell(s, p):
    v = s["values"].get(p)
    if not _num(v):
        return "n/a"
    t = fmt(v, s["unit"])
    hi, lo = (s.get("high") or {}).get(p), (s.get("low") or {}).get(p)
    if _num(hi) and _num(lo):
        t += f" ({fmt(lo, s['unit'])}–{fmt(hi, s['unit'])})"
    return t


def _core(label):
    return set(_norm(label).split()) - {"total", "sales", "revenue", "revenues", "net", "growth", "y/y", "yoy", "mm",
                                        "the", "of", "and", "%"}


def covered(label, kind, taken):
    """True when the consensus table already carries this line (same kind, same words)."""
    if kind in ("revenue", "eps"):
        return bool(taken.get(kind))
    a = _core(label)
    for other in taken.get(kind, []):
        b = _core(other)
        if a and b and len(a & b) / len(a | b) >= 0.6:
            return True
    return False


def _table(v, periods, lines, head):
    files = [os.path.basename(f) for f in (v.get("files") or [v.get("file")]) if f]
    L = [head, "", f"Source: {v['name']} ({v['kind']}), as of {v.get('asof') or 'n/a'}, last reported period "
         f"{v.get('last_actual') or 'n/a'}; file(s): {', '.join(files)}. Each row names its sheet row.", "",
         "| Line | Unit | " + " | ".join(periods) + " | Sheet row |", "|---|---|" + "---|" * len(periods) + "---|"]
    n = 0
    for kind in KIND_ORDER:
        if not lines.get(kind):
            continue
        L.append(f"| **{KIND_TITLE[kind]}** | | " + " | ".join("" for _ in periods) + " | |")
        for label, s in lines[kind]:
            if not any(_num(s["values"].get(p)) for p in periods):
                continue
            ref = next((s["cells"].get(p) for p in periods if s["cells"].get(p)), "")
            L.append(f"| {label} | {s['unit']} | " + " | ".join(cell(s, p) for p in periods) + f" | {ref} |")
            n += 1
    L.append("")
    return L, n


def _mod_value(model, sheet_cache, col, row):
    """A MOD cell's cached value (the model is only read); None when the file has none for it."""
    if model not in sheet_cache:
        try:
            import openpyxl
            wb = openpyxl.load_workbook(model, read_only=True, data_only=True)
            sheet_cache[model] = {(i, j): v for i, row_ in enumerate(wb["MOD"].iter_rows(values_only=True), 1)
                                  for j, v in enumerate(row_, 1) if v is not None}
            wb.close()
        except Exception:                                    # no model to read: the table says n/a
            sheet_cache[model] = {}
    from openpyxl.utils import column_index_from_string
    return sheet_cache[model].get((int(row), column_index_from_string(col)))


def ours_vs_street(compare):
    """The third table from /model-street's compare.json: our forecast against the consensus, line by line."""
    cons = [v for v in compare.get("vendors", []) if v.get("kind") == "consensus"]
    if not cons:
        return ["## 3. Ours vs the Street by driver", "", "compare.json has no consensus vendor: nothing to set our forecast against.", ""], 0
    vid, vname = cons[0]["id"], cons[0]["name"]
    periods = list(compare["periods"].get("quarters", [])) + list(compare["periods"].get("years", []))
    cache = {}
    L = ["## 3. Ours vs the Street by driver", "",
         f"From /model-street's compare.json ({compare.get('asof')}): our MOD forecast against {vname}. Gap = ours ÷ "
         "consensus − 1 on levels and per-share lines, ours − consensus in bps on growth and margin lines (R-154: under "
         "about 5% on a level is no variance; over 20% needs the most backup). Ours is the model's cached value; "
         "n/a means the file holds none for that cell.", "",
         "| Line | Unit | Period | Ours | Consensus (low–high) | Gap |", "|---|---|---|---|---|---|"]
    n = 0
    for line in compare.get("lines", []):
        ent = (line.get("vendors") or {}).get(vid) or {}
        if not ent.get("label"):
            continue
        unit = {"level": "mm", "pct": "pct", "per_share": "per_share"}.get(line["unit"], "mm")
        for p in periods:
            c = ent["values"].get(p)
            if not _num(c):
                continue
            col = (line.get("mod") or {}).get("col_of", {}).get(p)
            o = _mod_value(compare.get("model"), cache, col, line["mod"]["row"]) if col else None
            hi, lo = (ent.get("high") or {}).get(p), (ent.get("low") or {}).get(p)
            ct = fmt(c, unit) + (f" ({fmt(lo, unit)}–{fmt(hi, unit)})" if _num(hi) and _num(lo) else "")
            if _num(o) and unit == "pct":
                gap = f"{(o - c) * 1e4:+.0f} bps"
            elif _num(o) and c:
                gap = f"{o / c - 1:+.1%}"
            else:
                gap = "n/a"
            L.append(f"| {line['label']} | {unit} | {p} | {fmt(o, unit) if _num(o) else 'n/a'} | {ct} | {gap} |")
            n += 1
    L.append("")
    return L, n


def build(src, out, compare_path=None, today=None):
    today = today or dt.date.today().isoformat()
    vs, skipped = exports(src)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    rep = {"vendors": [{"id": v["id"], "name": v["name"], "kind": v["kind"], "asof": v.get("asof")} for v in vs],
           "lines": 0, "periods": [], "compare": None, "skipped": skipped}
    if not vs:
        open(out, "w", encoding="utf-8").write(
            f"# Street data: expectations by driver\n\nNo Street data export (xlsx) in `{STREET_DIR}` as of {today}: "
            "the Street's expectations by driver are not available to this run. Consensus EPS and revenue still come "
            "from /model-consensus.\n")
        print(json.dumps(rep))
        return rep
    periods = []
    for v in vs:
        for p in _forward_periods(v, today):
            if p not in periods:
                periods.append(p)
    qs = sorted((p for p in periods if P.is_quarter(p)), key=P.key)[:2]
    ys = sorted((p for p in periods if not P.is_quarter(p)), key=P.key)[:2]
    periods = qs + ys
    rep["periods"] = periods
    L = ["# Street data: expectations by driver", "",
         f"As of {today}. Street data is tier 6, the expectations bar (R-163): a consensus export is the mean of the "
         "broker models the vendor holds (low–high in brackets where the export gives them); a vendor model is one "
         "house's own estimate, anchored to guidance, not the Street. Cite a number from this file as "
         "`[Street data, L<line number>]`. Nothing here is a fact about the business or a reasoned view: a company "
         "claim set against it agrees or differs on expectations, never a closed gap. Percent lines are growth or "
         "margin rates; mm lines are in the export's millions.", ""]
    taken = {}
    n_total = 0
    cons = [v for v in vs if v["kind"] == "consensus"]
    ests = [v for v in vs if v["kind"] != "consensus"]
    for i, v in enumerate(cons, 1):
        lines = select(v)
        tbl, n = _table(v, periods, lines, f"## 1. The Street's consensus by line ({v['name']})")
        L += tbl
        n_total += n
        for k, items in lines.items():
            taken.setdefault(k, []).extend(lab for lab, _ in items)
    for v in ests:
        lines = select(v)
        if cons:
            lines = {k: [(lab, s) for lab, s in items if not covered(lab, k, taken)] for k, items in lines.items()}
        head = f"## 2. One house's estimate ({v['name']})" + (": only the lines the consensus export lacks" if cons else "")
        tbl, n = _table(v, periods, lines, head)
        L += tbl
        n_total += n
    cp = compare_path or os.path.join(src, "_model_work", "model-street", "compare.json")
    if os.path.exists(cp):
        tbl, n = ours_vs_street(json.load(open(cp, encoding="utf-8")))
        L += tbl
        n_total += n
        rep["compare"] = cp
    else:
        L += ["## 3. Ours vs the Street by driver", "",
              "Not available: /model-street has not run on this model (no compare.json). After the forecast, run it "
              "and rerun this step to set our numbers against the Street's.", ""]
    if skipped:
        L += ["Skipped (not a Street data export this step reads): " + ", ".join(skipped), ""]
    open(out, "w", encoding="utf-8").write("\n".join(L))
    rep["lines"] = n_total
    print(json.dumps(rep))
    return rep


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--compare")
    ap.add_argument("--today")
    a = ap.parse_args()
    build(a.src, a.out, a.compare, a.today)


if __name__ == "__main__":
    main()
