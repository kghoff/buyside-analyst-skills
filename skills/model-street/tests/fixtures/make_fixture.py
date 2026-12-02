# skills/model-street/tests/fixtures/make_fixture.py
"""(Trimmed from model-summary's fixture, Dec 2026.) TEST_model.xlsx with only what model-street touches: MOD
(Q1 16 - Q4 29E plus FY columns; actual years 2016-2025; revenue, % yoy, gross profit, operating income, EPS, non-GAAP
EPS) and two small tabs, Multiples and Consensus, so the tests can prove where the new tab lands and that the open
tab, the print area and the other parts do not move. Constants only. A test workbook made by openpyxl: never a user's
model."""
import openpyxl

YEARS = range(2016, 2030)
LAST_ACTUAL = 2025
MOD_ROWS = [(3, "INCOME STATEMENT", "Revenue", "rev"), (4, None, "% yoy", "g"), (5, None, "Gross Profit", "gp"),
            (6, None, "Operating Income", "oi"), (7, None, "Shares, diluted", "shares"), (8, None, "EPS, diluted", "eps"),
            (14, "NON-GAAP METRICS", "Non-GAAP EPS, Diluted", "eps_ng")]


def fy(y):
    return f"{y}" + ("E" if y > LAST_ACTUAL else "")


def series():
    out, rev = {k: [] for k in ("q", "y", "rev", "g", "gp", "oi", "shares", "eps", "eps_ng")}, 100.0
    for y in YEARS:
        for qn in range(1, 5):
            rev *= 1.02
            oi = rev * 0.2
            for k, v in dict(q=f"Q{qn} {y % 100:02d}" + ("E" if y > LAST_ACTUAL else ""), y=y, rev=rev, g=0.0824,
                             gp=rev * 0.6, oi=oi, shares=50.0, eps=oi * 0.75 / 50.0, eps_ng=oi * 0.75 / 50.0 + 0.1).items():
                out[k].append(v)
    return out


def _mod(ws):
    s, col, cols = series(), 4, {}
    for y in YEARS:
        for qn in range(1, 5):
            lab = f"Q{qn} {y % 100:02d}" + ("E" if y > LAST_ACTUAL else "")
            ws.cell(2, col, lab)
            cols[lab], col = col, col + 1
        ws.cell(2, col, fy(y))
        cols[fy(y)], col = col, col + 1
    for r, sec, lab, key in MOD_ROWS:
        if sec:
            ws.cell(r, 1, sec)
        ws.cell(r, 2, lab)
        for i, q in enumerate(s["q"]):
            ws.cell(r, cols[q], s[key][i])
        for y in YEARS:
            v = [s[key][i] for i in range(len(s["q"])) if s["y"][i] == y]
            ws.cell(r, cols[fy(y)], sum(v) / 4 if key in ("shares", "g") else sum(v))
    ws.print_area = "A1:D10"
    return cols


def build(path, consensus=True):
    wb = openpyxl.Workbook()
    wb.active.title = "MOD"
    _mod(wb["MOD"])
    m = wb.create_sheet("Multiples")
    m["A1"], m["B3"] = "Multiples", 17.5
    if consensus:
        c = wb.create_sheet("Consensus")
        c["A1"], c["B35"] = "Consensus", 1.64
    wb.create_sheet("Valuation")["A1"] = "Valuation"
    wb.active = len(wb.sheetnames) - 1                            # Valuation open
    wb.save(path)
    return path


def columns(path):
    """{period label: column letter} of the fixture's MOD, as a test needs them to say where a link must point."""
    from openpyxl.utils import get_column_letter
    wb = openpyxl.load_workbook(path, read_only=True)
    hdr = next(wb["MOD"].iter_rows(min_row=2, max_row=2, values_only=True))
    wb.close()
    return {str(v).strip(): get_column_letter(k) for k, v in enumerate(hdr, start=1) if v is not None and k > 3}
