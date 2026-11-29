"""Step 4's GICS candidates (candidates.py) and the C12 gate (comps_check.py). Why it matters: the comp sheet must
start from the sub-industry (C12), every member left out must have a reason the user can see, and a GICS change
since the comps were chosen must not slip in unnoticed. The GICS layer is faked; no network."""
import pytest

import candidates as CA
import comps_check as CC

HCE = {"code": "35101010", "name": "Health Care Equipment"}


def fake_cli(lookup, members=None, code=0, err=""):
    calls = []

    def cli(*args):
        calls.append(args)
        if code:
            return code, None, err
        if args[0] == "lookup":
            return 0, lookup, ""
        return 0, {"members": members or []}, ""
    cli.calls = calls
    return cli


def official(t="DXCM", **k):
    return {t: {"status": "official", "ticker": t, "sub_industry": HCE, "industry_group": {"code": "3510"},
                "as_of": "2026-11-29", "stale": False, **k}}


def test_members_come_from_the_gics_layer_with_overrides_and_without_the_subject():
    mem = [{"ticker": "DXCM", "security": "Dexcom", "index": "S&P 500", "status": "official"},
           {"ticker": "ABT", "security": "Abbott", "index": "S&P 500", "status": "official"},
           {"ticker": "PRIV", "security": None, "index": None, "status": "user"}]
    cli = fake_cli(official(), mem)
    res = CA.candidates("dxcm", cli)
    assert cli.calls[1] == ("members", "sub_industry", "35101010", "--include-user")
    assert [m["ticker"] for m in res["members"]] == ["ABT", "PRIV"]
    assert res["subject"]["sub_industry"] == HCE and res["warnings"] == []


def test_an_off_index_subject_falls_back_to_research_and_says_so():
    res = CA.candidates("PRIV", fake_cli({"PRIV": {"status": "not_classified", "ticker": "PRIV",
                                                    "reason": "not in the S&P 500/400/600 as of 2026-11-29"}}))
    assert res["members"] == [] and res["subject"]["status"] == "not_classified"
    assert "propose comps from the research and the web" in res["warnings"][0]


def test_stale_data_and_a_user_override_are_warned():
    res = CA.candidates("DXCM", fake_cli(official(status="user", stale=True, stale_reason="refresh failed",
                                                  note="user-supplied 2026-11-29: mine"), []))
    assert any("stale" in w for w in res["warnings"]) and any("your override" in w for w in res["warnings"])


def test_no_gics_data_stops_with_the_layers_message():
    with pytest.raises(SystemExit, match="no GICS data yet"):
        CA.candidates("DXCM", fake_cli({}, code=1, err="no GICS data yet: run refresh"))


CAND = {"subject": {"ticker": "DXCM", "status": "official", "sub_industry": HCE},
        "members": [{"ticker": t} for t in ("ABT", "MDT", "PODD", "SYK")]}


def good():
    return {"subject": "DXCM", "gics": {"code": "35101010"}, "core": ["ABT", "PODD"],
            "comps": [{"ticker": "ABT", "group": "Sub-industry: Health Care Equipment"},
                      {"ticker": "PODD", "group": "Sub-industry: Health Care Equipment"},
                      {"ticker": "TNDM", "group": "Look-alike: diabetes devices", "why": "same pump-and-sensor users"}],
            "pruned": [{"ticker": "MDT", "why": "conglomerate; diabetes is a small segment"},
                       {"ticker": "SYK", "why": "orthopaedic capital equipment, hospital buyers"}]}


def test_a_complete_accounting_passes():
    assert CC.check(good(), CAND) == []


@pytest.mark.parametrize("change, expect", [
    (lambda c: c["pruned"].pop(), "SYK is in the sub-industry but neither a comp nor pruned"),
    (lambda c: c["pruned"][0].update(why=" "), "MDT is pruned without a reason"),
    (lambda c: c["comps"][0].update(group="Look-alike: big medtech"), "ABT is a sub-industry member"),
    (lambda c: c["comps"][2].update(group="Sub-industry: Health Care Equipment"), "TNDM is not in the sub-industry"),
    (lambda c: c["comps"][2].pop("why"), "TNDM is a look-alike without a reason"),
    (lambda c: c["core"].append("MDT"), "core peer MDT is not among the comps"),
    (lambda c: c.update(gics={"code": "35101020"}), "propose the comps afresh"),
    (lambda c: c["comps"][1].update(group="Diabetes devices"), "its group must start with"),
])
def test_each_gap_in_the_accounting_is_named(change, expect):
    c = good()
    change(c)
    assert any(expect in p for p in CC.check(c, CAND)), CC.check(c, CAND)


def test_a_member_new_since_the_comps_were_chosen_is_caught_and_named():
    cand = {**CAND, "members": CAND["members"] + [{"ticker": "NEWCO"}]}
    assert any(p.startswith("NEWCO is in the sub-industry") for p in CC.check(good(), cand))
    assert CC.new_members(good(), cand) == ["NEWCO"]


def test_an_unclassified_subject_checks_only_labels_and_core_peers():
    cand = {"subject": {"ticker": "PRIV", "status": "not_classified"}, "members": []}
    c = {"subject": "PRIV", "gics": None, "core": ["TNDM"], "comps": [
        {"ticker": "TNDM", "group": "Look-alike: diabetes devices", "why": "same users"}]}
    assert CC.check(c, cand) == []


def test_subject_asked_with_a_dash_is_still_left_out_of_its_own_members():
    """The layer answers BRK-B as ticker BRK.B (dot spelling) and lists it so; the subject must not become its own comp."""
    look = {"BRK-B": {**official("BRK.B")["BRK.B"]}}
    res = CA.candidates("BRK-B", fake_cli(look, [{"ticker": "BRK.B"}, {"ticker": "MKL"}]))
    assert [m["ticker"] for m in res["members"]] == ["MKL"]


BRK_CAND = {"subject": {"ticker": "PGR", "status": "official", "sub_industry": {"code": "40301050", "name": "P&C"}},
            "members": [{"ticker": "BRK.B"}, {"ticker": "CINF"}]}


def test_tickers_are_compared_in_the_layers_spelling_not_as_typed():
    """The layer lists BRK.B upper case; a user typing brk-b or cinf must not get false 'not a member' lines."""
    c = {"subject": "PGR", "gics": {"code": "40301050"}, "core": ["BRK-B"], "pruned": [],
         "comps": [{"ticker": "BRK-B", "group": "Sub-industry: P&C"}, {"ticker": " cinf", "group": "Sub-industry: P&C"}]}
    assert CC.check(c, BRK_CAND) == []
    assert CC.new_members(c, BRK_CAND) == []


def test_a_repeated_ticker_is_named():
    c = good()
    c["comps"].append(dict(c["comps"][0], ticker="abt"))
    c["pruned"].append(dict(c["pruned"][0]))
    probs = CC.check(c, CAND)
    assert any("ABT is listed twice" in p for p in probs) and any("MDT is listed twice" in p for p in probs)


def test_the_subject_may_not_be_its_own_comp():
    c = good()
    c["comps"].append({"ticker": "dxcm", "group": "Look-alike: itself", "why": "x"})
    assert any("the subject DXCM is listed as a comp" in p for p in CC.check(c, CAND))


def test_a_comps_file_from_before_gics_says_so():
    c = good()
    del c["gics"]
    probs = CC.check(c, CAND)
    assert any("predates GICS" in p for p in probs) and not any("None" in p for p in probs)


def test_official_subject_whose_sub_industry_did_not_join_is_not_called_off_index():
    look = {"DXCM": {"status": "official", "ticker": "DXCM", "sub_industry": {"code": None, "name": None},
                     "problem": 'sub-industry "X" is not in the GICS hierarchy'}}
    res = CA.candidates("DXCM", fake_cli(look))
    assert res["members"] == [] and "did not join to a GICS code" in res["warnings"][-1]
    assert "not in the S&P 1500" not in res["warnings"][-1] and "is not in the GICS hierarchy" in res["warnings"][-1]
    # and comps_check treats that subject as unclassified, as candidates does
    c = {"subject": "DXCM", "gics": None, "core": [], "comps": [
        {"ticker": "TNDM", "group": "Look-alike: devices", "why": "w"}]}
    assert CC.check(c, {"subject": res["subject"], "members": []}) == []


def test_unclassified_subject_cannot_have_sub_industry_labelled_comps():
    cand = {"subject": {"ticker": "PRIV", "status": "not_classified"}, "members": []}
    c = {"subject": "PRIV", "gics": None, "core": [], "comps": [{"ticker": "TNDM", "group": "Sub-industry: devices"}]}
    assert any("TNDM" in p and "no sub-industry" in p for p in CC.check(c, cand))


def test_no_node_or_a_timeout_stops_with_a_plain_message(monkeypatch):
    import subprocess

    def boom(*a, **k):
        raise FileNotFoundError("node")
    monkeypatch.setattr(subprocess, "run", boom)
    with pytest.raises(SystemExit, match="node"):
        CA.run_cli("lookup", "DXCM")

    def slow(*a, **k):
        raise subprocess.TimeoutExpired("node", 600)
    monkeypatch.setattr(subprocess, "run", slow)
    with pytest.raises(SystemExit, match="did not answer"):
        CA.run_cli("lookup", "DXCM")


def test_stale_warning_without_a_reason_has_no_empty_brackets():
    res = CA.candidates("DXCM", fake_cli(official(stale=True), []))
    assert not any("None" in w for w in res["warnings"])
