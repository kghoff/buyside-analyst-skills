"""The model's renamed rows and the plans that name them must move together: a forecast plan still naming
'Seg A Revenue' after the row became 'Seg A Revenue (old)' makes the next /model-update roll or /model-forecast run
fail on a missing key, and a kpi plan without the new metrics drops them on a model-kpis rerun."""
import json

import sync
from conftest import plan, values

OLD = "REVENUE BUILD | Seg A Revenue"


def test_old_key_maps_before_a_duplicate_number():
    assert sync.old_name("REVENUE BUILD | Seg A Revenue") == "REVENUE BUILD | Seg A Revenue (old)"
    assert sync.old_name("REVENUE BUILD | Seg A Revenue #2") == "REVENUE BUILD | Seg A Revenue (old) #2"


def test_rename_keys_everywhere_the_plan_names_the_row():
    fp = {"rows": [{"key": OLD, "method": "formula",
                    "template": "{pyq:" + OLD + "}*(1+{fy:REVENUE BUILD | Seg A growth})"},
                   {"key": "REVENUE BUILD | Seg A Revenue, international", "template": "{pyq:" + OLD + ", international}"}],
          "drivers": [{"name": "d", "rows": [OLD, "REVENUE BUILD | Seg A growth"]}],
          "revenue_identity": {"terms": [{"factors": [{"key": OLD}]}]}}
    out, n = sync.rename_keys(fp, {OLD: sync.old_name(OLD)})
    new = sync.old_name(OLD)
    assert out["rows"][0]["key"] == new
    assert out["rows"][0]["template"] == "{pyq:" + new + "}*(1+{fy:REVENUE BUILD | Seg A growth})"
    assert out["rows"][1]["key"] == "REVENUE BUILD | Seg A Revenue, international"      # a longer key is another row
    assert out["rows"][1]["template"] == "{pyq:" + OLD + ", international}"
    assert out["drivers"][0]["rows"] == [new, "REVENUE BUILD | Seg A growth"]
    assert out["revenue_identity"]["terms"][0]["factors"][0]["key"] == new
    assert n == 4


def test_append_kpi_adds_the_new_metrics_once_and_marks_the_old_labels():
    kplan = {"metrics": [{"key": "rev_a", "label": "Seg A Revenue"}, {"key": "us", "label": "U.S. Revenue"}]}
    kvals = {"rev_a": {"Q1 26": {"value": 50}}}
    p = plan()
    p["old_rows"][0]["key"] = "KEY OPERATING METRICS | Seg A Revenue"
    k2, v2 = sync.append_kpi(kplan, kvals, p, values())
    labels = [m["label"] for m in k2["metrics"]]
    assert labels == ["Seg A Revenue (old)", "U.S. Revenue", "Seg X Revenue", "Seg Y Revenue"]
    assert v2["rev_x"]["Q1 26"]["value"] == 60 and v2["rev_a"] == kvals["rev_a"]
    k3, _ = sync.append_kpi(k2, v2, p, values())                       # a rerun adds nothing twice
    assert [m["label"] for m in k3["metrics"]] == labels


def test_record_appends(tmp_path):
    sync.record(str(tmp_path), {"recasts": ["a.pdf"], "quarters": ["Q1 27"], "effective": "Q1 27"})
    sync.record(str(tmp_path), {"recasts": [], "quarters": ["Q2 27"], "effective": "Q1 27"})
    h = json.load(open(tmp_path / "handled.json"))
    assert [e["quarters"] for e in h] == [["Q1 27"], ["Q2 27"]] and all(e.get("date") for e in h)


def test_cited_recasts_are_stems_of_segment_recast_files():
    p = plan()
    p["evidence"].append({"file": "Press Releases/_md/2027 Q1 TEST release.md", "line": 1, "quote": "x"})
    assert sync.cited_recasts(p, values()) == ["2026-12-01 TEST segment recast"]


def test_rename_keys_catches_a_bare_reference():
    """model-forecast's templates also name a row as {<SECTION> | <label>} with no prefix (methods.TOKEN)."""
    fp = {"rows": [{"key": "X", "template": "{" + OLD + "}+{pyq:" + OLD + "}"}]}
    out, n = sync.rename_keys(fp, {OLD: sync.old_name(OLD)})
    new = sync.old_name(OLD)
    assert out["rows"][0]["template"] == "{" + new + "}+{pyq:" + new + "}" and n == 2


def test_record_covers_every_recast_file_the_run_saw(tmp_path):
    """An uncited second copy (an .xlsx beside the PDF) must not stop every later review."""
    d = tmp_path / "src" / "Segment Recasts"
    (d / "_md").mkdir(parents=True)
    (d / "2026-12-01 TEST segment recast.pdf").write_text("x")
    (d / "2026-12-01 TEST recast tables.xlsx").write_text("x")
    assert sync.recast_files(str(tmp_path / "src")) == ["2026-12-01 TEST recast tables", "2026-12-01 TEST segment recast"]
