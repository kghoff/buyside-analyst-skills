# skills/model-momentum/tests/fixtures/make_fixture.py
"""AAA_model.xlsx with only what model-momentum touches: a MOD stub and a Short Check stub whose verdict is a filler
short (so the conftest group, a confirmed neighborhood, raises the R-056 flag). The verdict is a formula with no
stored value, as model-short writes it before Excel recalculates, so the value comes from model-short's layout.json
record beside the model. A test workbook made by openpyxl: never a user's model."""
import json
import os

import openpyxl


def build(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "MOD"
    ws["A1"], ws["B1"] = "Revenue", 100.0
    ws["A2"], ws["B2"] = "Revenue x 2", "=B1*2"
    sc = wb.create_sheet("Short Check")
    sc["A1"] = "AAA Short Check"
    sc["A5"], sc["B5"] = "Verdict (the rule)", '=IF(1=1,"Filler short","No short")'
    sc["A6"], sc["B6"] = "Neighborhood (group rolling over?)", "unknown"
    wb.save(path)
    lay = os.path.join(os.path.dirname(path), "_model_work", "model-short")
    os.makedirs(lay, exist_ok=True)
    json.dump({"expected": {"B5": "Filler short"}}, open(os.path.join(lay, "layout.json"), "w"))
    return path
