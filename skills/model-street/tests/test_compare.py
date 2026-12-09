import json
import os
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
sys.path.insert(0, os.path.join(HERE, "fixtures"))
import compare as C  # noqa: E402
import make_vendor_files as F  # noqa: E402


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    d = tmp_path_factory.mktemp("cmp")
    return {"mod": F.make_mod(str(d / "TEST_model.xlsx")), "plan": F.make_plan(str(d / "plan.json")),
            "canalyst": F.make_canalyst(str(d / "c.xlsx")), "tear": F.make_va_tear(str(d / "t.xlsx")),
            "lim": F.make_va_lim(str(d / "l.xlsx")), "other": F.make_other(str(d / "o.xlsx")), "dir": d}


@pytest.fixture(scope="module")
def out(env):
    return C.compare(env["mod"], [env["canalyst"], env["tear"], env["lim"], env["other"]], env["plan"], ticker="TEST")


def line(out, lid):
    return next(ln for ln in out["lines"] if ln["id"] == lid)


def test_periods_follow_mod_and_values_are_keyed_by_mod_labels(out):
    # why: the tab's columns are MOD's periods, E and all; the vendor's '4Q-26E' must land in 'Q4 26E'
    assert out["periods"] == {"quarters": ["Q4 26E", "Q1 27E"], "years": ["2026E", "2027E"],
                              "actual_quarters": ["Q1 25", "Q2 25", "Q3 25", "Q4 25", "Q1 26", "Q2 26", "Q3 26"],
                              "actual_years": ["2025"]}
    rev = line(out, "rev")
    assert rev["mod"]["row"] == 10 and rev["mod"]["col_of"]["Q4 26E"] == "L"
    assert rev["vendors"]["canalyst"]["values"]["Q4 26E"] == 170 and rev["vendors"]["canalyst"]["cells"]["Q4 26E"] == "Model!L7"
    assert rev["vendors"]["va_consensus"]["values"]["Q4 26E"] == 171.5 and rev["vendors"]["va_consensus"]["high"]["2026E"] == 630
    assert [v["id"] for v in out["vendors"]] == ["canalyst", "va_consensus"]
    assert out["skipped_files"][0]["file"].endswith("o.xlsx")


def test_lines_come_from_statement_rows_plan_factors_and_organic_kpis(out):
    ids = [ln["id"] for ln in out["lines"]]
    assert ids[:3] == ["rev", "rev_yoy", "f-medical-devices-sales"]
    assert "d-medical-devices-growth" in ids and "k-medical-devices-organic-growth" in ids
    assert {"gp", "gm", "oi", "om", "eps_gaap", "eps_ng", "shares", "da", "cfo", "capex", "fcf"} <= set(ids)
    assert line(out, "gm")["mod"]["row"] == 13 and line(out, "gm")["unit"] == "pct"


def test_segment_level_line_maps_by_tokens_and_never_to_a_growth_label(out):
    # why: 'Medical Devices Sales' must find 'Total medical device sales' (singular, different word order) and
    # must not take 'Y/Y Medical Devices Revenue growth' just because the words overlap
    f = line(out, "f-medical-devices-sales")
    assert f["vendors"]["va_consensus"]["label"] == "Total medical device sales" and f["vendors"]["va_consensus"]["match"].startswith("tokens 1.00")
    assert f["vendors"]["canalyst"]["label"] == "Medical Devices Revenue"            # the plainest of two alike labels
    g = line(out, "d-medical-devices-growth")
    assert g["vendors"]["canalyst"]["label"] == "Y/Y Medical Devices Revenue growth"
    assert g["vendors"]["va_consensus"]["label"] == "Total Medical devices - Y/Y growth"
    k = line(out, "k-medical-devices-organic-growth")
    assert k["vendors"]["canalyst"]["label"] == "Y/Y Medical Devices Organic Revenue growth"
    assert k["vendors"]["va_consensus"]["label"] == "Total Medical devices - Organic growth"


def test_synonyms_pick_the_first_pattern_with_one_row(out):
    assert line(out, "gm")["vendors"]["canalyst"]["label"] == "GAAP Gross margin"
    assert line(out, "eps_ng")["vendors"]["canalyst"]["label"] == "Non-GAAP Diluted Earnings Per Share"
    assert line(out, "eps_ng")["vendors"]["va_consensus"]["label"] == "EPS - Diluted - Operating"
    assert line(out, "fcf")["vendors"]["canalyst"]["label"] == "FCF, Pre Div"
    gm = line(out, "gm")["vendors"]["va_consensus"]
    assert gm["label"] is None and "gm" in out["unmapped"]["va_consensus"]


def test_override_wins_and_a_bad_override_is_reported(env):
    o = C.compare(env["mod"], [env["canalyst"]], env["plan"],
                  overrides={"f-medical-devices-sales": {"canalyst": "some other row"}, "rev": {"canalyst": "No Such Row"}})
    f = line(o, "f-medical-devices-sales")["vendors"]["canalyst"]
    assert f["label"] == "Some Other Row" and f["match"] == "override" and f["values"]["Q4 26E"] == 1
    r = line(o, "rev")["vendors"]["canalyst"]
    assert r["label"] is None and "not a row" in r["note"] and "rev" in o["unmapped"]["canalyst"]


def test_missing_optional_line_is_a_note_missing_revenue_stops(env):
    mod = F.make_mod(str(env["dir"] / "nogp_model.xlsx"), with_gp=False)
    o = C.compare(mod, [env["canalyst"]], env["plan"])
    assert "gp" not in [ln["id"] for ln in o["lines"]] and any("Gross profit" in n for n in o["notes"])
    norev = F.make_mod(str(env["dir"] / "norev_model.xlsx"), with_revenue=False)
    with pytest.raises(SystemExit, match="no Revenue row"):
        C.compare(norev, [env["canalyst"]], env["plan"])


def test_vendor_levels_rescale_when_mod_is_in_thousands(env):
    # why: a vendor's 170 (millions) against a MOD in thousands must read 170,000, or every variance is -99.9%
    mod = F.make_mod(str(env["dir"] / "k_model.xlsx"), units="$ K")
    o = C.compare(mod, [env["canalyst"]], env["plan"])
    assert line(o, "rev")["vendors"]["canalyst"]["values"]["Q4 26E"] == 170000
    assert line(o, "eps_gaap")["vendors"]["canalyst"]["values"]["Q4 26E"] == 0.85         # per share untouched
    assert line(o, "gm")["vendors"]["canalyst"]["values"]["Q4 26E"] == 0.55               # fractions untouched
    assert any("scaled by 1000" in n for n in o["notes"])


def test_cli_writes_the_contract(env, tmp_path):
    import subprocess
    outp = tmp_path / "compare.json"
    r = subprocess.run([sys.executable, os.path.join(HERE, "..", "scripts", "compare.py"), "--model", env["mod"], "--plan", env["plan"],
                        "--ticker", "TEST", "--out", str(outp), env["canalyst"], env["tear"]], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    d = json.load(open(outp))
    assert set(d) >= {"ticker", "asof", "model", "plan", "periods", "vendors", "lines", "unmapped", "skipped_files", "guidance", "notes"}
    assert d["ticker"] == "TEST" and d["guidance"][0]["period"] == "2026"
    summ = json.loads(r.stdout)
    assert summ["mapped"]["canalyst"] >= 10


@pytest.fixture(scope="module")
def plain(tmp_path_factory):
    d = tmp_path_factory.mktemp("plain")
    lim = F.make_va_lim_plain(str(d / "l.xlsx"))
    neg = C.compare(F.make_mod(str(d / "NEG_model.xlsx"), capex_sign=-1), [lim], F.make_plan(str(d / "p.json")), ticker="NEG")
    pos = C.compare(F.make_mod(str(d / "POS_model.xlsx")), [lim], F.make_plan(str(d / "p.json")), ticker="POS")
    return neg, pos


def test_plural_revenues_maps_to_total_revenue(plain):
    # why: Visible Alpha labels total revenue 'Revenues' (ServiceNow 2026-12-07); '^revenue$' alone missed it
    rev = line(plain[0], "rev")["vendors"]["va_consensus"]
    assert rev["label"] == "Revenues" and rev["match"] == "synonym" and rev["values"]["Q4 26E"] == 171.5


def test_capex_printed_positive_takes_mods_negative_sign(plain):
    # why: MOD carries capex as a negative outflow, the vendor as a positive purchase; compared as is, the Δ read
    # -220% on equal spend (ServiceNow 2026-12-09)
    cx = line(plain[0], "capex")["vendors"]["va_consensus"]
    assert cx["sign_flipped"] is True
    assert cx["values"]["Q4 26E"] == -6 and cx["values"]["2026E"] == -24
    assert cx["high"]["Q4 26E"] == -5 and cx["low"]["Q4 26E"] == -7          # high and low swap with the sign
    assert any("shown with MOD's sign" in n for n in plain[0]["notes"])


def test_capex_on_the_same_sign_is_left_alone(plain):
    cx = line(plain[1], "capex")["vendors"]["va_consensus"]
    assert "sign_flipped" not in cx and cx["values"]["Q4 26E"] == 6
