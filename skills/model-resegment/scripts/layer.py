"""Write a checked re-segment plan into a COPY of the user's model (MOD tab), on the raw XML (never openpyxl's save).

usage: python3 layer.py --model MODEL.xlsx --plan <W>/resegment_plan.json --values <W>/kpi_values.json --out OUT.xlsx
Prints the JSON report (also the input of verify.py).

The book's rule for a reporting change (R-125): keep the old, mark clearly where it ends, layer the new below.
1. One blank row, then each new metric (label, units) and, when growth_rows, the growth rows the old block carries
   (% yoy / % 2 year / % qoq; all three when there is no old block) are inserted directly below the last old row's
   block. Every reference in the workbook follows the shift (model-forecast's xledit.insert_rows).
2. Reported periods: quarters typed blue with a note (file, line, the printed text), as model-kpis does; the full year
   by kind (flow = SUM of the four quarters when all are printed, else the printed full year; stock = link to Q4;
   rate = the printed full year). Growth formulas =IFERROR(X/X_compare-1,"n.a.") only where both cells hold
   something. Forecast (E) columns are never written: re-planning on the new rows is /model-forecast's job.
3. Each old row's label gets " (old)" and a note saying where its reporting ends and where the change is printed.
Cell styles are copied from the old block (metric and growth rows), so the new rows look like their neighbours.
4. When the model carries model-ratios' growth shading (R-143), it is re-applied so the new growth rows get it too.
Refuses (ValueError): a new label already in the section (a rerun), an old row key not in MOD, a section not in
MOD, or an accepted value from a document printed before the new basis (see old_basis)."""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FC = os.path.join(HERE, "..", "..", "model-forecast", "scripts")
sys.path.insert(0, FC)
import build as fbuild  # noqa: E402  (model-forecast's build: its row, note and style helpers)
from modmap import ModMap  # noqa: E402
from xledit import insert_rows, set_cells, unshare  # noqa: E402
from xlsx import Package, Styles  # noqa: E402

sys.path.insert(0, HERE)
from plan_check import section_of  # noqa: E402

TAB = "MOD"
GROWTH = ("% yoy", "% 2 year", "% qoq")
NOTE = "Re-segment: "
BLUE, GREEN, BLACK = "FF0000FF", "FF008000", "FF000000"
PCT = "0.0%"
assert fbuild.TAB == TAB


def _kpi_period(label):
    """MOD period label -> model-kpis period key: 'Q1 26' stays, '2026' -> 'FY 26'; forecast labels -> None."""
    if label.endswith("E"):
        return None
    if re.match(r"^Q[1-4] \d\d$", label):
        return label
    if re.match(r"^\d{4}$", label):
        return f"FY {label[2:]}"
    return None


def _compare(m, label, kind):
    """The period a growth row compares `label` with, or None."""
    labels = set(m.labels)
    try:
        if m.is_q(label):
            if kind == "% yoy":
                return m.pyq(label)
            if kind == "% 2 year":
                return m.pyq(m.pyq(label))
            return m.prev(label)
    except (StopIteration, ValueError):
        return None
    if re.match(r"^\d{4}$", label) and kind != "% qoq":
        back = str(int(label) - (1 if kind == "% yoy" else 2))
        return back if back in labels else None
    return None


def _row_styles(xml, row, cols):
    return {c: fbuild._cell_attr(xml, f"{c}{row}", "s") for c in cols}


def layer(model, plan, values, out):
    pkg = Package(model)
    m, colab = fbuild._remap(pkg)
    sec = section_of(plan)
    have = {k.split(" | ", 1)[1].split(" #")[0].lower() for k in m.keys if k.split(" | ", 1)[0] == sec}
    mets = plan.get("new_metrics") or []
    again = [x["label"] for x in mets if x["label"].lower() in have]
    if again:
        raise ValueError(f"already in {sec}: {', '.join(again)} (this re-segment was built before)")
    gone = [o["key"] for o in plan.get("old_rows") or [] if o["key"] not in m.keys]
    if gone:
        raise ValueError(f"old rows not in MOD: {', '.join(gone)} (see rowmap.md)")
    olds = [(o, m.row(o["key"])) for o in plan.get("old_rows") or []]
    early = old_basis(values, plan.get("effective"))
    if early:
        raise ValueError("values from documents printed before the new basis (old-basis figures; remove them from "
                         "the reader's values/<key>.json and rerun kpi_check.py): " + "; ".join(early))

    # where the block goes, and the old block's growth rows (the pattern the new rows copy)
    if olds:
        last = max(r for _, r in olds)
        while last + 1 in m.analysis_rows:
            last += 1
        at = last + 1
        first = min(r for _, r in olds)
        pattern = []
        r = first + 1
        while r in m.analysis_rows:
            if m.analysis_rows[r] in GROWTH:
                pattern.append((m.analysis_rows[r], r))
            r += 1
        src_metric = first
    else:
        if not any(a and str(a).strip() == sec for _, a, _ in colab):
            raise ValueError(f"no section '{sec}' in MOD: name an existing section in the plan's 'section'")
        at = fbuild._section_end(colab, sec)
        pattern = [(g, None) for g in GROWTH]
        src_metric = at - 1                             # style like the section's last ordinary (non-growth) line
        while src_metric > 1 and (src_metric in m.analysis_rows or not any(i == src_metric and b for i, _, b in colab)):
            src_metric -= 1

    layout = []                                         # (role, metric, growth label, source row for styles)
    for x in mets:
        layout.append(("metric", x, None, src_metric))
        if x.get("growth_rows") and x.get("kind") != "rate":
            layout += [("growth", x, g, src) for g, src in pattern]      # src None: no old growth row to copy
    n = 1 + len(layout)
    insert_rows(pkg, TAB, at, n)
    part = fbuild._part(pkg)
    xml = unshare(pkg.text(part), TAB, TAB)
    st = Styles(pkg.text("xl/styles.xml"))
    shift = lambda r: r + n if r >= at else r       # noqa: E731
    cols = ["B", "C"] + [m.col(p) for p in m.order]
    hist = [(p, m.col(p), _kpi_period(p)) for p in m.order if _kpi_period(p)]

    cells, notes, rows, written, blank, typed = {}, {}, {}, [], {}, 0
    for i, (role, x, g, src) in enumerate(layout):
        r = at + 1 + i
        sty = _row_styles(xml, shift(src if src is not None else src_metric), cols)
        label = x["label"] if role == "metric" else g
        cells[f"B{r}"] = ("s", label, sty["B"] or "0")
        if role == "metric":
            rows[x["key"]] = r
            if sty["C"] or x.get("units"):
                cells[f"C{r}"] = ("s", x.get("units") or "", sty["C"] or "0")
            notes[f"B{r}"] = (f"{NOTE}new basis from {plan.get('effective')}. {x.get('definition', '')}\n"
                              f"Why it matters: {x.get('why', '')}")
        written += [f"B{r}", f"C{r}"]

    def style(r_src, col, color):
        s = sty_cache.setdefault((r_src, col), fbuild._cell_attr(xml, f"{col}{shift(r_src)}", "s"))
        return st.recolor(int(s), color) if s is not None else st.xf(color, "#,##0.0")

    sty_cache = {}
    filled = {}                                         # (row, col) -> True when the cell holds something
    for x in mets:
        r, v = rows[x["key"]], values.get(x["key"], {})
        for p, c, k in hist:
            if not k.startswith("FY") and k in v:
                e = v[k]
                cells[f"{c}{r}"] = ("n", e["value"], style(src_metric, c, BLUE))
                txt = f"Source: {e['file']} (md line ~{e['line']})\n“{str(e.get('_quote', ''))[:400]}”"
                if e.get("note"):
                    txt += f"\n{e['note']}"
                if e.get("conflict"):
                    txt += "\nOther figures seen for this period: " + "; ".join(e["conflict"])
                notes[f"{c}{r}"] = txt
                filled[(r, c)], typed = True, typed + 1
        for p, c, k in hist:
            if not k.startswith("FY"):
                continue
            qs = [q for q in m.quarters_of(p) if not q.endswith("E")]
            got = [q for q in qs if q in v]
            if x["kind"] == "flow" and len(qs) == 4 and len(got) == 4:
                cells[f"{c}{r}"] = ("f", f"SUM({m.col(qs[0])}{r}:{m.col(qs[3])}{r})", style(src_metric, c, BLACK))
            elif x["kind"] == "stock" and len(qs) == 4 and qs[3] in v:
                cells[f"{c}{r}"] = ("f", f"{m.col(qs[3])}{r}", style(src_metric, c, GREEN))
            elif k in v:
                e = v[k]
                cells[f"{c}{r}"] = ("n", e["value"], style(src_metric, c, BLUE))
                notes[f"{c}{r}"] = f"Source: {e['file']} (md line ~{e['line']})\n“{str(e.get('_quote', ''))[:400]}”"
                typed += 1
            else:
                continue
            filled[(r, c)] = True
        blank[x["key"]] = [p for p, c, k in hist if not filled.get((r, c)) and _after_first(k, v)]
    for i, (role, x, g, src) in enumerate(layout):
        if role != "growth":
            continue
        r, base = at + 1 + i, rows[x["key"]]
        for p, c, k in hist:
            q = _compare(m, p, g)
            if q and _kpi_period(q) and filled.get((base, c)) and filled.get((base, m.col(q))):
                sty_g = style(src, c, BLACK) if src is not None else st.refmt(style(src_metric, c, BLACK), PCT)
                cells[f"{c}{r}"] = ("f", f'IFERROR({c}{base}/{m.col(q)}{base}-1,"n.a.")', sty_g)
    for o, r in olds:
        lab = next(b for i, a, b in colab if i == r)
        cells[f"B{r}"] = ("s", f"{str(lab).strip()} (old)", fbuild._cell_attr(xml, f"B{r}", "s") or "0")
        ev = (plan.get("evidence") or [{}])[0]
        txt = (f"{NOTE}reported through {o['last']} on the old segments (last printed: {o.get('file')} line "
               f"{o.get('line')}); the company re-segmented from {plan.get('effective')} ({ev.get('file')} line "
               f"{ev.get('line')}). The new rows below carry the new basis.")
        if any(fbuild._cell(xml, f"{m.col(p)}{r}") != (None, False) for p in m.order if p.endswith("E")):
            txt += " This row's forecast still drives the model until /model-forecast re-plans on the new rows."
        notes[f"B{r}"] = txt
        written.append(f"B{r}")
    written += [ref for ref in cells if ref not in written]

    xml, _ = set_cells(xml, cells, replace=True)
    pkg.put(part, fbuild._ensure_r_ns(xml))
    fbuild._add_notes(pkg, part, notes, prefix=NOTE)
    pkg.put("xl/styles.xml", st.render())
    pkg.finish()
    pkg.save(out)
    import modfill
    import notebox
    modfill.fix(out, out)       # the user's MOD fill convention (quarters plain, years grey), every save
    notebox.fix(out, out)       # note boxes open readable, every save
    shaded = reshade(out)
    return {"out": out, "insert": [TAB, at, n], "rows": rows, "old_rows": {o["key"]: r for o, r in olds},
            "written": sorted(set(written)), "typed": typed, "blank": blank, "section": sec, "shading": shaded}


def old_basis(values, effective):
    """Accepted values whose own document (model-kpis' _docper) reports a period before `effective`: such a document
    printed the OLD segments. A recast has no period in its name (_docper None) and passes. Needed because model-kpis'
    choose() ranks an undated recast below every dated document, so a conflict would pick the old-basis figure."""
    from plan_check import qkey
    eff = qkey(effective)
    out = []
    for key, v in values.items():
        for p, e in v.items():
            d = (e or {}).get("_docper")
            dq = qkey(d.replace("FY", "Q4")) if isinstance(d, str) else None
            if eff and dq and dq < eff:
                out.append(f"{key} {p} from {e.get('file')} ({d})")
    return out


def reshade(path):
    """R-143: re-apply model-ratios' growth shading (by row label, its own rules only) when the model has it, so the
    new % yoy / % 2 year rows are shaded like every other. Run in a subprocess: model-ratios' xlsx module is not
    model-forecast's. Returns True when re-applied."""
    import subprocess
    import zipfile
    with zipfile.ZipFile(path) as z:
        if not any(b"model-ratios growth shading" in z.read(n) for n in z.namelist() if n.startswith("xl/worksheets/")):
            return False
    rs = os.path.join(HERE, "..", "..", "model-ratios", "scripts")
    code = ("import sys, openpyxl; sys.path.insert(0, sys.argv[1]); import cf; "
            "cf.fix(sys.argv[2], cf.plan(openpyxl.load_workbook(sys.argv[2])['MOD']))")
    subprocess.run([sys.executable, "-c", code, rs, path], check=True, capture_output=True, text=True)
    return True


def _after_first(k, v):
    """True for a period on or after the metric's first printed period (earlier blanks are not gaps: no splicing)."""
    if not v:
        return False
    order = lambda p: (int(p[3:]), 5 if p.startswith("FY") else int(p[1]))  # noqa: E731
    return order(k) >= min(order(p) for p in v)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--values", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if os.path.abspath(a.out) == os.path.abspath(a.model):
        sys.exit("--out must be a new file, not the model itself")
    plan = json.load(open(a.plan, encoding="utf-8"))
    values = json.load(open(a.values, encoding="utf-8"))
    print(json.dumps(layer(a.model, plan, values, a.out), indent=1))


if __name__ == "__main__":
    main()
