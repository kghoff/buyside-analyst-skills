"""The review note is what the user reads to decide whether the thesis still stands: the conclusion first (the call
before and after, the point count, the sell signals), every section in a fixed order, and before the pitch rerun a
draft with the review only (the call is not the reviewer's to write, spec 5 step 7)."""
import json

import note

PLAN = {
    "ticker": "DXCM", "as_of": "2027-01-05", "since_version": 1, "since_date": "2026-11-19",
    "what_changed": [{"text": "Volume guide raised to 18%", "anchor": "Earnings Calls/_md/call.md:2"}],
    "thesis_points": [
        {"point": 1, "head": "Volume runway", "status": "intact",
         "evidence": [{"text": "guide raised", "anchor": "Earnings Calls/_md/call.md:2"}], "would_change_it": "a cut"},
        {"point": 2, "head": "Margin | recovery", "status": "weakened",
         "evidence": [{"text": "GM down 80 bps", "anchor": "MOD!CB344"}], "would_change_it": "two quarters up"},
        {"point": 3, "head": "Estimates too low", "status": "intact",
         "evidence": [{"text": "Street moved up", "anchor": "SUM!K15"}], "would_change_it": "Street at ours"}],
    "key_drivers": [{"name": "volume", "base_view_holds": True, "turning": False,
                     "evidence": [{"text": "18%", "anchor": "Earnings Calls/_md/call.md:2"}]}],
    "sell_signals": {"thesis_invalid": {"fires": False, "why": "no point broken", "anchor": "SUM!K15"},
                     "views_converged": {"fires": True, "ours_vs_street_now": 0.039, "at_last_version": 0.071,
                                         "why": "gap under 5%", "anchor": "SUM!K15"},
                     "story_over": {"fires": False, "why": "no deceleration", "anchor": "MOD!CB344"}},
    "premortem": [{"item": "Medicare step", "started": False, "evidence": "nothing", "anchor": "SUM!K15"}],
    "exit_plan": [{"trigger": "second miss", "hit": False, "why": "no miss"}],
    "roll": [{"assumption": "volume_growth", "was": "16%", "proposed": "18%", "anchor": "x.md:2", "reason": "guide"},
             {"assumption": "gm", "was": "63%", "proposed": "62%", "anchor": "MOD!CB344", "reason": "mix"}],
    "judgment_calls": ["Gap at v1 read from the pitch's SUM cells"],
}
BEFORE = {"call": "Watch", "buy": 62.84, "irr": 0.12, "rr": 1.4, "eps": {"FY27": 2.10}}
AFTER = {"call": "Long", "buy": 70.5, "irr": 0.21, "rr": 2.6, "eps": {"FY27": 2.25}}
CHANGES = [{"key": "volume_growth", "was": "16%", "now": "18%", "anchor": "x.md:2", "reason": "guide",
            "thesis": "supports"}]
FULL = ["## What changed", "## Thesis points", "## Key drivers", "## Sell signals", "## Pre-mortem and the exit plan",
        "## Forecast changes", "## Valuation and the call, before and after", "## Judgment calls"]


def test_the_note_opens_with_the_conclusion_and_has_every_section_in_order(tmp_path):
    p = note.write(PLAN, "DXCM", "2027-01-05", str(tmp_path), before=BEFORE, after=AFTER, changes=CHANGES)
    assert p.endswith("2027-01-05 DXCM review.md")
    lines = open(p).read().splitlines()
    assert lines[0].startswith("# ") and "DXCM" in lines[0]      # no draft marker: the full note is a source
    assert lines[1] == ("**Conclusion:** Watch → Long; 2 thesis points intact, 1 weakened, 0 broken; "
                        "sell signals: views converged")
    text = "\n".join(lines)
    pos = [text.index(h) for h in FULL]
    assert pos == sorted(pos)


def test_no_signal_reads_none(tmp_path):
    plan = json.loads(json.dumps(PLAN))
    plan["sell_signals"]["views_converged"]["fires"] = False
    p = note.write(plan, "DXCM", "2027-01-05", str(tmp_path), before=BEFORE, after=AFTER, changes=[])
    assert open(p).read().splitlines()[1].endswith("sell signals: none")


def test_a_rejected_proposal_is_shown_and_a_pipe_does_not_break_the_table(tmp_path):
    p = note.write(PLAN, "DXCM", "2027-01-05", str(tmp_path), before=BEFORE, after=AFTER, changes=CHANGES)
    t = open(p).read()
    fc = t.split("## Forecast changes", 1)[1].split("\n## ", 1)[0]
    assert "volume_growth" in fc and "gm" in fc and "not taken" in fc
    assert "Margin \\| recovery" in t


def test_before_and_after_show_the_call_and_the_numbers(tmp_path):
    p = note.write(PLAN, "DXCM", "2027-01-05", str(tmp_path), before=BEFORE, after=AFTER, changes=CHANGES)
    va = open(p).read().split("## Valuation and the call, before and after", 1)[1].split("\n## ", 1)[0]
    for s in ("Watch", "Long", "$62.84", "$70.50", "12%", "21%", "1.4x", "2.6x", "FY27", "2.10", "2.25"):
        assert s in va, s


def test_the_draft_has_only_the_review_sections_and_no_pdf(tmp_path):
    out = tmp_path / "review_draft.md"
    p = note.write(PLAN, "DXCM", "2027-01-05", None, changes=CHANGES, draft=True, out=str(out))
    assert p == str(out)
    t = out.read_text()
    assert t.startswith("<!-- draft: track-review -->\n# ")      # the brain's sweep skips a draft (lib/brain/sweep.py)
    assert "**Conclusion:**" not in t
    for h in FULL[:6]:
        assert h in t
    for h in FULL[6:]:
        assert h not in t
    assert list(tmp_path.glob("*.pdf")) == []


def test_the_pdf_is_rendered_with_its_table_of_contents(tmp_path, monkeypatch):
    """House rule: every report has a table of contents after the cover; momentum's note passes --no-toc because it
    writes its own, this one leaves render.py's on."""
    seen = {}

    class R:
        returncode = 0
        stdout = stderr = ""

    def fake_run(cmd, **kw):
        seen["cmd"] = cmd
        open(cmd[3], "w").write("pdf")
        return R()

    monkeypatch.setattr(note.subprocess, "run", fake_run)
    md = tmp_path / "x.md"
    md.write_text("# x\n")
    pdf, why = note.render(str(md), str(tmp_path / "x.pdf"), "DXCM review")
    assert why is None and "--no-toc" not in seen["cmd"] and seen["cmd"][1] == note.RENDER


def test_the_pdf_puts_title_and_conclusion_on_a_cover_and_leaves_the_markdown_plain(tmp_path, monkeypatch):
    """render.py puts the contents after a cover block, else first; the cover keeps the conclusion on page one."""
    seen = {}

    class R:
        returncode = 0
        stdout = stderr = ""

    def fake_run(cmd, **kw):
        seen["src"] = open(cmd[2]).read()
        open(cmd[3], "w").write("pdf")
        return R()

    monkeypatch.setattr(note.subprocess, "run", fake_run)
    p = note.write(PLAN, "DXCM", "2027-01-05", str(tmp_path), before=BEFORE, after=AFTER, changes=CHANGES)
    plain = open(p).read()
    note.render(p, p[:-3] + ".pdf", "DXCM review")
    cover = seen["src"].split("</div>", 1)[0]
    assert cover.startswith('<div class="cover"') and "**Conclusion:**" in cover and "## " not in cover
    assert open(p).read() == plain and sorted(x.name for x in tmp_path.iterdir()) == [
        "2027-01-05 DXCM review.md", "2027-01-05 DXCM review.pdf"]


def test_a_declined_roll_says_the_user_declined_it(tmp_path):
    """"Not run" would read as a skipped step; the user said no, and the note must say so."""
    p = note.write(PLAN, "DXCM", "2027-01-05", str(tmp_path), before=BEFORE, after=AFTER, changes=None, roll="declined")
    fc = open(p).read().split("## Forecast changes", 1)[1].split("\n## ", 1)[0]
    assert "declined by the user" in fc and "not run" not in fc and "No forecast roll ran" not in fc


def test_the_draft_is_a_prefix_of_the_full_note(tmp_path):
    """Step 7 writes the draft at the note's final path (the thesis version links to it); Step 8 overwrites it. The
    pitch analyst must have read the same review sections the final note keeps."""
    d = note.write(PLAN, "DXCM", "2027-01-05", None, changes=CHANGES, draft=True, out=str(tmp_path / "d.md"))
    f = note.write(PLAN, "DXCM", "2027-01-05", str(tmp_path), before=BEFORE, after=AFTER, changes=CHANGES)
    body = lambda t: t.split("\n## What changed", 1)[1].split("\n## Valuation and the call", 1)[0]
    assert body(open(f).read()).rstrip("\n") == body(open(d).read()).rstrip("\n")
