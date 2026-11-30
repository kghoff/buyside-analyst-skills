"""First run only: the typed inputs of the Fundamental Edge (FE) S&P 500 decomposition, read from the user's own copy
of the FE workbook into W/seed.json. FE's numbers are FactSet- and I/B/E/S-derived: they go into the user's workbook
only, never into the repo. Columns are found by their header text in row 33; a different layout stops.
usage: python3 seed.py --fe <FE workbook.xlsx> --out W/seed.json"""
import argparse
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
    years, point = [], None
    for r in range(34, ws.max_row + 1):
        y = ws[f"{c['Year']}{r}"].value
        if y is None:
            break
        day = ws[f"{c['Year-end']}{r}"].value.date().isoformat()
        if isinstance(y, (int, float)):
            src = str(ws[f"{c['EPS source']}{r}"].value or "FactSet")
            years.append({"year": int(y), "date": day, "price": ws[f"{c['Price']}{r}"].value,
                          "ntm": ws[f"{c['EPS']}{r}"].value, "trailing": ws[f"{c['Trailing GAAP EPS (typed)']}{r}"].value,
                          "source": f"FE: {src}",
                          "notes": {"price": f"{where(c['Price'], r)}: the S&P 500 year-end close as FE typed it",
                                    "ntm": f"{where(c['EPS'], r)}: {EPS_WHAT.get(src, src)}",
                                    "trailing": f"{where(c['Trailing GAAP EPS (typed)'], r)}: S&P / Shiller "
                                                "as-reported (GAAP) EPS as FE typed it"}})
        elif str(y).strip().endswith("YTD"):
            point = {"date": day, "price": ws[f"{c['Price (FactSet)']}{r}"].value,
                     "ntm": ws[f"{c['Fwd NTM EPS (FactSet)']}{r}"].value, "source": "FE: FactSet",
                     "note": f"{where(c['Fwd NTM EPS (FactSet)'], r)}: FactSet's NTM index aggregate, FE's last point"}
    if not years:
        raise SystemExit("market-model: no year rows under the FE workbook's row 33")
    return {"years": years, "fe_point": point, "file": name}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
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
