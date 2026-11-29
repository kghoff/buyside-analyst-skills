"""Growth shading on MOD (R-143): conditional formats on every "% yoy" and "% 2 year" row, green fill when growth
accelerates, red when it decelerates. The book: "over years the shading tracks the multiple closely".

Accelerating = this period's growth above the period before's: a quarter against the previous quarter (Q1 against
last year's Q4, skipping the FY and spacer columns), a fiscal year against the previous fiscal year. Equal or blank =
no shade. Only years that have quarter columns are shaded; annual-only estimate years (2027E | spacer | 2028E) are
left for model-forecast's add_quarters, which extends these rules when it gives those years their quarters.

The rules are live expression rules (they follow the numbers as actuals and the forecast change), written as raw XML
straight into the saved file after safe_save (openpyxl never saves the user's file; safe_save can't carry them), and
only MOD's sheet part and styles.xml change. The formulas name no row: INDEX($1:$1048576, ROW(), COLUMN() - k) reads
the cell k columns left on the cell's own row. A later skill's row move (model-kpis inserting its section above the
balance sheet) shifts the ranges but never the formula text in a conditional format, so a formula naming E5 would
compare the wrong rows after it. Rows are found by their column-B label at every run. Each formula carries MARK, which
is how a rerun (and add_quarters) knows a rule is this skill's: a rerun removes only rules with MARK and never touches
the user's. Fills only, never the font: MOD's font colours (blue typed, black formula, green link) keep their meaning."""
import os
import re

from openpyxl.utils import get_column_letter as L

from periods import Periods
from xlsx import Package, esc, unesc

LABELS = ("% yoy", "% 2 year")
MARK = 'N("model-ratios growth shading")=0'                     # always TRUE; marks the rule as this skill's
GREEN, RED = "FFC6EFCE", "FFFFC7CE"                              # Excel's soft "good" / "bad" fills
DXF = '<dxf><fill><patternFill patternType="solid"><fgColor rgb="{0}"/><bgColor rgb="{0}"/></patternFill></fill></dxf>'
# what comes after <conditionalFormatting> in a worksheet (schema order)
AFTER_CF = ("dataValidations", "hyperlinks", "printOptions", "pageMargins", "pageSetup", "headerFooter", "rowBreaks",
            "colBreaks", "customProperties", "cellWatches", "ignoredErrors", "smartTags", "drawing", "legacyDrawing",
            "legacyDrawingHF", "picture", "oleObjects", "controls", "webPublishItems", "tableParts", "extLst")
CF_BLOCK = re.compile(r"<conditionalFormatting\b[^>]*?(?:/>|>.*?</conditionalFormatting>)", re.S)
CF_RULE = re.compile(r"<cfRule\b[^>]*?(?:/>|>.*?</cfRule>)", re.S)


def previous(p, c):
    """The column this period's growth is compared with, or None."""
    q, y, _ = p.cols[c]
    return p.find(0, y - 1) if q == 0 else p.qoq(c)


def plan(ws):
    """[(row, [columns], offset to the comparison column)]: one entry per growth row and comparison distance (1 for
    Q2-Q4, 3 for Q1 in the house layout, 6 for a fiscal year), so each block's relative formula holds for every cell."""
    p = Periods(ws)
    with_quarters = {y for q, y, _ in p.cols.values() if q}
    by_offset = {}
    for c in sorted(p.cols):
        k = previous(p, c) if p.cols[c][1] in with_quarters else None
        if k:
            by_offset.setdefault(c - k, []).append(c)
    rows = [r for r in range(1, ws.max_row + 1) if isinstance(ws.cell(r, 2).value, str) and ws.cell(r, 2).value.strip() in LABELS]
    return [(r, cols, off) for r in rows for off, cols in sorted(by_offset.items())]


def _areas(r, cols):
    runs = []
    for c in cols:
        if runs and runs[-1][1] == c - 1:
            runs[-1][1] = c
        else:
            runs.append([c, c])
    return " ".join(f"{L(a)}{r}" if a == b else f"{L(a)}{r}:{L(b)}{r}" for a, b in runs)


def formula(off, op):
    this, prev = "INDEX($1:$1048576,ROW(),COLUMN())", f"INDEX($1:$1048576,ROW(),COLUMN()-{off})"
    return f"AND({MARK},COUNT({this},{prev})=2,{this}{op}{prev})"


def is_ours(rule_xml):
    return any(MARK in unesc(f) for f in re.findall(r"<formula>(.*?)</formula>", rule_xml, re.S))


def strip_ours(xml):
    """Remove every cfRule carrying MARK (and a block left with no rule); the user's rules stay as they are."""
    def block(m):
        b = m.group(0)
        if not is_ours(b):
            return b
        b = CF_RULE.sub(lambda r: "" if is_ours(r.group(0)) else r.group(0), b)
        return b if "<cfRule" in b else ""
    return CF_BLOCK.sub(block, xml)


def _dxf_ids(styles):
    """(styles.xml, green dxf id, red dxf id), appending the two dxfs only when styles.xml doesn't have them."""
    m = re.search(r"<dxfs\b([^>]*?)(?:/>|>(.*?)</dxfs>)", styles, re.S)
    have = re.findall(r"<dxf\b[^>]*?(?:/>|>.*?</dxf>)", (m.group(2) or "") if m else "", re.S)
    ids, add = [], []
    for rgb in (GREEN, RED):
        x = DXF.format(rgb)
        if x in have:
            ids.append(have.index(x))
        else:
            ids.append(len(have) + len(add))
            add.append(x)
    if add:
        body = "".join(have + add)
        el = f'<dxfs count="{len(have) + len(add)}">{body}</dxfs>'
        if m:
            styles = styles[:m.start()] + el + styles[m.end():]
        else:
            at = re.search(r"</cellStyles>|<cellStyles\b[^>]*/>", styles)
            at = at.end() if at else re.search(r"<tableStyles\b|<colors\b|<extLst\b|</styleSheet>", styles).start()
            styles = styles[:at] + el + styles[at:]
    return styles, ids[0], ids[1]


def write(pkg, part, rules):
    """Replace this skill's rules on the sheet `part` of a raw package with `rules` (from plan)."""
    xml = strip_ours(pkg.text(part))
    styles, up, down = _dxf_ids(pkg.text("xl/styles.xml"))
    prio = max([int(p) for p in re.findall(r'<cfRule\b[^>]*priority="(\d+)"', xml)] + [0])
    blocks = []
    for r, cols, off in rules:
        rs = ""
        for dxf, op in ((up, ">"), (down, "<")):
            prio += 1
            rs += f'<cfRule type="expression" dxfId="{dxf}" priority="{prio}"><formula>{esc(formula(off, op))}</formula></cfRule>'
        blocks.append(f'<conditionalFormatting sqref="{_areas(r, cols)}">{rs}</conditionalFormatting>')
    last = list(CF_BLOCK.finditer(xml))
    if last:
        i = last[-1].end()
    else:
        pos = [m.start() for t in AFTER_CF for m in [re.search(rf"<{t}\b", xml)] if m]
        i = min(pos) if pos else xml.rindex("</worksheet>")
    pkg.put(part, xml[:i] + "".join(blocks) + xml[i:])
    if rules:
        pkg.put("xl/styles.xml", styles)


def fix(path, rules, tab="MOD"):
    """Write `rules` into the saved workbook at `path`: MOD's sheet part and styles.xml change, every other part is
    copied byte for byte."""
    pkg = Package(path)
    part = {name: p for name, _, _, p in pkg.sheets()}[tab]
    write(pkg, part, rules)
    pkg.save(path + ".cf.tmp")
    os.replace(path + ".cf.tmp", path)
