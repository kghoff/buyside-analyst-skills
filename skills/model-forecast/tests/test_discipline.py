"""The book's forecast disciplines (R-010, R-120, R-129, R-136, R-138, R-141): the check shows the forecast beside the
company's own history and says, as a NOTE (never a failure), where the forecast asks for something the history never
delivered. The planner may have a reason; the user must see the question either way."""
import openpyxl
import pytest

import check as C
from modmap import ModMap

HIST = list(range(2019, 2026))                    # 2019..2025 actual
FC = [f"{y}E" for y in range(2026, 2031)]          # 2026E..2030E forecast


def _labels(hist=HIST, fc=FC):
    lab = []
    for y in hist:
        lab += [f"Q{q} {str(y)[2:]}" for q in range(1, 5)] + [y, None]
    for p in fc:
        yy = p[2:4]
        lab += [f"Q{q} {yy}E" for q in range(1, 5)] + [p, None]
    return lab


def _book(tmp_path, fc=FC):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "MOD"
    for k, v in enumerate(_labels(fc=fc)):
        ws.cell(2, 4 + k, v)
    ws["A4"], ws["B5"], ws["B6"], ws["B7"] = "INCOME STATEMENT", "Revenue:", "Operating Income", "incremental margin"
    ws["A9"], ws["B10"] = "NON-GAAP METRICS", "Non-GAAP Operating Income"
    ws["A12"], ws["B13"] = "CASH FLOWS FROM OPERATING ACTIVITIES:", "(+) Depreciation & Amortization"
    ws["A15"], ws["B16"] = "REVENUE BUILD", "Total market"
    p = tmp_path / "d.xlsx"
    wb.save(p)
    return ModMap(str(p))


# history: revenue +10 a year from 100 (2019); operating income rises 2 a year (20% incrementals), 2022 is the best (30%)
REV = {2019: 100, 2020: 110, 2021: 120, 2022: 130, 2023: 140, 2024: 150, 2025: 160}
OI = {2019: 10, 2020: 12, 2021: 14, 2022: 17, 2023: 19, 2024: 21, 2025: 23}


def _grid(m, rev_fc, oi_fc, mkt=None):
    g = {}
    for y in HIST:
        g[(5, m.col(str(y)))], g[(6, m.col(str(y)))] = REV[y], OI[y]
        g[(13, m.col(str(y)))] = 5
    for p, r, o in zip(FC, rev_fc, oi_fc):
        g[(5, m.col(p))], g[(6, m.col(p))], g[(13, m.col(p))] = r, o, 5
    for p, v in (mkt or {}).items():
        g[(16, m.col(p))] = v
    return g


# a steady forecast: 8% a year (inside the 6.7-9.1% band of 2021-2025) at 20% incrementals (the history's usual)
STEADY_REV = [160 * 1.08 ** (i + 1) for i in range(5)]
STEADY_OI = [23 + 0.2 * (r - 160) for r in STEADY_REV]


def test_a_forecast_inside_its_history_raises_no_note(tmp_path):
    m = _book(tmp_path)
    notes, md = C.discipline(m, _grid(m, STEADY_REV, STEADY_OI), {"market": None})
    assert not [n for n in notes if "incremental" in n or "growth" in n or "hockey" in n]


def test_an_incremental_margin_above_the_best_of_five_years_is_a_note_with_or_without_a_reason(tmp_path):
    """R-141: constant bps of expansion quietly assume rising incrementals; a year above anything the last five years
    delivered must be seen, and its reason named."""
    m = _book(tmp_path)
    oi = list(STEADY_OI)
    oi[2] = oi[1] + 0.45 * (STEADY_REV[2] - STEADY_REV[1])          # 2028E at 45% vs the best 30% (2022)
    oi[3], oi[4] = oi[2] + 0.2 * (STEADY_REV[3] - STEADY_REV[2]), oi[2] + 0.2 * (STEADY_REV[4] - STEADY_REV[2])
    notes, md = C.discipline(m, _grid(m, STEADY_REV, oi), {})
    hit = [n for n in notes if "incremental" in n.lower()]
    assert len(hit) == 1 and "2028E" in hit[0] and "45.0%" in hit[0] and "30.0%" in hit[0] and "no reason" in hit[0]
    notes, _ = C.discipline(m, _grid(m, STEADY_REV, oi), {"reasons": {"incremental_margin": "new plant fully absorbed"}})
    assert any("new plant fully absorbed" in n for n in notes if "incremental" in n.lower())


def test_the_approval_table_shows_incrementals_and_dollar_growth_beside_five_years_of_history(tmp_path):
    """The user reads the forecast beside its evidence: five history years, then every forecast year."""
    m = _book(tmp_path)
    _, md = C.discipline(m, _grid(m, STEADY_REV, STEADY_OI), {})
    hdr = next(l for l in md.splitlines() if l.startswith("| |"))
    assert hdr.split("|")[2].strip() == "2021" and "2025" in hdr and "2030E" in hdr and "2020" not in hdr
    inc = next(l for l in md.splitlines() if l.startswith("| Incremental operating margin"))
    assert "30.0%" in inc and "20.0%" in inc
    dol = next(l for l in md.splitlines() if l.startswith("| Revenue added ($)"))
    assert "10.0" in dol and "12.8" in dol
    assert "largest in the last 10 years: 10.0" in md.lower()


def test_model_ratios_incremental_margin_row_is_used_when_model_ratios_wrote_it(tmp_path):
    """model-ratios already writes the incremental margin under operating income; the check reads that row."""
    m = _book(tmp_path)
    g = _grid(m, STEADY_REV, STEADY_OI)
    g[(7, m.col("2025"))] = 0.777
    _, md = C.discipline(m, g, {})
    assert "77.7%" in next(l for l in md.splitlines() if l.startswith("| Incremental operating margin (GAAP)"))


def test_growth_outside_the_five_year_band_and_a_hockey_stick_are_notes(tmp_path):
    """R-129: fast growers slow; slow, slow, then a sharp step-up is the shape to distrust."""
    m = _book(tmp_path)
    rev = [168.0, 176.4, 185.2, 222.3, 266.7]          # 5%, 5%, 5%, then 20%, 20%: back-loaded and above the band
    oi = [23 + 0.1 * (r - 160) for r in rev]
    notes, _ = C.discipline(m, _grid(m, rev, oi), {})
    band = [n for n in notes if "five-year band" in n]
    assert band and any("2029E" in n for n in band)
    assert any("hockey" in n.lower() and "2029E" in n for n in notes)
    notes, _ = C.discipline(m, _grid(m, rev, oi), {"reasons": {"hockey_stick": "launch in 2029"}})
    assert any("launch in 2029" in n for n in notes if "hockey" in n.lower())


def test_ceiling_check_notes_an_implausible_share_gain_and_a_long_run_that_outgrows_its_market(tmp_path):
    """R-138: project the company and its market; a forecast that needs an implausible share is lowered."""
    m = _book(tmp_path)
    flat_mkt = {"2025": 1600, **{p: 1400 for p in FC}}            # share 10% -> 16.8% (1.7x)
    plan = {"market": {"key": "REVENUE BUILD | Total market", "long_run": 0.03, "long_run_source": "x"}}
    notes, md = C.discipline(m, _grid(m, STEADY_REV, STEADY_OI, flat_mkt), plan)
    assert any("share" in n and "10.0%" in n and "16.8%" in n for n in notes)
    grow_mkt = {"2025": 1600, **{p: 1600 * 1.08 ** (i + 1) for i, p in enumerate(FC)}}   # grows with the company
    notes, md = C.discipline(m, _grid(m, STEADY_REV, STEADY_OI, grow_mkt), plan)
    assert not any("implied share" in n for n in notes)
    assert "implied share" in md.lower() and "10.0%" in md
    # the long run: revenue identity at 10% a year for 30 years vs a market at 3%
    plan["revenue_identity"] = {"terms": [{"factors": [{"key": "INCOME STATEMENT | Revenue:", "long_run": 0.10}]}]}
    notes, md = C.discipline(m, _grid(m, STEADY_REV, STEADY_OI, grow_mkt), plan)
    assert any("30 years" in n for n in notes)


def test_an_implied_share_over_100_percent_is_a_note(tmp_path):
    m = _book(tmp_path)
    mkt = {"2025": 1600, **{p: 200 for p in FC}}
    notes, _ = C.discipline(m, _grid(m, STEADY_REV, STEADY_OI, mkt),
                            {"market": {"key": "REVENUE BUILD | Total market"}})
    assert any("over 100%" in n for n in notes)


def test_no_market_row_says_the_ceiling_check_could_not_run(tmp_path):
    m = _book(tmp_path)
    notes, _ = C.discipline(m, _grid(m, STEADY_REV, STEADY_OI), {})
    assert any("ceiling check" in n.lower() and "market" in n for n in notes)


def test_rule_of_72_line(tmp_path):
    m = _book(tmp_path)
    _, md = C.discipline(m, _grid(m, STEADY_REV, STEADY_OI), {})
    assert "Rule of 72" in md and "8.0% a year" in md and "9.0 years" in md


def test_fewer_than_five_forecast_years_is_a_problem(tmp_path):
    """R-010: five explicit years; a two-year forecast cannot carry the DCF or the 3-year IRR honestly."""
    assert C.check_horizon(_book(tmp_path, fc=FC[:2]))
    assert C.check_horizon(_book(tmp_path)) == []


def test_headlines_carry_ebitda(tmp_path):
    """R-120: the model forecasts revenue, EBITDA, EPS and FCF, the four metrics the multiples are built on."""
    m = _book(tmp_path)
    t = C.headlines(m, _grid(m, STEADY_REV, STEADY_OI))
    row = next(l for l in t.splitlines() if l.startswith("| EBITDA"))
    assert "30.6" in row                     # 2026E: operating income 23 + 0.2 x 12.8 = 25.56, plus D&A 5


def test_user_facing_words_treat_guidance_as_a_check():
    """R-155: what the user and the agents read must not make guidance the target the forecast has to hit."""
    import os
    root = os.path.join(os.path.dirname(__file__), "..")
    for f in ("SKILL.md", "scripts/check.py", "scripts/plan_page.py"):
        t = open(os.path.join(root, f), encoding="utf-8").read().lower()
        assert "guidance is hit" not in t and "land inside" not in t and "lands inside its range" not in t, f
