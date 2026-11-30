"""Fixture universe for the screen, built with model-momentum's own fixture helpers (imported by path, not copied):
five sub-industries under two industry groups, with known answers.

  S1 (IG A) strong tape, estimates up    -> confirmed   (4 listings: ALPA / ALPC are one company, so 3 counted)
  S2 (IG A) strong tape, estimates down  -> peak on peak
  S3 (IG B) weak tape,   estimates up    -> early
  S4 (IG B) weak tape,   estimates down  -> off menu
  S5 (IG B) 2 members                     -> too thin"""
import importlib.util
import os
import random

import pytest

HERE = os.path.dirname(os.path.realpath(__file__))
MM_TESTS = os.path.join(HERE, "..", "..", "model-momentum", "tests")
_spec = importlib.util.spec_from_file_location("mm_conftest", os.path.join(MM_TESTS, "conftest.py"))
mm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mm)

AS_OF = mm.AS_OF
PLAN = {                      # sub-industry: (industry group, members, daily drift, NTM now, NTM 90 days ago)
    "10101010": ("1010", ["ALPA", "ALPC", "S1B", "S1C"], 0.0025, 2.0, 1.8),
    "10101020": ("1010", ["S2A", "S2B", "S2C"], 0.0025, 2.0, 2.2),
    "20101010": ("2010", ["S3A", "S3B", "S3C"], -0.0020, 2.0, 1.8),
    "20101020": ("2010", ["S4A", "S4B", "S4C"], -0.0020, 2.0, 2.2),
    "20101030": ("2010", ["S5A", "S5B"], 0.0, 2.0, 2.0),
}
SECURITY = {"ALPA": "Alpha Corp. (Class A)", "ALPC": "Alpha Corp. (Class C)"}
NAMES = {"1010": "Group A", "2010": "Group B", **{c: f"Sub {c[-2:]}" for c in PLAN}}


@pytest.fixture(scope="session")
def universe():
    """(snap, codes) shaped as the universe CLI's read and build.all_codes' {ticker: {level: code}}."""
    c = mm.cal()
    rnd = random.Random(7)
    shocks = [rnd.gauss(0, 0.01) for _ in c[1:]]
    snap = {"as_of": AS_OF, "universe": "S&P 1500", "benchmark": "^SP500TR", "survivorship": "today's members",
            "stale": False, "benchmark_prices": mm.series(c, shocks, 1.0, 0.0002, 1), "rows": {}}
    codes = {}
    seed = 100
    for sub, (ig, ts, drift, now, ago) in PLAN.items():
        for i, t in enumerate(ts):
            seed += 1
            row = mm._row(mm.series(c, shocks, 1.0, drift + 0.0002 * i, seed), now, ago)
            row["index"] = "S&P 500" if i == 0 else "S&P 400"
            snap["rows"][t] = row
            codes[t] = {"sub_industry": sub, "industry": sub[:6], "industry_group": ig}
    return snap, codes


@pytest.fixture
def fake_run(universe):
    """model-momentum's fake node, answering the GICS lookup with the share-class pair named as one company."""
    snap, codes = universe
    return mm.fake_node((snap, None, None, {t: {"sub_industry": v["sub_industry"]} for t, v in codes.items()}),
                        security=SECURITY)


UNIVERSE_OK = {"as_of": AS_OF, "stale": False, "universe": "S&P 1500"}


@pytest.fixture
def node_for(universe):
    """A factory of model-momentum's fake node answering with the full codes (both industry groups), so the build's
    whole path (status, refresh, read, GICS lookup) runs without Node or the network. calls records every call."""
    snap, codes = universe

    def make(calls=None, status=None, refresh=None):
        return mm.fake_node((snap, None, None, codes), calls=calls, status=status or UNIVERSE_OK, refresh=refresh,
                            security=SECURITY)
    return make
