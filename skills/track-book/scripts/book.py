# Copied from skills/market-model/scripts/book.py (styles, order, _reorder, _next_vml_id, write; keep in sync).
"""(Changes: track-book's seven tabs (TABS) and README; messages say track-book.) The book workbook,
<research_dir>/_book.xlsx.

Once it exists the workbook is the user's: only the tabs passed to write() are replaced, by XML-part edits with the
house Package writer, and every other part must come out byte-identical (write() checks, and deletes its output when
anything else changed). Replaced tabs go back to the position they had, so a tab the user moved stays put; a new one
lands after the one before it in TABS (else after the README)."""
import os
import re

from tabkit import changed_parts
from xlsx import CT, Package, Styles, comments_parts, esc, relpath_of, resolve

TABS = ("Book", "Pipeline", "Coverage", "Exposure", "Wedge", "Calendar", "History")
README = (
    "The book and coverage tracker (/track-book)",
    "",
    "Book: longs and shorts. Pipeline: the watch list. Coverage: every pitched name and how fresh it is. Exposure: "
    "counts by GICS group. Wedge: long IRR against short IRR. Calendar: the next 90 days. History: one row per name "
    "per refresh.",
    "",
    "Blue cells are copied from each model or thesis (hover for the source); black cells are formulas on today's "
    "price; yellow cells (Conviction, Notes) are yours and are kept on every refresh.",
    "",
    "Not built (needs a capital base): weights, capital at risk, exposure caps by group (R-057), position size "
    "against daily volume (R-297), the take-cover trigger (R-298).",
    "",
    "Any other tab, this one included, is yours: /track-book never touches it.",
)


def create(path):
    """A new workbook with only the README tab. Only when the file does not exist (openpyxl makes a new file of our
    own here, never the user's)."""
    if os.path.exists(path):
        raise SystemExit(f"track-book: {path} exists; create() makes a new workbook only")
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "README"
    for i, line in enumerate(README, 1):
        ws.cell(i, 1, line or None)
    ws["A1"].font = openpyxl.styles.Font(b=True, sz=14)
    ws.column_dimensions["A"].width = 120
    wb.save(path)


def styles(path):
    """The workbook's styles, for the tab writers (every W of one write must share it)."""
    return Styles(Package(path).text("xl/styles.xml"))


def sheet_names(path):
    return [s[0] for s in Package(path).sheets()]


def tab_parts(path, names):
    """Every part hanging off these tabs that exists, followed recursively (sheet -> comments / vml / drawing ->
    charts), with their .rels parts."""
    pkg = Package(path)
    todo = [p for n, _, _, p in pkg.sheets() if n in names]
    seen = set()
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        todo += [resolve(p, t) for _, (_, t) in pkg.rels(relpath_of(p)).items() if "TargetMode" not in t]
    return {p for p in seen | {relpath_of(p) for p in seen} if p in pkg.parts}


def _next_vml_id(pkg):
    """Copied from model-momentum's build_parts.next_vml_id: the first free VML shape-id block."""
    ids = [int(x) for p, data in pkg.parts.items() if p.endswith(".vml")
           for d in re.findall(rb'idmap\b[^>]*\bdata="([\d,\s]+)"', data) for x in re.findall(rb"\d+", d)]
    return max(ids + [0]) + 1


def anchor(col, row, ncols, nrows, nid, rid):
    """A chart's frame: 0-based top-left column and row, its size in columns and rows."""
    return (f'<xdr:twoCellAnchor editAs="oneCell"><xdr:from><xdr:col>{col}</xdr:col><xdr:colOff>0</xdr:colOff>'
            f'<xdr:row>{row}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from><xdr:to><xdr:col>{col + ncols}</xdr:col>'
            f'<xdr:colOff>0</xdr:colOff><xdr:row>{row + nrows}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:to>'
            '<xdr:graphicFrame macro="">'
            f'<xdr:nvGraphicFramePr><xdr:cNvPr id="{nid}" name="Chart {nid - 1}"/><xdr:cNvGraphicFramePr/>'
            '</xdr:nvGraphicFramePr><xdr:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/></xdr:xfrm><a:graphic>'
            '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart">'
            '<c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" '
            f'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="{rid}"/>'
            "</a:graphicData></a:graphic></xdr:graphicFrame><xdr:clientData/></xdr:twoCellAnchor>")


def _put_tab(pkg, name, sh, charts):
    """The tab at the end, with its charts (one drawing, an anchor each) and notes (comments + VML).
    charts = [(chart xml, col, row, ncols, nrows)] (0-based column and row of the top-left corner)."""
    part = pkg.add_sheet(name, "")
    drid = lrid = None
    if charts:
        dpart = f"xl/drawings/drawing{pkg.free('xl/drawings/drawing{}.xml')}.xml"
        anchors = []
        for i, (xml, col, row, nc, nr) in enumerate(charts):
            cpart = f"xl/charts/chart{pkg.free('xl/charts/chart{}.xml')}.xml"
            pkg.put(cpart, xml)
            pkg.content_override(cpart, CT["chart"])
            anchors.append(anchor(col, row, nc, nr, i + 2, pkg.attach(dpart, "chart", cpart)))
        pkg.put(dpart, '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                       '<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" '
                       'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">' + "".join(anchors) + "</xdr:wsDr>")
        pkg.content_override(dpart, CT["drawing"])
        drid = pkg.attach(part, "drawing", dpart)
    if sh.comments:
        pkg.content_default("vml", "application/vnd.openxmlformats-officedocument.vmlDrawing")
        cn, vn = pkg.free("xl/comments{}.xml"), pkg.free("xl/drawings/vmlDrawing{}.vml")
        cx, vml = comments_parts(sh.comments, _next_vml_id(pkg))
        pkg.put(f"xl/comments{cn}.xml", cx)
        pkg.put(f"xl/drawings/vmlDrawing{vn}.vml", vml)
        lrid = pkg.attach(part, "vml", f"xl/drawings/vmlDrawing{vn}.vml")
        pkg.attach(part, "comments", f"xl/comments{cn}.xml", CT["comments"])
    pkg.put(part, sh.xml(drid, lrid))


def order(before, ours):
    """The tab order after a rebuild: every other tab where it was, each of ours back at its old index, a new one of
    ours after the one before it in TABS (else after README, else first)."""
    out = [n for n in before if n not in ours]
    for n in sorted((n for n in ours if n in before), key=before.index):
        out.insert(min(before.index(n), len(out)), n)
    for k, n in enumerate(ours):
        if n in out:
            continue
        prev = next((p for p in reversed(ours[:k]) if p in out), None)
        at = out.index(prev) + 1 if prev else (out.index("README") + 1 if "README" in out else 0)
        out.insert(at, n)
    return out


def _reorder(pkg, names):
    """Put the <sheet> tags in this order; sheet-scoped names (localSheetId), activeTab and firstSheet follow their
    sheets (model-summary's tabkit.move_first, for any order)."""
    wb = pkg.text("xl/workbook.xml")
    tags = re.findall(r"<sheet\b[^>]*/>", wb)
    by = {n: next(t for t in tags if f'name="{esc(n)}"' in t) for n in names}
    new = [by[n] for n in names]
    body = re.search(r"<sheets>(.*?)</sheets>", wb, re.S)
    wb = wb[:body.start(1)] + "".join(new) + wb[body.end(1):]
    pos = {tags.index(t): k for k, t in enumerate(new)}
    wb = re.sub(r'(<definedName\b[^>]*?localSheetId=")(\d+)(")',
                lambda mm: f"{mm.group(1)}{pos[int(mm.group(2))]}{mm.group(3)}", wb)
    wb = re.sub(r'\b(activeTab|firstSheet)="(\d+)"', lambda mm: f'{mm.group(1)}="{pos[int(mm.group(2))]}"', wb)
    pkg.put("xl/workbook.xml", wb)


def write(src, dst, tabs):
    """tabs = {name: (W, charts)} for some of TABS, every W sharing one Styles (book.styles(src)). Replaces those tabs
    in a copy of src saved to dst; every other part must be byte-identical, else dst is deleted and the run stops."""
    if os.path.abspath(src) == os.path.abspath(dst):
        raise SystemExit("track-book: the output must be a copy, not the workbook itself")
    assert tabs and set(tabs) <= set(TABS), f"write() takes track-book's tabs only, got {sorted(tabs)}"
    sts = {id(w.st): w.st for w, _ in tabs.values()}
    assert len(sts) == 1, "every tab must be written with the one Styles of the workbook"
    pkg = Package(src)
    before = [s[0] for s in pkg.sheets()]
    names = [n for n in TABS if n in tabs]
    for n in names:
        if n in before:
            pkg.remove_sheet(n)
    for n in names:
        w, charts = tabs[n]
        w.sh.comments = w.notes
        _put_tab(pkg, n, w.sh, charts)
    _reorder(pkg, order(before, [n for n in TABS if n in before or n in names]))
    pkg.put("xl/styles.xml", next(iter(sts.values())).render())
    pkg.finish()
    pkg.save(dst)
    bad = changed_parts(src, dst, tab_parts(src, names) | tab_parts(dst, names))
    if bad:
        os.remove(dst)
        raise SystemExit("track-book: the build changed parts it must not touch: " + ", ".join(bad))
    return dst
