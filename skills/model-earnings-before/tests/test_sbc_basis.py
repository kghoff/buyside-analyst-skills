"""R-110: the print risk / reward (band 2: P/E x NTM EPS against today's price) prices the valuation EPS, non-GAAP with
stock compensation kept as a cost where /model-kpis's bridges allow (valbasis). The model checks and the variance
grid are untouched: the grid compares with the Street on the Street's basis, apples to apples."""
import json
import os

import openpyxl
import pytest

import make_fixture as mf
from conftest import FPLAN, RESEARCH, TODAY

NTM = ("Q4 26E", "Q1 27E", "Q2 27E", "Q3 27E")


def _variant(fixture_model, tmp_path, sbc_in_ni, sbc_row):
    """The fixture with /model-kpis's NON-GAAP METRICS layout below row 15: non-GAAP EPS = EPS + 0.10 and the
    (SBC as a cost) row = EPS + 0.04."""
    import context
    m = str(tmp_path / "m.xlsx")
    wb = openpyxl.load_workbook(fixture_model); ws = wb["MOD"]
    cols = {str(c.value): c.column for c in ws[2] if c.value is not None}
    s = mf.series()
    labels = ["GAAP Net Income", "(+/-) Amortization of Intangibles"] + \
        (["(+/-) Stock-Based Compensation"] if sbc_in_ni else []) + \
        ["Non-GAAP Net Income", "", "Non-GAAP Diluted Shares", "Non-GAAP EPS, Diluted"] + \
        (["Non-GAAP EPS (SBC as a cost)"] if sbc_row else [])
    for i, lab in enumerate(labels):
        r = 17 + i
        ws.cell(r, 2, lab or None)
        add = {"Non-GAAP EPS, Diluted": 0.10, "Non-GAAP EPS (SBC as a cost)": 0.04}.get(lab)
        if add is not None:
            for q, c in cols.items():
                if q in s:
                    ws.cell(r, c, s[q]["eps"] + add)
    wb.save(m)
    (tmp_path / "earnings.json").write_text(json.dumps(mf.EARN))
    return context.run(m, str(tmp_path), "TEST", values=m, research=RESEARCH, forecast_plan=FPLAN, today=TODAY)


def test_software_like_print_rr_uses_the_sbc_as_a_cost_eps(fixture_model, tmp_path):
    c = _variant(fixture_model, tmp_path, True, True)
    s = mf.series()
    assert c["checks"]["ntm_eps"]["value"] == pytest.approx(sum(s[p]["eps"] + 0.04 for p in NTM))
    assert c["checks"]["ntm_eps"]["basis"] == "non-GAAP, SBC as a cost"
    eps_check = next(m for m in c["checks"]["metrics"] if m["name"] == "EPS, diluted")
    assert eps_check["row"] == 7                                   # the model checks stay on GAAP diluted


def test_dxcm_like_print_rr_uses_non_gaap_eps(fixture_model, tmp_path):
    c = _variant(fixture_model, tmp_path, False, False)
    s = mf.series()
    assert c["checks"]["ntm_eps"]["value"] == pytest.approx(sum(s[p]["eps"] + 0.10 for p in NTM))
    assert not any("/model-kpis" in w for w in c["warnings"])


def test_older_model_warns(fixture_model, tmp_path):
    c = _variant(fixture_model, tmp_path, True, False)
    assert c["checks"]["ntm_eps"]["basis"] == "non-GAAP, SBC added back"
    assert any("/model-kpis" in w for w in c["warnings"])
