"""Step 2.4 - the valuation rows that keep stock compensation as a cost (R-110, decision C9).

usage: python3 sbc_cost.py --model <model.xlsx> --out <model_out.xlsx> [--work <work_dir>]

Run after ng_build.py (and before analysis_rows.py). It reads the bridges ng_build wrote, by label (valbasis.py), and
writes, only where a bridge adds stock compensation back (an item or link row labelled SBC / stock-based /
share-based compensation):
  - "Adjusted EBITDA (SBC as a cost)" = Adjusted EBITDA - the EBITDA bridge's SBC item(s), under Adjusted EBITDA;
  - "Non-GAAP EPS (SBC as a cost)" = (non-GAAP net income for diluted EPS - the net income bridge's SBC item(s)
    x (1 - tax rate)) / non-GAAP diluted shares, under Non-GAAP EPS, Diluted. The tax rate is the bridge's own
    (non-GAAP tax / non-GAAP pre-tax income) when MOD has both rows, else the period's GAAP effective rate, held
    between 0% and 100%; every cell's note says which (an approximation the user can see).
A bridge with no SBC item gets no row: its non-GAAP figure already keeps SBC as a cost, and valuation uses it.
Every period column gets the formula: actual columns where the bridge is filled, and forecast (E) columns guarded by
IF(ISNUMBER(...)), so they follow the forecast's SBC once /model-forecast fills the bridge.
Rerun-safe: existing rows are rewritten in place; a row whose bridge no longer adds SBC back is removed.
check(ws) is what ng_verify.py runs on these rows."""
import argparse
import json
import os
import re
from copy import copy

import openpyxl
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter as L

import valbasis as vb
from xlmodel import (mod_sheet, PeriodMap, Evaluator, find_row, insert_rows, delete_rows, note, norm, BLACK)

ANALYSIS = {"% margin", "bps yoy", "% yoy", "incremental margin", "% of sales", "% 2 year", "% qoq"}
EPS_FMT = '"$"#,##0.00_);\\("$"#,##0.00\\)'
NG_PRETAX = re.compile(r"^non-gaap (pre-?tax income|income before (provision for )?(income )?tax(es)?)$")
NG_TAX = re.compile(r"^non-gaap (provision for )?(income )?tax(es)?( expense| provision)?$")
IS = "INCOME STATEMENT"
NI_EPS = re.compile(r"^(non-gaap|adjusted) net income for diluted eps$")
SHARES = re.compile(r"^(non-gaap|adjusted) (diluted )?shares")


def _row_after(ws, base):
    """The row just below `base` and its analysis rows (% margin, % yoy...)."""
    r = base + 1
    while norm(ws.cell(r, 2).value) in ANALYSIS:
        r += 1
    return r


def _sum(c, rows):
    return "+".join(f"{L(c)}{r}" for r in rows)


def tax_rate(ws, ev, pm):
    """(formula(col) -> rate text, value(col) -> rate, description), or (None, None, why not). The bridge's own
    non-GAAP rate when MOD has a non-GAAP pre-tax income row and a non-GAAP tax row, else the GAAP effective rate (sign
    read from the history: the house template stores taxes negative). Held between 0% and 100%; 0 on an error."""
    sec = vb.section(vb.lines(ws))
    pt, tx = vb.find(sec, NG_PRETAX), vb.find(sec, NG_TAX)
    num = lambda r, c: ev.v(ws.cell(r, c).coordinate)                     # noqa: E731

    def clamp(f):
        try:
            return max(0.0, min(1.0, f()))
        except Exception:
            return 0.0
    if pt and tx:
        return (lambda c: f"IFERROR(MAX(0,MIN(1,ABS({L(c)}{tx[0]})/{L(c)}{pt[0]})),0)",
                lambda c: clamp(lambda: abs(num(tx[0], c)) / num(pt[0], c)),
                f"the bridge's own non-GAAP tax rate (|row {tx[0]}| / row {pt[0]})")
    p = find_row(ws, r"^(\(.\) )?(pre-?tax income|income before (provision for )?(income )?tax)", IS)
    t = find_row(ws, r"^(\(.\) )?(provision for )?income tax", IS)
    ni = find_row(ws, r"^net income", IS)
    if not (p and t):
        return None, None, "MOD's income statement has no pre-tax income and income tax rows to take a tax rate from"
    sign = -1                                                               # house template: taxes negative
    for c in sorted(pm.per):
        vals = [num(r, c) for r in (p, t, ni or p)]
        if ni and all(isinstance(v, (int, float)) for v in vals):
            sign = -1 if abs(vals[0] + vals[1] - vals[2]) <= abs(vals[0] - vals[1] - vals[2]) else 1
            break
    s = "-" if sign < 0 else ""
    return (lambda c: f"IFERROR(MAX(0,MIN(1,{s}{L(c)}{t}/{L(c)}{p})),0)",
            lambda c: clamp(lambda: sign * num(t, c) / num(p, c)),
            f"the period's GAAP effective tax rate ({s}row {t} / row {p}; MOD has no non-GAAP tax rate)")


def _write_row(ws, at, src, label, units):
    """Fill row `at` (already blank or inserted) like row `src`, with a black label."""
    for c in range(1, ws.max_column + 1):
        ws.cell(at, c)._style = copy(ws.cell(src, c)._style)
        ws.cell(at, c).value = None
    ws.cell(at, 2).value = label
    ws.cell(at, 3).value = units


def _place(ws, existing, base, label, units, log):
    """Row for the output: the existing one (cleared) or a new one under base's analysis rows."""
    if existing:
        r = existing[0]
        log.append(f"'{label}' rewritten in place (row {r}).")
    else:
        r = _row_after(ws, base)
        insert_rows(ws, r, 1)
        log.append(f"'{label}' added at row {r}.")
    _write_row(ws, r, base, label, units)
    return r


def _remove(ws, existing, why, log):
    try:
        delete_rows(ws, existing[0], 1)
    except ValueError as e:
        raise SystemExit(f"'{existing[1]}' (row {existing[0]}) should go ({why}) but another cell links to it: {e}. "
                         "Point that link at the row valuation should use, then rerun.")
    log.append(f"Removed '{existing[1]}': {why}.")


def _cell(ws, r, c, f, txt, fmt=None):
    x = ws.cell(r, c)
    x.value = "=" + f
    f0 = x.font
    x.font = Font(name=f0.name, sz=f0.sz, b=f0.b, i=f0.i, color=BLACK)
    if fmt:
        x.number_format = fmt
    note(x, txt)


def _eps_parts(ws, pm):
    """(non-GAAP EPS row, NI-for-EPS row, shares row, [SBC rows], rate formula fn, rate value fn, rate text), or a
    string saying why the EPS row can't be built."""
    m = vb.read(vb.lines(ws)); sec = vb.section(vb.lines(ws))
    nrow = (vb.find(sec, NI_EPS) or (m["ni"]["end"],))[0]
    sh = vb.find(sec, SHARES)
    rate, rate_val, rate_txt = tax_rate(ws, Evaluator(ws), pm)
    if rate is None:
        return rate_txt
    if not sh:
        return "MOD's non-GAAP section has no non-GAAP diluted shares row"
    return m["eps_ng"][0], nrow, sh[0], m["ni"]["sbc"], rate, rate_val, rate_txt


def build(ws):
    pm = PeriodMap(ws)
    log = []
    # ---------------- EBITDA
    m = vb.read(vb.lines(ws))
    eb = m["ebitda"]
    if eb and eb["sbc"]:
        base, sbc = eb["end"], eb["sbc"]
        units = ws.cell(base, 3).value
        r = _place(ws, m["ebitda_sbc"], base, vb.EBITDA_SBC_LABEL, units, log)
        m = vb.read(vb.lines(ws)); base, sbc = m["ebitda"]["end"], m["ebitda"]["sbc"]
        n = 0
        for c in sorted(pm.per):
            body = f"{L(c)}{base}-({_sum(c, sbc)})"
            what = (f"Adjusted EBITDA (row {base}) - the bridge's stock-compensation add-back (row "
                    f"{', '.join(map(str, sbc))}): EBITDA with SBC kept as a cost (R-110), the EBITDA valuation uses.")
            if ws.cell(base, c).value not in (None, ""):
                _cell(ws, r, c, body, what + (" Follows the forecast's SBC." if c in pm.estimate else "")); n += 1
            elif c in pm.estimate:
                _cell(ws, r, c, f'IF(ISNUMBER({L(c)}{base}),{body},"")',
                      what + " Blank until /model-forecast fills Adjusted EBITDA; then it follows the forecast's SBC.")
                n += 1
        note(ws.cell(r, 2), "Adjusted EBITDA with the stock compensation the company adds back taken back out "
                            "(R-110: SBC is a real cost). Valuation's EV/EBITDA reads this row.")
        log.append(f"Adjusted EBITDA adds SBC back (rows {', '.join(map(str, sbc))}): '{vb.EBITDA_SBC_LABEL}' "
                   f"written in {n} columns.")
    elif m["ebitda_sbc"]:
        _remove(ws, m["ebitda_sbc"], "the Adjusted EBITDA bridge no longer adds SBC back", log)
    elif eb:
        log.append("Adjusted EBITDA's bridge adds no SBC back: it already keeps SBC as a cost, so no extra row.")
    # ---------------- EPS
    m = vb.read(vb.lines(ws))
    ni = m["ni"]
    if ni and ni["sbc"] and m["eps_ng"]:
        parts = _eps_parts(ws, pm)
        if isinstance(parts, str):
            log.append(f"WARNING: the net income bridge adds SBC back but '{vb.EPS_SBC_LABEL}' was not written: "
                       f"{parts}. Valuation falls back to non-GAAP EPS (SBC added back) with a warning.")
        else:
            r = _place(ws, m["eps_sbc"], m["eps_ng"][0], vb.EPS_SBC_LABEL, "$", log)
            base, nrow, sh, sbc, rate, rate_val, rate_txt = _eps_parts(ws, pm)
            n = 0
            for c in sorted(pm.per):
                body = f"({L(c)}{nrow}-({_sum(c, sbc)})*(1-{rate(c)}))/{L(c)}{sh}"
                what = (f"(Non-GAAP net income for diluted EPS, row {nrow} - the net income bridge's SBC add-back, "
                        f"row {', '.join(map(str, sbc))}, x (1 - tax rate)) / non-GAAP diluted shares, row "
                        f"{sh}. Tax rate: {rate_txt}, held between 0% and 100%; an approximation. "
                        "Non-GAAP EPS with SBC kept as a cost (R-110), the EPS valuation uses.")
                if ws.cell(base, c).value not in (None, ""):
                    _cell(ws, r, c, body, what + f" This period's rate: {rate_val(c):.1%}."
                          + (" Follows the forecast's SBC." if c in pm.estimate else ""), EPS_FMT)
                    n += 1
                elif c in pm.estimate:
                    _cell(ws, r, c, f'IF(ISNUMBER({L(c)}{base}),{body},"")',
                          what + " Blank until /model-forecast fills non-GAAP EPS; then it follows the forecast's SBC.",
                          EPS_FMT)
                    n += 1
            note(ws.cell(r, 2), "Non-GAAP EPS with the stock compensation the company adds back taken back out, after "
                                "tax (R-110: SBC is a real cost). Valuation's P/E reads this row.")
            log.append(f"Non-GAAP net income adds SBC back (rows {', '.join(map(str, sbc))}): "
                       f"'{vb.EPS_SBC_LABEL}' written in {n} columns; tax rate: {rate_txt}.")
    elif m["eps_sbc"]:
        _remove(ws, m["eps_sbc"], "the non-GAAP net income bridge no longer adds SBC back", log)
    elif ni:
        log.append("Non-GAAP net income's bridge adds no SBC back: non-GAAP EPS already keeps SBC as a cost, so no "
                   "extra row.")
    return log


def check(ws):
    """(checks, fails): ng_verify's test of these rows. A row must exist exactly when its bridge adds SBC back, and
    every value must equal the definition recomputed from its parts (independently of the cell's formula)."""
    pm, ev = PeriodMap(ws), Evaluator(ws)
    m = vb.read(vb.lines(ws))
    fails, n = [], 0
    for key, row_key, label in (("ebitda", "ebitda_sbc", vb.EBITDA_SBC_LABEL), ("ni", "eps_sbc", vb.EPS_SBC_LABEL)):
        b = m[key]
        need = bool(b and b["sbc"] and (key == "ebitda" or m["eps_ng"]))
        if need and not m[row_key]:
            fails.append(f"'{label}' missing: the {'Adjusted EBITDA' if key == 'ebitda' else 'net income'} bridge adds "
                         "SBC back. Run sbc_cost.py.")
        if m[row_key] and not need:
            fails.append(f"'{label}' (row {m[row_key][0]}) present but its bridge adds no SBC back.")
    num = lambda r, c: ev.v(ws.cell(r, c).coordinate)                     # noqa: E731
    if m["ebitda_sbc"] and m["ebitda"]:
        r, base, sbc = m["ebitda_sbc"][0], m["ebitda"]["end"], m["ebitda"]["sbc"]
        for c in sorted(pm.per):
            if c in pm.estimate or not isinstance(num(base, c), (int, float)):
                continue
            n += 1
            want = num(base, c) - sum(num(s, c) or 0 for s in sbc)
            got = num(r, c)
            if not isinstance(got, (int, float)) or abs(got - want) > 1e-6:
                fails.append(f"{label_of(ws, r)} {pm.key(c)}: {got} vs Adjusted EBITDA - SBC = {want}")
    if m["eps_sbc"] and m["ni"] and m["eps_ng"]:
        parts = _eps_parts(ws, pm)
        if isinstance(parts, str):
            fails.append(f"'{vb.EPS_SBC_LABEL}': {parts}")
            return n, fails
        base, nrow, sh, sbc, _, rate_val, _ = parts
        r = m["eps_sbc"][0]
        for c in sorted(pm.per):
            if c in pm.estimate or not isinstance(num(base, c), (int, float)):
                continue
            n += 1
            t, s, shares = rate_val(c), sum(num(x, c) or 0 for x in sbc), num(sh, c)
            want = (num(nrow, c) - s * (1 - t)) / shares if isinstance(shares, (int, float)) and shares else None
            got = num(r, c)
            if want is None or not isinstance(got, (int, float)) or abs(got - want) > 1e-6:
                fails.append(f"{label_of(ws, r)} {pm.key(c)}: {got} vs (NI - SBC x (1 - {t:.3f})) / shares = {want}")
    return n, fails


def label_of(ws, r):
    return str(ws.cell(r, 2).value)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True); ap.add_argument("--out", required=True); ap.add_argument("--work")
    a = ap.parse_args()
    wb = openpyxl.load_workbook(a.model); ws = mod_sheet(wb)
    if not vb.section(vb.lines(ws)):
        print(json.dumps({"log": ["MOD has no NON-GAAP METRICS section: nothing to do."]}))
        return
    log = build(ws)
    wb.calculation.fullCalcOnLoad = True
    import safe_save; safe_save.safe_save(wb, a.model, a.out)   # never openpyxl's save: it drops the user's text boxes / shapes
    import modfill; modfill.fix(a.out, a.out)   # the user's MOD fill convention (quarters plain, years grey), every save
    import notebox; notebox.fix(a.out, a.out)   # note boxes open readable, every save
    if a.work:
        json.dump({"log": log}, open(os.path.join(a.work, "sbc_cost_log.json"), "w"), indent=1)
    print(json.dumps({"log": log}, indent=1))


if __name__ == "__main__":
    main()
