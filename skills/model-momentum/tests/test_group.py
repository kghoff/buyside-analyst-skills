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
    assert "fetched 3 from outside the universe" in r["why"][0]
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


# C1: two listings of one company are one neighbour, and the stock's own other class is no neighbour at all: GOOG
# beside GOOGL would put the stock in its own basket (beta and R² near 1), and FOX + FOXA would count Fox twice.
SEC = {"GOOGL": "Alphabet Inc. (Class A)", "GOOG": "Alphabet Inc. (Class C)", "META": "Meta Platforms",
       "FOXA": "Fox Corporation (Class A)", "FOX": "Fox Corporation (Class B)", "PINS": "Pinterest",
       "SNAP": "Snap Inc.", "NWSA": "News Corp (Class A)", "NWS": "News Corp (Class B)", "NYT": "New York Times"}
SUB = ["GOOGL", "GOOG", "META", "FOXA", "FOX", "PINS"]
IG = SUB + ["SNAP", "NWSA", "NWS", "NYT"]
CLS2 = {"sector": {"code": "50"}, "industry_group": {"code": "5020"}, "industry": {"code": "502030"},
        "sub_industry": {"code": "50203010"}, "security": SEC["GOOGL"]}


def fake2(*args, **kw):
    script, cmd, level, code, *_ = args
    ts = SUB if level != "industry_group" else IG
    return 0, {"code": code, "name": level, "members": [{"ticker": t, "security": SEC[t]} for t in ts]}, ""


def test_issuer_strips_the_share_class_only():
    assert g.issuer("Alphabet Inc. (Class C)") == "Alphabet Inc."
    assert g.issuer("Berkshire Hathaway (Series B) ") == "Berkshire Hathaway"
    assert g.issuer("Snap Inc.") == "Snap Inc."
    assert g.issuer(None) == ""


def test_the_stocks_twin_is_dropped_and_a_twin_pair_of_neighbours_counts_once():
    universe = set(IG) - {"FOX"}                       # FOXA in the universe, FOX not: FOXA is kept
    r = g.choose("GOOGL", CLS2, universe, run=fake2)
    assert "GOOG" not in r["members"], "the stock's own other class is not a neighbour"
    assert r["members"] == ["META", "FOXA", "PINS"]
    assert r["folded"] == {"FOXA": ["FOX"]}, "the folded listing's shares are added to the kept row's"
    assert any(f.startswith("GOOG dropped") for f in r["folds"])
    assert "FOX folded into FOXA: one company, counted once" in r["folds"]
    assert r["trade_wind"]["members"] == ["META", "FOXA", "PINS", "SNAP", "NWS", "NYT"], "the trade wind folds too"
    assert r["trade_wind"]["folded"] == {"FOXA": ["FOX"], "NWS": ["NWSA"]}


def test_a_twin_pair_both_in_the_universe_keeps_the_first_by_sort():
    r = g.choose("META", {**CLS2, "security": SEC["META"]}, set(IG), run=fake2)
    assert r["members"] == ["GOOG", "FOX", "PINS"]
    assert r["folded"] == {"GOOG": ["GOOGL"], "FOX": ["FOXA"]}
    assert r["trade_wind"]["folded"]["NWS"] == ["NWSA"]


def test_members_without_prices_do_not_count_toward_the_three():
    """I2: a member whose price fetch failed stays a member (its estimates count) but cannot carry the returns; with
    too few priced, the group steps up a level and says why."""
    universe = {"KR", "WMK", "IMKTA", "COST", "WMT", "DG", "DLTR", "SYY"}
    r = g.choose("SFM", CLS, universe, run=fake, unpriced={"KR", "WMK"})
    assert r["level"] != "sub_industry"
    assert any("without prices" in w for w in r["why"])
