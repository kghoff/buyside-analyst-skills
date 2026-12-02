"""Prove a re-segment build (layer.py) changed only what it should, and that the new rows are right.

usage: python3 verify.py --before MODEL.xlsx --after OUT.xlsx --plan <W>/resegment_plan.json --values <W>/kpi_values.json
                         --report <W>/layer_report.json --work <TMP>/v
Prints {"problems": [...], ...}; exit 1 on any problem.

1. Every XML part parses (what Excel refuses, LibreOffice may forgive).
2. LibreOffice recalculates both files; every value on every tab is the same at its shifted position, apart from the
   cells layer.py wrote (model-forecast's xlverify.compare).
3. The tie: in every reported period where every segment_revenue row (and every reconciling row) holds a number, their
   sum equals MOD's Revenue within rounding (half a unit of the printed precision per term, plus one for Revenue).
   Skipped, and said so in "tie", when the plan's revenue_unchanged cites that the change left revenue as it was.
4. Every typed cell in the new rows is an accepted value, blue, with a note; sums black, links green; no error values.
5. MOD's fill convention and readable note boxes (modfill / notebox checks)."""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "model-forecast", "scripts"))
sys.path.insert(0, HERE)
import openpyxl  # noqa: E402
from openpyxl.utils.cell import column_index_from_string, coordinate_from_string  # noqa: E402

from layer import _kpi_period  # noqa: E402

REVENUE = re.compile(r"^(total\s+)?(net\s+)?(revenues?|sales)\b", re.I)
BLUE, BLACK, GREEN = "FF0000FF", "FF000000", "FF008000"
DEFAULT_UNIT = 0.1


def _decimals(raw):
    m = re.search(r"\d(?:[\d,]*)\.(\d+)", str(raw or ""))
    return len(m.group(1)) if m else 0


def unit_of(entry):
    """The printed precision of one accepted value, in the model's units."""
    return 10 ** -_decimals(entry.get("raw")) * float(entry.get("scale", 1) or 1)


def tie(pv):
    """pv: {period: {"terms": [numbers or None], "revenue": number, "tol": number}} -> problems."""
    probs = []
    for p, d in pv.items():
        t = d["terms"]
        if not t or any(not isinstance(x, (int, float)) for x in t) or not isinstance(d.get("revenue"), (int, float)):
            continue
        s = sum(t)
        if abs(s - d["revenue"]) > d["tol"] + 1e-9:
            probs.append(f"tie {p}: the segment rows add to {round(s, 6)}, Revenue is {d['revenue']} "
                         f"(gap {round(s - d['revenue'], 6)}, allowed {round(d['tol'], 6)})")
    return probs


def periods(grid, cols, term_rows, recon_rows, rev_row, units):
    """grid: {(row, col): value}; cols: {period: column index}; units: {period: largest printed unit}."""
    out = {}
    for p, c in cols.items():
        terms = [grid.get((r, c)) for r in list(term_rows) + list(recon_rows)]
        n = len(terms) * (4 if p.startswith("FY") or re.match(r"^\d{4}$", p) else 1)
        out[p] = {"terms": terms, "revenue": grid.get((rev_row, c)), "tol": 0.5 * units.get(p, DEFAULT_UNIT) * (n + 1)}
    return out


def _mod_layout(path):
    """(period label -> column index, row keys -> row) of the MOD tab, via model-forecast's ModMap."""
    from modmap import ModMap
    m = ModMap(path)
    return m, {p: column_index_from_string(m.col(p)) for p in m.order}


def typed(after, plan, values, rep):
    """Problems with the cells layer.py wrote into the new metric rows."""
    m, cols = _mod_layout(after)
    ws = openpyxl.load_workbook(after)["MOD"]
    probs = []
    for x in plan.get("new_metrics") or []:
        r, v = rep["rows"][x["key"]], values.get(x["key"], {})
        for p, c in cols.items():
            k = _kpi_period(p)
            if not k:
                continue
            cell = ws.cell(r, c)
            val, color = cell.value, (cell.font.color.rgb if cell.font and cell.font.color else None)
            if isinstance(val, str) and val.startswith("="):
                want = GREEN if re.fullmatch(r"=\$?[A-Z]+\$?\d+", val) else BLACK     # a link is green, a sum black
                if color != want:
                    probs.append(f"{x['label']} {p}: formula {cell.coordinate} is {color}, should be {want}")
                continue
            if val is None:
                continue
            e = v.get(k)
            if e is None:
                probs.append(f"{x['label']} {p}: {cell.coordinate} = {val} is not an accepted value")
                continue
            if not isinstance(val, (int, float)) or abs(val - e["value"]) > 1e-9 * max(1, abs(e["value"])):
                probs.append(f"{x['label']} {p}: {cell.coordinate} = {val}, accepted value {e['value']}")
            if color != BLUE:
                probs.append(f"{x['label']} {p}: typed {cell.coordinate} is not blue")
            if not cell.comment or "Source:" not in cell.comment.text:
                probs.append(f"{x['label']} {p}: typed {cell.coordinate} has no source note")
    return probs


def check_tie(after_values_path, after, plan, values, rep):
    """(problems, periods checked, why skipped or '')."""
    same = plan.get("revenue_unchanged")
    if same and not any(x.get("segment_revenue") for x in plan.get("new_metrics") or []):
        return [], 0, (f"skipped: the change left revenue reporting as it was ({same.get('file')} line "
                       f"{same.get('line')}); no new segment revenue row to tie")
    m, cols = _mod_layout(after)
    grid = {}
    wb = openpyxl.load_workbook(after_values_path, data_only=True, read_only=True)
    for row in wb["MOD"].iter_rows():
        for c in row:
            if getattr(c, "value", None) is not None:
                grid[(c.row, c.column)] = c.value
    wb.close()                                     # read-only keeps the file open (Windows locks it)
    rev = next((r for k, r in m.keys.items() if k.split(" | ", 1)[0] == "INCOME STATEMENT"
                and REVENUE.match(k.split(" | ", 1)[1])), None)
    if rev is None:
        return ["tie: no Revenue row in INCOME STATEMENT"], 0, ""
    seg = [x for x in plan.get("new_metrics") or [] if x.get("segment_revenue")]
    term_rows = [rep["rows"][x["key"]] for x in seg]
    at, n = rep["insert"][1], rep["insert"][2]
    recon = []
    for rk in plan.get("reconciling") or []:
        r = m.keys.get(rk["key"])
        recon.append(r if r is not None else None)
    if None in recon:
        return [f"tie: a reconciling row is no longer in MOD: {plan.get('reconciling')}"], 0, ""
    hist = {p: c for p, c in cols.items() if _kpi_period(p)}
    units = {}
    for p in hist:
        k = _kpi_period(p)
        us = [unit_of(e) for x in seg for q, e in values.get(x["key"], {}).items()
              if q == k or (k.startswith("FY") and q.endswith(k[3:]) and q.startswith("Q"))]
        units[p] = max(us) if us else DEFAULT_UNIT
    pv = periods(grid, hist, term_rows, recon, rev, units)
    checked = sum(1 for d in pv.values() if all(isinstance(x, (int, float)) for x in d["terms"]) and d["terms"])
    return tie(pv), checked, ""


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for f in ("--before", "--after", "--plan", "--values", "--report", "--work"):
        ap.add_argument(f, required=True)
    a = ap.parse_args()
    import lo
    import modfill
    import notebox
    import xlverify
    plan = json.load(open(a.plan, encoding="utf-8"))
    values = json.load(open(a.values, encoding="utf-8"))
    rep = json.load(open(a.report, encoding="utf-8"))
    out = {"problems": []}
    bad = xlverify.bad_parts(a.after)
    if bad:
        out["problems"] += [f"broken XML: {b}" for b in bad]
        print(json.dumps(out, indent=1))
        sys.exit(1)
    rb = lo.recalc(a.before, os.path.join(a.work, "verify_before"))
    ra = lo.recalc(a.after, os.path.join(a.work, "verify_after"))
    written = {"MOD": {(coordinate_from_string(x)[1], column_index_from_string(coordinate_from_string(x)[0]))
                       for x in rep["written"]}}
    tab, at, n = rep["insert"]
    gb, ga = xlverify._grid(rb), xlverify._grid(ra)
    d = xlverify.compare(gb, ga, [(tab, at, n)], written)
    out["values_compared"] = sum(len(g) for g in gb.values())
    out["problems"] += [f"moved or changed: {t}: {x}" for t, x in d[:25]]
    errs = [f"error value in a new row: MOD {openpyxl.utils.get_column_letter(c)}{r} = {v}"
            for (r, c), v in ga.get("MOD", {}).items()
            if at <= r < at + n and isinstance(v, str) and v.startswith("#")]
    out["problems"] += errs
    probs, checked, skipped = check_tie(ra, a.after, plan, values, rep)
    out["tie_periods_checked"] = checked
    if skipped:
        out["tie"] = skipped
    out["problems"] += probs
    out["problems"] += typed(a.after, plan, values, rep)
    out["problems"] += [f"fill convention: {x}" for x in modfill.summary(modfill.check(a.after))]
    out["problems"] += [f"squashed note box: {x}" for x in notebox.check(a.after)[:12]]
    print(json.dumps(out, indent=1))
    sys.exit(1 if out["problems"] else 0)


if __name__ == "__main__":
    main()
