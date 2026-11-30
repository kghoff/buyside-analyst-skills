"""What a rerun keeps, read from _market.xlsx itself (spec 5.2-5.4, 8): the Earnings vs Multiple tab's typed year
rows (with their source notes), the Market tab's own monthly rows, the FE splice point, and every yellow input. Read
with openpyxl in normal mode (formulas as text, comments kept); never saved. History rows are found by their header row's
text, wherever it sits; inputs by their label in column A within their own block (Earnings vs Multiple rows 1-12,
the Market tab's INPUTS block), so a moved history block is still found but a moved input is not."""
import datetime as dt

import openpyxl

TABS = ("Market", "Market DCF", "Earnings vs Multiple")


def empty():
    return {"order": [], "has": {t: False for t in TABS}, "years": [], "monthly": [], "inputs": {}, "evm_inputs": {},
            "fe_point": None}


def _day(v):
    if isinstance(v, dt.datetime):
        return v.date().isoformat()
    if isinstance(v, dt.date):
        return v.isoformat()
    return str(v) if v else None


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _note(c):
    return c.comment.text if c.comment else None


def _find(ws, *heads):
    """(row, {header: column letter}) of the first row holding every header, or (None, {})."""
    for row in ws.iter_rows():
        cols = {str(c.value).strip(): c.column_letter for c in row if c.value is not None}
        if all(h in cols for h in heads):
            return row[0].row, cols
    return None, {}


def read(path):
    import layout_decomp as LD
    import layout_market as LM
    s = empty()
    wb = openpyxl.load_workbook(path)
    s["order"] = list(wb.sheetnames)
    for t in TABS:
        s["has"][t] = t in wb.sheetnames
    if s["has"]["Earnings vs Multiple"]:
        ws = wb["Earnings vs Multiple"]
        r0, cols = _find(ws, *LD.KEEP_HEADS)
        r = (r0 or 0) + 1
        while r0 and ws[f"{cols['Year']}{r}"].value not in (None, ""):
            g = lambda h: ws[f"{cols[h]}{r}"]   # noqa: E731
            y = g("Year").value
            s["years"].append({"year": int(y) if _num(y) is not None else str(y), "date": _day(g("Date").value),
                               "price": _num(g("Price").value), "ntm": _num(g("NTM EPS").value),
                               "trailing": _num(g("Trailing GAAP EPS").value), "tnx": _num(g("10-year").value),
                               "source": g("Source").value,
                               "notes": {k: _note(g(h)) for k, h in (("price", "Price"), ("ntm", "NTM EPS"),
                                                                       ("trailing", "Trailing GAAP EPS"),
                                                                       ("tnx", "10-year"))}})
            r += 1
        s["evm_inputs"] = LD.read_inputs(ws)
    if s["has"]["Market"]:
        ws = wb["Market"]
        r0, cols = _find(ws, *LM.HIST_HEADS)
        r = (r0 or 0) + 1
        while r0 and ws[f"{cols['Date']}{r}"].value not in (None, ""):
            basis = str(ws[f"{cols['Basis']}{r}"].value or "")
            if basis.startswith("own"):
                g = lambda h: _num(ws[f"{cols[h]}{r}"].value)   # noqa: E731
                s["monthly"].append({"date": _day(ws[f"{cols['Date']}{r}"].value), "basis": basis,
                                     **{k: g(h) for k, h in LM.MONTHLY_FIELDS.items()}})
            r += 1
        s["inputs"] = LM.read_inputs(ws)
        s["fe_point"] = LM.read_fe_point(ws)
    wb.close()
    return s
