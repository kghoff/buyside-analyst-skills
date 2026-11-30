"""First run only: the typed inputs of the course's (FE's) S&P 500 decomposition, read from the user's own copy
of the FE workbook into W/seed.json. FE's numbers are FactSet- and I/B/E/S-derived: they go into the user's workbook
only, never into the repo. Columns are found by their header text in row 33; a different layout stops, and so does
a year row whose price, NTM or trailing EPS is not a number (a file saved without cached values reads blank) or whose
Year-end is not a date; the message names the cell.
usage: python3 seed.py --fe <FE workbook.xlsx> --out W/seed.json"""
import argparse
import datetime as dt
import json
import os

import openpyxl

SHEET = "S&P DECOMP"
NEED = ("Year", "Year-end", "Price", "EPS", "EPS source", "Trailing GAAP EPS (typed)", "Fwd NTM EPS (FactSet)",
        "Price (FactSet)")
EPS_WHAT = {"FactSet": "FactSet's index aggregate of mean consensus next-twelve-month EPS at that year-end",
            "I/B/E/S linked": "I/B/E/S forward EPS (price ÷ Yardeni's December forward P/E) × FE's link factor, so "
                              "the series meets FactSet at the 1999 year-end"}


def read_fe(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    if SHEET not in wb.sheetnames:
        raise SystemExit(f"market-model: {os.path.basename(path)} has no '{SHEET}' sheet: not the FE workbook")
    ws = wb[SHEET]
    hdr = {str(c.value).strip(): c.column_letter for c in ws[33] if c.value is not None}
    missing = [h for h in NEED if h not in hdr]
    if missing:
        raise SystemExit(f"market-model: the FE workbook's row 33 lacks {missing}: not the layout seed.py reads")
    c = {h: hdr[h] for h in NEED}
    name = os.path.basename(path)
    where = lambda col, r: f"{name}, {SHEET}!{col}{r}"   # noqa: E731

    def num(h, r):
        v = ws[f"{c[h]}{r}"].value
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            raise SystemExit(f"market-model: {where(c[h], r)} ({h}) is not a number ({v!r}); if the file was saved "
                             "without cached values, open it in Excel, save it and run again")
        return v

    def day(r):
        v = ws[f"{c['Year-end']}{r}"].value
        if not isinstance(v, dt.date):
            raise SystemExit(f"market-model: {where(c['Year-end'], r)} (Year-end) is not a date ({v!r})")
        return (v.date() if isinstance(v, dt.datetime) else v).isoformat()

    years, point = [], None
    for r in range(34, ws.max_row + 1):
        y = ws[f"{c['Year']}{r}"].value
        if y is None:
            break
        if isinstance(y, (int, float)):
            src = str(ws[f"{c['EPS source']}{r}"].value or "FactSet")
            years.append({"year": int(y), "date": day(r), "price": num("Price", r), "ntm": num("EPS", r),
                          "trailing": num("Trailing GAAP EPS (typed)", r),
                          "source": f"FE: {src}",
                          "notes": {"price": f"{where(c['Price'], r)}: the S&P 500 year-end close as FE typed it",
                                    "ntm": f"{where(c['EPS'], r)}: {EPS_WHAT.get(src, src)}",
                                    "trailing": f"{where(c['Trailing GAAP EPS (typed)'], r)}: S&P / Shiller "
                                                "as-reported (GAAP) EPS as FE typed it"}})
        elif str(y).strip().endswith("YTD"):
            point = {"date": day(r), "price": num("Price (FactSet)", r), "ntm": num("Fwd NTM EPS (FactSet)", r),
                     "source": "FE: FactSet",
                     "note": f"{where(c['Fwd NTM EPS (FactSet)'], r)}: FactSet's NTM index aggregate, FE's last point"}
    if not years:
        raise SystemExit("market-model: no year rows under the FE workbook's row 33")
    return {"years": years, "fe_point": point, "file": name}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fe", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    s = read_fe(a.fe)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(s, open(a.out, "w"), indent=1)
    print(json.dumps({"years": len(s["years"]), "first": s["years"][0]["year"], "last": s["years"][-1]["year"],
                      "fe_point": s["fe_point"] and s["fe_point"]["date"], "out": a.out}))


if __name__ == "__main__":
    main()
