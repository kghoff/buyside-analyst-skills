"""A fake node for the build: the universe CLI's read answer (four S&P 500 members and one S&P 400) and
fetch_market's ^GSPC / ^TNX closes, so the whole build runs without Node, Yahoo or the user's files. The seed is
synthetic (test_layout_decomp.rows), never FE's numbers."""
import json
import os

import pytest

from test_layout_decomp import rows as year_rows

AS_OF = "2026-11-30"


def est(n1, n2):
    def f(n, end):
        return {"end": end, "now": n, "d7": n, "d30": n * 0.99, "d60": n, "d90": n * 0.97, "up7": 0, "up30": 3,
                "down7": 0, "down30": 1, "analysts": 20, "currency": "USD"}
    return {"fy1": f(n1, "2026-12-31"), "fy2": f(n2, "2027-12-31")}


def snapshot(as_of=AS_OF):
    rows = {}
    for t, (idx, n1, n2, mcap, sh) in {"AAA": ("S&P 500", 10, 11, 3e12, 1e10), "BBB": ("S&P 500", 6, 7, 1e12, 5e9),
                                       "CCC": ("S&P 500", 4, 5, 5e11, 4e9), "DDD": ("S&P 500", 2, 2.2, 2e11, 3e9),
                                       "EEE": ("S&P 400", 1, 1, 1e10, 1e9)}.items():
        rows[t] = {"extra": False, "index": idx, "estimates": est(n1, n2),
                   "valuation": {"price": mcap / sh, "currency": "USD", "shares": sh, "market_cap": mcap,
                                 "trailing_eps": n1 * 0.85, "dividend_yield": 0.012}}
    return {"as_of": as_of, "stale": False, "universe": "S&P 1500", "rows": rows}


def prices():
    years = [f"{y}-12-31" for y in range(1991, 2026)]
    recent = ["2026-11-25", "2026-11-26", "2026-11-28", "2026-11-30"]
    return {"from": "1990-12-21",
            "gspc": {"dates": recent, "close": [6800.0, 6850.0, 6880.0, 6900.0], "source": "fake"},
            "tnx": {"dates": years + recent, "close": [5.0] * len(years) + [4.1, 4.1, 4.15, 4.2], "source": "fake"}}


def seed_years():
    return [r for r in year_rows() if isinstance(r["year"], int)]


def write_seed(path, years=None):
    json.dump({"years": years or seed_years(),
               "fe_point": {"date": "2026-11-17", "ntm": 300.0, "price": 6700.0, "source": "FE: FactSet",
                            "note": "fake FE point"}, "file": "fake.xlsx"}, open(path, "w"))
    return str(path)


@pytest.fixture
def seed_file(tmp_path):
    return write_seed(tmp_path / "seed.json")


@pytest.fixture
def fake_run():
    """run(script, *args) -> (exit code, JSON answer, stderr), as build.node; .snap is the universe answer, .calls
    every call made."""
    calls = []

    def run(script, *args, timeout=900):
        calls.append((os.path.basename(script), args))
        if os.path.basename(script) == "universe-cli.mjs":
            return 0, run.snap, ""
        if os.path.basename(script) == "fetch_market.mjs":
            return 0, prices(), ""
        raise AssertionError(f"unexpected script {script}")
    run.snap, run.calls = snapshot(), calls
    return run
