"""Step 5's SEC data for every comp (fetch_xbrl.py). Why it matters: a comp silently left without SEC data would show
blanks with no reason, and a stale or broken cached file would put old numbers on the sheet. The CLI is faked."""
import json
import os
import shutil
import time

import fetch_xbrl as F
from conftest import FIX

SMALL = os.path.join(FIX, "xbrl_small.json")


def setup(tmp_path, comps=("PODD", "TNDM")):
    w, md = tmp_path / "work", tmp_path / "model"
    w.mkdir()
    md.mkdir()
    json.dump({"subject": "DXCM", "core": [], "comps": [{"ticker": t} for t in comps], "files": {}},
              open(w / "comps.json", "w"))
    return w, md


def runner(ok=("DXCM", "PODD", "TNDM"), calls=None):
    def run(cli, t):
        (calls if calls is not None else []).append(t)
        return (open(SMALL).read(), None) if t in ok else (None, f"no SEC filings found for {t}")
    return run


def test_every_comp_and_the_subject_get_a_file_or_a_recorded_error(tmp_path):
    w, md = setup(tmp_path)
    out = F.fetch(str(w), str(md), cli="cli.js", runner=runner(ok=("DXCM", "PODD")))
    cfg = json.load(open(w / "comps.json"))
    assert cfg["files"]["DXCM"]["xbrl"] == str(w / "xbrl" / "DXCM.json")
    assert cfg["files"]["TNDM"] == {"xbrl_error": "no SEC filings found for TNDM"}
    assert out["TNDM"] == "FAILED: no SEC filings found for TNDM"


def test_model_industrys_peer_file_is_reused_before_fetching(tmp_path):
    w, md = setup(tmp_path)
    shared = md / "Industry P&L" / "peers" / "PODD" / "xbrl.json"
    shared.parent.mkdir(parents=True)
    shutil.copy(SMALL, shared)
    calls = []
    F.fetch(str(w), str(md), cli="cli.js", runner=runner(calls=calls))
    assert "PODD" not in calls
    assert json.load(open(w / "comps.json"))["files"]["PODD"]["xbrl"] == str(shared)


def test_an_own_cache_is_reused_under_30_days_and_refetched_after(tmp_path):
    w, md = setup(tmp_path, comps=())
    F.fetch(str(w), str(md), cli="cli.js", runner=runner())
    calls = []
    F.fetch(str(w), str(md), cli="cli.js", runner=runner(calls=calls), now=lambda: time.time() + 29 * 86400)
    assert calls == []
    F.fetch(str(w), str(md), cli="cli.js", runner=runner(calls=calls), now=lambda: time.time() + 31 * 86400)
    assert calls == ["DXCM"]


def test_a_file_without_ttm_or_balances_is_an_error_not_a_source(tmp_path):
    w, md = setup(tmp_path, comps=())
    F.fetch(str(w), str(md), cli="cli.js", runner=lambda cli, t: ('{"ticker": "DXCM", "ttm": null}', None))
    assert "no TTM block" in json.load(open(w / "comps.json"))["files"]["DXCM"]["xbrl_error"]


def test_a_missing_cli_is_named(tmp_path):
    w, md = setup(tmp_path, comps=())
    F.fetch(str(w), str(md), cli=str(tmp_path / "nope.js"))
    assert "not installed" in json.load(open(w / "comps.json"))["files"]["DXCM"]["xbrl_error"]


def test_a_garbled_or_oddly_shaped_cached_file_is_refetched_not_a_crash(tmp_path):
    w, md = setup(tmp_path, comps=("PODD",))
    shared = md / "Industry P&L" / "peers" / "PODD" / "xbrl.json"
    shared.parent.mkdir(parents=True)
    shared.write_bytes(b'{"ttm": {"a": 1}, "annual": [')           # cut off mid-write
    (w / "xbrl").mkdir()
    (w / "xbrl" / "DXCM.json").write_bytes(b"\xff\xfe\x00bad")       # not even text
    calls = []
    F.fetch(str(w), str(md), cli="cli.js", runner=runner(calls=calls))
    assert sorted(calls) == ["DXCM", "PODD"]
    assert json.load(open(w / "comps.json"))["files"]["PODD"]["xbrl"] == str(w / "xbrl" / "PODD.json")
    assert F.usable(str(w / "xbrl" / "DXCM.json"))
    (w / "xbrl" / "X.json").write_text('{"ttm": {"a": 1}, "annual": []}')
    assert not F.usable(str(w / "xbrl" / "X.json"))


def test_text_that_is_not_json_is_named_as_such_and_leaves_no_cache_file(tmp_path):
    w, md = setup(tmp_path, comps=())
    F.fetch(str(w), str(md), cli="cli.js", runner=lambda cli, t: ('{"ttm": ', None))
    assert "not valid JSON" in json.load(open(w / "comps.json"))["files"]["DXCM"]["xbrl_error"]
    assert not (w / "xbrl" / "DXCM.json").exists()


def test_a_comps_file_without_files_is_filled_in(tmp_path):
    w, md = setup(tmp_path, comps=())
    cfg = json.load(open(w / "comps.json"))
    del cfg["files"]
    json.dump(cfg, open(w / "comps.json", "w"))
    F.fetch(str(w), str(md), cli="cli.js", runner=runner())
    assert "xbrl" in json.load(open(w / "comps.json"))["files"]["DXCM"]


def test_a_failure_drops_a_stale_xbrl_path(tmp_path):
    w, md = setup(tmp_path, comps=())
    F.fetch(str(w), str(md), cli="cli.js", runner=runner())
    F.fetch(str(w), str(md), cli="cli.js", runner=runner(ok=()), now=lambda: time.time() + 40 * 86400)
    assert json.load(open(w / "comps.json"))["files"]["DXCM"] == {"xbrl_error": "no SEC filings found for DXCM"}


class P:
    def __init__(self, rc, out="", err=""):
        self.returncode, self.stdout, self.stderr = rc, out, err


def test_the_cli_error_that_is_recorded_is_the_message_not_the_node_footer(tmp_path, monkeypatch):
    cli = tmp_path / "cli.js"
    cli.write_text("")
    err = "file:///x/cli.js:9\n  throw new Error('no SEC filings found for ZZZ');\nError: no SEC filings found for ZZZ\n    at run (cli.js:9)\n\nNode.js v22.1.0"
    monkeypatch.setattr(F.subprocess, "run", lambda *a, **k: P(1, "", err))
    text, why = F.run_cli(str(cli), "ZZZ")
    assert text is None and "no SEC filings found for ZZZ" in why and "Node.js" not in why


def test_a_hung_cli_is_an_error_for_that_ticker_not_a_crash(tmp_path, monkeypatch):
    cli = tmp_path / "cli.js"
    cli.write_text("")

    def hang(*a, **k):
        raise F.subprocess.TimeoutExpired("node", 1)
    monkeypatch.setattr(F.subprocess, "run", hang)
    assert "timed out" in F.run_cli(str(cli), "ZZZ")[1]


def test_usable_matches_what_quality_needs(tmp_path):
    def u(x):
        p = tmp_path / "u.json"
        p.write_text(json.dumps(x))
        return F.usable(str(p))
    good = json.load(open(SMALL))
    assert u(good)
    assert not u([1])                                       # top level is not an object
    assert not u({**good, "ttm": "x"})                      # a TTM that is not a block
    assert not u({**good, "annual": {"income": {"2024": {}}, "balance": {"2023": {}}}})   # no year in both
    assert not u({**good, "annual": {"income": {"2024": {}}, "balance": []}})


def test_ticker_is_upper_cased_for_the_peer_folder_and_cache_name_but_the_key_is_as_given(tmp_path):
    w, md = setup(tmp_path, comps=("podd",))
    shared = md / "Industry P&L" / "peers" / "PODD" / "xbrl.json"
    shared.parent.mkdir(parents=True)
    shutil.copy(SMALL, shared)
    F.fetch(str(w), str(md), cli="cli.js", runner=runner())
    assert json.load(open(w / "comps.json"))["files"]["podd"]["xbrl"] == str(shared)


def test_a_cli_that_exits_0_with_no_json_is_named(tmp_path, monkeypatch):
    cli = tmp_path / "cli.js"
    cli.write_text("")
    monkeypatch.setattr(F.subprocess, "run", lambda *a, **k: P(0, "oops\n", "stray warning"))
    assert F.run_cli(str(cli), "ZZZ") == (None, "the SEC tool printed no JSON")


def test_the_cli_is_called_with_the_upper_case_ticker(tmp_path):
    w, md = setup(tmp_path, comps=("podd",))
    calls = []
    F.fetch(str(w), str(md), cli="cli.js", runner=runner(calls=calls))
    assert "PODD" in calls and "podd" not in calls


def _old_tool_copy(dest):
    """SMALL as the SEC tool wrote it before schemaVersion 11 (no employee_related_liabilities field)."""
    x = json.load(open(SMALL))
    x.pop("schemaVersion")
    dest.parent.mkdir(parents=True, exist_ok=True)
    json.dump(x, open(dest, "w"))


def test_a_file_from_before_the_tools_schema_11_is_refetched_not_reused(tmp_path):
    """Files written before employee_related_liabilities existed lack the field, which quality.py would read as
    'the company has none': SFM's ROIC stayed too low on such a file. Neither model-industry's peer file nor the own
    cache is reused below schema 11, however recent."""
    w, md = setup(tmp_path, comps=("PODD",))
    _old_tool_copy(md / "Industry P&L" / "peers" / "PODD" / "xbrl.json")
    _old_tool_copy(w / "xbrl" / "DXCM.json")
    calls = []
    F.fetch(str(w), str(md), cli="cli.js", runner=runner(calls=calls))
    assert sorted(calls) == ["DXCM", "PODD"]
    cfg = json.load(open(w / "comps.json"))
    assert cfg["files"]["PODD"]["xbrl"] == str(w / "xbrl" / "PODD.json")       # its own fresh copy, not the old one
    assert json.load(open(w / "xbrl" / "DXCM.json"))["schemaVersion"] == 11
