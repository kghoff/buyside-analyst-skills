"""The monitor's group is model-momentum's group (spec 2: "the monitor's group basket is model-momentum's"): the same
GICS level, the same members, the same share-class folds. It reads the universe snapshot and never refreshes it (P-4:
a refresh takes about 25 minutes; a stale snapshot only changes who is in the basket, and the note says so)."""
import os

import pytest

import members as mb
import group as g

CLS = {"status": "official", "security": "DexCom Inc.", "sector": {"code": "35", "name": "Health Care"},
       "industry_group": {"code": "3510", "name": "HC Equipment & Services"},
       "industry": {"code": "351010", "name": "HC Equipment & Supplies"},
       "sub_industry": {"code": "35101010", "name": "Health Care Equipment"}}
LISTS = {("sub_industry", "35101010"): ["DXCM", "ABT", "MDT", "BSX", "PODD", "FOX", "FOXA"],
         ("industry", "351010"): ["DXCM", "ABT", "MDT", "BSX", "PODD"],
         ("industry_group", "3510"): ["DXCM", "ABT", "MDT", "BSX", "PODD", "UNH"]}
NAMES = {"FOX": "Fox Corp (Class B)", "FOXA": "Fox Corp (Class A)"}
EST = {"fy1": {"end": "2026-12-31", "now": 2.2, "d90": 2.0}, "fy2": {"end": "2027-12-31", "now": 2.5, "d90": 2.3}}
ROWS = {t: {"estimates": EST, "valuation": {"price": 50.0, "shares": 1e8}} for t in
        ("DXCM", "ABT", "MDT", "BSX", "PODD", "UNH", "FOXA", "FOX")}


def fake(calls, status=None):
    def run(script, *args, timeout=None):
        name, (cmd, *rest) = os.path.basename(script), args
        calls.append((name, *args))
        if name == "refresh_universe.mjs":
            raise AssertionError("the monitor must never refresh the universe (P-4)")
        if name == "gics-cli.mjs" and cmd == "lookup":
            return 0, {rest[0]: CLS}, ""
        if name == "gics-cli.mjs" and cmd == "members":
            ts = LISTS[(rest[0], rest[1])]
            return 0, {"code": rest[1], "name": rest[0],
                       "members": [{"ticker": t, "security": NAMES.get(t, f"{t} Inc.")} for t in ts]}, ""
        if name == "universe-cli.mjs" and cmd == "status":
            return 0, status or {"as_of": "2026-11-30", "stale": False}, ""
        if name == "universe-cli.mjs" and cmd == "read":
            assert "--no-prices" in rest, "the monitor fetches its prices fresh; it reads only the list"
            return 0, {"as_of": "2026-11-30", "rows": ROWS}, ""
        raise AssertionError(args)
    return run


def test_pick_is_model_momentums_choice_and_never_refreshes():
    calls = []
    got = mb.pick("DXCM", run=fake(calls))
    want = g.choose("DXCM", CLS, set(ROWS), run=fake([]))
    assert got["members"] == want["members"] and got["level"] == want["level"] == "sub_industry"
    assert "DXCM" not in got["members"]
    assert sorted(got["members"]) == ["ABT", "BSX", "FOX", "MDT", "PODD"]      # FOXA folded into FOX, counted once
    assert got["snapshot_as_of"] == "2026-11-30" and got["stale"] is False
    assert not any(c[0] == "refresh_universe.mjs" for c in calls)


def test_pick_carries_the_snapshots_group_revisions_for_the_quadrant():
    got = mb.pick("DXCM", run=fake([]))
    rv = got["revisions"]
    assert rv["up"] == 5 and rv["down"] == 0 and rv["agg_ntm_change"] > 0
    assert "per" not in rv


def test_a_stale_snapshot_is_said_not_refreshed():
    got = mb.pick("DXCM", run=fake([], status={"as_of": "2026-09-01", "stale": True}))
    assert got["stale"] is True and got["snapshot_as_of"] == "2026-09-01"


def test_not_classified_names_the_override_command():
    def run(script, *args, timeout=None):
        if os.path.basename(script) == "gics-cli.mjs":
            return 0, {"ZZZ": {"status": "not_classified", "reason": "not in the S&P 1500"}}, ""
        return fake([])(script, *args)
    with pytest.raises(SystemExit, match="override"):
        mb.pick("ZZZ", run=run)


def test_pick_reports_how_many_members_the_revisions_counted():
    got = mb.pick("DXCM", run=fake([]))
    assert got["revisions_counted"] == got["revisions"]["counted"] == len(got["members"])


def test_main_turns_any_failure_into_a_json_error(monkeypatch, capsys):
    """The skill reads members.json whatever happens; a crash must still leave {error} there, and a non-zero exit."""
    import json
    import sys

    def boom(t):
        raise RuntimeError("node was killed")
    monkeypatch.setattr(mb, "pick", boom)
    monkeypatch.setattr(sys, "argv", ["members.py", "--ticker", "dxcm"])
    with pytest.raises(SystemExit) as e:
        mb.main()
    assert e.value.code != 0
    out = json.loads(capsys.readouterr().out)
    assert out["members"] == [] and "node was killed" in out["error"]
