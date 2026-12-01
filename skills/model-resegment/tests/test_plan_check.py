"""The plan is the reader's transcription of the company's change; code refuses any claim the model or the documents
don't back, because a wrong old row or a wrong effective quarter would mark real reporting as ended."""
import copy

import plan_check
from conftest import fixture_model, fixture_src, plan


def _ctx(tmp_path):
    model = fixture_model(str(tmp_path / "m.xlsx"))
    src = fixture_src(str(tmp_path / "src"))
    return model, src


def test_a_clean_plan_passes(tmp_path):
    model, src = _ctx(tmp_path)
    assert plan_check.check_model(plan(), model, src) == []


def _refusal(tmp_path, edit, word):
    model, src = _ctx(tmp_path)
    p = copy.deepcopy(plan())
    edit(p)
    probs = plan_check.check_model(p, model, src)
    assert any(word in x for x in probs), probs


def test_unknown_old_row(tmp_path):
    _refusal(tmp_path, lambda p: p["old_rows"][0].update(key="KEY OPERATING METRICS | Seg Z Revenue"), "no MOD row")


def test_last_not_a_model_period(tmp_path):
    _refusal(tmp_path, lambda p: p["old_rows"][0].update(last="Q4 19"), "not a reported period")


def test_last_not_before_effective(tmp_path):
    _refusal(tmp_path, lambda p: p.update(effective="Q4 26"), "before the effective quarter")


def test_cited_line_without_its_quote(tmp_path):
    _refusal(tmp_path, lambda p: p["evidence"][0].update(line=5), "not on")


def test_missing_cited_file(tmp_path):
    _refusal(tmp_path, lambda p: p["evidence"][0].update(file="nope.md"), "no file")


def test_new_label_collides_with_a_row(tmp_path):
    _refusal(tmp_path, lambda p: p["new_metrics"][0].update(label="Seg B Revenue"), "already a row")


def test_needs_a_segment_revenue_metric(tmp_path):
    def edit(p):
        for m in p["new_metrics"]:
            m["segment_revenue"] = False
    _refusal(tmp_path, edit, "segment_revenue")


def test_metric_fields(tmp_path):
    _refusal(tmp_path, lambda p: p["new_metrics"][0].pop("patterns"), "patterns")
    _refusal(tmp_path, lambda p: p["new_metrics"][0].update(kind="level"), "kind")


def test_old_rows_in_one_section(tmp_path):
    _refusal(tmp_path, lambda p: p["old_rows"].append(
        {"key": "INCOME STATEMENT | Revenue", "last": "Q4 26", "file": p["evidence"][0]["file"], "line": 3,
         "quote": "reports two segments"}), "one section")


def test_unknown_reconciling_row(tmp_path):
    _refusal(tmp_path, lambda p: p["reconciling"].append({"key": "KEY OPERATING METRICS | Other", "why": "x"}),
             "no MOD row")


def test_to_kpi_plan_keeps_only_kpi_fields_and_prefers_the_newest_basis():
    k = plan_check.to_kpi_plan(plan())
    m = k["metrics"][0]
    assert set(m) <= {"key", "label", "units", "kind", "definition", "why", "patterns", "doc_types", "group",
                      "prefer_restated"}
    assert m["prefer_restated"] is True and m["group"] == "Re-segment Q1 27"
    assert k["notes"] == plan()["notes"]


def test_a_repeated_label_cannot_be_renamed(tmp_path):
    """Renaming 'Label #2' to 'Label (old) #2' would hand the other row the plain key: refuse."""
    model, src = _ctx(tmp_path)
    keys = {"KEY OPERATING METRICS | Seg A Revenue", "KEY OPERATING METRICS | Seg A Revenue #2",
            "KEY OPERATING METRICS | Seg B Revenue", "INCOME STATEMENT | Revenue"}
    p = copy.deepcopy(plan())
    p["old_rows"][0]["key"] = "KEY OPERATING METRICS | Seg A Revenue #2"
    assert any("repeats" in x for x in plan_check.check(p, keys, ["Q4 26"], src))


def test_a_profit_only_change_passes_with_a_cited_unchanged_revenue_line(tmp_path):
    """MDT FY26: Diabetes stopped being a reportable segment, but releases still print its revenue; only segment profit
    moved. No new revenue row exists to tie, so the plan must say so, citing the line, instead."""
    model, src = _ctx(tmp_path)
    p = copy.deepcopy(plan())
    for m in p["new_metrics"]:
        m["segment_revenue"] = False
    p["revenue_unchanged"] = {"file": p["evidence"][0]["file"], "line": 3, "quote": "two segments: X and Y"}
    assert plan_check.check_model(p, model, src) == []


def test_revenue_unchanged_must_be_cited_on_its_line(tmp_path):
    def edit(p):
        for m in p["new_metrics"]:
            m["segment_revenue"] = False
        p["revenue_unchanged"] = {"file": p["evidence"][0]["file"], "line": 5, "quote": "two segments: X and Y"}
    _refusal(tmp_path, edit, "revenue_unchanged")


def test_revenue_unchanged_cannot_sit_beside_revenue_rows(tmp_path):
    _refusal(tmp_path, lambda p: p.update(revenue_unchanged={"file": p["evidence"][0]["file"], "line": 3,
                                                                 "quote": "two segments"}), "both")
