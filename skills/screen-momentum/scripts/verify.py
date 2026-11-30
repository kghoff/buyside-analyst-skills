# Copied from skills/model-momentum/scripts/verify.py (shared helper; keep in sync).
"""(Changes: book.TABS instead of one tab; no expected values (the tabs hold typed values, not formulas); the PNG is
of the Screen tab alone, rendered from a Screen-only copy, so no title search or page count is relied on.)
Recalculate the built workbook in LibreOffice and check it:
- it opens and recalculates, and each of the four tabs is there;
- no error values on the four tabs (#N/A included: the screen writes "n/a" text, never an error);
- every other part of the workbook is byte-identical to the input (the old tabs' parts may change or go);
- a PNG of the Screen tab for Claude to look at (if it cannot be made, "png" says why; verify does not fail on it).

usage: python3 verify.py --workbook <research_dir>/_momentum.xlsx --out W/out.xlsx --work W"""
import argparse
import json
import os
import zipfile

import openpyxl

import book
import lo

ALLOWED = {"xl/workbook.xml", "xl/_rels/workbook.xml.rels", "[Content_Types].xml", "xl/styles.xml", "xl/calcChain.xml",
           "docProps/app.xml"}
ERRORS = {"#NULL!", "#DIV/0!", "#VALUE!", "#REF!", "#NAME?", "#NUM!", "#N/A", "#SPILL!", "#CALC!"}


def screen_png(rec, work):
    """The Screen tab as a PNG: a temp copy holding only Screen (our own derived file, deleted after), one page."""
    tmp = os.path.join(work, "verify", "screen_only.xlsx")
    wb = openpyxl.load_workbook(rec)
    for n in wb.sheetnames:
        if n != "Screen":
            del wb[n]
    wb.save(tmp)
    try:
        pdf = lo.render_pdf(tmp, os.path.join(work, "verify"))
        return lo.page_png(pdf, 0, os.path.join(work, "screen.png"))
    finally:
        os.remove(tmp)


def run(workbook, out, work):
    rec = lo.recalc(out, os.path.join(work, "verify"))
    wb = openpyxl.load_workbook(rec, read_only=True, data_only=True)
    missing = [n for n in book.TABS if n not in wb.sheetnames]
    errors = [f"{n}!{c.coordinate}" for n in book.TABS if n in wb.sheetnames for row in wb[n].iter_rows()
              for c in row if isinstance(getattr(c, "value", None), str) and c.value in ERRORS]
    wb.close()
    a, b = zipfile.ZipFile(workbook), zipfile.ZipFile(out)
    skip = ALLOWED | book.tab_parts(workbook)
    changed = [n for n in a.namelist() if n not in skip and (n not in b.namelist() or a.read(n) != b.read(n))]
    try:
        png = screen_png(rec, work)
    except Exception as e:                                # the PNG is for looking, not for passing
        png = f"not rendered: {e}"
    return {"tabs_missing": missing, "errors": errors[:30], "changed_parts": changed, "png": png,
            "recalculated": rec, "ok": not missing and not errors and not changed}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--workbook", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", required=True)
    a = ap.parse_args()
    r = run(a.workbook, a.out, a.work)
    print(json.dumps(r, indent=1, default=str))
    raise SystemExit(0 if r["ok"] else 1)
