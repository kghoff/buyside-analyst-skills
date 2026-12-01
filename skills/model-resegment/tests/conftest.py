import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "model-forecast", "scripts"))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))       # this skill's scripts first

import openpyxl  # noqa: E402
from openpyxl.styles import Font  # noqa: E402

# The fixture company reported segments A and B through Q4 26 and re-segments into X and Y from Q1 27; a recast
# restates 2026 on the new basis. Revenue = A + B (= X + Y) in every reported quarter.
HDR = {"D": "Q1 25", "E": "Q2 25", "F": "Q3 25", "G": "Q4 25", "H": "2025",
       "J": "Q1 26", "K": "Q2 26", "L": "Q3 26", "M": "Q4 26", "N": "2026",
       "P": "Q1 27E", "Q": "Q2 27E", "R": "Q3 27E", "S": "Q4 27E", "T": "2027E"}
A = {"D": 40, "E": 42, "F": 44, "G": 46, "J": 50, "K": 52, "L": 54, "M": 56}
B = {"D": 35, "E": 36, "F": 37, "G": 38, "J": 40, "K": 41, "L": 42, "M": 43}
X = {"Q1 26": 60, "Q2 26": 62, "Q3 26": 64, "Q4 26": 66}
Y = {"Q1 26": 30, "Q2 26": 31, "Q3 26": 32, "Q4 26": 33}
RECAST = "Segment Recasts/_md/2026-12-01 TEST segment recast.md"
BLUE = "FF0000FF"


def fixture_model(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "MOD"
    ws["A1"] = "TEST - Model"
    ws["C2"] = "Units"
    for c, v in HDR.items():
        ws[f"{c}2"] = v
    ws["A3"] = "KEY OPERATING METRICS"
    for r, lab, vals in ((5, "Seg A Revenue", A), (7, "Seg B Revenue", B)):
        ws[f"B{r}"], ws[f"C{r}"] = lab, "$ M"
        for c, v in vals.items():
            ws[f"{c}{r}"] = v
            ws[f"{c}{r}"].font = Font(color=BLUE)
        ws[f"H{r}"], ws[f"N{r}"] = f"=SUM(D{r}:G{r})", f"=SUM(J{r}:M{r})"
        for c, pc in (("P", "J"), ("Q", "K"), ("R", "L"), ("S", "M")):
            ws[f"{c}{r}"] = f"={pc}{r}*1.05"          # the forecast runs on the old segments
        ws[f"T{r}"] = f"=SUM(P{r}:S{r})"
        ws[f"B{r + 1}"] = "% yoy"
        for c, pc in (("J", "D"), ("K", "E"), ("L", "F"), ("M", "G"), ("N", "H")):
            ws[f"{c}{r + 1}"] = f'=IFERROR({c}{r}/{pc}{r}-1,"n.a.")'
    ws["A10"] = "INCOME STATEMENT"
    ws["B11"], ws["C11"] = "Revenue", "$ M"
    for c in list(A):
        ws[f"{c}11"] = A[c] + B[c]
        ws[f"{c}11"].font = Font(color=BLUE)
    ws["H11"], ws["N11"] = "=SUM(D11:G11)", "=SUM(J11:M11)"
    for c in "PQRS":
        ws[f"{c}11"] = f"={c}5+{c}7"
    ws["T11"] = "=SUM(P11:S11)"
    s = wb.create_sheet("SUM")
    s["A1"], s["B1"] = "Revenue 2026", "=MOD!N11"
    s["A2"], s["B2"] = "Revenue 2027E", "=MOD!T11"
    wb.save(path)
    return path


def fixture_src(root):
    """A source folder with the recast the plan and the values cite (line numbers are 1-based)."""
    p = os.path.join(root, RECAST)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    lines = ["# TEST segment recast", "",
             "Beginning in the first quarter of fiscal 2027, the Company reports two segments: X and Y.", "",
             "| Segment | Q1 26 | Q2 26 | Q3 26 | Q4 26 |", "|---|---|---|---|---|",
             "| X | 60 | 62 | 64 | 66 |", "| Y | 30 | 31 | 32 | 33 |"]
    with open(p, "w") as f:
        f.write("\n".join(lines) + "\n")
    return root


def plan():
    return {"effective": "Q1 27",
            "evidence": [{"file": RECAST, "line": 3, "quote": "reports two segments: X and Y"}],
            "old_rows": [{"key": "KEY OPERATING METRICS | Seg A Revenue", "last": "Q4 26", "file": RECAST, "line": 3,
                          "quote": "reports two segments"},
                         {"key": "KEY OPERATING METRICS | Seg B Revenue", "last": "Q4 26", "file": RECAST, "line": 3,
                          "quote": "reports two segments"}],
            "new_metrics": [
                {"key": "rev_x", "label": "Seg X Revenue", "units": "$ M", "kind": "flow", "segment_revenue": True,
                 "definition": "X segment revenue", "why": "new segment", "patterns": [r"^\|\s*X\s*\|"],
                 "doc_types": ["recast"], "growth_rows": True},
                {"key": "rev_y", "label": "Seg Y Revenue", "units": "$ M", "kind": "flow", "segment_revenue": True,
                 "definition": "Y segment revenue", "why": "new segment", "patterns": [r"^\|\s*Y\s*\|"],
                 "doc_types": ["recast"], "growth_rows": True}],
            "reconciling": [],
            "notes": ["X takes A plus part of B; not comparable to the old rows"]}


def values():
    """Accepted values as kpi_check.py writes kpi_values.json: {key: {period: entry}}."""
    out = {}
    for key, vals, line in (("rev_x", X, 7), ("rev_y", Y, 8)):
        out[key] = {p: {"period": p, "value": v, "raw": str(v), "scale": 1, "file": RECAST, "line": line,
                        "_quote": f"| {'X' if key == 'rev_x' else 'Y'} | ..."} for p, v in vals.items()}
    return out
