"""R-110 (decision C9): stock compensation is a real cost, so valuation prices EPS and EBITDA with SBC kept as a cost.
Whether a company's "non-GAAP" adds SBC back differs by company AND by metric, so model-kpis reads its own bridges:

- a DXCM-like company adds SBC back only in Adjusted EBITDA: its non-GAAP EPS already keeps SBC as a cost (no extra
  EPS row; valuation uses non-GAAP EPS unchanged), while EBITDA must be lowered by the SBC add-back;
- a software-like company adds SBC back in both: non-GAAP EPS must come down by SBC x (1 - tax rate) / shares.

If these tests break, a P/E or EV/EBITDA somewhere is flattering the stock by the SBC the company adds back."""
import glob
import os
import subprocess
import sys

import openpyxl
import pytest

SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "scripts")
sys.path.insert(0, SCRIPTS)
import valbasis  # noqa: E402
from xlmodel import Evaluator, PeriodMap  # noqa: E402

PERIODS = ["Q1 24", "Q2 24", "Q3 24", "Q4 24", "2024", "Q1 25E", "Q2 25E", "Q3 25E", "Q4 25E", "2025E"]
HIST = range(4, 9)            # D..H: actual quarters + FY
FILLED_EST = (9,)             # I (Q1 25E): a column /model-forecast has filled; J..M stay empty
SBC_HIST, SBC_FC = 10.0, 12.0
PRETAX, TAX = 20.0, -4.0      # GAAP effective rate 20% (the house template stores taxes negative)
SHARES = 10.0


def _model(path, sbc_in_ni):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    for i, p in enumerate(PERIODS):
        ws.cell(1, 4 + i, p)
    rows = [("A", "INCOME STATEMENT"), ("B", "Revenue", 100), ("B", "Pre-Tax Income", PRETAX),
            ("B", "Income Taxes", TAX), ("B", "Net Income", "=X4+X5"), ("B", "EPS, diluted", "=X6/10"), None,
            ("A", "NON-GAAP METRICS"), None,
            ("B", "GAAP Net Income", "=X6"), ("B", "(+/-) Amortization of Intangibles", 2.0)]
    if sbc_in_ni:
        rows.append(("B", "(+/-) Stock-Based Compensation", "SBC"))
    rows += [("B", "(+/-) Adjustments related to taxes", -1.0), ("B", "Non-GAAP Net Income", "NI_SUM"), None,
             ("B", "GAAP Net Income", "=X6"), ("B", "(+/-) D&A", 5.0), ("B", "(+/-) SBC", "SBC"),
             ("B", "(+/-) Income Tax", "=-X5"), ("B", "Adjusted EBITDA", "EB_SUM"), None,
             ("B", "Non-GAAP Net Income", "NI_LINK"), ("B", "Non-GAAP Net Income for Diluted EPS", "NI_EPS"),
             ("B", "Non-GAAP Diluted Shares", SHARES), ("B", "Non-GAAP EPS, Diluted", "EPS"), None,
             ("A", "BALANCE SHEET"), ("B", "Cash", 50)]
    r, at = 2, {}
    for spec in rows:
        if spec is None:
            r += 1; continue
        if spec[0] == "A":
            ws.cell(r, 1, spec[1]); r += 1; continue
        _, label, v = spec
        ws.cell(r, 2, label)
        at.setdefault(label, []).append(r)
        for c in list(HIST) + list(FILLED_EST):
            X = openpyxl.utils.get_column_letter(c)
            if v == "SBC":
                val = SBC_FC if c in FILLED_EST else SBC_HIST
            elif v == "NI_SUM":
                first = at["GAAP Net Income"][0]
                val = f"=SUM({X}{first}:{X}{r - 1})"
            elif v == "EB_SUM":
                first = at["GAAP Net Income"][1]
                val = f"=SUM({X}{first}:{X}{r - 1})"
            elif v == "NI_LINK":
                val = f"={X}{at['Non-GAAP Net Income'][0]}"
            elif v == "NI_EPS":
                val = f"={X}{r - 1}"
            elif v == "EPS":
                val = f"={X}{r - 2}/{X}{r - 1}"
            elif isinstance(v, str):
                val = v.replace("X", X)
            else:
                val = v
            ws.cell(r, c, val)
        r += 1
    wb.save(path)
    return path


def _run(model, out):
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "sbc_cost.py"), "--model", model, "--out", out],
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stderr + p.stdout
    return p.stdout


def _built(tmp_path, sbc_in_ni):
    m = _model(str(tmp_path / "m.xlsx"), sbc_in_ni)
    out = str(tmp_path / "out.xlsx")
    _run(m, out)
    wb = openpyxl.load_workbook(out)
    return out, wb["MOD"]


def _row(ws, label):
    return next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 2).value == label)


def test_dxcm_like_eps_unchanged_and_ebitda_lowered_by_sbc(tmp_path):
    """SBC only in the EBITDA bridge: no EPS row (the company's non-GAAP EPS already keeps SBC as a cost), and an
    Adjusted EBITDA (SBC as a cost) row that is Adjusted EBITDA minus the SBC add-back."""
    _, ws = _built(tmp_path, sbc_in_ni=False)
    labels = [ws.cell(r, 2).value for r in range(1, ws.max_row + 1)]
    assert valbasis.EPS_SBC_LABEL not in labels
    ev = Evaluator(ws)
    adj, cost = _row(ws, "Adjusted EBITDA"), _row(ws, valbasis.EBITDA_SBC_LABEL)
    assert cost == adj + 1
    for c in HIST:
        assert ev.v(ws.cell(cost, c).coordinate) == pytest.approx(ev.v(ws.cell(adj, c).coordinate) - SBC_HIST)
    vb = valbasis.choose(valbasis.lines(ws))
    assert vb["eps"]["basis"] == "non_gaap" and vb["eps"]["row"] == _row(ws, "Non-GAAP EPS, Diluted")
    assert vb["eps"]["text"] == "non-GAAP, SBC as a cost" and vb["eps"]["warning"] is None
    assert vb["ebitda"]["basis"] == "sbc_cost" and vb["ebitda"]["row"] == cost


def test_software_like_eps_lowered_by_sbc_after_tax(tmp_path):
    """SBC in both bridges: EPS (SBC as a cost) = non-GAAP EPS - SBC x (1 - 20%) / shares, every actual period."""
    _, ws = _built(tmp_path, sbc_in_ni=True)
    ev = Evaluator(ws)
    ng, cost = _row(ws, "Non-GAAP EPS, Diluted"), _row(ws, valbasis.EPS_SBC_LABEL)
    assert cost == ng + 1
    for c in HIST:
        want = ev.v(ws.cell(ng, c).coordinate) - SBC_HIST * (1 - 0.20) / SHARES
        assert ev.v(ws.cell(cost, c).coordinate) == pytest.approx(want)
    assert "GAAP effective tax rate" in ws.cell(cost, 4).comment.text and "20.0%" in ws.cell(cost, 4).comment.text
    vb = valbasis.choose(valbasis.lines(ws))
    assert vb["eps"]["basis"] == "sbc_cost" and vb["eps"]["row"] == cost
    assert vb["ebitda"]["basis"] == "sbc_cost"


def test_forecast_columns_follow_the_forecasts_sbc(tmp_path):
    """A forecast column the forecast has filled uses ITS SBC (12, not history's 10); an empty one waits for it."""
    _, ws = _built(tmp_path, sbc_in_ni=True)
    ev = Evaluator(ws)
    adj, cost = _row(ws, "Adjusted EBITDA"), _row(ws, valbasis.EBITDA_SBC_LABEL)
    c = FILLED_EST[0]
    assert ev.v(ws.cell(cost, c).coordinate) == pytest.approx(ev.v(ws.cell(adj, c).coordinate) - SBC_FC)
    empty = ws.cell(cost, 11).value
    assert empty.startswith("=IF(ISNUMBER(K") and f"K{adj}" in empty
    eps = ws.cell(_row(ws, valbasis.EPS_SBC_LABEL), 11).value
    assert eps.startswith("=IF(ISNUMBER(K")


def test_rerun_rewrites_in_place(tmp_path):
    out, ws = _built(tmp_path, sbc_in_ni=True)
    before = [ws.cell(r, 2).value for r in range(1, ws.max_row + 1)]
    out2 = str(tmp_path / "out2.xlsx")
    _run(out, out2)
    ws2 = openpyxl.load_workbook(out2)["MOD"]
    assert [ws2.cell(r, 2).value for r in range(1, ws2.max_row + 1)] == before


def test_tax_sign_read_from_the_history(tmp_path):
    """A model storing taxes positive (net income = pre-tax - taxes) still gets a 20% rate, not -20%."""
    m = _model(str(tmp_path / "m.xlsx"), True)
    wb = openpyxl.load_workbook(m); ws = wb["MOD"]
    for c in list(HIST) + list(FILLED_EST):
        X = openpyxl.utils.get_column_letter(c)
        ws.cell(5, c, -TAX); ws.cell(6, c, f"={X}4-{X}5")
    wb.save(m)
    out = str(tmp_path / "out.xlsx"); _run(m, out)
    ws = openpyxl.load_workbook(out)["MOD"]; ev = Evaluator(ws)
    ng, cost = _row(ws, "Non-GAAP EPS, Diluted"), _row(ws, valbasis.EPS_SBC_LABEL)
    assert ev.v(ws.cell(cost, 4).coordinate) == pytest.approx(ev.v(ws.cell(ng, 4).coordinate) - 0.8)


def test_verify_requires_the_rows_and_checks_their_values(tmp_path):
    """ng_verify's check: a bridge that adds SBC back with no row fails; a wrong value fails; a built model passes."""
    import sbc_cost
    ws = openpyxl.load_workbook(_model(str(tmp_path / "m.xlsx"), True))["MOD"]
    _, fails = sbc_cost.check(ws)
    assert any("missing" in f for f in fails) and len(fails) == 2
    out, ws = _built(tmp_path, sbc_in_ni=True)
    n, fails = sbc_cost.check(ws)
    assert n == 10 and fails == []
    ws.cell(_row(ws, valbasis.EPS_SBC_LABEL), 4).value = 9.99
    _, fails = sbc_cost.check(ws)
    assert len(fails) == 1 and "Q1 24" in fails[0]


def test_old_model_falls_back_to_non_gaap_with_a_warning(tmp_path):
    """A model built before the rows existed keeps working: non-GAAP, labelled 'SBC added back', and a warning."""
    ws = openpyxl.load_workbook(_model(str(tmp_path / "m.xlsx"), True))["MOD"]
    vb = valbasis.choose(valbasis.lines(ws))
    assert vb["eps"]["basis"] == "non_gaap" and vb["eps"]["text"] == "non-GAAP, SBC added back"
    assert "Rerun /model-kpis" in vb["eps"]["warning"] and "Rerun /model-kpis" in vb["ebitda"]["warning"]


def test_no_non_gaap_section_means_gaap(tmp_path):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    ws["A2"] = "INCOME STATEMENT"; ws["B3"] = "EPS, diluted"
    vb = valbasis.choose(valbasis.lines(ws))
    assert vb["eps"]["basis"] == "gaap" and vb["eps"]["row"] is None and vb["ebitda"]["basis"] == "gaap"


def test_consumer_copies_are_identical():
    """One helper, copied into every consumer (house rule); a drifted copy would price a different E."""
    src = open(os.path.join(SCRIPTS, "valbasis.py")).read()
    skills = os.path.join(SCRIPTS, "..", "..")
    copies = {s: os.path.join(skills, s, "scripts", "valbasis.py") for s in
              ("model-price-history", "model-valuation", "model-multiples", "model-short", "model-earnings-before")}
    missing = [s for s, p in copies.items() if not os.path.exists(p)]
    if len(missing) == len(copies):
        pytest.skip("none of the consumers is here: the /financial-model giveaway ships model-kpis on its own")
    assert not missing, missing
    drift = [s for s, p in copies.items() if open(p).read() != src]
    assert not drift, drift
