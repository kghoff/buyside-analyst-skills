import pytest
import group as g

CLS = {"status": "official", "sector": {"code": "30", "name": "Consumer Staples"},
       "industry_group": {"code": "3010", "name": "Consumer Staples Distribution & Retail"},
       "industry": {"code": "301010", "name": "Consumer Staples Distribution & Retail"},
       "sub_industry": {"code": "30101030", "name": "Food Retail"}}
MEMBERS = {("sub_industry", "30101030"): ["SFM", "KR", "WMK", "IMKTA", "VLGEA"],
           ("industry", "301010"): ["SFM", "KR", "WMK", "IMKTA", "VLGEA", "COST", "WMT", "DG", "DLTR", "SYY"],
           ("industry_group", "3010"): ["SFM", "KR", "WMK", "IMKTA", "VLGEA", "COST", "WMT", "DG", "DLTR", "SYY"]}


def fake(*args, **kw):
    script, cmd, *rest = args
    if cmd == "members":
        return 0, {"code": rest[1], "name": rest[0], "members": [{"ticker": t} for t in MEMBERS[(rest[0], rest[1])]]}, ""
    raise AssertionError(args)


def test_thin_sub_industry_pulls_extras_and_stays_at_the_sub_industry():
    universe = {"KR", "COST", "WMT", "DG", "DLTR", "SYY"}
    r = g.choose("SFM", CLS, universe, run=fake)
    assert r["level"] == "sub_industry"
    assert sorted(r["extras"]) == ["IMKTA", "VLGEA", "WMK"]
    assert "SFM" not in r["members"], "the stock is never its own neighbour"
    assert "fetched 3 from the S&P 1500" in r["why"][0]
    assert r["trade_wind"]["members"] == ["KR", "COST", "WMT", "DG", "DLTR", "SYY"]


def test_still_thin_steps_up_to_the_industry_and_says_why():
    MEMBERS[("sub_industry", "30101030")] = ["SFM", "KR"]
    try:
        r = g.choose("SFM", CLS, {"KR", "COST", "WMT", "DG"}, run=fake)
    finally:
        MEMBERS[("sub_industry", "30101030")] = ["SFM", "KR", "WMK", "IMKTA", "VLGEA"]
    assert r["level"] == "industry"
    assert any("one level up" in w for w in r["why"])


def test_not_classified_stops_and_names_the_override_command():
    with pytest.raises(SystemExit, match="override SFM"):
        g.classify("SFM", run=lambda *a, **k: (0, {"SFM": {"status": "not_classified", "reason": "x"}}, ""))
