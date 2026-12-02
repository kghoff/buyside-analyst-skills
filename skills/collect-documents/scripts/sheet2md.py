#!/usr/bin/env python3
"""Spreadsheet exports dropped into Sellside Research (a data vendor's consensus, estimates, targets or valuation grid,
or any .xlsx / .csv a reader should see) -> one Markdown document the agents read like a converted PDF.

Every worksheet becomes tables: empty rows and columns dropped; the wide rows before the first row holding two or more
numbers are the header (a group label over merged columns is carried right across them); a lone text cell starts a new
section (`####`) whose table repeats the header; numbers print with commas and one decimal above 1,000, else two
decimals; dates as YYYY-MM-DD. Two shapes get a normalised copy in front of the raw tables because other skills parse
them: a broker table (a firm column plus a target column) is rewritten with the header words `Firm | Analyst | Date |
Consensus Status | Rating | Normalized Rating | Price Target | Implied return % | Action` (model-consensus's
supplement.py reads firm, date, rating, price target, action), and its Average / Mean / Median / High / Low target rows
become a two-column consensus-target table.
A workbook whose cells are formulas without cached values (an add-in export) is refused: re-export it as values.

usage: python3 sheet2md.py peek FILE             JSON {sheets, firstLines, note}: what Claude reads to name the document
       python3 sheet2md.py pending DIR           registered Sellside Research sheets with no Markdown copy yet
       python3 sheet2md.py convert DIR ID        write <tier>/_md/<label>.md, add it to the manifest, re-render _manifest.md
Code only; no vendor names (a DXCM-style example at most).
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.realpath(__file__))
CATEGORY = "Sellside Research"
SHEET_EXT = (".xlsx", ".xlsm", ".csv")
# header words supplement.py parses (lower-cased: firm, date, rating / recommendation, price target, action)
BROKER_COLS = [("Firm", r"^(broker|firm|analyst firm|broker name|contributor|house)$"),
               ("Analyst", r"^analyst( name)?$"),
               ("Date", r"^(date|last change|last changed|as of|last updated?|published|publication date|rating date)$"),
               ("Consensus Status", r"^(consensus status|status)$"),
               ("Rating", r"^(analyst rating|rating|recommendation|rec\.?|current rating)$"),
               ("Normalized Rating", r"^(normali[sz]ed rating|standard rating)$"),
               ("Price Target", r"^(target price|price target|target|pt|tp|current target( price)?)$"),
               ("Implied return %", r"^(current implied return|implied return( %)?|upside( %)?)$"),
               ("Action", r"^(rating action|action)$")]
SUMMARY = [("average", "Mean target"), ("mean", "Mean target"), ("median", "Median target"),
           ("high", "High target"), ("highest", "High target"), ("max", "High target"),
           ("low", "Low target"), ("lowest", "Low target"), ("min", "Low target")]


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def fmt(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, (dt.datetime, dt.date)):
        return v.strftime("%Y-%m-%d")
    if is_num(v):
        if isinstance(v, float) and v != v:
            return ""
        a = abs(v)
        if a < 5e-7:
            return "0"
        s = f"{v:,.1f}" if a >= 1000 else f"{v:.2f}"
        return re.sub(r"\.?0+$", "", s) if "." in s else s
    return re.sub(r"\s+", " ", str(v)).replace("|", "/").strip()


def formulas_without_values(path):
    """True for a workbook whose sheets hold more formulas than stored values (an add-in export: nothing to read)."""
    if not path.lower().endswith((".xlsx", ".xlsm")):
        return False
    with zipfile.ZipFile(path) as z:
        xml = b"".join(z.read(n) for n in z.namelist() if n.startswith("xl/worksheets/sheet"))
    formulas = xml.count(b"<f>") + xml.count(b"<f ")
    return formulas > 0 and formulas > len(re.findall(rb"<v>[^<]", xml))


MAX_ROWS, MAX_COLS = 400, 120  # a sheet past this (a vendor's full model tab) is a dataset, not a document to read


def read(path):
    """[(sheet title, rows)] with empty rows and columns dropped; a CSV is one sheet named after the file.
    A sheet over MAX_ROWS x MAX_COLS is replaced by a one-line note: a reader agent is given whole files, and a
    1,400-row model tab would swamp its group; the tab stays in the spreadsheet, which model-street reads."""
    if path.lower().endswith(".csv"):
        with open(path, newline="", encoding="utf-8-sig") as f:
            rows = [[_cell(c) for c in r] for r in csv.reader(f)]
        sheets = [(os.path.splitext(os.path.basename(path))[0], rows)]
    else:
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        sheets = [(ws.title, [list(r) for r in ws.iter_rows(values_only=True)]) for ws in wb.worksheets]
        wb.close()
    out = []
    for title, rows in sheets:
        rows = [r for r in rows if any(c is not None and str(c).strip() != "" for c in r)]
        if not rows:
            continue
        width = max(len(r) for r in rows)
        rows = [list(r) + [None] * (width - len(r)) for r in rows]
        keep = [j for j in range(width) if any(r[j] is not None and str(r[j]).strip() != "" for r in rows)]
        if len(rows) > MAX_ROWS or len(keep) > MAX_COLS:
            out.append((title, [[f"[Sheet not converted: {len(rows)} rows x {len(keep)} columns, a dataset rather than a "
                                 "page; read it from the spreadsheet itself (model-street reads vendor models)]"]]))
            continue
        out.append((title, [[r[j] for j in keep] for r in rows]))
    return out


def _cell(s):
    s = s.strip()
    if s == "":
        return None
    try:
        return float(s.replace(",", "")) if re.fullmatch(r"-?[\d,]*\.?\d+", s) else s
    except ValueError:
        return s


def _filled(r):
    return [j for j, c in enumerate(r) if c is not None and str(c).strip() != ""]


def split_rows(rows):
    """(meta lines, header rows, body rows). Header rows sit before the first row holding two or more numbers: a wide
    row (three or more cells), or a group label over the data columns (nothing in column 0, where a metadata key
    such as "Ticker" would sit). A lone text cell just above the data is a section label and belongs to the body."""
    first = next((i for i, r in enumerate(rows) if sum(is_num(c) for c in r) >= 2), len(rows))
    kinds = []
    for r in rows[:first]:
        f = _filled(r)
        kinds.append("header" if len(f) >= 3 or (f and f[0] != 0) else "meta")
    last_header = max((i for i, k in enumerate(kinds) if k == "header"), default=-1)
    start = first
    while start - 1 > last_header and start - 1 >= 0 and kinds[start - 1] == "meta" and len(_filled(rows[start - 1])) == 1 \
            and isinstance(rows[start - 1][_filled(rows[start - 1])[0]], str):
        start -= 1
    meta = [r for r, k in zip(rows[:start], kinds[:start]) if k == "meta"]
    header = [r for r, k in zip(rows[:start], kinds[:start]) if k == "header"]
    return meta, header, rows[start:]


def join_header(header, width):
    """One header label per column. A group label (a merged cell over several period columns) sits in a sparse row
    above the first dense one: carry it right until the next label, so every column names its metric."""
    dense = [sum(1 for c in h if fmt(c)) >= 0.6 * width for h in header]
    k = dense.index(True) if True in dense else len(header)
    header = [list(h) + [None] * (width - len(h)) for h in header]
    for h in header[:k]:
        last = None
        for j in range(1, width):
            if fmt(h[j]):
                last = h[j]
            elif last is not None:
                h[j] = last
    cols = []
    for j in range(width):
        parts = [fmt(h[j]) for h in header if fmt(h[j])]
        cols.append(" ".join(dict.fromkeys(parts)))
    if cols and not cols[0]:
        cols[0] = "Line item"
    return cols


def table(cols, body):
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(fmt(c) for c in r) + " |" for r in body]
    return lines


def sheet_md(title, rows):
    meta, header, body = split_rows(rows)
    width = max(len(r) for r in rows)
    out = [f"### {title}", ""]
    for r in meta:
        cells = [fmt(c) for c in r if fmt(c)]
        if cells:
            out.append("- " + (": ".join([cells[0], " ".join(cells[1:])]) if len(cells) > 1 else cells[0]))
    if meta:
        out.append("")
    cols = join_header(header, width) if header else [f"col{j + 1}" for j in range(width)]
    buf = []

    def flush():
        if buf:
            out.extend(table(cols, buf) + [""])
        buf.clear()
    for r in body:
        cells = [c for c in r if c is not None and str(c).strip() != ""]
        if len(cells) == 1 and isinstance(cells[0], str) and not any(is_num(c) for c in r):
            flush()
            out += [f"#### {cells[0].strip()}", ""]
            continue
        buf.append(r)
    flush()
    return out


def broker_block(sheets):
    """The normalised broker table and consensus-target table from any sheet with a firm column and a target column."""
    out = []
    for title, rows in sheets:
        hi = next((i for i, r in enumerate(rows)
                   if any(isinstance(c, str) and re.fullmatch(BROKER_COLS[0][1], c.strip().lower()) for c in r)
                   and any(isinstance(c, str) and re.fullmatch(BROKER_COLS[6][1], c.strip().lower()) for c in r)), None)
        if hi is None:
            continue
        col = {}
        for j, c in enumerate(rows[hi]):
            if not isinstance(c, str):
                continue
            for name, pat in BROKER_COLS:
                if name not in col and re.fullmatch(pat, c.strip().lower()):
                    col[name] = j
        names = [n for n, _ in BROKER_COLS if n in col]
        acts, cons = [], {}
        for r in rows[hi + 1:]:
            firm = fmt(r[col["Firm"]]) if col["Firm"] < len(r) else ""
            if not firm:
                continue
            pt = r[col["Price Target"]] if col["Price Target"] < len(r) else None
            if firm.lower() in dict(SUMMARY):
                if is_num(pt):
                    cons[firm.lower()] = pt
                continue
            if "Rating" in col and not fmt(r[col["Rating"]] if col["Rating"] < len(r) else None):
                continue
            acts.append([fmt(r[col[n]] if col[n] < len(r) else None) for n in names])
        if not acts:
            continue
        out += [f"### Broker ratings and targets ({title})", "",
                "Each broker's latest rating and target as the export carries them, in the columns the consensus skill reads.", ""]
        out += table(names, acts) + [""]
        block = [f"| {lab} | {fmt(cons[k])} |" for k, lab in SUMMARY if k in cons]
        if block:
            out += ["### Consensus target (as the export prints it)", "", "| Item | Value |", "|---|---|"] + block + [""]
    return out


def to_markdown(path, title=None):
    if formulas_without_values(path):
        raise SystemExit(f"{os.path.basename(path)}: its cells are formulas with no stored values (an add-in export). "
                         "Re-export it as values and drop that file in instead.")
    sheets = read(path)
    if not sheets:
        raise SystemExit(f"{os.path.basename(path)}: no data in any sheet")
    lines = [f"# {title or os.path.splitext(os.path.basename(path))[0]}", "",
             f"Converted from the spreadsheet `{os.path.basename(path)}` ({len(sheets)} sheet{'s' if len(sheets) != 1 else ''}: "
             + ", ".join(t for t, _ in sheets) + ") by sheet2md.py: every sheet, every row, as printed. Units are the sheet's own "
             "(a unit column or a note in the sheet says which).", ""]
    lines += broker_block(sheets)
    for t, rows in sheets:
        lines += sheet_md(t, rows) + [""]
    return "\n".join(lines) + "\n"


def peek(path):
    if formulas_without_values(path):
        return {"sheets": [], "firstLines": [], "note": "formulas with no stored values (an add-in export): re-export as values"}
    sheets = read(path)
    lines = []
    for t, rows in sheets:
        for r in rows:
            cells = [fmt(c) for c in r if fmt(c)]
            if cells:
                lines.append(" | ".join(cells)[:200])
            if len(lines) >= 40:
                break
        if len(lines) >= 40:
            break
    return {"sheets": [t for t, _ in sheets], "firstLines": lines, "note": None}


def _manifest(d):
    return json.load(open(os.path.join(d, "_manifest.json"), encoding="utf-8"))


def pending(d):
    m = _manifest(d)
    out = []
    for iid, e in m.get("items", {}).items():
        if e.get("category") != CATEGORY or e.get("status") != "found":
            continue
        files = e.get("files") or []
        src = next((f for f in files if f.lower().endswith(SHEET_EXT)), None)
        if src and not any(f.endswith(".md") for f in files) and os.path.exists(os.path.join(d, src)):
            out.append({"id": iid, "file": src, "md": md_path(src)})
    return out


def md_path(src):
    head, name = src.rsplit("/", 1)
    return f"{head}/_md/{os.path.splitext(name)[0]}.md"


def convert(d, iid):
    item = next((p for p in pending(d) if p["id"] == iid), None)
    if not item:
        raise SystemExit(f"{iid} is not a pending spreadsheet in {CATEGORY}")
    m = _manifest(d)
    e = m["items"][iid]
    text = to_markdown(os.path.join(d, item["file"]), title=e.get("label"))
    out = os.path.join(d, item["md"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    e["files"] = list(e.get("files") or []) + [item["md"]]
    e["note"] = "; ".join(x for x in [e.get("note"), "Markdown converted from the spreadsheet by sheet2md.py"] if x)
    m["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")
    mp = os.path.join(d, "_manifest.json")
    with open(mp + ".tmp", "w", encoding="utf-8") as f:            # write then rename, as manifest.mjs does
        json.dump(m, f, indent=2)
    os.replace(mp + ".tmp", mp)
    subprocess.run(["node", os.path.join(HERE, "manifest.mjs"), "render", d], check=True)
    return {"id": iid, "md": item["md"], "lines": text.count("\n")}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["peek", "pending", "convert"])
    ap.add_argument("path", help="FILE for peek; the ticker folder DIR for pending / convert")
    ap.add_argument("id", nargs="?")
    a = ap.parse_args()
    if a.cmd == "peek":
        print(json.dumps(peek(a.path)))
    elif a.cmd == "pending":
        print(json.dumps(pending(a.path), indent=1))
    else:
        if not a.id:
            raise SystemExit("convert needs DIR and ID")
        print(json.dumps(convert(a.path, a.id)))


if __name__ == "__main__":
    main()
