"""The framework asks the writers for numbers they can't compute (they do no arithmetic): incremental margins and the
best of five years (the lie detector for long-term targets, R-080), growth in dollars (R-136), FCF per share (R-112),
capex / D&A (R-087), the net share change after SBC (R-111), normalized FCF (R-147), years of consecutive growth (R-351)
and the beat record by metric (R-153). drivers_math must carry them as Calc, or the report can't cite them."""
import pytest

from drivers import capital, compute, guidance_record, incrementals, normalized_fcf, streaks, to_md

YEARS = list(range(2015, 2026))


def S(**metrics):
    return {m: dict(v) for m, v in metrics.items()}


def _fy(vals, start=2014):
    return {f"FY{start + i}": v for i, v in enumerate(vals)}


# revenue 2014..2025: +10 a year, +40 in 2021 (the largest gain), a fall in 2024; 2018's 50% incremental is too old
REV = [100, 110, 120, 130, 140, 150, 160, 200, 210, 220, 215, 225]
OI = [10, 12, 14, 16, 21, 23, 25, 33, 36, 39, 35, 37]


def test_incremental_margin_by_year_and_the_best_of_the_last_five_years():
    """2018's 50% is older than five years; 2024 (revenue fell, 80% decremental) is not an incremental to beat."""
    out = incrementals(S(rev=_fy(REV), oi=_fy(OI)), "rev", "oi", YEARS)
    y = {r["year"]: r for r in out["by_year"]}
    assert y[2022]["revenue_change"] == 10 and y[2022]["incremental"] == pytest.approx(0.3)
    assert out["best_5y"]["year"] == 2022 and out["best_5y"]["value"] == pytest.approx(0.3)
    assert out["average_5y"] == pytest.approx((0.2 + 0.3 + 0.3 + 0.2) / 4)
    assert y[2024]["incremental"] == pytest.approx(0.8)           # shown by year, just not a bar to beat


def test_revenue_added_in_dollars_and_its_ten_year_max():
    out = incrementals(S(rev=_fy(REV), oi=_fy(OI)), "rev", "oi", YEARS)
    assert out["max_revenue_change_10y"] == {"year": 2021, "value": 40}


def test_capital_block_capex_to_da_fcf_per_share_and_net_share_change():
    s = S(cfo=_fy([50, 60], 2024), capex=_fy([-20, -30], 2024), da=_fy([10, 15], 2024), sh=_fy([100, 98], 2024))
    rows = {r["year"]: r for r in capital(s, {"cfo": "cfo", "capex": "capex", "da": "da", "diluted_shares": "sh"}, [2024, 2025])}
    r = rows[2025]
    assert r["capex_to_da"] == pytest.approx(2.0) and r["fcf"] == 30
    assert r["fcf_per_share"] == pytest.approx(30 / 98) and r["share_change"] == pytest.approx(98 / 100 - 1)
    assert rows[2024]["share_change"] is None


def test_capital_block_works_without_a_share_count():
    s = S(cfo=_fy([50], 2025), capex=_fy([-20], 2025), da=_fy([10], 2025))
    r = capital(s, {"cfo": "cfo", "capex": "capex", "da": "da"}, [2025])[0]
    assert r["fcf_per_share"] is None and r["capex_to_da"] == pytest.approx(2.0)


def test_diluted_shares_are_averaged_from_quarters_not_summed():
    s = S(cfo=_fy([50], 2025), capex=_fy([-20], 2025), sh={f"Q{q} 2025": 100 for q in range(1, 5)})
    r = capital(s, {"cfo": "cfo", "capex": "capex", "diluted_shares": "sh"}, [2025])[0]
    assert r["fcf_per_share"] == pytest.approx(0.3)


def test_normalized_fcf_is_five_year_cash_margin_before_working_capital_less_70pct_of_capex():
    rev = [100, 100, 100, 100, 200]
    cfo = [30, 30, 30, 30, 40]
    wc = [0, 0, 0, 0, -20]                  # 2025: a working-capital drag the normal year doesn't have
    s = S(rev=_fy(rev, 2021), cfo=_fy(cfo, 2021), wc=_fy(wc, 2021), capex=_fy([-10] * 4 + [-40], 2021))
    n = normalized_fcf(s, {"revenue": "rev", "cfo": "cfo", "wc": "wc", "capex": "capex"}, 2025)
    assert n["cash_margin_5y"] == pytest.approx(0.3)            # (30*4 + 60/200) / 5 = 0.3
    assert n["value"] == pytest.approx(0.3 * 200 - 0.7 * 40)
    assert "estimate" in n["label"].lower()


def test_streaks_count_consecutive_growth_years_back_from_the_last_year():
    s = S(ni=_fy([5, 6, 4, 5, 6, 7, 8], 2019), cfo=_fy([10, 11, 12, 13, 14, 15, 16], 2019), capex=_fy([-1] * 7, 2019))
    out = streaks(s, {"net_income": "ni", "cfo": "cfo", "capex": "capex"}, 2025)
    assert out["net_income"] == 4 and out["fcf"] == 6 and out["through"] == 2025


GT = [  # guidance_track.csv rows (strings, as csv gives them)
    {"fiscal_year": "2022", "metric": "revenue", "basis": "GAAP", "initial_low": "100", "initial_high": "110", "actual": "112", "vs_initial_mid": "0.0666667"},
    {"fiscal_year": "2023", "metric": "revenue", "basis": "GAAP", "initial_low": "120", "initial_high": "130", "actual": "126", "vs_initial_mid": "0.008"},
    {"fiscal_year": "2024", "metric": "revenue", "basis": "GAAP", "initial_low": "140", "initial_high": "150", "actual": "138", "vs_initial_mid": "-0.0482759"},
    {"fiscal_year": "2025", "metric": "revenue", "basis": "GAAP", "initial_low": "160", "initial_high": "170", "actual": "", "vs_initial_mid": ""},
    {"fiscal_year": "2024", "metric": "operating margin", "basis": "non-GAAP", "initial_low": "0.2", "initial_high": "0.2", "actual": "0.21", "vs_initial_mid": "0.05"},
]


def test_guidance_record_by_metric_summarises_the_beat_against_the_first_guide():
    """"Habitually beats by X%" must be a Calc, not an agent's mental arithmetic."""
    rec = {(r["metric"], r["basis"]): r for r in guidance_record(GT)}
    r = rec[("revenue", "GAAP")]
    assert r["n"] == 3 and r["years"] == "2022-2024"
    assert r["average_vs_first_mid"] == pytest.approx((0.0666667 + 0.008 - 0.0482759) / 3)
    assert r["median_vs_first_mid"] == pytest.approx(0.008)
    assert (r["above"], r["inside"], r["below"]) == (1, 1, 1) and r["hit_rate"] == pytest.approx(2 / 3)
    assert rec[("operating margin", "non-GAAP")]["above"] == 1


def _cfg():
    return {"revenue": "rev", "cogs": "cogs", "opex": [], "operating_income": "oi", "first_year": 2015, "last_year": 2025,
            "tax_rate": 0.2, "net_income": "ni", "cfo": "cfo", "capex": "capex", "da": "da", "wc": "wc",
            "diluted_shares": "sh"}


def test_compute_and_markdown_carry_the_new_calcs_labelled():
    rev = _fy(REV)
    s = S(rev=rev, cogs={k: -0.4 * v for k, v in rev.items()}, oi=_fy(OI), ni=_fy([v * 0.8 for v in OI]),
          cfo=_fy([v * 1.2 for v in OI]), capex=_fy([-3] * 12), da=_fy([2] * 12), wc=_fy([0] * 12), sh=_fy([10] * 12))
    m = compute(s, _cfg())
    for k in ("incrementals", "capital", "normalized_fcf", "streaks"):
        assert k in m
    m["guidance_record"] = guidance_record(GT)
    md = to_md(m)
    for h in ("## Incremental operating margin and growth in dollars", "## Capital and per share",
              "## Normalized FCF", "## Growth streaks", "## Guidance record by metric"):
        assert h in md
    assert "Best of the last 5 years: 30.0% (2022)" in md
    assert "estimate" in md.lower()


# why: house rule R-110, valuation FCF is after SBC: SBC is a real cost paid in shares. FCF = CFO - capex adds it
# back, so a company paying staff in stock looks richer than it is; the after-SBC figure must sit beside it, labelled,
# so the writers and the driver analyst cite the valuation basis and never have to subtract it themselves
def test_fcf_after_sbc_sits_beside_fcf_in_the_bridge_capital_and_normalized_blocks():
    from drivers import fcf_bridge
    s = S(ni=_fy([100], 2025), da=_fy([20], 2025), sbc=_fy([15], 2025), wc=_fy([-10], 2025), cfo=_fy([130], 2025),
          capex=_fy([-40], 2025), sh=_fy([10], 2025))
    cfg = {"net_income": "ni", "da": "da", "sbc": "sbc", "wc": "wc", "cfo": "cfo", "capex": "capex", "diluted_shares": "sh"}
    b = fcf_bridge(s, cfg, [2025])[0]
    assert b["fcf"] == 90 and b["fcf_after_sbc"] == 75
    r = capital(s, cfg, [2025])[0]
    assert r["fcf_after_sbc"] == 75 and r["fcf_after_sbc_per_share"] == pytest.approx(7.5)
    assert r["fcf_per_share"] == pytest.approx(9.0)            # the before-SBC figure stays, labelled as such
    # a negative-signed SBC line (some models keep it as a cost) still reduces FCF
    s2 = S(**{**s, "sbc": _fy([-15], 2025)})
    assert capital(s2, cfg, [2025])[0]["fcf_after_sbc"] == 75
    # without an sbc metric the after-SBC figures show n.a., never FCF passed off as after SBC
    r = capital(s, {k: v for k, v in cfg.items() if k != "sbc"}, [2025])[0]
    assert r["fcf_after_sbc"] is None and r["fcf_after_sbc_per_share"] is None


def test_normalized_fcf_on_the_after_sbc_basis():
    rev, cfo, wc, sbc = [100] * 5, [30] * 5, [0] * 5, [5] * 5
    s = S(rev=_fy(rev, 2021), cfo=_fy(cfo, 2021), wc=_fy(wc, 2021), sbc=_fy(sbc, 2021), capex=_fy([-10] * 5, 2021))
    n = normalized_fcf(s, {"revenue": "rev", "cfo": "cfo", "wc": "wc", "capex": "capex", "sbc": "sbc"}, 2025)
    assert n["value"] == pytest.approx(0.3 * 100 - 7)
    assert n["cash_margin_after_sbc_5y"] == pytest.approx(0.25)
    assert n["value_after_sbc"] == pytest.approx(0.25 * 100 - 7)
    assert "after SBC" in n["label_after_sbc"] and "estimate" in n["label_after_sbc"].lower()
    assert "value_after_sbc" not in normalized_fcf(s, {"revenue": "rev", "cfo": "cfo", "wc": "wc", "capex": "capex"}, 2025)


def test_markdown_labels_fcf_after_sbc_as_the_valuation_basis():
    rev = _fy(REV)
    s = S(rev=rev, cogs={k: -0.4 * v for k, v in rev.items()}, oi=_fy(OI), ni=_fy([v * 0.8 for v in OI]),
          cfo=_fy([v * 1.2 for v in OI]), capex=_fy([-3] * 12), da=_fy([2] * 12), wc=_fy([0] * 12), sh=_fy([10] * 12),
          sbc=_fy([1] * 12))
    md = to_md(compute(s, {**_cfg(), "sbc": "sbc"}))
    assert md.count("FCF after SBC") >= 3                     # bridge, capital table, per share
    assert "FCF after SBC per diluted share" in md and "R-110" in md
    assert "Normalized FCF after SBC" in md


def test_guidance_record_counts_full_year_guides_only_and_reads_fy_labels():
    # the habitual-beat calc is about annual guides; a quarter guide with its actual is a different game (and
    # "Q4 2026" / "FY2026" must not crash the report)
    rows = GT + [
        {"fiscal_year": "Q4 2024", "metric": "revenue", "basis": "GAAP", "initial_low": "40", "initial_high": "42",
         "actual": "30", "vs_initial_mid": "-0.268"},
        {"fiscal_year": "FY2021", "metric": "revenue", "basis": "GAAP", "initial_low": "90", "initial_high": "100",
         "actual": "95", "vs_initial_mid": "0.0"}]
    r = {(x["metric"], x["basis"]): x for x in guidance_record(rows)}[("revenue", "GAAP")]
    assert r["n"] == 4 and r["years"] == "2021-2024"
