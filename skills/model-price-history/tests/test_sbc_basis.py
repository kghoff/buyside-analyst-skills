"""R-110: Px Data's P/E prices EPS with stock compensation kept as a cost. Which MOD row that is depends on the bridges
/model-kpis built (valbasis.py), never on an assumption:
- software-like (the net income bridge adds SBC back): the "Non-GAAP EPS (SBC as a cost)" row;
- DXCM-like (no SBC in the net income bridge): the company's non-GAAP EPS, which already keeps SBC as a cost;
- an older model (SBC added back, no row yet): non-GAAP EPS as before, with a warning to rerun /model-kpis.
The user's GAAP override (price_history.json "eps_basis": "gaap") still wins."""
import os
import sys

import openpyxl
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import build  # noqa: E402
import engine  # noqa: E402
import modmap  # noqa: E402

QS = ["Q1 24", "Q2 24", "Q3 24", "Q4 24"]


def _model(path, sbc_in_ni, sbc_row):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    for i, p in enumerate(QS + ["2024"]):
        ws.cell(1, 4 + i, p)
    rows = [("A", "INCOME STATEMENT"), ("B", "Revenue", 100), ("B", "EPS, diluted", 1.0), None,
            ("A", "NON-GAAP METRICS"), None, ("B", "GAAP Net Income", 10), ("B", "(+/-) Amortization of Intangibles", 2)]
    if sbc_in_ni:
        rows.append(("B", "(+/-) Stock-Based Compensation", 5))
    rows += [("B", "Non-GAAP Net Income", 17 if sbc_in_ni else 12), None,
             ("B", "Non-GAAP Net Income", 17 if sbc_in_ni else 12), ("B", "Non-GAAP Diluted Shares", 10),
             ("B", "Non-GAAP EPS, Diluted", 1.7 if sbc_in_ni else 1.2)]
    if sbc_row:
        rows.append(("B", "Non-GAAP EPS (SBC as a cost)", 1.3))
    rows += [None, ("A", "BALANCE SHEET")]
    r = 2
    for spec in rows:
        if spec is None:
            r += 1; continue
        if spec[0] == "A":
            ws.cell(r, 1, spec[1])
        else:
            ws.cell(r, 2, spec[1])
            for c in range(4, 9):
                ws.cell(r, c, spec[2] * (4 if c == 8 else 1))
        r += 1
    wb.save(path)
    return path


def _cfg(mod, C=None):
    role = build.eps_role(C or {}, mod["rows"], mod["valbasis"])
    return role, build.ng_role(role)


def test_software_like_pe_uses_the_sbc_as_a_cost_row(tmp_path):
    mod = modmap.read(_model(str(tmp_path / "m.xlsx"), True, True))
    role, ng = _cfg(mod)
    assert role == "eps_sbc" and ng == "eps_sbc"
    assert mod["rows"]["eps_ng"]["label"] == "Non-GAAP EPS, Diluted"          # the SBC row never poses as eps_ng
    full = {q: pd.Timestamp(f"2024-0{i + 2}-01") for i, q in enumerate(QS)}
    rows = engine.quarter_table(mod, full, {"ng_role": ng, "oi_role": "oi_gaap", "roic_role": "roic"})
    assert [r["eps_n"] for r in rows] == [1.3] * 4                              # 1.3, not the add-back 1.7
    assert rows[-1]["ttm_n"] == 5.2


def test_dxcm_like_pe_uses_non_gaap_eps(tmp_path):
    mod = modmap.read(_model(str(tmp_path / "m.xlsx"), False, False))
    assert _cfg(mod) == ("eps_ng", "eps_ng")
    assert mod["valbasis"]["eps"]["text"] == "non-GAAP, SBC as a cost"


def test_older_model_keeps_non_gaap_with_a_warning(tmp_path):
    mod = modmap.read(_model(str(tmp_path / "m.xlsx"), True, False))
    assert _cfg(mod) == ("eps_ng", "eps_ng")
    assert "Rerun /model-kpis" in mod["valbasis"]["eps"]["warning"]


def test_gaap_override_still_wins(tmp_path):
    mod = modmap.read(_model(str(tmp_path / "m.xlsx"), True, True))
    assert _cfg(mod, {"eps_basis": "gaap"}) == ("eps_gaap", "eps_ng")
