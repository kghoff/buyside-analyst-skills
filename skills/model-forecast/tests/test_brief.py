"""The planner can only follow rules it is given. These lines carry book rules no script can apply for it (the naive
baseline, the tax bounce, billings / RPO) and the plan fields the check reads (`market`, `reasons`)."""
import os

REF = os.path.join(os.path.dirname(__file__), "..", "references")


def _read(f):
    return open(os.path.join(REF, f), encoding="utf-8").read()


def test_brief_carries_the_baseline_the_tax_bounce_and_billings():
    b = _read("forecast_brief.md")
    assert "R-130" in b and "4–6%" in b and "25–50 bps" in b
    assert "R-149" in b and "15–25%" in b
    assert "R-146" in b and "RPO" in b and "billings" in b.lower()


def test_brief_points_incrementals_and_the_ceiling_at_the_checks_fields():
    b = _read("forecast_brief.md")
    assert "reasons" in b and "`market`" in b


def test_plan_prompt_documents_market_and_reasons():
    p = _read("plan_prompt.md")
    assert '"market": {"key"' in p and '"reasons"' in p
    for k in ("incremental_margin", "growth_band", "hockey_stick", "market_share"):
        assert k in p


def test_plan_prompt_leaves_model_kpis_sbc_rows_alone():
    """model-kpis writes "(SBC as a cost)" rows whose forecast cells are already formulas on the forecast's own SBC
    (decision C9, R-110). A plan entry over them would replace the house valuation basis with the planner's own
    formula, so the prompt must send them to `keep`."""
    import os
    t = open(os.path.join(os.path.dirname(__file__), "..", "references", "plan_prompt.md")).read()
    assert "(SBC as a cost)" in t and "keep" in t[t.index("(SBC as a cost)"):t.index("(SBC as a cost)") + 400]
