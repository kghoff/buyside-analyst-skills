# skills/model-street/scripts/build.py
"""Build the Street Models tab into a copy of the user's model: our forecast against the vendor models' (Canalyst's
estimate, Visible Alpha's consensus, ...) line by line, our actuals against theirs, the line mapping with a yellow
override per vendor, and the vendor's guidance log. compare.py (the vendor readers and the line matcher) supplies the
numbers; this file only lays the tab out, keeps what the user typed on a rerun, and proves no other part changed.

usage: python3 build.py --model M --work W --ticker T --out W/out.xlsx [--plan P] [FILE.xlsx ...]
With no FILE, every .xlsx in <research_dir>/<T>/Sellside Research/_Street Data/ is read (settings research_dir).
Prints the report's facts as JSON. Writes W/compare.json, W/layout.json (what verify.py checks) and
W/inputs_written.next.json (copyover.py promotes it)."""
import argparse
import datetime as dt
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "lib"))
import openpyxl  # noqa: E402

from tabkit import BLACK, GEN, W, box, changed_parts, paint, resolve_values, tab_parts  # noqa: E402
from xlsx import CT, Package, Styles, colname, comments_parts  # noqa: E402

TAB = "Street Models"
AFTER = ("Consensus", "Multiples")           # the tab goes right after the first of these the model has, else last
STREET_DATA = os.path.join("Sellside Research", "_Street Data")
# R-154: variance vs the Street on levels: under ~5% none, 5-20% the interesting zone, over 20% needs the most backup.
BAND, FLAG = "Variance band (±)", "Variance flag (±)"
AUDIT_LVL, AUDIT_BPS = "Audit tolerance (±, levels)", "Audit tolerance (± points, % lines)"
DEFAULTS = {BAND: 0.05, FLAG: 0.20, AUDIT_LVL: 0.005, AUDIT_BPS: 0.001}   # 0.001 = 0.1 point = 10 bps
THRESH_ROW = {BAND: 3, FLAG: 4, AUDIT_LVL: 5, AUDIT_BPS: 6}
OVR = "Override ("                            # the mapping block's yellow header: "Override (<vendor id>)"
MNY, PS, PCT, BPS, DATE = '#,##0.0;(#,##0.0)', '0.00;(0.00)', '0.0%;(0.0%)', '#,##0" bps";(#,##0)" bps"', "yyyy-mm-dd"
FMT = {"level": MNY, "per_share": PS, "pct": PCT}
UNIT = {"level": "$M", "per_share": "$/sh", "pct": "%"}
NAVY, WHITE, LIGHT, PALE, GREY = "FF002060", "FFFFFFFF", "FFBDD7EE", "FFDDEBF7", "FF808080"
GOOD, BAD, AMBER = ("FFC6EFCE", "FF006100"), ("FFFFC7CE", "FF9C0006"), ("FFFFEB9C", "FF9C5700")
FLAG_GOOD, FLAG_BAD = ("FF006100", "FFFFFFFF"), ("FF9C0006", "FFFFFFFF")


def _n(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def ovr_label(line_id, vid):
    return f"Override|{line_id}|{vid}"


# ---------------------------------------------------------------- what the tab holds now (a rerun keeps it)
def read_existing(model):
    """{label: value} for the yellow cells on the current tab: the four thresholds (by their label in column B) and
    every mapping override (by line id and the vendor id in the "Override (<vid>)" header). None: no tab."""
    wb = openpyxl.load_workbook(model, read_only=True)
    try:
        if TAB not in wb.sheetnames:
            return None
        rows = [list(r) for r in wb[TAB].iter_rows(values_only=True)]
    finally:
        wb.close()
    out, hdr = {}, None
    for r in rows:
        r = list(r) + [None] * 4
        lab = str(r[1]).strip() if isinstance(r[1], str) else ""
        if lab in DEFAULTS and r[2] is not None:
            out[lab] = r[2]
        if any(isinstance(c, str) and c.startswith(OVR) for c in r):
            hdr = {j: c[len(OVR):-1] for j, c in enumerate(r) if isinstance(c, str) and c.startswith(OVR) and c.endswith(")")}
            continue
        if hdr and not lab:                       # the mapping block ends at its first empty row
            hdr = None
            continue
        if hdr and lab != "Line id":
            for j, vid in hdr.items():
                v = r[j] if j < len(r) else None
                if v is not None and str(v).strip() != "":
                    out[ovr_label(lab, vid)] = str(v).strip()
    return out


def overrides_from(used, users):
    """{line id: {vendor id: label}} from the kept override cells (only the ones the user typed)."""
    out = {}
    for lab in users:
        if lab.startswith("Override|"):
            _, lid, vid = lab.split("|", 2)
            out.setdefault(lid, {})[vid] = used[lab]
    return out


# ---------------------------------------------------------------- the tab
def bar(w, rng):
    paint(w, rng, color=WHITE, fill=NAVY, b=True)


def hdr(w, rng, align="center"):
    paint(w, rng, fill=LIGHT, b=True, align=align)


def vendor_note(v, cell, hi=None, lo=None, flipped=False):
    s = f"{v['name']} ({'consensus mean' if v['kind'] == 'consensus' else 'its own estimate'}): {os.path.basename(v['file'])}, {cell}"
    if _n(hi) or _n(lo):
        s += f"; high {hi:g} / low {lo:g}" if _n(hi) and _n(lo) else f"; high {hi:g}" if _n(hi) else f"; low {lo:g}"
    if flipped:
        s += "; printed positive there, shown with MOD's sign (an outflow is negative in MOD)"
    return s


def block(w, L, top, title, periods, lines, vendors, deltas, kind):
    """One comparison block (forecast or audit) from row `top`: title bar, two header rows (period, then Ours /
    vendor / Δ), group label rows and line rows. Columns: B line, C unit, then per period 1 + 2k columns.
    Appends every Δ cell to `deltas` ({ref, ours, vendor, unit, vid}); returns the next free row."""
    k = len(vendors)
    width = 1 + 2 * k
    last = colname(3 + len(periods) * width) if periods else "C"
    w.text(f"A{top}", title, b=True)
    bar(w, f"A{top}:{last}{top}")
    h1, h2 = top + 1, top + 2
    w.text(f"B{h2}", "Line", b=True)
    w.text(f"C{h2}", "Unit", b=True)
    for i, p in enumerate(periods):
        c0 = 4 + i * width
        w.text(f"{colname(c0)}{h1}", p, b=True)
        if width > 1:
            w.sh.merges.append(f"{colname(c0)}{h1}:{colname(c0 + width - 1)}{h1}")
        w.text(f"{colname(c0)}{h2}", "Ours", b=True)
        for j, v in enumerate(vendors):
            w.text(f"{colname(c0 + 1 + j)}{h2}", v["name"], b=True)
            w.text(f"{colname(c0 + 1 + k + j)}{h2}", f"Δ vs {v['name']}", b=True)
    hdr(w, f"B{h1}:{last}{h2}")
    r = h2 + 1
    group = None
    for ln in lines:
        if ln.get("group") != group:
            group = ln.get("group")
            w.text(f"B{r}", group or "Other", b=True, i=True)
            paint(w, f"B{r}:{last}{r}", fill=PALE)
            r += 1
        unit = ln.get("unit", "level")
        fmt = FMT.get(unit, MNY)
        w.text(f"B{r}", ln["label"])
        w.text(f"C{r}", UNIT.get(unit, unit), color=GREY)
        for i, p in enumerate(periods):
            c0 = 4 + i * width
            ours = f"{colname(c0)}{r}"
            col = (ln.get("mod") or {}).get("col_of", {}).get(p)
            tgt = f"MOD!${col}${ln['mod']['row']}" if col else None
            has_ours = bool(col) and tgt not in L["empty"]
            if has_ours:
                w.link(ours, tgt, fmt, None, check=False)
                L["links"][ours] = tgt
            else:
                w.text(ours, "n/a", color=GREY, i=True)
            for j, v in enumerate(vendors):
                vref, dref = f"{colname(c0 + 1 + j)}{r}", f"{colname(c0 + 1 + k + j)}{r}"
                vd = (ln.get("vendors") or {}).get(v["id"]) or {}
                val = (vd.get("values") or {}).get(p) if vd.get("label") else None
                if _n(val):
                    cell = (vd.get("cells") or {}).get(p, "")
                    w.typed(vref, val, fmt, vendor_note(v, cell, (vd.get("high") or {}).get(p), (vd.get("low") or {}).get(p),
                                                        bool(vd.get("sign_flipped"))))
                    if has_ours:
                        if unit == "pct":
                            w.formula(dref, f"{ours}-{vref}", PCT, None, check=False)   # points, shown as a %
                        else:
                            w.formula(dref, f'IFERROR({ours}/{vref}-1,"n/a")', PCT, None, check=False)
                        deltas.append({"ref": dref, "ours": ours, "vendor": vref, "unit": unit, "vid": v["id"],
                                       "line": ln["id"], "period": p, "block": kind})
                else:
                    w.text(vref, "n/a", color=GREY, i=True)
        r += 1
    # shading: levels only on the forecast block (R-154: no margin band); the audit block flags any gap beyond
    # the tolerance, points on % lines (shown as a %). The unit column tells a % line apart.
    first, lastr = h2 + 1, r - 1
    if lastr >= first and k:
        for i in range(len(periods)):
            c0 = 4 + i * width
            for j in range(k):
                c = colname(c0 + 1 + k + j)
                rg, x = f"{c}{first}:{c}{lastr}", f"{c}{first}"
                lvl = f'ISNUMBER({x}),$C{first}<>"%"'
                if kind == "forecast":
                    w.sh.cf.append((rg, f"AND({lvl},{x}>$C${THRESH_ROW[FLAG]})", w.st.dxf(*FLAG_GOOD)))
                    w.sh.cf.append((rg, f"AND({lvl},{x}<-$C${THRESH_ROW[FLAG]})", w.st.dxf(*FLAG_BAD)))
                    w.sh.cf.append((rg, f"AND({lvl},{x}>=$C${THRESH_ROW[BAND]})", w.st.dxf(*GOOD)))
                    w.sh.cf.append((rg, f"AND({lvl},{x}<=-$C${THRESH_ROW[BAND]})", w.st.dxf(*BAD)))
                else:
                    w.sh.cf.append((rg, f"AND({lvl},ABS({x})>$C${THRESH_ROW[AUDIT_LVL]})", w.st.dxf(*AMBER)))
                    w.sh.cf.append((rg, f'AND(ISNUMBER({x}),$C{first}="%",ABS({x})>$C${THRESH_ROW[AUDIT_BPS]})', w.st.dxf(*AMBER)))
    L["blocks"][kind] = {"top": top, "first": first, "last": lastr, "periods": periods}
    return r + 1


def mapping_block(w, L, top, lines, vendors, used):
    k = len(vendors)
    last = colname(4 + 3 * k) if k else "D"
    w.text(f"A{top}", "3. MAPPING: our MOD row and the vendor line it is compared with (type a vendor label in a "
                      "yellow cell to override the match; a rerun keeps it)", b=True)
    bar(w, f"A{top}:{last}{top}")
    h = top + 1
    w.text(f"B{h}", "Line id", b=True)
    w.text(f"C{h}", "Line", b=True)
    w.text(f"D{h}", "Our MOD row", b=True)
    for j, v in enumerate(vendors):
        c = 5 + 3 * j
        w.text(f"{colname(c)}{h}", f"{v['name']}: matched line", b=True)
        w.text(f"{colname(c + 1)}{h}", "Match", b=True)
        w.text(f"{colname(c + 2)}{h}", f"{OVR}{v['id']})", b=True)
    hdr(w, f"B{h}:{last}{h}", align=None)
    r = h + 1
    for ln in lines:
        w.text(f"B{r}", ln["id"])
        w.text(f"C{r}", ln["label"])
        w.text(f"D{r}", (ln.get("mod") or {}).get("key", ""))
        for j, v in enumerate(vendors):
            c = 5 + 3 * j
            vd = (ln.get("vendors") or {}).get(v["id"]) or {}
            if vd.get("label"):
                w.text(f"{colname(c)}{r}", vd["label"])
                w.text(f"{colname(c + 1)}{r}", str(vd.get("match", "")), color=GREY)
            else:
                cands = vd.get("candidates") or []
                w.text(f"{colname(c)}{r}", "not matched", color=GREY, i=True)
                w.text(f"{colname(c + 1)}{r}", "", color=GREY)
                if cands:
                    w.notes[f"{colname(c)}{r}"] = "Closest vendor lines: " + "; ".join(
                        f"{lab} ({sc:.2f})" if _n(sc) else str(lab) for lab, sc in cands[:5])
            lab = ovr_label(ln["id"], v["id"])
            w.input_(f"{colname(c + 2)}{r}", lab, used.get(lab, ""), GEN,
                     "Yellow: type the vendor's line label exactly as its file prints it to force the match; "
                     "leave empty for the automatic match. A rerun keeps it.")
        r += 1
    L["blocks"]["mapping"] = {"top": top, "first": h + 1, "last": r - 1}
    return r + 1


def guidance_block(w, L, top, guidance, vendors):
    w.text(f"A{top}", "4. GUIDANCE LOG (as the vendor file records it; newest first)", b=True)
    bar(w, f"A{top}:I{top}")
    h = top + 1
    for c, t in zip("BCDEFGHI", ("Date", "Type", "Item", "Period", "Low", "High", "Mid", "Source")):
        w.text(f"{c}{h}", t, b=True)
    hdr(w, f"B{h}:I{h}", align=None)
    src = ", ".join(os.path.basename(v["file"]) for v in vendors if v.get("kind") == "estimate") or "the vendor file"
    w.notes[f"B{h}"] = f"Typed from {src}: the company's guides as the vendor logged them (low / high / midpoint)."
    r = h + 1
    rows = sorted(guidance, key=lambda g: str(g.get("date") or ""), reverse=True)
    for g in rows:
        d = g.get("date")
        if isinstance(d, (dt.date, dt.datetime)):
            d = d.date() if isinstance(d, dt.datetime) else d
            w.sh.set(f"B{r}", "n", (d - dt.date(1899, 12, 30)).days, w.style(BLACK, DATE))
        else:
            w.text(f"B{r}", str(d or ""))
        w.text(f"C{r}", str(g.get("type") or ""))
        w.text(f"D{r}", str(g.get("item") or ""))
        w.text(f"E{r}", str(g.get("period") or ""))
        for c, kx in zip("FGH", ("low", "high", "mid")):
            v = g.get(kx)
            if _n(v):
                w.value(f"{c}{r}", v, PS if abs(v) < 100 else MNY)
        w.text(f"I{r}", str(g.get("source") or ""))
        r += 1
    L["blocks"]["guidance"] = {"top": top, "first": h + 1, "last": r - 1}
    return r + 1


def empty_mod_cells(model, lines, periods):
    """{'MOD!$C$R'} of the MOD cells the lines point at that hold nothing (no formula, no value): an annual-only
    driver row's quarter columns, a line not yet forecast. A link there would show 0 and a -100% variance."""
    refs = {}
    for ln in lines:
        m = ln.get("mod") or {}
        for p in periods:
            col = (m.get("col_of") or {}).get(p)
            if col:
                refs[f"MOD!${col}${m['row']}"] = (m["row"], col)
    if not refs:
        return set()
    from openpyxl.utils import column_index_from_string
    empty = set()
    wb = openpyxl.load_workbook(model, read_only=True)
    try:
        ws = wb["MOD"]
        rows = {r for r, _ in refs.values()}
        cells = {}
        for r in sorted(rows):
            vals = next(ws.iter_rows(min_row=r, max_row=r, values_only=True))
            for ref, (rr, col) in refs.items():
                if rr == r:
                    k = column_index_from_string(col) - 1
                    cells[ref] = vals[k] if k < len(vals) else None
    finally:
        wb.close()
    return {ref for ref, v in cells.items() if v is None or (isinstance(v, str) and not v.strip())}


def lay_out(w, C, used, ticker, today):
    L = {"links": {}, "deltas": [], "blocks": {}}
    vendors = C.get("vendors") or []
    P = C.get("periods") or {}
    w.text("A1", f"{ticker}: our model vs the Street's models", b=True, sz=14)
    bar(w, "A1:L1")
    w.text("A2", f"As of {today}. Our numbers link to MOD (green); vendor numbers are typed from their files (blue, the "
                 "note names the file and cell); Δ = ours / vendor − 1 on levels and per-share lines, ours − vendor in "
                 "the difference in points on % lines, shown as a %. A vendor's forecast is its own view: Canalyst-style models are an analyst's estimate, "
                 "Visible Alpha-style exports are the consensus mean.", i=True)
    for lab, row in THRESH_ROW.items():
        w.text(f"B{row}", lab)
        fmt = PCT if lab in (BAND, FLAG, AUDIT_LVL) else "0"
        note = {BAND: "R-154: under about 5% there is no variance (don't force one); 5-20% is the interesting zone. "
                      "Levels only; % lines show the difference in points as a %, unshaded.",
                FLAG: "R-154: beyond 20% the gap needs the most backup (dark fill).",
                AUDIT_LVL: "Actuals audit: a gap beyond this on a level line is shaded amber (a typo, a restatement or a "
                           "definition to check).",
                AUDIT_BPS: "Actuals audit: a gap beyond this many points (0.001 = 0.1 point) on a % line is shaded amber."}[lab]
        w.input_(f"C{row}", lab, used[lab], fmt, note)
    w.text("B7", "Vendor files read", b=True)
    r = 8
    if not vendors:
        w.text("B8", "none: no vendor export found, so only our own column is shown. Drop a vendor model export into "
                     f"{STREET_DATA}/ (filed by /collect-documents) and rerun.", color=GREY, i=True)
        r = 9
    for v in vendors:
        w.text(f"B{r}", f"{v['name']}: {'consensus mean' if v['kind'] == 'consensus' else 'its own estimate'}; "
                        f"{os.path.basename(v['file'])}{' / ' + str(v['sheet']) if v.get('sheet') else ''}; as of "
                        f"{v.get('asof') or 'n/a'}; last actual {v.get('last_actual') or 'n/a'}")
        r += 1
    r += 1
    lines = C.get("lines") or []
    allp = [p for k in ("quarters", "years", "actual_quarters", "actual_years") for p in (P.get(k) or [])]
    L["empty"] = empty_mod_cells(C.get("model") or "", lines, allp) if os.path.exists(C.get("model") or "") else set()
    r = block(w, L, r, "1. FORECAST VS THE STREET BY DRIVER", list(P.get("quarters") or []) + list(P.get("years") or []),
              lines, vendors, L["deltas"], "forecast")
    r = block(w, L, r, "2. ACTUALS AUDIT: our reported numbers against the vendor's (a gap is a typo, a restatement or a "
                       "definition, never a view)", list(P.get("actual_quarters") or []) + list(P.get("actual_years") or []),
              lines, vendors, L["deltas"], "audit")
    r = mapping_block(w, L, r, lines, vendors, used)
    if C.get("guidance"):
        guidance_block(w, L, r, C["guidance"], vendors)
    return L


# ---------------------------------------------------------------- placing the tab
def place_after(pkg, name, after):
    """Move the freshly appended tab `name` to sit right after `after` (None: leave it last). Sheet-local names and
    the workbook views keep pointing at the same tabs."""
    wb = pkg.text("xl/workbook.xml")
    tags = re.findall(r"<sheet\b[^>]*/>", wb)
    names = [re.search(r'name="([^"]*)"', t).group(1) for t in tags]
    if after is None or after not in names or names[-1] != name:
        return len(tags) - 1
    idx = names.index(after) + 1
    if idx >= len(tags) - 1:
        return len(tags) - 1
    wb = wb.replace(tags[-1], "", 1).replace(tags[idx], tags[-1] + tags[idx], 1)
    wb = re.sub(r'(<definedName\b[^>]*localSheetId=")(\d+)(")',
                lambda m: m.group(1) + str(int(m.group(2)) + (idx <= int(m.group(2)) < len(tags) - 1)) + m.group(3), wb)
    wb = re.sub(r'\b(activeTab|firstSheet)="(\d+)"',
                lambda m: f'{m.group(1)}="{int(m.group(2)) + (idx <= int(m.group(2)) < len(tags) - 1)}"', wb)
    pkg.put("xl/workbook.xml", wb)
    return idx


def write_tab(pkg, w, after):
    if TAB in [s[0] for s in pkg.sheets()]:
        pkg.remove_sheet(TAB)
    part = pkg.add_sheet(TAB, "")
    pos = place_after(pkg, TAB, after)
    lrid = None
    if w.notes:
        pkg.content_default("vml", "application/vnd.openxmlformats-officedocument.vmlDrawing")
        ids = [int(x) for p, data in pkg.parts.items() if p.endswith(".vml")
               for d in re.findall(rb'<o:idmap v:ext="edit" data="([\d,\s]+)"', data) for x in re.findall(rb"\d+", d)]
        cn, vn = pkg.free("xl/comments{}.xml"), pkg.free("xl/drawings/vmlDrawing{}.vml")
        cx, vml = comments_parts(w.notes, max(ids + [0]) + 1)
        pkg.put(f"xl/comments{cn}.xml", cx)
        pkg.put(f"xl/drawings/vmlDrawing{vn}.vml", vml)
        lrid = pkg.attach(part, "vml", f"xl/drawings/vmlDrawing{vn}.vml")
        pkg.attach(part, "comments", f"xl/comments{cn}.xml", CT["comments"])
    pkg.put(part, w.sh.xml(None, lrid))
    return part, pos


# ---------------------------------------------------------------- build
def default_files(research_dir, ticker):
    d = os.path.join(research_dir, ticker, STREET_DATA)
    return sorted(p for p in glob.glob(os.path.join(d, "*.xlsx")) if not os.path.basename(p).startswith("~$"))


def build(model, work, ticker, out, vendor_files=None, plan=None, research_dir=None, today=None, compare_fn=None):
    if os.path.abspath(out) == os.path.abspath(model):
        raise SystemExit("model-street: --out must be a copy, not the model itself.")
    os.makedirs(work, exist_ok=True)
    warnings = []
    files = list(vendor_files or [])
    if not files and research_dir:
        files = default_files(research_dir, ticker)
    if not files:
        warnings.append(f"No vendor export given or found in {os.path.join(ticker, STREET_DATA)}: the tab shows our own "
                        "column only. File a vendor model export there with /collect-documents and rerun.")
    p = os.path.join(work, "inputs_written.json")
    written = json.load(open(p)) if os.path.exists(p) else None
    existing = read_existing(model)
    if existing is not None and written is None:
        warnings.append("There is no inputs_written.json (the record of what the last build wrote), so every yellow "
                        "cell that differs from the default is treated as typed by you.")
    # overrides first: they are inputs to compare(); the thresholds join them once the lines are known
    pre_used, pre_users = resolve_values(existing, written, dict(DEFAULTS))
    ovr_new = {lab: "" for lab in (existing or {}) if lab.startswith("Override|")}
    ovr_new.update({lab: "" for lab in (written or {}) if lab.startswith("Override|")})
    o_used, o_users = resolve_values(existing, written, ovr_new)
    overrides = overrides_from(o_used, o_users)

    if compare_fn is None:
        import compare as _compare                         # Fork A's module: vendor readers + the line matcher
        compare_fn = _compare.compare
    C = compare_fn(model, files, plan, overrides or None)
    json.dump(C, open(os.path.join(work, "compare.json"), "w"), indent=1, default=str)
    lines, vendors = C.get("lines") or [], C.get("vendors") or []
    new = dict(DEFAULTS)
    new.update({ovr_label(ln["id"], v["id"]): "" for ln in lines for v in vendors})
    used, users = resolve_values(existing, written, new)
    for lab in sorted(o_users):                            # an override for a line or vendor no longer on the tab: say so
        if lab not in new:
            warnings.append(f"The override {lab!r} points at a line or vendor that is no longer on the tab; it is dropped.")
    for f in C.get("skipped_files") or []:
        if isinstance(f, dict):
            warnings.append(f"Skipped vendor file {os.path.basename(str(f.get('file', '')))}: {f.get('why', '')}")
        else:
            warnings.append(f"Skipped vendor file: {f}")
    for vid, ids in (C.get("unmapped") or {}).items():
        if ids:
            nm = next((v["name"] for v in vendors if v["id"] == vid), vid)
            warnings.append(f"{nm}: no line matched for {', '.join(ids)}; the mapping block lists the closest candidates, "
                            "type the vendor's label in the yellow Override cell to force one.")
    for n in C.get("notes") or []:
        warnings.append(str(n))

    pkg = Package(model)
    st = Styles(pkg.text("xl/styles.xml"))
    old = tab_parts(pkg, TAB)
    names = [s[0] for s in pkg.sheets() if s[0] != TAB]
    after = next((a for a in AFTER if a in names), None)
    w = W(st, users)
    L = lay_out(w, C, used, ticker, today or dt.date.today())
    w.sh.comments = w.notes
    w.sh.freeze = "D1"
    w.sh.widths.update({1: 2, 2: 44, 3: 7, **{c: 12 for c in range(4, 4 + 60)}})
    part, pos = write_tab(pkg, w, after)
    pkg.put("xl/styles.xml", st.render())
    pkg.finish()
    pkg.save(out)
    import notebox
    notebox.fix(out, out, since=model)
    bad = changed_parts(model, out, old | tab_parts(Package(out), TAB) | {part})
    if bad:
        os.remove(out)
        raise SystemExit("model-street: the build changed parts it must not touch: " + ", ".join(bad))

    json.dump({"links": L["links"], "deltas": L["deltas"], "blocks": L["blocks"], "empty_mod_cells": sorted(L["empty"]), "kinds": w.kinds, "notes": w.notes,
               "inputs": w.inputs, "users": sorted(users), "warnings": warnings},
              open(os.path.join(work, "layout.json"), "w"), indent=0, default=str)
    json.dump({lab: {"value": v, "user": lab in users} for lab, v in used.items()},
              open(os.path.join(work, "inputs_written.next.json"), "w"), indent=1, default=str)
    compared = {v["id"]: sum(1 for ln in lines if ((ln.get("vendors") or {}).get(v["id"]) or {}).get("label")) for v in vendors}
    return {"tab": TAB, "position": pos, "after": after, "vendor_files": files,
            "vendors": [{k: v.get(k) for k in ("id", "name", "kind", "file", "asof", "last_actual")} for v in vendors],
            "periods": C.get("periods"), "lines": len(lines), "lines_compared": compared,
            "unmapped": C.get("unmapped") or {}, "overrides": overrides, "users_kept": sorted(users),
            "deltas": len(L["deltas"]), "empty_mod_cells": len(L["empty"]), "guidance_rows": len(C.get("guidance") or []),
            "skipped_files": C.get("skipped_files") or [], "notes": C.get("notes") or [], "warnings": warnings}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--ticker", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--plan", help="the forecast plan JSON (default: <model dir>/_model_work/forecast/forecast_plan.json)")
    ap.add_argument("files", nargs="*", help="vendor exports (.xlsx); default: the ticker's _Street Data folder")
    a = ap.parse_args()
    import settings
    plan = a.plan or os.path.join(os.path.dirname(os.path.abspath(a.model)), "_model_work", "forecast", "forecast_plan.json")
    print(json.dumps(build(a.model, a.work, a.ticker.upper(), a.out, a.files, plan if os.path.exists(plan) else None,
                           settings.research_dir()), indent=1, default=str))


if __name__ == "__main__":
    main()
