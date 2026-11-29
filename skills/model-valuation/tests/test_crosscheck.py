"""The book's cross-checks on the Valuation tab (R-210, R-211, R-147): independent lenses on the same forecast, so a
target they would all reject is caught. Fast: no LibreOffice (the reference model's cached values stand in for the
recalculated copy; build sections go into a W that records formula text and the value verify will demand).

- Payback Time: FCF per share = the FCF ratio (FCF after SBC / net income, weighted over up to ten profitable years,
  the recent ones heaviest: the book) x GAAP diluted EPS; the sum of the next N years at the FCF growth rate (the
  book's formula); the years until the running sum repays today's price, interpolated within the year it does (the
  reference implementation's convention), never past 50; over 8 years fails the book's standard.
- Ten Cap: 10 x owner earnings (operating cash flow - stock compensation - maintenance capex + the tax provision): the
  book's definition with SBC taken off, because SBC is a cost (R-110, the user's decision of 2026-11-29); maintenance
  capex defaults to the book's 70% of capex. A model without an SBC row keeps the book's version and says so.
- Owner earnings should run at 75% of EPS or more over ten years (R-211): a gap says earnings are not turning into cash.
- Equity Bond: book value compounding at retained ratio (clamped to 0-100%) x ROE, priced at a historical P/E and discounted at the hurdle.
- Bond comparison: the earnings yield on the valuation EPS against the 10-year Treasury.
- Normalized FCF (R-147): normal revenue x (cash margin before working capital, after SBC - maintenance capex).
- Cheap on every lens is a reason to recheck the inputs, not a buy signal (R-210)."""
import json
import math
import os
import shutil
from types import SimpleNamespace

import pytest

import build
import crosscheck as xc
from conftest import REFERENCE
from modmap import ModMap
from xlsx import Package, Styles


# ---------------------------------------------------------------- the math, against the book's own formulas
def test_payback_price_is_the_books_sum_of_eight_growing_years():
    f, g = 2.0, 0.10
    assert xc.payback_price(f, g, 8) == pytest.approx(sum(f * (1 + g) ** t for t in range(1, 9)))
    assert xc.payback_price(f, 0.0, 8) == pytest.approx(16.0)


def test_payback_years_is_when_the_cumulative_cash_repays_the_price():
    """The reference implementation's convention: add up the years' cash (growth from year 1); in the year the running
    sum reaches the price, count the part of that year's cash needed, linearly. Not the continuous log solution, which
    reads a different number of years off the same cash."""
    f, g, p = 2.0, 0.10, 30.0
    n = xc.payback_years(f, g, p)
    cum, i = 0.0, 0
    while cum < p:
        i += 1
        cum += f * (1 + g) ** i
    before = cum - f * (1 + g) ** i
    assert n == pytest.approx((i - 1) + (p - before) / (f * (1 + g) ** i))
    assert n != pytest.approx(math.log(1 + p * g / (f * (1 + g))) / math.log(1 + g), abs=1e-6)   # not the log form
    assert 8 < n < 10                                        # at 10% growth $30 takes about 9 years: over the standard
    assert xc.payback_years(1.0, 0.0, 49.5) == pytest.approx(49.5)      # 49.5 years still counts
    assert xc.payback_years(1.0, 0.0, 51.0) is None                     # past 50 years: never pays back
    assert xc.payback_years(2.0, 0.0, 10.0) == pytest.approx(5.0)       # no growth: a 10% FCF yield is 10 years
    assert xc.payback_years(-1.0, 0.1, 10.0) is None                    # no cash: never pays back
    assert xc.payback_years(2.0, -0.5, 100.0) is None                   # shrinking cash never reaches the price


def test_owner_earnings_add_the_tax_provision_back_and_take_off_maintenance_capex():
    # MOD stores '(-)' rows negative: capex -100 and a tax provision of -30
    assert xc.owner_earnings(ocf=500.0, capex=-100.0, tax=-30.0, maint=0.7) == pytest.approx(500 - 70 + 30)


def test_owner_earnings_take_stock_compensation_off():
    """Operating cash flow adds SBC back as if it were free; the house counts it as a cost (R-110, decided 2026-11-29),
    so owner earnings take it off again. MOD's SBC add-back row is positive."""
    assert xc.owner_earnings(ocf=500.0, capex=-100.0, tax=-30.0, maint=0.7, sbc=40.0) == \
        pytest.approx(500 - 40 - 70 + 30)


def test_fcf_ratio_weights_recent_profitable_years_heaviest():
    """The book: the FCF ratio (FCF to net income) is a ten-year weighted average that leans on recent years. Years
    with net income at or below zero have no ratio and are left out; the rest are weighted 1..n, oldest to newest
    (the house's scheme: the book names no weights)."""
    hist = [{"year": str(2014 + k), "fcf": fcf, "ni": ni}
            for k, (fcf, ni) in enumerate([(50, 100), (10, -20), (90, 100), (120, 100)])]
    ratio, n = xc.fcf_ratio(hist)
    assert n == 3
    assert ratio == pytest.approx((1 * 0.5 + 2 * 0.9 + 3 * 1.2) / 6)
    assert xc.fcf_ratio(hist[:2] + [{"year": "2016", "fcf": 5, "ni": None}])[1] == 1     # a year without numbers
    hist12 = [{"year": str(2000 + k), "fcf": 1.0 + k, "ni": 1.0} for k in range(12)]
    assert xc.fcf_ratio(hist12)[1] == 10                                                  # ten years at most
    assert xc.fcf_ratio([{"year": "2020", "fcf": 5, "ni": -1}]) == (None, 0)


def test_equity_bond_clamps_the_retained_share():
    """A company paying out more than it earns retains nothing, not a negative share; a typed 150% retains all of it
    (the reference implementation clamps the same way)."""
    hi = xc.equity_bond(bvps=10.0, roe=0.2, retained=1.5, n=5, pe=20.0, hurdle=0.2, price=30.0)
    lo = xc.equity_bond(bvps=10.0, roe=0.2, retained=-0.3, n=5, pe=20.0, hurdle=0.2, price=30.0)
    assert hi["retained"] == 1.0 and hi["growth"] == pytest.approx(0.2)
    assert lo["retained"] == 0.0 and lo["growth"] == 0.0


def test_default_retained_share_is_clamped_when_dividends_exceed_net_income(data):
    """1 - dividends / net income goes negative when a company pays out more than it earns: the default is 0%, and
    its note says it was clamped."""
    d = {**data, "vals": {**data["vals"], "div": -2 * data["vals"]["ni"]}}
    x = xc._defaults(d)["xc.retained"]
    assert x["value"] == 0.0 and "clamped" in x["reason"]


def test_equity_bond_follows_the_books_steps():
    r = xc.equity_bond(bvps=10.0, roe=0.2, retained=0.5, n=5, pe=20.0, hurdle=0.2, price=30.0)
    g = 0.5 * 0.2
    fb = 10.0 * (1 + g) ** 5
    assert r["growth"] == pytest.approx(g)
    assert r["future_eps"] == pytest.approx(fb * 0.2)
    assert r["sticker"] == pytest.approx(fb * 0.2 * 20 / 1.2 ** 5)
    assert r["ret"] == pytest.approx((fb * 0.2 * 20 / 30.0) ** (1 / 5) - 1)
    assert xc.equity_bond(bvps=10.0, roe=None, retained=0.5, n=5, pe=20.0, hurdle=0.2, price=30.0)["sticker"] is None


def test_cheap_on_every_lens_is_flagged_and_one_dear_lens_clears_it():
    says = {"payback": "cheap", "tencap": "cheap", "bond": "cheap", "treasury": "cheap", "nfcf": "cheap"}
    assert xc.flag(says) == xc.EVERY
    assert xc.flag({**says, "bond": "not cheap"}) == xc.NOT_EVERY
    assert xc.flag({**says, "treasury": "n/a"}) == xc.EVERY          # only the lenses with an answer count
    assert xc.flag({k: "n/a" for k in says}) == xc.NOT_EVERY


# ---------------------------------------------------------------- MOD data from the reference model
@pytest.fixture(scope="module")
def data():
    return xc.collect(REFERENCE, REFERENCE, ModMap(REFERENCE), eps_row=462, fcf_row=615, fcf_end="2028E")


def test_collect_reads_the_last_actual_year_and_ten_years_of_history(data):
    assert data["ok"], data.get("why")
    assert data["year"] == "2025"
    v = data["vals"]
    assert v["ocf"] == pytest.approx(1440.7) and v["capex"] == pytest.approx(-363.5) and v["tax"] == pytest.approx(-252.1)
    assert v["shares"] == pytest.approx(405.5) and v["equity"] == pytest.approx(2746)
    assert [h["year"] for h in data["history"]][-1] == "2025" and len(data["history"]) <= 10
    assert data["defaults"]["xc.maint_share"]["value"] == 0.7      # the book's default
    # every default the book does not give says so in its note
    for k, d in data["defaults"].items():
        assert d["anchor"] in ("book", "house extension, not in the book"), k
    # the FCF growth default is MOD's own CAGR, last actual year to the end year
    assert data["defaults"]["xc.fcf_growth"]["value"] == pytest.approx((1445.8966024420724 / 1077.2) ** (1 / 3) - 1)


def test_payback_fcf_per_share_is_the_ratio_times_gaap_eps(data):
    """FCF per share = FCF ratio x the EPS that matches net income: MOD's GAAP diluted EPS (row 401), not the
    valuation's non-GAAP EPS (row 462), or the ratio's denominator and the EPS would not be the same earnings."""
    assert data["rows"]["eps_gaap"] == 401
    assert data["vals"]["eps_gaap"] == pytest.approx(2.062392108508015)
    used = [h for h in data["fcf_hist"] if h["ni"] > 0]
    assert [h["year"] for h in used] == ["2019", "2020", "2021", "2022", "2023", "2024", "2025"]   # NI > 0 only
    want = sum((k + 1) * h["fcf"] / h["ni"] for k, h in enumerate(used)) / sum(range(1, len(used) + 1))
    r = xc.results(data, xc.default_inputs(data), price=88.48, ntm_eps=2.9, hurdle=0.2, shares_now=390.0)
    assert r["fcf_ratio"] == pytest.approx(want) and r["fcf_ratio_years"] == 7
    assert r["fcfps"] == pytest.approx(want * 2.062392108508015)


def test_owner_earnings_vs_eps_by_year_uses_the_valuation_eps(data):
    h = data["history"][-1]
    assert h["sbc"] == pytest.approx(159.6)                     # MOD's SBC add-back, 2025
    oe = xc.owner_earnings(h["ocf"], h["capex"], h["tax"], 0.7, h["sbc"]) / h["shares"]
    assert h["eps"] == pytest.approx(2.093011563599799)        # MOD's Non-GAAP EPS, Diluted (row 462)
    r = xc.results(data, xc.default_inputs(data), price=88.48, ntm_eps=2.9, hurdle=0.2, shares_now=390.0)
    assert r["history"][-1]["ratio"] == pytest.approx(oe / h["eps"])
    v = data["vals"]
    assert r["oe"] == pytest.approx(v["ocf"] - v["sbc"] + 0.7 * v["capex"] - v["tax"])     # Ten Cap after SBC too


def test_a_model_without_an_sbc_row_keeps_the_books_owner_earnings_and_says_so(monkeypatch):
    """No SBC row: owner earnings stay the book's version (SBC added back), and the user hears it, in the warnings
    and on the tab, rather than reading a Ten Cap that silently treats stock pay as free."""
    monkeypatch.setitem(xc.ROWS, "sbc", (r"operating activities", r"^no such row$", False))
    d = xc.collect(REFERENCE, REFERENCE, ModMap(REFERENCE), eps_row=462, fcf_row=615, fcf_end="2028E")
    assert any("owner earnings" in w.lower() for w in d["warnings"]), d["warnings"]
    r = xc.results(d, xc.default_inputs(d), price=88.48, ntm_eps=2.9, hurdle=0.2, shares_now=390.0)
    v = d["vals"]
    assert r["oe"] == pytest.approx(v["ocf"] + 0.7 * v["capex"] - v["tax"])
    b = _b(d)
    build.sec8_crosschecks(b, 100)
    assert any("no SBC row" in str(c[1]) for c in b.w.sh.cells.values()), "the tab says SBC is not taken off"


# ---------------------------------------------------------------- the tab section
def _b(data, treasury=None):
    st = Styles(Package(REFERENCE).text("xl/styles.xml"))
    pins = xc.default_inputs(data, pins=True)
    used = {k: v["value"] for k, v in pins.items()}
    d = {**data, "treasury": treasury or {"yield": 0.045, "date": "2026-11-27", "asof": "2026-11-29",
                                          "source": "Yahoo Finance chart (^TNX, 10-year US Treasury yield)"}}
    return SimpleNamespace(w=build.W(st), ref={"price": "$B$5", "sh": "$B$8", "hurdle": "$B$11",
                                               "ntm_eps_growth": "$B$30"},
                           dcf={"price": {"last": {"value": 88.48}}, "ctx": {"shares": 390.0}},
                           used={**used, "hurdle": 0.2}, pin=pins, changed={},
                           ctx={"metrics": {"basis": "ng", "eps": {"ntm": {"value": 2.9}},
                                            "fcf_text": "FCF after SBC"}, "crosscheck": d})


def _row(b, label):
    return next(int(ref[1:]) for ref, t in b.w.col_a.items() if t == label)


def test_section_writes_every_lens_with_live_formulas_and_yellow_inputs(data):
    b = _b(data)
    build.sec8_crosschecks(b, 100)
    e, f = b.w.expected, b.w.ftext
    tc = _row(b, "Ten Cap price")
    # maintenance capex follows the user's maintenance-share cell, not a typed 70%
    assert b.ref["xc.maint_share"] in f[f"B{_row(b, 'Maintenance capex ($M)')}"]
    assert e[f"B{tc}"] == pytest.approx(10 * xc.owner_earnings(1440.7, -363.5, -252.1, 0.7, 159.6) / 405.5)
    # every yellow input is one the user owns: blue on yellow, with a note saying where the default came from
    assert set(b.w.inputs) == set(xc.INPUTS)
    for key, ref in b.w.inputs.items():
        assert b.w.notes[ref].startswith("Default:"), key
    # the inputs live on MOD: the operating cash flow is a green link, not a typed number
    ocf = _row(b, "Operating cash flow, 2025 ($M)")
    assert f"B{ocf}" in b.w.links and f[f"B{ocf}"].startswith("MOD!")
    # stock compensation is a green link and owner earnings take it off (R-110)
    sb = _row(b, "Stock compensation, 2025 ($M)")
    oer = _row(b, "Owner earnings, after stock compensation (R-110) ($M)")
    assert f"B{sb}" in b.w.links and f"B{sb}" in f[f"B{oer}"]
    # the FCF ratio is live over the history table, weighted; FCF per share is that ratio times GAAP diluted EPS
    fr = _row(b, "FCF ratio (weighted, recent years heaviest)")
    assert "SUMPRODUCT" in f[f"B{fr}"]
    assert e[f"B{fr}"] == pytest.approx(xc.fcf_ratio(data["fcf_hist"])[0])
    eg = _row(b, "GAAP diluted EPS, 2025")
    assert f"B{eg}" in b.w.links and f[f"B{eg}"] == "MOD!$" + data["refs"]["eps_gaap"].split("!$")[1]
    fp = b.ref["xc.fcfps"].replace("$", "")
    assert f"B{fr}" in f[fp] and f"B{eg}" in f[fp]
    # the retained share the growth uses is clamped live, so a typed 150% cannot compound equity past ROE
    ru = _row(b, "Retained share used (clamped to 0-100%)")
    assert "MIN(1,MAX(0," in f[f"B{ru}"]
    # the payback flag names the book's limit
    pc = _row(b, "Payback Time check")
    assert e[f"B{pc}"] in ("within 8 years: cheap", "over 8 years (R-210)", "never pays back")
    fl = _row(b, "Cross-check flag")
    assert e[f"B{fl}"] in (xc.EVERY, xc.NOT_EVERY)
    # labels the next rerun finds the user's values by are unique on the tab
    labs = list(b.w.col_a.values())
    for key in b.w.inputs:
        assert labs.count(build.label_of(key)) == 1


def test_treasury_yield_is_typed_blue_with_its_date_and_a_missing_one_is_said(data):
    b = _b(data)
    build.sec8_crosschecks(b, 100)
    t = _row(b, "10-year US Treasury yield")
    assert f"B{t}" in b.w.typed and "2026-11-27" in b.w.notes[f"B{t}"] and "^TNX" in b.w.notes[f"B{t}"]
    b = _b(data, treasury={"asof": "2026-11-29", "error": "Yahoo ^TNX: fetch failed"})
    build.sec8_crosschecks(b, 100)
    t = _row(b, "10-year US Treasury yield")
    assert b.w.sh.cells[(t, 2)][1].startswith("not fetched")      # the row says so; the build carries on
    assert b.w.expected[f"B{_row(b, 'Bond comparison lens')}"] == "n/a"


def test_a_model_without_the_rows_skips_the_section_and_says_why(data):
    b = _b({"ok": False, "why": "MOD has no row for operating cash flow"})
    r = build.sec8_crosschecks(b, 100)
    assert r > 100 and any("operating cash flow" in t for t in b.w.col_a.values())
    assert not b.w.inputs


# ---------------------------------------------------------------- verify's guard on the recalculated tab
def _rec(tmp_path, flag, years=None, fcfps_eps=2.5):
    """A stand-in recalculated tab (a test file, never a model) with section 8's cells and their layout refs."""
    import openpyxl
    f, g, p = 2.0, 0.10, 30.0
    cells = {"B5": p, "B10": f, "B11": g, "B12": years if years is not None else xc.payback_years(f, g, p),
             "B13": 5.0, "B14": 50.0, "B20": "cheap", "B21": "cheap", "B22": "cheap", "B23": "n/a", "B24": "cheap",
             "B26": flag, "B8": 0.8, "B9": fcfps_eps}
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Valuation"
    for ref, x in cells.items():
        ws[ref] = x
    rec = str(tmp_path / "rec.xlsx")
    wb.save(rec)
    ref = {"price": "$B$5", "xc.fcf_ratio": "$B$8", "xc.eps_gaap": "$B$9", "xc.fcfps": "$B$10", "xc.fcf_growth": "$B$11", "xc.pb_years": "$B$12", "xc.oeps": "$B$13",
           "xc.tencap": "$B$14", "xc.flag": "$B$26",
           **{f"xc.lens.{k}": f"$B${20 + i}" for i, (k, _) in enumerate(xc.LENSES)}}
    (tmp_path / "layout.json").write_text(json.dumps({"ref": ref}))
    return rec, str(tmp_path)


def test_verify_catches_a_flag_that_hides_cheap_on_every_lens(tmp_path):
    import verify
    assert verify.crosscheck(*_rec(tmp_path, xc.EVERY)) == []
    probs = verify.crosscheck(*_rec(tmp_path, xc.NOT_EVERY))
    assert probs and "flag" in probs[0]


def test_verify_catches_payback_years_that_do_not_repay_the_price(tmp_path):
    import verify
    probs = verify.crosscheck(*_rec(tmp_path, xc.EVERY, years=5.0))
    assert any("today's price" in p for p in probs)


def test_verify_catches_fcf_per_share_that_is_not_the_ratio_times_gaap_eps(tmp_path):
    """The definition changed (2026-11-29): FCF per share is the FCF ratio x GAAP EPS. A tab that shows another number
    there (one year's FCF / shares, say) prices Payback Time off something else."""
    import verify
    assert verify.crosscheck(*_rec(tmp_path, xc.EVERY)) == []             # 0.8 x 2.5 = 2.0 = FCF per share
    probs = verify.crosscheck(*_rec(tmp_path, xc.EVERY, fcfps_eps=3.0))
    assert any("FCF ratio" in p for p in probs), probs
