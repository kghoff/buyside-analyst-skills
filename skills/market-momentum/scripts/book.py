# skills/market-momentum/scripts/book.py
"""The dedicated workbook, <research_dir>/_market.xlsx (spec 3.2), shared with market-model, updated in place.

Once it exists the workbook is the user's: only this skill's four tabs (TABS) are replaced, by XML-part edits with
the house Package writer, and every other part must come out byte-identical (write() checks, and deletes its output
when anything else changed). Replaced tabs go back to the position they had, so a tab the user moved stays put.
The README tab is ours only on the first run (create; the shared README both skills write when they create the
workbook); after that it is the user's like any other tab.

What a rerun carries over is read from the workbook itself (read_state): the yellow Notes cells by GICS code, and the
Tracker's quadrant and forward P/E columns, one per universe snapshot. Columns are found by header text, never by
fixed position."""
import os
import re

from tabkit import changed_parts
from xlsx import Package, Styles, comments_parts, esc, relpath_of, resolve

TABS = ("Screen", "Industry Groups", "Leaders & Laggards", "Tracker")
NOTES_TABS = ("Screen", "Industry Groups")
Q_HEAD, PE_HEAD = "Quadrant {}", "Fwd P/E {}"            # the Tracker's dated column headers
_Q_RE, _PE_RE = re.compile(r"^Quadrant (\d{4}-\d\d-\d\d)$"), re.compile(r"^Fwd P/E (\d{4}-\d\d-\d\d)$")
CODE_RE = re.compile(r"^\d{2,8}$")
README = (
    "The pulse of the market (market-momentum and market-model)",
    "",
    "Market (market-model): where the S&P 500's valuation stands: NTM and trailing EPS and P/E, the implied WACC and "
    "equity risk premium on a fixed median company, the P/E and ERP reads and the regime, revisions, the history since "
    "1991. Market DCF (market-model): your 30-year market DCF sandbox, written once and never rebuilt. Earnings vs "
    "Multiple (market-model): the S&P 500's yearly price move split into earnings and multiple since 1991, as live "
    "formulas.",
    "",
    "Screen, Industry Groups, Leaders & Laggards, Tracker (market-momentum): every GICS sub-industry and industry group "
    "ranked on the book's three measures, grouped by quadrant; the leaders and laggards; each group's quadrant and "
    "forward P/E per snapshot.",
    "",
    "Each skill rebuilds only its own tabs (Market DCF only on --reset-dcf). Yellow cells are yours and are kept. Any "
    "other tab, this one included, is yours: neither skill touches it.",
)


def create(path):
    """A new workbook with only the README tab. Only when the file does not exist (openpyxl makes a new file of our
    own here, never the user's)."""
    if os.path.exists(path):
        raise SystemExit(f"market-momentum: {path} exists; create() makes a new workbook only")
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


def _code(v):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        v = str(int(v))
    v = str(v or "").strip()
    return v if CODE_RE.match(v) else None


def _header(rows, *need):
    """(row index, {header text: column index}) of the first row holding every needed header."""
    for i, row in enumerate(rows):
        cols = {str(v).strip(): j for j, v in enumerate(row) if v is not None}
        if all(n in cols for n in need):
            return i, cols
    return None, {}


def read_state(path):
    """{"notes": {code: text}, "tracker": {"dates", "quadrant": {code: {date: q}}, "pe": {code: {date: x}},
    "names": {code: name}, "levels": {code: level}}, "order": [sheet names]}. The Screen / Industry Groups Notes are
    the user's word for the groups listed there (an emptied cell stays empty); the Tracker's Notes column is read for
    the groups no longer listed."""
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    state = {"notes": {}, "tracker": {"dates": [], "quadrant": {}, "pe": {}, "names": {}, "levels": {}},
             "order": list(wb.sheetnames)}
    listed = set()
    for name in NOTES_TABS:
        if name not in wb.sheetnames:
            continue
        rows = list(wb[name].iter_rows(values_only=True))
        i, cols = _header(rows, "Code", "Notes")
        if i is None:
            continue
        for row in rows[i + 1:]:
            code = _code(row[cols["Code"]] if cols["Code"] < len(row) else None)
            if not code:
                continue
            listed.add(code)
            note = row[cols["Notes"]] if cols["Notes"] < len(row) else None
            if note not in (None, ""):
                state["notes"][code] = str(note)
    if "Tracker" in wb.sheetnames:
        rows = list(wb["Tracker"].iter_rows(values_only=True))
        i, cols = _header(rows, "Code", "Level")
        if i is not None:
            T = state["tracker"]
            qcol = {(_Q_RE.match(h) or [None, None])[1]: j for h, j in cols.items() if _Q_RE.match(h)}
            pcol = {(_PE_RE.match(h) or [None, None])[1]: j for h, j in cols.items() if _PE_RE.match(h)}
            T["dates"] = sorted(set(qcol) | set(pcol))
            get = lambda row, j: row[j] if j is not None and j < len(row) else None   # noqa: E731
            for row in rows[i + 1:]:
                code = _code(get(row, cols["Code"]))
                if not code:
                    continue
                T["names"][code] = get(row, cols.get("Name"))
                T["levels"][code] = get(row, cols["Level"])
                for d, j in qcol.items():
                    if get(row, j) not in (None, ""):
                        T["quadrant"].setdefault(code, {})[d] = str(get(row, j))
                for d, j in pcol.items():
                    v = get(row, j)
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        T["pe"].setdefault(code, {})[d] = v
                note = get(row, cols.get("Notes"))
                if code not in listed and note not in (None, ""):
                    state["notes"][code] = str(note)
    wb.close()
    return state


def merge_tracker(tracker, today, as_of):
    """The Tracker with this snapshot's column: today = {code: {"quadrant", "pe", "name", "level"}}. A new snapshot
    adds a column; a rerun on the same snapshot replaces it (a group not measured today loses that date's value)."""
    Q = {c: {d: v for d, v in h.items() if d != as_of} for c, h in tracker.get("quadrant", {}).items()}
    P = {c: {d: v for d, v in h.items() if d != as_of} for c, h in tracker.get("pe", {}).items()}
    names, levels = dict(tracker.get("names", {})), dict(tracker.get("levels", {}))
    for c, x in today.items():
        Q.setdefault(c, {})[as_of] = x["quadrant"]
        if x.get("pe") is not None:
            P.setdefault(c, {})[as_of] = x["pe"]
        names[c], levels[c] = x.get("name") or names.get(c), x.get("level") or levels.get(c)
    return {"dates": sorted(set(tracker.get("dates", [])) | {as_of}), "quadrant": Q, "pe": P, "names": names,
            "levels": levels}


def tab_parts(path):
    """Every part hanging off our tabs, followed recursively (sheet -> comments / vml / drawing -> charts). Copied
    from model-momentum's verify.py, for TABS instead of its one tab."""
    pkg = Package(path)
    todo = [p for n, _, _, p in pkg.sheets() if n in TABS]
    seen = set()
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen |= {p, relpath_of(p)}
        todo += [resolve(p, t) for _, (_, t) in pkg.rels(relpath_of(p)).items() if "TargetMode" not in t]
    return seen


def _next_vml_id(pkg):
    """Copied from model-momentum's build_parts.next_vml_id: the first free VML shape-id block."""
    ids = [int(x) for p, data in pkg.parts.items() if p.endswith(".vml")
           for d in re.findall(rb'idmap\b[^>]*\bdata="([\d,\s]+)"', data) for x in re.findall(rb"\d+", d)]
    return max(ids + [0]) + 1


def _put_tab(pkg, name, sh):
    """Add the tab at the end with its notes (comments + VML), as model-momentum's build_parts.write_parts does
    without charts."""
    part = pkg.add_sheet(name, "")
    lrid = None
    if sh.comments:
        from xlsx import CT
        pkg.content_default("vml", "application/vnd.openxmlformats-officedocument.vmlDrawing")
        cn, vn = pkg.free("xl/comments{}.xml"), pkg.free("xl/drawings/vmlDrawing{}.vml")
        cx, vml = comments_parts(sh.comments, _next_vml_id(pkg))
        pkg.put(f"xl/comments{cn}.xml", cx)
        pkg.put(f"xl/drawings/vmlDrawing{vn}.vml", vml)
        lrid = pkg.attach(part, "vml", f"xl/drawings/vmlDrawing{vn}.vml")
        pkg.attach(part, "comments", f"xl/comments{cn}.xml", CT["comments"])
    pkg.put(part, sh.xml(None, lrid))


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
    """tabs = {name: W} for each of TABS, all sharing one Styles (book.styles(src)). Replaces our tabs in a copy of
    src saved to dst; every other part must be byte-identical, else dst is deleted and the run stops."""
    if os.path.abspath(src) == os.path.abspath(dst):
        raise SystemExit("market-momentum: the output must be a copy, not the workbook itself")
    assert set(tabs) == set(TABS), f"write() takes exactly the four tabs, got {sorted(tabs)}"
    st = {id(w.st): w.st for w in tabs.values()}
    assert len(st) == 1, "every tab must be written with the one Styles of the workbook"
    st = next(iter(st.values()))
    pkg = Package(src)
    before = [s[0] for s in pkg.sheets()]
    for n in TABS:
        if n in before:
            pkg.remove_sheet(n)
    for n in TABS:
        tabs[n].sh.comments = tabs[n].notes
        _put_tab(pkg, n, tabs[n].sh)
    _reorder(pkg, order(before, TABS))
    pkg.put("xl/styles.xml", st.render())
    pkg.finish()
    pkg.save(dst)
    bad = changed_parts(src, dst, tab_parts(src) | tab_parts(dst))
    if bad:
        os.remove(dst)
        raise SystemExit("market-momentum: the build changed parts it must not touch: " + ", ".join(bad))
    return dst
