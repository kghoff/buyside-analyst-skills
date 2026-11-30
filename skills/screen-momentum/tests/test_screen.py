"""The screen math. Every measure and every quadrant must be model-momentum's (one implementation, imported): the
screen measures each group with all its members. A stock's Momentum tab measures its group without the stock (plus
extras, stepping up a level when thin), so the two quadrants can differ in small groups; the math cannot."""
import datetime as dt
import importlib.util
import os

import pytest
from conftest import AS_OF, NAMES

import screen

SKILL = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")
MM = os.path.realpath(os.path.join(SKILL, "..", "model-momentum", "scripts"))


def folded_codes(universe):
    """The share-class fold the build makes (ALPC folded into ALPA), without the GICS layer."""
    snap, codes = universe
    return {t: c for t, c in codes.items() if t != "ALPC"}, {"ALPA": ["ALPC"]}


def test_screen_uses_model_momentums_math():
    # a copy of the math would drift from the Momentum tab; the screen must import model-momentum's own modules
    for mod, name in ((screen.m, "momentum.py"), (screen.g, "group.py"), (screen.compute, "compute.py")):
        assert os.path.realpath(mod.__file__) == os.path.join(MM, name)
    for root, _, files in os.walk(SKILL):
        assert not {"momentum.py", "group.py", "compute.py"} & set(files), f"a copy of model-momentum's math in {root}"


def test_share_classes_count_once(universe, fake_run):
    # Alpha's two listings are one company: counted twice it would weigh double in its group's basket
    snap, _ = universe
    codes, folded, notes = screen.all_codes(sorted(snap["rows"]), fake_run)
    assert "ALPC" not in codes and folded == {"ALPA": ["ALPC"]} and notes
    G = screen.groups(snap, codes, "sub_industry")
    assert sorted(G["10101010"]) == ["ALPA", "S1B", "S1C"]


def test_table_quadrants_and_thin(universe):
    # the fixture's groups have known quadrants; a 2-member group is noise (R-051's 3+ rule) and is not ranked
    snap, _ = universe
    codes, folded = folded_codes(universe)
    rows, thin = screen.table(snap, codes, "sub_industry", folded=folded, names=NAMES)
    q = {r["code"]: r["quadrant"] for r in rows}
    assert q == {"10101010": "confirmed", "10101020": "peak on peak", "20101010": "early", "20101020": "off menu"}
    assert [t["code"] for t in thin] == ["20101030"] and thin[0]["n_priced"] == 2
    s1 = next(r for r in rows if r["code"] == "10101010")
    assert (s1["n"], s1["n_priced"], s1["name"], s1["parent"], s1["parent_name"]) == (3, 3, "Sub 10", "1010", "Group A")
    assert s1["label"].startswith("in favor") and s1["up"] == 3 and s1["breadth"] == 1.0


def _mm(name):
    """A fresh copy of one of model-momentum's modules, loaded by path under another name: the reference the
    screen's numbers are checked against is not the module object the screen holds."""
    spec = importlib.util.spec_from_file_location(f"ref_{name}", os.path.join(MM, f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_measure_is_model_momentums(universe):
    # model-momentum's own compute.measures and forward_pe, called here on the same rows (share-class fold included),
    # give the screen's numbers to 1e-12: anything re-derived or re-weighted in screen.py fails this
    snap, _ = universe
    compute, momentum = _mm("compute"), _mm("momentum")
    bench, folded = snap["benchmark_prices"], {"ALPA": ["ALPC"]}
    for ts in (["S2A", "S2B", "S2C"], ["ALPA", "S1B", "S1C"]):
        x = screen.measure(snap, ts, folded)
        rows = compute._sub(snap, ts, folded)
        ref = compute.measures(rows, bench, momentum.windows(bench["dates"]), AS_OF)
        rv = ref["revisions"]
        pe = momentum.forward_pe(rows, rv["per"], screen._day90(AS_OF))
        exact = lambda v: pytest.approx(v, rel=1e-12, abs=1e-12)   # noqa: E731
        assert x["m12_1"] == exact(ref["m12_1"]) and x["m3"] == exact(ref["m3"])
        for k in ("breadth", "agg_ntm_change"):
            assert x[k] == exact(rv[k]), k
        assert (x["up"], x["down"], x["unchanged"]) == (rv["up"], rv["down"], rv["unchanged"])
        assert (x["pe_now"], x["pe_90d"], x["pe_change"]) == tuple(exact(v) for v in pe)
        assert x["n_priced"] == len(compute._px(rows)) and x["n"] == len(rows) == 3


def test_13_month_read_gives_the_full_reads_measures(universe, fake_run):
    # the build reads every member from RANK_DAYS before the snapshot (a 10-year read of 1,500 names is ~100 MB);
    # that must not move a single measure, quadrant or P/E against a full 10-year read
    import build
    snap, _ = universe
    codes, folded = folded_codes(universe)
    since = (dt.date.fromisoformat(AS_OF) - dt.timedelta(days=build.RANK_DAYS)).isoformat()
    full = fake_run("universe-cli.mjs", "read")[1]
    short = fake_run("universe-cli.mjs", "read", "--since", since)[1]
    assert len(short["benchmark_prices"]["dates"]) < len(full["benchmark_prices"]["dates"]) / 2, "the read is trimmed"
    keys = ("m12_1", "m3", "breadth", "agg_ntm_change", "pe_now", "pe_90d", "pe_change", "n_priced", "n", "quadrant")
    for lv in screen.LEVELS:
        a = {r["code"]: r for r in screen.table(full, codes, lv, folded=folded)[0]}
        b = {r["code"]: r for r in screen.table(short, codes, lv, folded=folded)[0]}
        assert set(a) == set(b) and a
        for c in a:
            for k in keys:
                assert b[c][k] == (a[c][k] if a[c][k] is None or isinstance(a[c][k], (str, int))
                                   else pytest.approx(a[c][k], rel=1e-12, abs=1e-12)), (lv, c, k)


def test_composite_ranks_on_a_constructed_case():
    # the composite is the mean percentile rank over the measures present x 100 (house extension); rank 1 =
    # strongest. Each percentile is Excel's PERCENTRANK.INC (names strictly below / (n - 1), cut to 10 decimals),
    # worked by hand here, so the tab's formulas and Python's block order cannot drift apart
    rows = [{"code": "A", "m12_1": 0.3, "m3": 0.2, "breadth": 0.9},
            {"code": "B", "m12_1": 0.1, "m3": 0.1, "breadth": 0.5},
            {"code": "C", "m12_1": -0.2, "m3": 0.0, "breadth": None},
            {"code": "D", "m12_1": 0.2, "m3": -0.1, "breadth": 0.1}]
    screen.composite(rows)
    by = {r["code"]: r for r in rows}
    third, two_thirds = 0.3333333333, 0.6666666666          # 1/3 and 2/3 cut (not rounded) at 10 decimals
    assert by["A"]["pct"] == {"m12_1": 1.0, "m3": 1.0, "breadth": 1.0} and by["A"]["composite"] == 100
    assert by["A"]["rank"] == {"m12_1": 1, "m3": 1, "breadth": 1}
    assert by["C"]["pct"] == {"m12_1": 0.0, "m3": third, "breadth": None} and by["C"]["rank"]["breadth"] is None
    assert by["C"]["composite"] == pytest.approx((0 + third) / 2 * 100, abs=1e-12)   # the missing breadth drops out
    assert by["D"]["pct"] == {"m12_1": two_thirds, "m3": 0.0, "breadth": 0.0}
    assert by["B"]["pct"] == {"m12_1": third, "m3": two_thirds, "breadth": 0.5}
    assert by["B"]["composite"] == pytest.approx((third + two_thirds + 0.5) / 3 * 100, abs=1e-12)


def test_percentrank_is_excels_with_ties_and_a_single_value():
    # Excel's PERCENTRANK.INC: ties take the lower position (both 0.1s have 2 names below of 5 = 0.4) and RANK.EQ
    # gives them the better rank (3, then 5); one value alone is 1; 7/10 is exactly 0.7, not 0.6999999999
    vals = [0.3, 0.1, 0.1, -0.2, 0.7, 0.05]
    assert [screen.percentrank_inc(vals, v) for v in vals] == [0.8, 0.4, 0.4, 0.0, 1.0, 0.2]
    assert [screen.rank_eq(vals, v) for v in vals] == [2, 3, 3, 6, 1, 5]
    assert screen.percentrank_inc([2.5], 2.5) == 1.0
    assert screen.percentrank_inc(list(range(11)), 7) == 0.7
    assert screen.percentrank_inc(list(range(10)), 7) == 0.7777777777    # Excel truncates; LibreOffice rounds (...78)
    rows = [{"code": c, "m12_1": v, "m3": v, "breadth": v} for c, v in zip("abcdef", vals)]
    screen.composite(rows)
    assert rows[1]["composite"] == rows[2]["composite"] == pytest.approx(40)


def test_blocks_order_and_sort(universe):
    # the book's order of preference: confirmed, then early, peak on peak, off menu; composite within each block
    rows = [{"code": c, "quadrant": q, "composite": s} for c, q, s in
            (("a", "off menu", 90), ("b", "confirmed", 10), ("c", "unknown", None), ("d", "confirmed", 60),
             ("e", "early", 50), ("f", "peak on peak", 70), ("g", "confirmed", None))]
    B = screen.blocks(rows)
    assert [q for q, _ in B] == ["confirmed", "early", "peak on peak", "off menu", "unknown"]
    assert [r["code"] for r in B[0][1]] == ["d", "b", "g"]


def test_leaders_sorted_by_side(universe):
    # longs: the strongest names in a good group first; shorts: the weakest in a bad group first
    snap, _ = universe
    codes, folded = folded_codes(universe)
    rows, _ = screen.table(snap, codes, "sub_industry", folded=folded, names=NAMES)
    L = screen.leaders(snap, rows)
    assert [x["quadrant"] for x in L] == ["confirmed", "early", "peak on peak", "off menu"]
    for x in L:
        v = [y["m3_vs_group"] for y in x["members"]]
        assert v == sorted(v, reverse=x["side"] == "long")
        assert x["side"] == ("long" if x["quadrant"] in ("confirmed", "early") else "short")
    top = L[0]["members"][0]
    assert top["index"] in ("S&P 500", "S&P 400") and top["ntm_rev"] == pytest.approx(0.1, abs=0.02)
    assert top["pe_vs_group"] is not None


def test_turned_against_the_last_snapshot():
    # a group whose quadrant changed since the previous snapshot is flagged; a same-day rerun compares with the
    # snapshot before it, not with itself; a group that was too thin to rank has not turned
    rows = [{"code": "A", "quadrant": "early"}, {"code": "B", "quadrant": "confirmed"}, {"code": "C", "quadrant": "early"}]
    tracker = {"dates": ["2026-10-30", "2026-11-27"],
               "quadrant": {"A": {"2026-10-30": "off menu", "2026-11-27": "confirmed"}, "B": {"2026-10-30": "confirmed"},
                            "C": {"2026-10-30": "too thin"}}}
    out = screen.turned(rows, tracker, "2026-11-27")
    assert [(r["code"], r["last"], r["turned"]) for r in rows] == [("A", "off menu", True), ("B", "confirmed", False),
                                                                   ("C", None, False)]
    assert out == [rows[0]]
    # A and B both last had one of the four on 2026-10-30: the date says which snapshot "last" is
    assert [r["last_date"] for r in rows] == ["2026-10-30", "2026-10-30", None]


def test_last_quadrant_skips_thin_and_unknown_snapshots_and_dates_them():
    # "last quadrant" is the newest earlier snapshot where the group had one of the four; thin / unknown / absent
    # snapshots in between are skipped, so the date it came from is shown (else "last" reads as last month's)
    rows = [{"code": "A", "quadrant": "early"}]
    tracker = {"dates": ["2026-09-01", "2026-10-01", "2026-11-01"],
               "quadrant": {"A": {"2026-09-01": "confirmed", "2026-10-01": "too thin", "2026-11-01": "unknown"}}}
    screen.turned(rows, tracker, "2026-12-01")
    assert (rows[0]["last"], rows[0]["last_date"], rows[0]["turned"]) == ("confirmed", "2026-09-01", True)


def test_model_momentums_build_does_not_shadow_this_skills_modules():
    # this skill has its own layout.py / tabkit.py / xlsx.py / lo.py (and build.py, verify.py later); loading
    # model-momentum's build for all_codes must not leave its same-named modules in place of ours (a fresh process,
    # so nothing is cached from other tests)
    import subprocess
    import sys
    code = ("import os, screen\n"
            "ans = {'X': {'status': 'official', 'security': 'X Inc.', **{lv: {'code': '1'} for lv in "
            "('sub_industry', 'industry', 'industry_group')}}}\n"
            "print(screen.all_codes(['X'], lambda *a, **k: (0, ans, ''))[0])\n"
            "import layout, tabkit, xlsx, lo, book\n"
            "print(*{os.path.dirname(os.path.realpath(x.__file__)) for x in (layout, tabkit, xlsx, lo, book)})\n")
    p = subprocess.run([sys.executable, "-c", code], cwd=os.path.join(SKILL, "scripts"), capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    lines = p.stdout.strip().splitlines()
    assert "'X'" in lines[0] and lines[1] == os.path.realpath(os.path.join(SKILL, "scripts"))
