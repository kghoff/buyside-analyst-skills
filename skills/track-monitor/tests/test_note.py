"""The note leads with the conclusion (the house's "conclusion first"): a reader who stops after the first line knows
whether to run a review. It never hides a gap: missing numbers are said, not left out."""
import datetime as dt
import json
import os
import subprocess
import sys

import note

HERE = os.path.dirname(os.path.abspath(__file__))
ROW = {"ticker": "DXCM", "as_of": "2026-12-07", "since": "2026-11-30", "thesis_date": "2026-11-19", "price": 62.0,
       "ret_since": -0.05, "rel_spx_since": -0.06, "rel_group_since": -0.04, "ret_thesis": -0.22,
       "rel_spx_thesis": -0.25, "rel_group_thesis": -0.2, "ret_ytd": 0.0, "rel_spx_ytd": 0.01, "rel_group_ytd": 0.02,
       "group_rel_3m": 0.01, "group_rel_12_1": -0.03, "quadrant": "early", "beta": 0.8, "idio_sigma_daily": 0.015,
       "idio_days": [{"date": "2026-12-04", "move": -0.08, "group": 0.01, "idio": -0.088, "sigmas": -5.9}],
       "revisions": {"0y": {"end": "2026-12-31", "now": 2.7, "chg_7d": 0.0, "chg_30d": 0.038, "chg_90d": 0.08,
                            "up_30d": 3, "down_30d": 1}},
       "changes": [{"date": "2026-12-03", "firm": "F", "fromGrade": "Hold", "toGrade": "Buy", "action": "up"}],
       "short": {"pct_float": 0.04, "days_to_cover": 2.1, "date": "2026-11-14"}, "next_earnings": "2027-02-11",
       "target_mean": 95, "analysts": 25, "to_buy": 0.013, "to_no_brainer": None, "to_trim": None,
       "levels": {"buy": 62.84, "no_brainer": None, "trim": None}, "members": 14, "member_problems": {},
       "data_notes": ["BAD left out of the group basket: No data"]}
TRIP = {"id": "watch_buy", "rule": "R-214", "says": "the price 62.00 is at or below the buy price",
        "suggests": "/track-review"}


def test_conclusion_first(tmp_path):
    md = note.write(str(tmp_path), ROW, [TRIP], flags=[], debate=["- [2026-12-03] bear: ..."], chart=None,
                    status="watch")
    lines = open(md).read().splitlines()
    assert os.path.basename(md) == "2026-12-07 DXCM monitor.md"
    assert lines[0] == "# DXCM monitor, 2026-12-07"
    assert lines[2].startswith("**Review suggested:**") and "R-214" in lines[2]
    t2 = note.write(str(tmp_path / "b"), ROW, [], flags=[], debate=[], chart=None, status="watch")
    assert open(t2).read().splitlines()[2].startswith("**Nothing to do this week.**")


def test_other_suggestions_sit_under_the_conclusion_without_making_it_a_review(tmp_path):
    soon = {"id": "earnings_soon", "rule": "R-269", "says": "the print is on 2026-12-15", "suggests": "/model-earnings-before"}
    lines = open(note.write(str(tmp_path), ROW, [soon], [], [], None, "long")).read().splitlines()
    assert lines[2].startswith("**Nothing to do this week.**")
    assert "/model-earnings-before" in lines[3] and "R-269" in lines[3]


def test_body_carries_the_week_and_says_every_gap(tmp_path):
    flags = [{"kind": "tone_shift", "driver": None, "what": "management stopped saying 'record'"}]
    t = open(note.write(str(tmp_path), ROW, [TRIP], flags, ["- [2026-12-03] bear · new · rising · stage: formation · x"],
                        "2026-12-07 DXCM monitor.png", "watch")).read()
    for h in ("## Price", "## The Street", "## The debate this week", "## Flags", "## Levels", "## Data notes"):
        assert h in t, h
    assert "-5.9" in t and "2026-12-04" in t                     # the flagged idio day, dated
    assert "- [2026-12-03] bear · new · rising" in t              # the librarian's bullets verbatim
    assert "management stopped saying 'record'" in t
    assert "BAD left out" in t
    assert "![" in t and "monitor.png" in t
    assert "62.84" in t


def test_numbers_missing_still_writes_a_note(tmp_path):
    """Spec 8: Yahoo down still yields the week's note; it says the numbers are missing and why."""
    md = note.write(str(tmp_path), None, [], [], [], None, "watch", ticker="DXCM", day="2026-12-07",
                    problem="Yahoo bars DXCM: fetch failed")
    t = open(md).read()
    assert t.splitlines()[0] == "# DXCM monitor, 2026-12-07"
    assert "numbers are missing" in t and "fetch failed" in t


def _series(n, f):
    d, out = dt.date(2025, 1, 1), []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += dt.timedelta(1)
    px = [f(i) for i in range(n)]
    return {"dates": out, "close": px, "adjclose": px}


def test_chart_and_cli(tmp_path):
    s = _series(300, lambda i: 60 + i * 0.01)
    w = {"ticker": "DXCM", "benchmark": "^SP500TR", "prices": {"DXCM": s, "^SP500TR": _series(300, lambda i: 100.0),
                                                                "ABT": _series(300, lambda i: 100 + i * 0.02)},
         "member_problems": {}, "news": []}
    for name, obj in (("week.json", w), ("row.json", {**ROW, "thesis_date": s["dates"][100]}), ("trips.json", [TRIP]),
                      ("flags.json", [])):
        json.dump(obj, open(tmp_path / name, "w"))
    (tmp_path / "debate_new.md").write_text("- [2026-12-03] bear · new · rising · stage: formation · x\n")
    out = subprocess.run([sys.executable, os.path.join(HERE, "..", "scripts", "note.py"), "--row",
                          str(tmp_path / "row.json"), "--trips", str(tmp_path / "trips.json"), "--flags",
                          str(tmp_path / "flags.json"), "--debate", str(tmp_path / "debate_new.md"), "--week",
                          str(tmp_path / "week.json"), "--status", "watch", "--out-dir", str(tmp_path / "Monitor")],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert open(got["chart"], "rb").read(4) == b"\x89PNG"
    assert os.path.basename(got["chart"]) in open(got["md"]).read()


def test_basket_size_says_how_many_members_were_used(tmp_path):
    r = {**ROW, "members": 14, "members_used": {"since": 12, "thesis": 12, "ytd": 12, "m3": 12, "m12_1": 11}}
    assert "basket of 12 of 14 members" in open(note.write(str(tmp_path), r, [], [], [], None, "watch")).read()


def test_numbers_missing_note_carries_the_group_error(tmp_path):
    t = open(note.write(str(tmp_path), None, [], [], [], None, "watch", ticker="DXCM", day="2026-12-07",
                        problem="fetch failed", members={"error": "no universe snapshot", "members": []})).read()
    assert "no group measures: no universe snapshot" in t


def test_annual_idio_vol_uses_the_r274_divisor(tmp_path):
    import numbers_week as nw
    t = open(note.write(str(tmp_path), {**ROW, "idio_sigma_daily": 0.01}, [], [], [], None, "watch")).read()
    assert f"annual {0.01 * nw.DAILY_DIVISOR:.1%}" in t


def test_since_row_shows_the_close_the_period_starts_from(tmp_path):
    """The period starts at last week's close (since_base), not at SINCE; the table says which close."""
    t = open(note.write(str(tmp_path), {**ROW, "since_base": "2026-11-27"}, [], [], [], None, "watch")).read()
    assert "| Since the last look | close of 2026-11-27 |" in t


def test_flags_the_thesis_already_knew_are_shown_and_labelled(tmp_path):
    """The Flags section is the librarian's reading, so an old flag still appears, but labelled: the reader must see why
    it did not make the conclusion suggest a review."""
    old = {"kind": "driver_turning", "driver": "gross margin", "what": "Q3 guide walked down",
           "entries": ["guidance.md: 2026-10-28 Walk-down"]}
    new = {"kind": "tone_shift", "driver": None, "what": "CEO stopped saying record",
           "entries": ["management.md: 2026-12-03 Tone"]}
    t = open(note.write(str(tmp_path), ROW, [], [old, new], [], None, "long")).read()
    assert "Q3 guide walked down (known at the last thesis version)" in t
    assert "CEO stopped saying record" in t and "record (known" not in t
    assert t.splitlines()[2].startswith("**Nothing to do this week.**")
    m = open(note.write(str(tmp_path / "b"), None, [], [old], [], None, "long", ticker="DXCM", day="2026-12-07",
                        problem="fetch failed", thesis_date="2026-11-19")).read()
    assert "(known at the last thesis version)" in m
