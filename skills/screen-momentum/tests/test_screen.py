"""The screen math. Every measure and every quadrant must be model-momentum's (one implementation), so a group's
quadrant on the screen is the one a stock's Momentum tab shows for that group."""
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


def test_measure_is_model_momentums(universe):
    # the same rows through compute.measures give the same numbers: nothing re-derived here
    snap, _ = universe
    ts = ["S2A", "S2B", "S2C"]
    x = screen.measure(snap, ts)
    W = screen.m.windows(snap["benchmark_prices"]["dates"])
    ref = screen.compute.measures({t: snap["rows"][t] for t in ts}, snap["benchmark_prices"], W, AS_OF)
    assert x["m12_1"] == ref["m12_1"] and x["m3"] == ref["m3"]
    assert x["revisions"]["agg_ntm_change"] == ref["revisions"]["agg_ntm_change"]
    assert x["pe_now"] == pytest.approx(snap["rows"]["S2B"]["valuation"]["price"] / x["revisions"]["per"]["S2B"]["ntm"],
                                        rel=0.5)      # a median of three of these


def test_composite_ranks_on_a_constructed_case():
    # the composite is the mean percentile rank over the measures present (house extension); rank 1 = strongest
    rows = [{"code": "A", "m12_1": 0.3, "m3": 0.2, "breadth": 0.9},
            {"code": "B", "m12_1": 0.1, "m3": 0.1, "breadth": 0.5},
            {"code": "C", "m12_1": -0.2, "m3": 0.0, "breadth": None},
            {"code": "D", "m12_1": 0.2, "m3": -0.1, "breadth": 0.1}]
    screen.composite(rows)
    by = {r["code"]: r for r in rows}
    assert by["A"]["composite"] == 100 and by["A"]["rank"] == {"m12_1": 1, "m3": 1, "breadth": 1}
    assert by["C"]["rank"]["breadth"] is None
    assert by["C"]["composite"] == pytest.approx((0 + 100 / 3) / 2)          # 12-1 last, 3-month third of four
    assert by["D"]["composite"] == pytest.approx((200 / 3 + 0 + 0) / 3)
    assert by["B"]["composite"] == pytest.approx((100 / 3 + 200 / 3 + 50) / 3)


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
