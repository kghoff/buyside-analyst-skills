# Copied from skills/market-model/scripts/verify.py (shared helper; keep in sync).
"""(Changes from market-model's: the PNG is of the Book tab; the chart check stays and passes with no charts.
market-model's changes: only the tabs this run wrote (W/layout.json "tabs") are checked, so a rerun never compares the user's
Market DCF against defaults; links are compared as well as formulas; None and "" are equal (an empty label); every
chart on those tabs must point at a range holding a number after the recalculation; the PNG is of the Market tab, its
charts included, picked from the whole workbook's PDF (no tab deleted, so its links still resolve).)
Recalculate the built workbook in LibreOffice and check it:
- it opens and recalculates, and each tab written this run is there;
- every formula and link cell with an expected value (W/layout.json "expected") recalculates to the value Python
  worked out (relative 1e-6; text compares exactly). Date-formatted cells carry no expected value;
- no error values on the tabs written this run;
- every chart on those tabs has data: each series' values range holds at least one number;
- every other part of the workbook is byte-identical to the input (the rebuilt tabs' parts may change or go);
- a PNG of the Book tab for Claude to look at (if it cannot be made, "png" says why; verify does not fail on it).

usage: python3 verify.py --workbook <research_dir>/_book.xlsx --out W/out.xlsx --work W"""
import argparse
import json
import math
import os
import re
import zipfile

import openpyxl

import book
import lo
from xlsx import Package, unesc

ALLOWED = {"xl/workbook.xml", "xl/_rels/workbook.xml.rels", "[Content_Types].xml", "xl/styles.xml", "xl/calcChain.xml",
           "docProps/app.xml"}
ERRORS = {"#NULL!", "#DIV/0!", "#VALUE!", "#REF!", "#NAME?", "#NUM!", "#N/A", "#SPILL!", "#CALC!"}


def close(a, b):
    """market-momentum's verify.close (strings exactly, numbers to 1e-6), with None and "" equal."""
    if b is None or b == "":
        return a is None or a == ""
    if isinstance(b, str):
        return a == b
    if not isinstance(a, (int, float)) or isinstance(a, bool):
        return False
    return math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-9)


def _values(wb, ref):
    """The values of a chart's range like 'Market'!$F$117:$F$153 (one cell or a block)."""
    sheet, rng = ref.rsplit("!", 1)
    ws = wb[sheet.strip("'").replace("''", "'")]
    got = ws[rng.replace("$", "")]
    if not isinstance(got, tuple):
        return [got.value]
    return [c.value for row in got for c in (row if isinstance(row, tuple) else (row,))]


def charts_with_data(out, rec, tabs):
    """(number of charts on these tabs, [chart part: range for each series holding no number])."""
    pkg = Package(out)
    wb = openpyxl.load_workbook(rec, data_only=True)
    parts = sorted(p for p in book.tab_parts(out, tabs) if p.startswith("xl/charts/chart") and p.endswith(".xml"))
    empty = []
    for part in parts:
        for f in re.findall(r"<c:(?:val|yVal)><c:numRef><c:f>(.*?)</c:f>", pkg.text(part)):
            if not any(isinstance(v, (int, float)) and not isinstance(v, bool) for v in _values(wb, unesc(f))):
                empty.append(f"{part}: {unesc(f)}")
    wb.close()
    return len(parts), empty


def tab_png(rec, work, name):
    """One tab as a PNG (market-momentum's screen_png with the tab as a parameter). The whole recalculated workbook is
    rendered, one page per tab (SinglePageSheets), and the tab's page is picked by its place in the tab order: a copy
    without the other tabs would turn Market's links to Earnings vs Multiple into #REF!, and LibreOffice prints
    hidden tabs too."""
    names = book.sheet_names(rec)
    pdf = lo.render_pdf(rec, os.path.join(work, "verify"))
    import fitz
    with fitz.open(pdf) as doc:
        pages = len(doc)
    if pages != len(names):
        raise RuntimeError(f"{pages} PDF pages for {len(names)} tabs; cannot tell which page is {name}")
    return lo.page_png(pdf, names.index(name), os.path.join(work, f"{name.lower().replace(' ', '_')}.png"))


def run(workbook, out, work):
    lay = json.load(open(os.path.join(work, "layout.json")))      # no record = nothing to check: stop
    tabs, expected = lay["tabs"], lay["expected"]
    rec = lo.recalc(out, os.path.join(work, "verify"))
    wb = openpyxl.load_workbook(rec, data_only=True)
    missing = [n for n in tabs if n not in wb.sheetnames]
    errors = [f"{n}!{c.coordinate}" for n in tabs if n in wb.sheetnames for row in wb[n].iter_rows()
              for c in row if isinstance(getattr(c, "value", None), str) and c.value in ERRORS]
    failed = [{"cell": f"{n}!{ref}", "got": wb[n][ref].value, "want": want} for n in tabs if n in wb.sheetnames
              for ref, want in expected.get(n, {}).items() if not close(wb[n][ref].value, want)]
    checked = sum(len(expected.get(n, {})) for n in tabs)
    wb.close()
    n_charts, empty = charts_with_data(out, rec, tabs)
    a, b = zipfile.ZipFile(workbook), zipfile.ZipFile(out)
    skip = ALLOWED | book.tab_parts(workbook, tabs)
    changed = [n for n in a.namelist() if n not in skip and (n not in b.namelist() or a.read(n) != b.read(n))]
    try:
        png = tab_png(rec, work, "Book") if "Book" in tabs else "not rendered: the Book tab was not written"
    except Exception as e:                                # the PNG is for looking, not for passing
        png = f"not rendered: {e}"
    return {"tabs": tabs, "tabs_missing": missing, "checked": checked, "failed": failed[:30], "errors": errors[:30],
            "charts": n_charts, "empty_charts": empty, "changed_parts": changed, "png": png, "recalculated": rec,
            "ok": not missing and not failed and not errors and not empty and not changed}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--workbook", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", required=True)
    a = ap.parse_args()
    r = run(a.workbook, a.out, a.work)
    print(json.dumps(r, indent=1, default=str))
    raise SystemExit(0 if r["ok"] else 1)
