"""Synthetic vendor exports and a small MOD workbook of the shapes the readers and compare.py expect. No vendor data:
every number here is made up. Shapes follow the real files (Canalyst model: Front Page / Model / Guidance / Summary
Page; Visible Alpha tear sheet: 'Pre-Earning Consensus' + Key; line-item monitor: Trend + Dispersion)."""
import datetime as dt
import json

import openpyxl

PERIODS_C = ["FY2024", "Q1-2025", "Q2-2025", "Q3-2025", "Q4-2025", "FY2025", "Q1-2026", "Q2-2026", "Q3-2026", "Q4-2026",
             "FY2026", "FY2027"]
MOD_PERIODS = ["Q1 25", "Q2 25", "Q3 25", "Q4 25", "2025", "Q1 26", "Q2 26", "Q3 26", "Q4 26E", "2026E",
               "Q1 27E", "Q2 27E", "Q3 27E", "Q4 27E", "2027E"]


def _row(ws, r, start_col, values):
    for j, v in enumerate(values):
        if v is not None:
            ws.cell(row=r, column=start_col + j, value=v)


def make_canalyst(path):
    wb = openpyxl.Workbook()
    fp = wb.active
    fp.title = "Front Page"
    fp["C9"], fp["H9"] = "Company Model:", "Test Co"
    fp["C11"], fp["H11"] = "Updated: ", dt.datetime(2026, 11, 6)
    m = wb.create_sheet("Model")
    m["A1"], m["A2"], m["A3"], m["A4"], m["A5"] = "Test Co", "TST US", "USD", "Bloomberg", "USD"
    _row(m, 5, 3, PERIODS_C)
    rows = [
        ("Total Revenue, mm", [400, 100, 110, 120, 130, 460, 140, 150, 160, 170, 620, 700]),
        ("Y/Y Total Revenue growth, %", [None, None, None, None, None, 0.15, 0.4, 0.36, 0.33, 0.31, 0.348, 0.129]),
        ("Medical Devices Revenue, mm", [200, 50, 55, 60, 65, 230, 70, 75, 80, 85, 310, 350]),
        ("Total Medical Devices Reported Revenue, mm", [200, 50, 55, 60, 65, 230, 70, 75, 80, 85, 310, 350]),
        ("Y/Y Medical Devices Revenue growth, %", [None, None, None, None, None, 0.15, 0.4, 0.36, 0.33, 0.31, 0.35, 0.13]),
        ("Y/Y Medical Devices Organic Revenue growth, %", [None, None, None, None, None, 0.12, 0.3, 0.3, 0.3, 0.3, 0.3, 0.1]),
        ("GAAP Gross Profit, mm", [220, 55, 60, 66, 71, 252, 77, 82, 88, 94, 341, 385]),
        ("GAAP Gross margin, %", [0.55] * 12),
        ("GAAP Gross Margin, %", [0.55] * 12),            # the same line again, spelled with a capital M
        ("Operating profit, mm", [80, 20, 22, 24, 26, 92, 28, 30, 32, 34, 124, 140]),
        ("GAAP Diluted Earnings Per Share, $/share", [2.0, 0.5, 0.55, 0.6, 0.65, 2.3, 0.7, 0.75, 0.8, 0.85, 3.1, 3.5]),
        ("Non-GAAP Diluted Earnings Per Share, $/share", [2.2, 0.55, 0.6, 0.65, 0.7, 2.5, 0.75, 0.8, 0.85, 0.9, 3.3, 3.7]),
        ("Total CAPEX, mm", [20, 5, 5, 5, 5, 20, 6, 6, 6, 6, 24, 26]),
        ("Operating Cash Flow after WC, mm", [90, 20, 25, 25, 30, 100, 30, 30, 35, 35, 130, 150]),
        ("FCF, Pre Div, mm", [70, 15, 20, 20, 25, 80, 24, 24, 29, 29, 106, 124]),
        ("EoP Total Diluted Common Stock Outstanding, mm shares", [100] * 12),
        ("Some Other Row, mm", [1] * 12),
    ]
    for i, (label, vals) in enumerate(rows, start=7):
        m.cell(row=i, column=1, value=label)
        _row(m, i, 3, vals)
    g = wb.create_sheet("Guidance")
    g["B1"], g["B2"], g["F2"] = "Test Co", "Most Recent Period:", "Q3-2026"
    _row(g, 5, 2, ["Type", None, "Item", "Item Name", "Fiscal Period", "Base Period", None, "Low", "High", "Mid", None,
                   "Type", "Output", None, "Absolute", "Relative", None, "Date", "Link"])
    _row(g, 6, 2, ["Forward", None, "Non-GAAP Earnings Per Share - WAD", "MO_X", "FY2026", None, None, 3.2, 3.4, 3.3, None,
                   "Estimate", 3.3, None, 0, 0, None, dt.datetime(2026, 10, 21), "Press Release"])
    _row(g, 7, 2, ["Historical", None, "Non-GAAP Earnings Per Share - WAD", "MO_X", "Q3-2026", None, None, 0.8, 0.9, 0.85, None,
                   "Actual", 0.85, None, 0, 0, None, dt.datetime(2026, 7, 16), "Press Release"])
    wb.create_sheet("Summary Page")["A1"] = "Test Co"
    wb.save(path)
    return path


def make_va_tear(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Pre-Earning Consensus"
    ws["C3"] = "TEST CO:(TST)"
    periods = ["1Q-25", "2Q-25", "3Q-25", "4Q-25", "1Q-26", "2Q-26", "3Q-26", "4Q-26E", "4Q-26", "Diff (%)", "YoY (%)",
               "1Q-27E", "FY-25", "FY-26E", "FY-26", "FY-27E"]
    kinds = ["VA Actuals"] * 7 + ["Consensus", "Consensus", None, None, "Consensus", "VA Actuals", "Consensus", "Consensus", "Consensus"]
    subs = [None] * 7 + ["Current", "New", None, None, "Current", None, "Current", "New", "Current"]
    _row(ws, 4, 5, periods)
    _row(ws, 5, 5, kinds)
    ws["D6"] = "Units"
    _row(ws, 6, 5, subs)
    ws["C7"] = "Key Values"
    rows = [
        ("Total revenue", "$M", [100, 110, 120, 130, 140, 150, 160, 171.5, 999, 0.1, 0.2, 180, 460, 625, 999, 690]),
        ("Total medical device sales", "$M", [50, 55, 60, 65, 70, 75, 80, 86, 999, None, None, 90, 230, 312, 999, 345]),
        ("Total Medical devices - Organic growth", "%", [10, 11, 12, 13, 12, 12, 12, 13.26, 999, None, None, 12, 11.5, 12.3, 999, 10]),
        ("Total Medical devices - Y/Y growth", "%", [10, 11, 12, 13, 12, 12, 12, 14.0, 999, None, None, 12, 11.5, 12.9, 999, 10]),
        ("EPS - Diluted - Operating", "$Abs", [0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.91, 9, None, None, 0.8, 2.5, 3.31, 9, 3.7]),
        ("Total revenue", "$M", [1] * 16),
    ]
    for i, (label, unit, vals) in enumerate(rows, start=8):
        ws.cell(row=i, column=3, value=label)
        ws.cell(row=i, column=4, value=unit)
        _row(ws, i, 5, vals)
    k = wb.create_sheet("Key")
    k["C8"], k["D8"] = "Consensus Calculated", "19-Nov-2026"
    wb.save(path)
    return path


def make_va_lim(path):
    wb = openpyxl.Workbook()
    t = wb.active
    t.title = "Trend"
    t["D3"], t["D6"], t["E6"], t["D9"], t["E9"] = "Line Item Monitor - Trend", "Ticker", "TST", "As Of", dt.datetime(2026, 12, 2)
    _row(t, 11, 5, ["Unit", "4QFY-2026", None, "1QFY-2027", None, "FY-2026", None])
    _row(t, 12, 4, ["All numbers in $M unless stated otherwise", None, "Value", "YoY%", "Value", "YoY%", "Value", "YoY%"])
    t["D13"], t["E13"] = "Total revenue", "$M"
    _row(t, 13, 6, [171.5, 13.26, 180, 12.5, 625, 12])
    t["D14"], t["E14"] = "Dividend per share", "$Abs"
    _row(t, 14, 6, [0.5, 5, 0.5, 5, 2, 5])
    d = wb.create_sheet("Dispersion")
    d["D3"], d["D9"], d["E9"] = "Line Item Monitor - Dispersion", "As Of", dt.datetime(2026, 12, 2)
    _row(d, 11, 5, ["Unit", "4QFY-2026", None, None, "1QFY-2027", None, None, "FY-2026", None, None])
    _row(d, 12, 4, ["All numbers in $M unless stated otherwise", None, "Max", "consensus", "Min", "Max", "consensus", "Min", "Max", "consensus", "Min"])
    d["D13"], d["E13"] = "Total revenue", "$M"
    _row(d, 13, 6, [175, 171.5, 168, 183, 180, 177, 630, 625, 620])
    d["D14"], d["E14"] = "Dividend per share", "$Abs"
    _row(d, 14, 6, [0.6, 0.5, 0.4, 0.6, 0.5, 0.4, 2.2, 2, 1.8])
    wb.save(path)
    return path


def make_va_lim_plain(path):
    """A line-item monitor with the plain labels Visible Alpha prints for many companies: 'Revenues' (plural) and a
    positive 'Purchases of property and equipment'."""
    wb = openpyxl.Workbook()
    t = wb.active
    t.title = "Trend"
    t["D3"], t["D6"], t["E6"], t["D9"], t["E9"] = "Line Item Monitor - Trend", "Ticker", "TST", "As Of", dt.datetime(2026, 12, 2)
    _row(t, 11, 5, ["Unit", "4QFY-2026", None, "1QFY-2027", None, "FY-2026", None])
    _row(t, 12, 4, ["All numbers in $M unless stated otherwise", None, "Value", "YoY%", "Value", "YoY%", "Value", "YoY%"])
    t["D13"], t["E13"] = "Revenues", "$M"
    _row(t, 13, 6, [171.5, 13.26, 180, 12.5, 625, 12])
    t["D14"], t["E14"] = "Purchases of property and equipment", "$M"
    _row(t, 14, 6, [6, 20, 6.5, 8, 24, 20])
    d = wb.create_sheet("Dispersion")
    d["D3"], d["D9"], d["E9"] = "Line Item Monitor - Dispersion", "As Of", dt.datetime(2026, 12, 2)
    _row(d, 11, 5, ["Unit", "4QFY-2026", None, None, "1QFY-2027", None, None, "FY-2026", None, None])
    _row(d, 12, 4, ["All numbers in $M unless stated otherwise", None, "Max", "consensus", "Min", "Max", "consensus", "Min", "Max", "consensus", "Min"])
    d["D13"], d["E13"] = "Revenues", "$M"
    _row(d, 13, 6, [175, 171.5, 168, 183, 180, 177, 630, 625, 620])
    d["D14"], d["E14"] = "Purchases of property and equipment", "$M"
    _row(d, 14, 6, [7, 6, 5, 7.5, 6.5, 5.5, 26, 24, 22])
    wb.save(path)
    return path


def make_other(path):
    wb = openpyxl.Workbook()
    wb.active.title = "Model"            # the name alone must not make it a Canalyst file
    wb.active["A1"] = "nothing here"
    wb.save(path)
    return path


def make_mod(path, units="$ M", with_gp=True, with_revenue=True, capex_sign=1):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "MOD"
    ws["A1"], ws["C2"] = "TEST - Model", "Units"
    _row(ws, 2, 4, MOD_PERIODS)
    n = len(MOD_PERIODS)
    lines = [
        ("KEY OPERATING METRICS", None, None, None),
        (None, "Medical Devices Organic Growth", "%", [0.1] * n),
        (None, "% yoy", None, [0.0] * n),
        ("REVENUE BUILD", None, None, None),
        (None, "Medical Devices Sales", units, [50, 55, 60, 65, 230, 70, 75, 80, 86, 311, 90, 92, 94, 96, 372]),
        (None, "Medical Devices growth", "%", [0.1] * n),
        ("INCOME STATEMENT", None, None, None),
        (None, "Revenue:" if with_revenue else "Top line", units, [100, 110, 120, 130, 460, 140, 150, 160, 172, 622, 180, 185, 190, 195, 750]),
        (None, "% yoy", None, [0.1] * n),
        (None, "Gross Profit" if with_gp else "Something else", units, [55, 60, 66, 71, 252, 77, 82, 88, 95, 342, 99, 100, 104, 107, 410]),
        (None, "% margin", None, [0.55] * n),
        (None, "Operating Income", units, [20, 22, 24, 26, 92, 28, 30, 32, 35, 125, 36, 37, 38, 39, 150]),
        (None, "% margin", None, [0.2] * n),
        (None, "Shares, diluted", "M", [100] * n),
        (None, "EPS, diluted", "$", [0.5, 0.55, 0.6, 0.65, 2.3, 0.7, 0.75, 0.8, 0.86, 3.11, 0.8, 0.82, 0.84, 0.86, 3.32]),
        ("NON-GAAP METRICS", None, None, None),
        (None, "Non-GAAP EPS, Diluted", "$", [0.55, 0.6, 0.65, 0.7, 2.5, 0.75, 0.8, 0.85, 0.92, 3.32, 0.85, 0.87, 0.89, 0.91, 3.52]),
        ("CASH FLOWS FROM OPERATING ACTIVITIES:", None, None, None),
        (None, "(+) Depreciation & Amortization", units, [5] * n),
        (None, "Net Cash Provided by Operating Activities:", units, [20, 25, 25, 30, 100, 30, 30, 35, 36, 131, 36, 36, 36, 36, 144]),
        ("CASH FLOWS FROM INVESTING ACTIVITIES:", None, None, None),
        (None, "(-) CapEx (Purchase of PP&E)", units, [5 * capex_sign] * n),
        ("FREE CASH FLOW", None, None, None),
        (None, "(+/-) Free Cash Flow", units, [15, 20, 20, 25, 80, 25, 25, 30, 31, 111, 31, 31, 31, 31, 124]),
    ]
    for i, (sec, lab, unit, vals) in enumerate(lines, start=3):
        if sec:
            ws.cell(row=i, column=1, value=sec)
        if lab:
            ws.cell(row=i, column=2, value=lab)
        if unit:
            ws.cell(row=i, column=3, value=unit)
        if vals:
            _row(ws, i, 4, vals)
    wb.save(path)
    return path


def make_plan(path):
    plan = {"revenue_identity": {"terms": [{"factors": [{"key": "REVENUE BUILD | Medical Devices Sales"}]}]},
            "drivers": [{"name": "Driver 1", "rows": ["REVENUE BUILD | Medical Devices growth", "REVENUE BUILD | Medical Devices Sales"]}]}
    json.dump(plan, open(path, "w"))
    return path
