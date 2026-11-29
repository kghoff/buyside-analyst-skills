"""Give every annual-only estimate year at the right edge of MOD (2027E | spacer | 2028E ..., never 2050E) its four
quarters: each becomes a standard year block Q1 yyE | Q2 yyE | Q3 yyE | Q4 yyE | YYYYE | spacer, laid out exactly like
the last year that has quarters (the template block). /model-forecast only forecasts years with quarter columns.

usage: python3 add_quarters.py --model IN.xlsx --out OUT.xlsx [--work DIR]
exit 0: OUT written (or "nothing to do": every estimate year already has quarters, OUT is a plain copy of IN)
exit 1: a check failed (nothing written)       exit 3: stopped before any change (nothing written; the cells are named)

The region rebuilt is MOD from the first annual-only year's column to the last column. Each new cell is the template
cell's formula moved right 6 columns per year (every block is 6 wide, so prior quarter, same quarter last year and FY
references land right), with the template cell's style. Typed numbers are copied only from the template's estimate
columns (labels ending in E: Q4 26E, 2026E), never from its actual quarters; a number typed in the estimate quarter
(Q4 26E's 91 days in period) goes into all four new quarters, so the year (the template's SUM) adds up. Column widths, outline levels and hidden
flags follow the template columns. Then modfill fix. Conditional formats on MOD are carried along where the intent is plain: model-ratios' growth shading (R-143,
recognised by RATIOS_MARK in its formula; its areas in the template block are repeated in every new block) and a
whole-row band (from the template block's Q1 or earlier to its Q4 / FY / spacer, or to MOD's right edge) stretched to
the new last column. Stops (exit 3) when anything else outside the region refers into it
(MOD or any tab, defined names, charts, other conditional formats, data validations), or the region holds a typed number in a
row the template's estimate columns don't type, a note or a merged cell: the rebuild would discard user data.
Checks before writing (exit 1): LibreOffice recalculation of before and after, every cell outside the region keeps its
value, formula, style and note on every tab; no #REF! / #NAME? in the region the template block doesn't also have
(other errors, e.g. EPS on a quarter the forecast hasn't filled yet, are listed in errors_until_forecast); modmap
lists the new quarters and years; modfill check passes; every other part of the file is byte for byte the same.
Saved through safe_save (never openpyxl's own save)."""
import argparse
import copy
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import openpyxl  # noqa: E402
from openpyxl.formula.tokenizer import Token, Tokenizer  # noqa: E402
from openpyxl.formula.translate import Translator  # noqa: E402
from openpyxl.utils import get_column_letter as L  # noqa: E402
from openpyxl.worksheet.dimensions import ColumnDimension  # noqa: E402
from openpyxl.worksheet.formula import ArrayFormula  # noqa: E402

import lo  # noqa: E402
import modfill  # noqa: E402
import safe_save  # noqa: E402
import xlverify  # noqa: E402
from modmap import ModMap  # noqa: E402
from xlsx import Package, colnum, unesc  # noqa: E402

TAB = "MOD"
HDR = 2
WIDTH = 6
Q = re.compile(r"Q([1-4]) (\d\d)E?$")
FY = re.compile(r"(\d{4})E?$")
ERRORS = {"#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A", "#NUM!", "#NULL!"}
MAXCOL = 16384
# the parts safe_save rewrites: MOD's cells, new styles, workbook.xml (recalculate on open) and the dropped calcChain
REWRITTEN = {"xl/styles.xml", "xl/workbook.xml", "xl/calcChain.xml", "xl/_rels/workbook.xml.rels", "[Content_Types].xml"}


# model-ratios' growth-shading rules carry this in their formula (its cf.MARK; a shared contract, don't change one
# without the other). Their formulas name no row or column (INDEX($1:$1048576, ROW(), COLUMN() - k)).
RATIOS_MARK = 'N("model-ratios growth shading")=0'
CF_BLOCK = re.compile(r'<conditionalFormatting\b[^>]*?\bsqref="([^"]+)"[^>]*>(.*?)</conditionalFormatting>', re.S)


class Stop(Exception):
    pass


def _label(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def _formula(v):
    return isinstance(v, ArrayFormula) or (isinstance(v, str) and v.startswith("=") and len(v) > 1)


# ---------------------------------------------------------------- layout
def layout(ws):
    """The template block and the region, or None when every estimate year already has quarters."""
    hdr = {c: _label(ws.cell(HDR, c).value) for c in range(4, ws.max_column + 1)}
    hdr = {c: v for c, v in hdr.items() if v}
    qyy = {Q.match(v).group(2) for v in hdr.values() if Q.match(v)}
    annual = [c for c, v in sorted(hdr.items()) if re.fullmatch(r"\d{4}E", v) and v != "2050E" and v[2:4] not in qyy]
    if not annual:
        return None
    years = [c for c, v in sorted(hdr.items()) if FY.match(v) and v[2:4] in qyy and c < annual[0]]
    if not years:
        raise Stop("MOD row 2 has no year with quarter columns to copy from")
    fy = years[-1]
    want = [f"Q{n} {hdr[fy][2:4]}" for n in range(1, 5)]
    got = [hdr.get(fy - 4 + j, "") for j in range(4)]
    if [g.rstrip("E") for g in got] != want or hdr.get(fy + 1):
        raise Stop(f"the last year with quarters ({hdr[fy]}, MOD!{L(fy)}2) isn't laid out Q1 | Q2 | Q3 | Q4 | year | "
                   f"spacer (found {got}); add_quarters only copies the house layout")
    start = annual[0]
    if start != fy + 2:
        raise Stop(f"the first year without quarters ({hdr[start]}, MOD!{L(start)}2) doesn't sit right after "
                   f"{hdr[fy]}'s spacer column (MOD!{L(fy + 1)})")
    y0 = int(hdr[fy][:4])
    region = [(c, v) for c, v in sorted(hdr.items()) if c >= start]
    new_years = []
    for c, v in region:
        if c not in annual or int(v[:4]) != y0 + len(new_years) + 1:
            raise Stop(f"MOD!{L(c)}2 '{v}' sits among the years without quarters; add_quarters only rebuilds a run of "
                       f"consecutive annual-only years at the right edge (expected {y0 + len(new_years) + 1}E)")
        new_years.append(v)
    tq1 = fy - 4
    est = [hdr.get(tq1 + j, "").endswith("E") for j in range(WIDTH)]     # estimate columns of the template block
    return {"tq1": tq1, "start": start, "last": ws.max_column, "years": new_years, "est": est,
            "template": [hdr.get(tq1 + j, "") for j in range(WIDTH)]}


# ---------------------------------------------------------------- what refers into the region
def _span(ref):
    """(first col, last col) a reference covers, or None when it isn't a cell / column / row reference."""
    cols = []
    for p in ref.replace("$", "").split(":"):
        m = re.fullmatch(r"([A-Z]{1,3})(\d+)?", p)
        if m:
            cols.append(colnum(m.group(1)))
        elif re.fullmatch(r"\d+", p):
            cols += [1, MAXCOL]                              # a whole row
        else:
            return None
    return (min(cols), max(cols)) if cols else None


def _sheet(prefix):
    s = prefix.split("]")[-1]                                # an external workbook ([1]Sheet) never matches
    s = s[1:-1].replace("''", "'") if s.startswith("'") and s.endswith("'") else s
    return s if "]" not in prefix else None


def refs_into(formula, local, start):
    """The references in `formula` (written on tab `local`; None = must name its tab) to MOD at or right of `start`."""
    out = []
    try:
        tok = Tokenizer(formula if formula.startswith("=") else "=" + formula)
    except Exception:
        return [formula]                                     # can't read it: treat it as a reference (fail loud)
    for t in tok.items:
        if t.type != Token.OPERAND or t.subtype != Token.RANGE:
            continue
        v = t.value
        if "!" in v:
            sheet, ref = _sheet(v[:v.rindex("!")]), v[v.rindex("!") + 1:]
        else:
            sheet, ref = local, v
        if sheet != TAB:
            continue
        sp = _span(ref)
        if sp and sp[1] >= start:
            out.append(v)
    return out


def _sqref_hits(sqref, start):
    return [s for s in sqref.split() if (_span(s) or (0, 0))[1] >= start]


def _set_end(area, col):
    return re.sub(r"(:\$?)([A-Z]{1,3})(?=\$?\d*$)", lambda m: m.group(1) + L(col), area)


def cf_extend(xml, lay):
    """MOD's sheet XML with its conditional formats carried into the new year blocks, and the formats it can't carry
    (-> (xml, problems)). Ours: model-ratios' shading, each area inside the template block repeated 6 columns on per
    new year. A band: one area from the template's Q1 or earlier to its Q4 / FY / spacer, or to the right edge
    (lay["last"]), stretched to the same column of the last new block. Anything else reaching the region: a problem."""
    tq1, start, n = lay["tq1"], lay["start"], len(lay["years"])
    edge_year = start + 2 * (n - 1)                            # the last annual-only year's column (then a spacer)
    bad = []

    def block(m):
        ours = RATIOS_MARK in unesc(m.group(2))
        out = []
        for a in m.group(1).split():
            sp = _span(a) or (0, MAXCOL)
            if ours and sp[1] < start:
                out.append(a)
                if sp[0] >= tq1:
                    out += [_shift(a, WIDTH * k) for k in range(1, n + 1)]
            elif not ours and sp[0] <= tq1 and tq1 + 3 <= sp[1] < start:
                out.append(_set_end(a, sp[1] + WIDTH * n))
            elif not ours and sp[0] <= tq1 and sp[1] == lay["last"] and sp[1] in (edge_year, edge_year + 1):
                out.append(_set_end(a, start + WIDTH * n - (2 if sp[1] == edge_year else 1)))
            elif sp[1] >= start:
                bad.append(f"a conditional format on MOD covers {a}")
                out.append(a)
            else:
                out.append(a)
        return m.group(0).replace(f'sqref="{m.group(1)}"', f'sqref="{" ".join(out)}"', 1)
    return CF_BLOCK.sub(block, xml), bad


def blockers(path, ws, lay):
    """Every reason the region can't be rebuilt without losing something: references into it from outside, typed
    numbers the template doesn't type, notes, merged cells."""
    start, bad = lay["start"], []
    pkg = Package(path)
    for name, _, _, part in pkg.sheets():
        xml = safe_save.unshare_all(pkg.text(part))
        for m in safe_save.C_ELEM.finditer(xml):
            f = re.search(r"<f\b[^>]*>(.*?)</f>", m.group(0), re.S)
            if not f or (name == TAB and colnum(m.group(1)) >= start):
                continue
            hit = refs_into(unesc(f.group(1)), name, start)
            if hit:
                bad.append(f"{name}!{m.group(1)}{m.group(2)} refers to {', '.join(hit)}")
        for f in re.findall(r"<(?:formula[12]?|xm:f)>(.*?)</(?:formula[12]?|xm:f)>", xml, re.S):
            if RATIOS_MARK in unesc(f):
                continue                                     # names no cell: reads its own row (see RATIOS_MARK)
            hit = refs_into(unesc(f), name, start)
            if hit:
                bad.append(f"a conditional format or data validation on {name} refers to {', '.join(hit)}")
        if name == TAB:
            for s in re.findall(r'<dataValidation\b[^>]*\bsqref="([^"]+)"', xml) + \
                    re.findall(r"<xm:sqref>(.*?)</xm:sqref>", xml):
                hit = _sqref_hits(s, start)
                if hit:
                    bad.append(f"a conditional format or data validation on MOD covers {', '.join(hit)}")
            bad += cf_extend(xml, lay)[1]
    for p in sorted(x for x in pkg.parts if x.startswith("xl/charts/") and x.endswith(".xml")):
        for f in re.findall(r"<(?:c:)?f>(.*?)</(?:c:)?f>", pkg.text(p), re.S):
            hit = refs_into(unesc(f), None, start)
            if hit:
                bad.append(f"chart {p} plots {', '.join(hit)}")
    for nm, f in re.findall(r'<definedName\b[^>]*name="([^"]+)"[^>]*>(.*?)</definedName>', pkg.text("xl/workbook.xml"), re.S):
        hit = refs_into(unesc(f), None, start)
        if hit:
            bad.append(f"defined name {nm} refers to {', '.join(hit)}")
    typed_rows = {r for (r, c), cell in ws._cells.items() if lay["tq1"] <= c < lay["tq1"] + WIDTH and lay["est"][c - lay["tq1"]]
                  and cell.value is not None and not _formula(cell.value)}
    for (r, c), cell in sorted(ws._cells.items()):
        if c < start:
            continue
        if cell.value is not None and not _formula(cell.value) and r != HDR and r not in typed_rows:
            bad.append(f"MOD!{cell.coordinate} holds a typed {cell.value!r} (the template's estimate columns type nothing in row {r})")
        if cell.comment:
            bad.append(f"MOD!{cell.coordinate} has a note")
    for mr in ws.merged_cells.ranges:
        if mr.max_col >= start:
            bad.append(f"MOD!{mr.coord} is merged")
    return bad


# ---------------------------------------------------------------- the build
def _shift(ref, n):
    return re.sub(r"(\$?)([A-Z]{1,3})(?=\$?\d)", lambda m: m.group(1) + L(colnum(m.group(2)) + n), ref)


def _moved(v, origin, dest, n):
    if isinstance(v, ArrayFormula):
        return ArrayFormula(_shift(v.ref, n), Translator(v.text, origin=origin).translate_formula(dest))
    return Translator(v, origin=origin).translate_formula(dest)


def build(model, out):
    """Write OUT (no checks). Returns the report; raises Stop. Nothing is written when there is nothing to do."""
    wb = openpyxl.load_workbook(model)
    ws = wb[TAB]
    lay = layout(ws)
    if lay is None:
        return {"status": "nothing to do"}
    bad = blockers(model, ws, lay)
    if bad:
        raise Stop("; ".join(bad[:25]) + (f"; ... and {len(bad) - 25} more" if len(bad) > 25 else ""))
    tq1, start, est = lay["tq1"], lay["start"], lay["est"]
    replaced = {}
    n_formulas = 0
    for (r, c) in sorted(k for k in ws._cells if k[1] >= start):
        v = ws._cells[(r, c)].value
        if r != HDR and v is not None:
            if _formula(v):
                n_formulas += 1
            else:
                replaced.setdefault(r, []).append(f"{L(c)}{r}={v!r}")
        del ws._cells[(r, c)]
    template = {k: cell for k, cell in ws._cells.items() if tq1 <= k[1] < tq1 + WIDTH}
    # a number typed in the estimate quarter (Q4 26E: 91 days in period) holds for every new quarter, or the year's SUM
    # comes out a quarter's worth (SFM row 216: 91 days a year, DSO / DIO / DPO 4x off)
    q4 = {r: c for (r, t), c in template.items() if t == tq1 + 3 and est[3] and r != HDR
          and c.value is not None and not _formula(c.value)}
    for k, fy in enumerate(lay["years"], start=1):
        yy = fy[2:4]
        for (r, t), tc in sorted(template.items()):
            j, n = t - tq1, t + WIDTH * k
            v = tc.value
            if r == HDR:
                v = f"Q{j + 1} {yy}E" if j < 4 else fy if j == 4 else v
            elif _formula(v):
                v = _moved(v, tc.coordinate, f"{L(n)}{r}", WIDTH * k)
            elif not est[j]:
                v = None                                       # an actual's typed number: never copied
            nc = ws.cell(r, n)
            nc.value = v
            if tc.has_style:
                nc._style = copy.copy(tc._style)
        for r, tc in q4.items():
            for j in range(4):
                nc = ws.cell(r, tq1 + j + WIDTH * k)
                nc.value = tc.value
                if (r, tq1 + j) not in template and tc.has_style:
                    nc._style = copy.copy(tc._style)
    dims = {}                                                  # every column from the template on, one entry each
    for key, d in list(ws.column_dimensions.items()):
        lo_, hi = (d.min, d.max) if d.min and d.max else (colnum(key), colnum(key))
        if hi < tq1:
            continue
        del ws.column_dimensions[key]
        for c in range(lo_, hi + 1):
            dims[c] = d
    for c, d in dims.items():
        if c < start:
            nd = copy.copy(d)
            nd.index, nd.min, nd.max = L(c), c, c
            ws.column_dimensions[L(c)] = nd
    for k in range(1, len(lay["years"]) + 1):
        for j in range(WIDTH):
            d = dims.get(tq1 + j)
            if d is not None:
                n = tq1 + j + WIDTH * k
                ws.column_dimensions[L(n)] = ColumnDimension(ws, index=L(n), width=d.width, hidden=d.hidden,
                                                             outlineLevel=d.outlineLevel, collapsed=d.collapsed)
    safe_save.safe_save(wb, model, out)
    pkg = Package(out)                                         # conditional formats: raw XML, MOD's part only
    part = {x[0]: x[3] for x in pkg.sheets()}[TAB]
    xml = cf_extend(pkg.text(part), lay)[0]
    if xml != pkg.text(part):
        pkg.put(part, xml)
        pkg.save(out + ".cf.tmp")
        os.replace(out + ".cf.tmp", out)
    modfill.fix(out, out)
    first, last = start, start + WIDTH * len(lay["years"]) - 1
    return {"status": "built", "years": lay["years"], "template": lay["template"], "columns": f"{L(first)}:{L(last)}",
            "start": start, "tq1": tq1, "old_formulas_replaced": n_formulas,
            "region_constants_replaced": [{"row": r, "label": _label(ws.cell(r, 2).value), "cells": v}
                                          for r, v in sorted(replaced.items())]}


# ---------------------------------------------------------------- the checks
def _same(a, b):
    return xlverify._same(a, b)


def outside_changes(before, after, start):
    """Cells outside the region whose value differs ({tab: {(row, col): value}} grids)."""
    bad = []
    for tab in set(before) | set(after):
        b, a = before.get(tab, {}), after.get(tab, {})
        for rc in set(b) | set(a):
            if tab == TAB and rc[1] >= start:
                continue
            if not _same(b.get(rc), a.get(rc)):
                bad.append(f"{tab}!{L(rc[1])}{rc[0]}: {b.get(rc)!r} became {a.get(rc)!r}")
    return sorted(bad)


def region_errors(g, start, tq1):
    """Error values in the new columns that the template block's cell doesn't have. #REF! / #NAME? mean a formula was
    copied wrong: problems. Any other (#DIV/0! ...) comes from an actual quarter's formula reading an input the forecast
    hasn't filled yet (EPS = net income / shares on an empty quarter): listed by row for the user, not a problem
    (check.py notes errors that were there before the forecast). Returns (problems, {row: [cells]})."""
    problems, pending = [], {}
    for (r, c), v in sorted(g.items()):
        if c >= start and isinstance(v, str) and v in ERRORS:
            t = tq1 + (c - start) % WIDTH
            if g.get((r, t)) in ERRORS:
                continue
            if v in ("#REF!", "#NAME?"):
                problems.append(f"MOD!{L(c)}{r} is {v} (the template cell {L(t)}{r} isn't)")
            else:
                pending.setdefault(r, []).append(f"{L(c)}{r}")
    return problems, pending


def _cells(path):
    wb = openpyxl.load_workbook(path)
    return {ws.title: ({(c.row, c.column): (safe_save._val(c.value), safe_save.style_key(c), c.comment.text if c.comment else None)
                        for row in ws.iter_rows() for c in row if c.value is not None or c.has_style or c.comment},
                       safe_save._col_dims(ws)) for ws in wb.worksheets}


def verify(model, out, rep, work):
    problems = []
    if xlverify.bad_parts(out):
        problems += [f"broken XML: {x}" for x in xlverify.bad_parts(out)]
    start, tq1 = rep["start"], rep["tq1"]
    a, b = zipfile.ZipFile(model), zipfile.ZipFile(out)
    mod_part = {s[0]: s[3] for s in Package(model).sheets()}[TAB]
    for n in a.namelist():
        if n not in REWRITTEN and n != mod_part and (n not in b.namelist() or a.read(n) != b.read(n)):
            problems.append(f"file part {n} changed")
    cb, ca = _cells(model), _cells(out)
    for tab, (cells, cols) in cb.items():
        cells2, cols2 = ca.get(tab, ({}, {}))
        for rc in set(cells) | set(cells2):
            if tab == TAB and rc[1] >= start:
                continue
            if cells.get(rc) != cells2.get(rc):
                problems.append(f"{tab}!{L(rc[1])}{rc[0]}: formula, style or note changed")
        for c in set(cols) | set(cols2):
            if (tab != TAB or c < start) and cols.get(c) != cols2.get(c):
                problems.append(f"{tab} column {L(c)}: width / outline / hidden changed")
    gb = xlverify._grid(lo.recalc(model, os.path.join(work, "aq_before")))
    ga = xlverify._grid(lo.recalc(out, os.path.join(work, "aq_after")))
    problems += [f"value moved: {x}" for x in outside_changes(gb, ga, start)]
    broken, rep["errors_until_forecast"] = region_errors(ga.get(TAB, {}), start, tq1)
    problems += broken
    m = ModMap(out)
    for fy in rep["years"]:
        qs = [f"Q{n} {fy[2:4]}E" for n in range(1, 5)]
        if not set(qs) <= set(m.forecast_quarters()) or fy not in m.forecast_years():
            problems.append(f"modmap doesn't list {fy} and its quarters as forecast periods")
    problems += [f"fill convention: {x}" for x in modfill.summary(modfill.check(out))]
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--work")
    a = ap.parse_args()
    work = a.work or tempfile.mkdtemp(prefix="add_quarters_")
    os.makedirs(work, exist_ok=True)
    tmp = os.path.join(work, "add_quarters.tmp.xlsx")
    try:
        try:
            rep = build(a.model, tmp)
        except Stop as e:
            print(json.dumps({"status": "stopped", "problems": [str(e)]}, indent=1))
            sys.exit(3)
        if rep["status"] == "nothing to do":
            shutil.copyfile(a.model, a.out)
            print(json.dumps({"status": "nothing to do", "note": "every estimate year already has quarters"}, indent=1))
            return
        problems = verify(a.model, tmp, rep, work)
        rep["problems"] = problems[:30]
        rep["n_problems"] = len(problems)
        if problems:
            rep["status"] = "check failed"
            print(json.dumps(rep, indent=1))
            sys.exit(1)
        os.replace(tmp, a.out)
        rep["status"] = "written"
        print(json.dumps(rep, indent=1))
    finally:                                                  # never keep a copy of the model in the work folder
        for p in (tmp, os.path.join(work, "aq_before"), os.path.join(work, "aq_after")):
            if os.path.isdir(p):
                shutil.rmtree(p, ignore_errors=True)
            elif os.path.exists(p):
                os.remove(p)
        if not a.work:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
