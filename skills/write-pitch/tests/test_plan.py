import copy, json, re, subprocess, sys, pathlib
import pytest
from conftest import FIX
import plan
P = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "plan.py"
BASE = json.loads((FIX / "plan_example.json").read_text())
# an override that meets the twelve-word floor on its reason (R19 / R20)
OVR = {"reason": "The next print resets guidance, which the Street has not yet put in its models.", "evidence": "e"}

def check(tmp, plan, *extra):
    f = tmp / "p.json"; f.write_text(json.dumps(plan))
    r = subprocess.run([sys.executable, str(P), "--plan", str(f), *extra], capture_output=True, text=True)
    return r.returncode, r.stdout

def test_example_passes(tmp_path):
    assert check(tmp_path, BASE, "--valuation-verdict", "Buy")[0] == 0

def test_missing_core_slide(tmp_path):
    p = copy.deepcopy(BASE); del p["slides"][6]
    rc, out = check(tmp_path, p); assert rc == 1 and "valuation" in out

def test_four_thesis_points(tmp_path):
    p = copy.deepcopy(BASE); p["slides"][3]["points"].append(p["slides"][3]["points"][0])
    rc, out = check(tmp_path, p); assert rc == 1 and "3 thesis points" in out

def test_over_budget_takeaway(tmp_path):
    p = copy.deepcopy(BASE); p["slides"][1]["takeaway"] = "x" * 400
    rc, out = check(tmp_path, p); assert rc == 1 and "takeaway" in out

def test_unknown_placeholder(tmp_path):
    p = copy.deepcopy(BASE); p["slides"][3]["points"][0]["body"] += " {nope}"
    rc, out = check(tmp_path, p); assert rc == 1 and "{nope}" in out

def test_override_required_when_call_differs(tmp_path):
    p = copy.deepcopy(BASE); p["call"] = "Watch"; p["override"] = None
    rc, out = check(tmp_path, p, "--valuation-verdict", "Buy"); assert rc == 1 and "override" in out

def test_short_needs_alpha_short(tmp_path):
    p = copy.deepcopy(BASE); p["call"] = "Short"; p["override"] = {"reason": "x", "evidence": "y"}
    rc, out = check(tmp_path, p, "--short-verdict", "watchlist"); assert rc == 1 and "alpha short" in out

# why: the PM reads the deck, so a deck without Bear hides the downside
def test_risk_reward_needs_bear(tmp_path):
    p = copy.deepcopy(BASE); p["slides"][8]["cases"] = p["slides"][8]["cases"][:2]
    rc, out = check(tmp_path, p); assert rc == 1 and "bear" in out.lower()

# why: a support slide with no section would never be placed in the deck
def test_support_needs_section(tmp_path):
    p = copy.deepcopy(BASE); del p["slides"][10]["section"]
    rc, out = check(tmp_path, p); assert rc == 1 and "section" in out

# why: a long that misses both the IRR and R/R hurdles is not a buy unless the analyst argues it
def test_long_below_both_hurdles(tmp_path):
    p = copy.deepcopy(BASE); p["numbers"]["base_ret"]["value"] = 0.10
    rc, out = check(tmp_path, p, "--valuation-verdict", "Buy"); assert rc == 1 and "hurdle" in out
    p["call"] = "Watch"; p["override"] = dict(OVR)
    assert check(tmp_path, p, "--valuation-verdict", "Buy")[0] == 0

def test_long_missing_hurdle_numbers():
    p = copy.deepcopy(BASE); del p["numbers"]["risk_ret"]
    out = plan.check(p, "Buy")
    assert "[R20] call is Long but numbers risk_ret are missing: the hurdle check can't run" in out

def test_know_cold_key_missing(tmp_path):
    p = copy.deepcopy(BASE); p["pitch_sheet"]["know_cold"].append("ghost")
    rc, out = check(tmp_path, p); assert rc == 1 and "ghost" in out

# why: the template box holds what is shown, so "{price}" (7 chars) must count as "$72.40" not as its key
def test_budget_after_substitution(tmp_path):
    p = copy.deepcopy(BASE)
    p["numbers"]["price"]["shown"] = "y" * 200
    p["slides"][1]["takeaway"] = "{price}"
    rc, out = check(tmp_path, p); assert rc == 1 and "takeaway" in out and "200" in out

def test_unknown_quote_id(tmp_path):
    p = copy.deepcopy(BASE); at(p, "quote")["quotes"] = ["q9"]
    rc, out = check(tmp_path, p); assert rc == 1 and "q9" in out

def test_number_needs_anchor(tmp_path):
    p = copy.deepcopy(BASE); del p["numbers"]["price"]["anchor"]
    rc, out = check(tmp_path, p); assert rc == 1 and "price" in out and "anchor" in out

def test_empty_notes(tmp_path):
    p = copy.deepcopy(BASE); p["slides"][0]["notes"] = ""
    rc, out = check(tmp_path, p); assert rc == 1 and "notes" in out

def test_two_risks_with_prob(tmp_path):
    p = copy.deepcopy(BASE); p["slides"][4]["risks"][0]["prob"] = 1.5
    rc, out = check(tmp_path, p); assert rc == 1 and "prob" in out

def test_unknown_sum_box(tmp_path):
    p = copy.deepcopy(BASE); p["sum_boxes"]["Mystery"] = "x"
    rc, out = check(tmp_path, p); assert rc == 1 and "Mystery" in out

def test_hard_questions_count(tmp_path):
    p = copy.deepcopy(BASE); p["pitch_sheet"]["hard_questions"] = p["pitch_sheet"]["hard_questions"][:2]
    rc, out = check(tmp_path, p); assert rc == 1 and "hard_questions" in out

def at(p, kind):
    return next(s for s in p["slides"] if s["type"] == kind)

# why: a core type after slide 10 would be laid out as a support slide with no template
def test_core_type_after_slide_10(tmp_path):
    p = copy.deepcopy(BASE); p["slides"][14]["type"] = "thesis"
    rc, out = check(tmp_path, p); assert rc == 1 and "support layout" in out

def test_fewer_than_ten_slides(tmp_path):
    p = copy.deepcopy(BASE); p["slides"] = p["slides"][:7]
    rc, out = check(tmp_path, p); assert rc == 1 and "slide 8: expected the different slide" in out

def test_three_risks(tmp_path):
    p = copy.deepcopy(BASE); r = at(p, "risks")["risks"]; r.append(copy.deepcopy(r[0]))
    rc, out = check(tmp_path, p); assert rc == 1 and "exactly 2 risks, has 3" in out

# why: Short with the right verdict and an agreeing valuation Sell is the clean short path
def test_short_with_alpha_short_passes(tmp_path):
    p = copy.deepcopy(BASE); p["call"] = "Short"
    assert check(tmp_path, p, "--valuation-verdict", "sell", "--short-verdict", "Alpha Short")[0] == 0

def test_long_below_hurdles_with_hurdle_override_passes():
    p = copy.deepcopy(BASE); p["numbers"]["base_ret"]["value"] = 0.10
    p["hurdle_override"] = dict(OVR)
    assert plan.check(p, "Buy") == []

# why: every text kind is measured, not only takeaways
def test_budgets_on_sum_box_notes_and_cell():
    p = copy.deepcopy(BASE); p["sum_boxes"]["Trading Plan"] = "x" * 500
    at(p, "title")["notes"] = "x" * 1600; at(p, "table")["table"]["rows"][0][0] = "x" * 30
    out = "\n".join(plan.check(p, "Buy"))
    assert "sum_boxes Trading Plan" in out and "title) notes" in out and "table cell" in out

# why: a bare string would crash the builder that reads head and body
def test_string_thesis_point():
    p = copy.deepcopy(BASE); at(p, "thesis")["points"][0] = "just a string"
    assert any("thesis point 1 must be an object" in l for l in plan.check(p, "Buy"))

# why: thesis body is a box (420), risk sentences a bullet (170)
def test_budget_kinds():
    p = copy.deepcopy(BASE); at(p, "thesis")["points"][0]["body"] = "x" * 300
    assert plan.check(p, "Buy") == []
    at(p, "risks")["risks"][0]["mitigant"] = "x" * 200
    assert any("risk 1 mitigant" in l for l in plan.check(p, "Buy"))

# why: the pitch must not carry numbers the anchors never checked
def test_typed_number_flagged_but_years_pass():
    p = copy.deepcopy(BASE); at(p, "thesis")["points"][0]["body"] += " Up 15% by 2027E in Q3 26, 12x, 3.30."
    out = plan.check(p, "Buy")
    assert any("point 1 body: typed number '15%'" in l for l in out)
    assert any("'12x'" in l for l in out) and any("'3.30'" in l for l in out)
    assert not any("2027E" in l or "Q3" in l for l in out)

def test_quote_text_may_hold_numbers():
    p = copy.deepcopy(BASE); p["quotes"][0]["text"] = "We expect 15.5% growth."
    assert plan.check(p, "Buy") == []

def test_required_keys_and_supports():
    p = copy.deepcopy(BASE); del p["numbers"]["nobrainer_price"]
    p["slides"][12]["supports"] = "thesis.1"
    out = "\n".join(plan.check(p, "Buy"))
    assert "missing required keys nobrainer_price" in out and "none supports thesis.3" in out

def test_script_must_have_12_paragraphs():
    p = copy.deepcopy(BASE); p["pitch_sheet"]["script_3min"].pop()
    assert any("exactly 12 paragraphs" in l for l in plan.check(p, "Buy"))

# why: the lines go back to the agent, so a bad plan must produce lines, never a traceback
MALFORMED = [
    [], "text", 5, None,
    {"slides": "x", "numbers": [], "pitch_sheet": 3, "sum_boxes": [], "starting_verdicts": 7, "override": "x", "call": []},
    {"call": "Long", "numbers": {"irr_3y": 5, "base_ret": [], "risk_ret": "x"}, "slides": [1, None, []],
     "quotes": [3, None, {"id": []}], "pitch_sheet": {"know_cold": [[], {}], "hard_questions": [1], "napkin": "s"}},
    {"call": "Long", "starting_verdicts": {"valuation": [], "short": {}}, "override": [], "slides": [{"type": "thesis", "points": 4}],
     "sum_boxes": {"Buy price": 5, "Mgmt contact": None}, "numbers": {"price": {"value": 1, "shown": 3}}},
    {"slides": [{"type": "quote", "section": "support", "quotes": [[]], "supports": []},
                {"type": "two_column", "left": 5, "right": [], "table": 5, "cases": 4, "three_rs": 3}],
     "numbers": {"a": 1}},
]

def test_malformed_plans_never_traceback(tmp_path):
    for bad in MALFORMED:
        f = tmp_path / "bad.json"; f.write_text(json.dumps(bad))
        r = subprocess.run([sys.executable, str(P), "--plan", str(f)], capture_output=True, text=True)
        assert r.returncode == 1 and "Traceback" not in r.stderr, (bad, r.stderr)

def test_invalid_json_file(tmp_path):
    f = tmp_path / "bad.json"; f.write_text("{nope")
    r = subprocess.run([sys.executable, str(P), "--plan", str(f)], capture_output=True, text=True)
    assert r.returncode == 1 and "Traceback" not in r.stderr

def test_no_numbers_reported_once():
    p = copy.deepcopy(BASE); del p["numbers"]
    out = plan.check(p, "Buy")
    assert sum("numbers: missing" in l for l in out) == 1 and not any("is not defined in numbers" in l for l in out)

# why: the support section is the proof behind the core deck; too few is a thin pitch, too many a book report
def test_support_slide_count():
    p = copy.deepcopy(BASE)
    sup = [s for s in p["slides"] if s.get("section") == "support"]
    assert len(sup) == 10       # the fixture sits on the lower bound
    p["slides"].remove(next(s for s in sup if s["supports"] == "thesis.1"))
    assert any("[R12] support slides: needs 10 to 25" in l for l in plan.check(p, "Buy"))
    p = copy.deepcopy(BASE); p["slides"] += [copy.deepcopy(sup[0]) for _ in range(16)]
    assert any("has 26" in l for l in plan.check(p, "Buy"))

# why: the deck builder reads q and a from each checklist row, and a 15-question list must fit one slide
def test_checklist_shape():
    p = copy.deepcopy(BASE); c = at(p, "checklist")
    c["items"][0] = {"q": "Cheap?", "a": ""}
    c["items"][1] = {"q": "Cheap?", "a": "Yes, on every multiple we track"}
    out = "\n".join(plan.check(p, "Buy"))
    assert "item 1 needs a non-empty a" in out and "item 2 a: 31 characters" in out
    c["items"] = c["items"][:2]
    assert any("needs 3 to 15 items, has 2" in l for l in plan.check(p, "Buy"))

# why: the Valuation tab's own hurdle is the user's; the house 20% / 2:1 is only the fallback
def test_hurdles_from_valuation_tab(tmp_path):
    p = copy.deepcopy(BASE)     # IRR 21.5%, R/R 2.1: clears the house 20% and 2:1
    assert check(tmp_path, p, "--valuation-verdict", "Buy")[0] == 0
    rc, out = check(tmp_path, p, "--valuation-verdict", "Buy", "--buy-rr", "2.5")
    assert rc == 1 and "[R20]" in out and "under 2.5" in out
    assert check(tmp_path, p, "--valuation-verdict", "Buy", "--buy-rr", "1.5")[0] == 0
    assert plan.check(p, "Buy", hurdles={"buy_rr": None}) == []      # a missing tab input falls back

# why: "pound the table" on a set-up under the pound hurdle is the equivocal-payoff mistake
def test_pound_needs_pound_rr(tmp_path):
    p = copy.deepcopy(BASE); p["action"] = "Pound the table"
    rc, out = check(tmp_path, p, "--valuation-verdict", "Buy"); assert rc == 1 and "[R21]" in out
    assert check(tmp_path, p, "--valuation-verdict", "Buy", "--pound-rr", "2")[0] == 0

# why: "Wait for {buy_price}" in action is filled by the builder, so its key must exist
def test_action_placeholder_checked():
    p = copy.deepcopy(BASE); p["action"] = "Wait for {entry}"
    assert any("[R13] action: {entry} is not defined" in l for l in plan.check(p, "Buy"))

# why: the short block and the Watch lead print on slide 9 like any other text
def test_risk_reward_short_and_lead_budgeted():
    p = copy.deepcopy(BASE); rr = at(p, "risk_reward")
    rr["short"] = {"type": "Alpha short", "borrow": "x" * 200}
    rr["lead"] = "Buy below {buy_price}, up 25%"
    out = "\n".join(plan.check(p, "Buy"))
    assert "short borrow: 200 characters" in out and "lead: typed number '25%'" in out

# why: every line goes back to the agent, and the schema's rule list must be the list the code checks
def test_every_problem_line_has_a_rule_id():
    for bad in MALFORMED + [copy.deepcopy(BASE)]:
        for line in plan.check(bad, "Sell", "watchlist"):
            assert re.match(r"\[R\d+\] ", line), line


# why: plan.py is the gate before the build; each of these passed it once and then crashed build_md or build_sheet
# (a KeyError mid-run, after the analyst's rounds were spent), so each must come back to the analyst as a problem
def _breakers():
    def mut(f):
        p = copy.deepcopy(BASE); f(p); return p
    rr = lambda p: at(p, "risk_reward")  # noqa: E731
    return {
        "slide without title": mut(lambda p: p["slides"][0].pop("title")),
        "slide without takeaway": mut(lambda p: p["slides"][12].pop("takeaway")),
        "case without eps": mut(lambda p: rr(p)["cases"][0].pop("eps")),
        "case without prob": mut(lambda p: rr(p)["cases"][1].pop("prob")),
        "case without pe": mut(lambda p: rr(p)["cases"][2].pop("pe")),
        "case without ret": mut(lambda p: rr(p)["cases"][0].pop("ret")),
        "three_rs without roll": mut(lambda p: rr(p)["three_rs"].pop("roll")),
        "three_rs without rerating": mut(lambda p: rr(p)["three_rs"].pop("rerating")),
        "event without date": mut(lambda p: at(p, "setup").update(events=[{"label": "Q4 print"}])),
        "event without label": mut(lambda p: at(p, "setup").update(events=[{"date": "2026-02-03"}])),
        "hard question as a string": mut(lambda p: p["pitch_sheet"]["hard_questions"].__setitem__(0, "Why now?")),
        "override reason key not in numbers": mut(lambda p: p.update(override={"reason": "{ghost}", "evidence": "e"})),
        "override evidence key not in numbers": mut(lambda p: p.update(override={"reason": "r", "evidence": "{gh}"})),
        "no action": mut(lambda p: p.pop("action")),
        "quote without file": mut(lambda p: p["quotes"][0].pop("file")),
        "slide quotes as a string": mut(lambda p: at(p, "quote").update(quotes="q1")),
        "table rows not lists": mut(lambda p: at(p, "table")["table"].update(rows=["Revenue"])),
        "items on a non-checklist slide": mut(lambda p: at(p, "table").update(items={"q": "x"})),
        "price box not a single key": mut(lambda p: p["sum_boxes"].update({"Buy price": "about {buy_price}"})),
        "lead as a number": mut(lambda p: rr(p).update(lead=5)),
    }


@pytest.mark.parametrize("name", sorted(_breakers()))
def test_plans_the_builders_cannot_build_are_rejected(tmp_path, name):
    rc, out = check(tmp_path, _breakers()[name], "--valuation-verdict", "Buy")
    assert rc == 1 and re.match(r"\[R\d+\] ", out), (name, out)


# why: "plan OK" must mean "builds". Every single-field breakage of the example plan (deleted, null, a number, text,
# an empty list or object, an unknown {key}) that plan.py accepts must build the Markdown copy and the pitch sheet;
# build_deck.py reads the same fields with .get and fallbacks (a one-off sweep of it found nothing; its own tests
# cover the fallbacks). One slide of each type, so the sweep stays fast.
SWEEP_BASE = copy.deepcopy(BASE)
SWEEP_BASE["override"] = {"reason": "Catalyst at {price}.", "evidence": "Valuation!C5"}
at(SWEEP_BASE, "setup")["events"] = [{"date": "2026-02-03", "label": "Q4 print"}]
at(SWEEP_BASE, "risk_reward").update(short={"type": "Alpha short", "borrow": "General collateral"},
                                     lead="Buy below {buy_price}")
at(SWEEP_BASE, "text_chart").update(image={"png": "Filings_Charts_p1_r1c1.png"})
at(SWEEP_BASE, "two_column")["caption"] = "A caption"
SHEET_READS = ("ticker", "call", "action", "numbers", "pitch_20s", "pitch_sheet", "slides", "ways_to_win",
               "stress_test")    # all build_sheet reads


def _paths(x, pre=()):
    items = x.items() if isinstance(x, dict) else enumerate(x) if isinstance(x, list) else ()
    for k, v in items:
        yield pre + (k,)
        yield from _paths(v, pre + (k,))


def test_every_plan_plan_py_accepts_builds(tmp_path):
    import build_md, build_sheet
    first = {s["type"]: i for i, s in reversed(list(enumerate(SWEEP_BASE["slides"])))}.values()
    gone, accepted = object(), 0
    for path in _paths(SWEEP_BASE):
        if (path[0] == "slides" and len(path) > 1 and path[1] not in first) or (path[0] == "numbers" and len(path) > 2):
            continue
        for bad in (gone, None, 5, "x", [], {}, "{ghost}"):
            p = copy.deepcopy(SWEEP_BASE)
            parent = p
            for k in path[:-1]:
                parent = parent[k]
            if bad is gone:
                parent.pop(path[-1])
            else:
                parent[path[-1]] = bad
            if plan.check(p, "Buy"):
                continue
            accepted += 1
            try:
                build_md.build(p, "", str(tmp_path / "p.md"))
                if path[0] in SHEET_READS:
                    build_sheet.build(p, str(tmp_path / "s.docx"))
            except Exception as e:
                raise AssertionError(f"plan OK but the build failed: {path} = {bad!r}: {e!r}") from e
    assert accepted > 100            # the sweep really built plans, not just rejected everything


def r_lines(out, rid):
    return [l for l in out if l.startswith(f"[{rid}]")]


# why: anchors.py never reads slide text, so only a {key} is proved; a whole number ("40 stores", "EPS of 4"), a bps
# move, a $m figure or a comma-grouped count typed in text is as unchecked as a typed "15%"
def test_typed_numbers_of_every_form_flagged():
    p = copy.deepcopy(BASE)
    at(p, "thesis")["points"][0]["body"] += " Up 40bps, 40 stores, EPS of 4, $1.2bn, 1,250 units, 31m users, 5k reps."
    out = "\n".join(plan.check(p, "Buy"))
    for t in ("40bps", "'40'", "'4'", "$1.2bn", "1,250", "31m", "5k"):
        assert f"typed number {t if t.startswith(chr(39)) else repr(t)}" in out, t
    # labels are not measurements: years, quarters, halves, fiscal years, ranges, filings, dates, slide and step numbers
    p = copy.deepcopy(BASE)
    at(p, "thesis")["points"][0]["body"] += (" In Q3 26, 3Q26, FY27, FY 27, 1H26, 2H, 2027E, 2025-27, the 10-K, on"
                                             " March 3 and 12 May, 2026-02-03, see slide 12, step 2.")
    assert plan.check(p, "Buy") == []


# why: action and the override reasons print in the deck, the Markdown copy and the report like any other text
def test_action_and_override_text_checked_for_typed_numbers():
    p = copy.deepcopy(BASE)
    p["action"] = "Buy below 70"
    p["override"] = {"reason": "Beat by 12%", "evidence": "Valuation!F20"}
    p["hurdle_override"] = {"reason": "Catalyst in 30 days", "evidence": "Earnings Calls/_md/2026 Q3 XYZ call.md:214"}
    out = "\n".join(plan.check(p, "Buy"))
    assert "[R14] action: typed number '70'" in out
    assert "[R14] override reason: typed number '12%'" in out
    assert "[R14] hurdle_override reason: typed number '30'" in out
    assert "evidence" not in out                     # Tab!Cell and file:line citations are not typed numbers


# why: the buy price is the price at which the 3-year IRR equals the USER's hurdle; one worked at the house 20% when
# the Valuation tab says 15% tells the PM to buy at the wrong price
def test_buy_and_nobrainer_prices_follow_the_given_hurdle():
    p = copy.deepcopy(BASE)                           # buy_price at the 20% default
    assert not r_lines(plan.check(p, "Buy"), "R23")
    out = r_lines(plan.check(p, "Buy", hurdles={"irr": 0.15}), "R23")
    assert len(out) == 1 and "buy_price" in out[0] and "15%" in out[0]
    t = p["numbers"]["target_3y"]["value"]
    p["numbers"]["buy_price"].update(value=round(t / 1.15 ** 3, 2), shown=f"${t / 1.15 ** 3:.2f}")
    assert not r_lines(plan.check(p, "Buy", hurdles={"irr": 0.15}), "R23")
    p = copy.deepcopy(BASE)
    p["numbers"]["nobrainer_price"].update(value=55.0, shown="$55.00")
    assert any("nobrainer_price" in l and "30%" in l for l in r_lines(plan.check(p, "Buy"), "R23"))
    b = p["numbers"]["buy_price"]["value"]
    p = copy.deepcopy(BASE)
    p["numbers"]["buy_price"].update(value=round(b * 1.004, 2), shown=f"${b * 1.004:.2f}")   # within 0.5%
    assert not r_lines(plan.check(p, "Buy"), "R23")
    p["numbers"]["buy_price"].update(value=round(b * 1.01, 2), shown=f"${b * 1.01:.2f}")
    assert r_lines(plan.check(p, "Buy"), "R23")


# why: the buy price is the price at which the IRR over the Valuation tab's horizon equals the hurdle; R24 checks
# irr_3y over that horizon N, so pricing the buy over a fixed 3 years when N is 2 makes the two rules disagree and
# tells the PM to buy at a price whose IRR over N years misses the hurdle
def test_buy_and_nobrainer_prices_use_the_valuation_irr_horizon(tmp_path):
    p = copy.deepcopy(BASE)                           # priced over 3 years
    assert not r_lines(plan.check(p, "Buy"), "R23")
    out = r_lines(plan.check(p, "Buy", hurdles={"irr_years": 2}), "R23")
    assert len(out) == 2 and all("^2" in l for l in out), out
    t = p["numbers"]["target_3y"]["value"]
    for k, irr in (("buy_price", 0.2), ("nobrainer_price", 0.3)):
        p["numbers"][k].update(value=round(t / (1 + irr) ** 2, 2), shown=f"${t / (1 + irr) ** 2:.2f}")
    assert not r_lines(plan.check(p, "Buy", hurdles={"irr_years": 2}), "R23")
    rc, out = check(tmp_path, p, "--valuation-verdict", "Buy", "--irr-years", "2")
    assert "[R23]" not in out


# why: a hurdle check run on numbers anchors.py could not prove checks nothing; the Long must not pass on them
def test_hurdle_check_names_unverified_numbers(tmp_path):
    ap = tmp_path / "anchor_problems.json"
    ap.write_text(json.dumps([{"key": "irr_3y", "rule": "A3", "problem": "irr_3y: calc gives 0.1"},
                              {"key": "eps_27_street", "rule": "A1", "problem": "x"},
                              {"quote": "q1", "rule": "A4", "problem": "q1: not on line"}]))
    rc, out = check(tmp_path, BASE, "--valuation-verdict", "Buy", "--anchor-problems", str(ap))
    r20 = [l for l in out.splitlines() if l.startswith("[R20]")]
    assert rc == 1 and len(r20) == 1 and "unverified" in r20[0] and "irr_3y" in r20[0]
    assert "eps_27_street" not in r20[0]
    ap.write_text("[]")
    assert check(tmp_path, BASE, "--valuation-verdict", "Buy", "--anchor-problems", str(ap))[0] == 0
    ap.write_text(json.dumps([{"key": "target_3y", "rule": "A1", "problem": "x"}]))
    w = copy.deepcopy(BASE); w["call"] = "Watch"; w["override"] = dict(OVR)
    assert check(tmp_path, w, "--valuation-verdict", "Buy", "--anchor-problems", str(ap))[0] == 0   # Long only


# why: a verdict the mapping does not know ("Strong Buy", a typo) silently skipped the override check, so any call
# passed; the cell must be fixed instead
def test_verdict_outside_buy_hold_sell_is_a_problem():
    out = plan.check(BASE, "Strong Buy")
    assert "[R19] Valuation verdict 'Strong Buy' is not Buy / Hold / Sell; fix the cell" in out
    assert plan.check(BASE, " buy ") == []


# why: overriding the verdict and waiving the hurdles are two different claims; one field must not quietly do both
def test_override_does_not_waive_the_hurdles():
    p = copy.deepcopy(BASE); p["numbers"]["base_ret"]["value"] = 0.10
    p["override"] = dict(OVR)
    assert r_lines(plan.check(p, "Buy"), "R20")
    p["override"] = None; p["hurdle_override"] = dict(OVR)
    assert plan.check(p, "Buy") == []
    p["hurdle_override"] = dict(OVR, evidence="")
    assert r_lines(plan.check(p, "Buy"), "R20")


# why (the user's rule): a Long must clear both the IRR hurdle and the buy R/R, not either one
def test_long_must_clear_both_hurdles():
    assert plan.check(BASE, "Buy") == []
    out = r_lines(plan.check(BASE, "Buy", hurdles={"irr": 0.25}), "R20")    # IRR misses, R/R clears
    missed = out[0].split(";")[0]                                           # "... misses <what>; ..."
    assert len(out) == 1 and "IRR 21.5% under the 25%" in missed and "R/R" not in missed
    p = copy.deepcopy(BASE); p["numbers"]["base_ret"]["value"] = 0.20       # R/R 1.3 misses, IRR clears
    out = r_lines(plan.check(p, "Buy"), "R20")
    missed = out[0].split(";")[0]
    assert len(out) == 1 and "R/R 1.3 under 2" in missed and "IRR" not in missed


# why: no downside and no upside is not an infinite R/R; it must not clear the buy hurdle
def test_zero_risk_with_no_reward_fails():
    for base in (0.0, -0.05):
        p = copy.deepcopy(BASE); p["numbers"]["risk_ret"]["value"] = 0.0; p["numbers"]["base_ret"]["value"] = base
        assert r_lines(plan.check(p, "Buy"), "R20"), base
    p = copy.deepcopy(BASE); p["numbers"]["risk_ret"]["value"] = 0.0
    assert not r_lines(plan.check(p, "Buy"), "R20")


# why: plan.py and sum_boxes.py must refuse the same characters, or a plan passes the check and then stops the run
def test_plan_and_sum_boxes_share_one_illegal_set():
    import common, sum_boxes
    assert plan.ILLEGAL is common.ILLEGAL and sum_boxes.ILLEGAL is common.ILLEGAL


# why: the setup slide's event labels print on the chart and in the Markdown copy, and the plan's notes print in the
# report; a "fell 12%" typed there is as unchecked as one typed in a bullet (labels and dates still pass)
def test_event_labels_and_notes_checked_for_typed_numbers():
    p = copy.deepcopy(BASE)
    at(p, "setup")["events"] = [{"date": "2026-02-03", "label": "Fell 12% on the guide cut"},
                                {"date": "2026-05-01", "label": "Q1 26 print, March 3 call, FY27 guide"}]
    p["notes"] = ["The bear case leans on a 22x multiple.", "Leaned on the base case at {base_p}."]
    out = plan.check(p, "Buy")
    assert "[R14] slide 3 (setup) event 1 label: typed number '12%'; use a {key} from numbers" in out
    assert "[R14] notes 1: typed number '22x'; use a {key} from numbers" in out
    assert not [l for l in out if "event 2" in l or "notes 2" in l], out


# why: irr_3y is the number the Long's hurdle check rests on; one that does not follow from the plan's own price and
# 3-year target (a stale cell, a typo) passes or fails the hurdle on a number the deck contradicts
def test_irr_ties_to_target_and_price(tmp_path):
    p = copy.deepcopy(BASE)                       # target $130, price $72.40: 3-year IRR 21.5%
    assert not r_lines(plan.check(p, "Buy"), "R24")
    p["numbers"]["irr_3y"].update(value=0.25, shown="25.0%")
    out = r_lines(plan.check(p, "Buy"), "R24")
    assert len(out) == 1 and "irr_3y" in out[0] and "21.5%" in out[0]
    # the horizon is the Valuation tab's "IRR: years" (fewer than 3 when the forecast is short)
    p = copy.deepcopy(BASE)
    assert r_lines(plan.check(p, "Buy", hurdles={"irr_years": 2}), "R24")
    v = (130 / 72.4) ** 0.5 - 1
    p["numbers"]["irr_3y"].update(value=round(v, 4), shown=f"{v:.1%}")
    assert not r_lines(plan.check(p, "Buy", hurdles={"irr_years": 2}), "R24")
    rc, out = check(tmp_path, p, "--valuation-verdict", "Buy", "--irr-years", "2")
    assert "[R24]" not in out
    # within the rounding the shown numbers imply: $130 could be 129.50 to 130.49
    p = copy.deepcopy(BASE)
    p["numbers"]["irr_3y"].update(value=0.2163, shown="21.6%")
    assert not r_lines(plan.check(p, "Buy"), "R24")


# why: an override sets aside the Valuation verdict or the user's hurdles; the house asks for a reason of at least
# twelve words (the same floor as Valuation's exception reasons), so "catalyst" alone cannot waive a hurdle
def test_override_reasons_need_twelve_words():
    short = {"reason": "Catalyst soon.", "evidence": "Valuation!C5"}
    long_ = {"reason": "The print in two weeks resets guidance higher, which the Street has not modelled yet.",
             "evidence": "Valuation!C5"}
    p = copy.deepcopy(BASE); p["numbers"]["base_ret"]["value"] = 0.10
    p["hurdle_override"] = short
    out = r_lines(plan.check(p, "Buy"), "R20")
    assert out and "12 words" in out[0]
    p["hurdle_override"] = long_
    assert plan.check(p, "Buy") == []
    w = copy.deepcopy(BASE); w["call"] = "Watch"; w["override"] = short
    out = r_lines(plan.check(w, "Buy"), "R19")
    assert out and "12 words" in out[0]
    w["override"] = long_
    assert plan.check(w, "Buy") == []


# why: the thesis version records the trim level the trading plan holds (the ladder's trim rung on the Valuation tab),
# and track-monitor's trim tripwire reads it; a plan without it leaves the position with no level to trim at
def test_trim_price_is_required(tmp_path):
    p = copy.deepcopy(BASE); del p["numbers"]["trim_price"]
    rc, out = check(tmp_path, p, "--valuation-verdict", "Buy")
    assert rc == 1 and "[R3]" in out and "trim_price" in out


# why: a pitch that ends a /track-review must carry the reviewer's per-point statuses into the thesis version and say
# openly where the analyst differs (track-upkeep spec section 5 step 7); a silent disagreement is a judgment call the
# user never hears about. The statuses are keyed to the PREVIOUS version's points (number and head as printed there),
# so a point the new pitch drops or replaces still leaves a trace in the record
PREV = [{"point": 1, "head": "Volume runway"}, {"point": 2, "head": "Set-up"}, {"point": 3, "head": "Estimates"}]
WHY = "The reviewer reads the step-down as permanent; the October deck shows it reverses next year."
GOOD_STATUS = [{"point": 1, "head": "Volume runway", "status": "intact", "review_status": "intact", "reason": ""},
               {"point": 2, "head": "Set-up", "status": "weakened", "review_status": "broken", "reason": WHY},
               {"point": 3, "head": "Estimates", "status": "replaced by 3", "review_status": "weakened",
                "reason": WHY}]


def prev_brain(tmp_path):
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib" / "brain"))
    import pages
    b = pages.ensure(str(tmp_path / "XYZ"), "XYZ")
    pages.add_version(b, "## v1 2026-08-01 (pitch)\n### Thesis points\n1. Volume runway\n2. Set-up\n3. Estimates\n"
                         "### Key drivers\n")
    return b


def r28(p, **kw):
    return r_lines(plan.check(p, "Buy", review=True, prev_points=PREV, **kw), "R28")


def test_review_note_needs_thesis_status(tmp_path):
    note = tmp_path / "review.md"; note.write_text("# review\n")
    b = prev_brain(tmp_path)
    rc, out = check(tmp_path, BASE, "--valuation-verdict", "Buy", "--review-note", str(note), "--brain", b)
    assert rc == 1 and "[R28]" in out and "thesis_status" in out
    p = copy.deepcopy(BASE); p["thesis_status"] = copy.deepcopy(GOOD_STATUS)
    assert check(tmp_path, p, "--valuation-verdict", "Buy", "--review-note", str(note), "--brain", b)[0] == 0
    assert check(tmp_path, BASE, "--valuation-verdict", "Buy")[0] == 0          # no review: no statuses needed


def test_thesis_status_is_keyed_to_the_previous_version():
    p = copy.deepcopy(BASE); p["thesis_status"] = copy.deepcopy(GOOD_STATUS)
    assert r28(p) == []
    p["thesis_status"] = copy.deepcopy(GOOD_STATUS)[:2]                       # a previous point left out
    assert any("point 3" in l for l in r28(p))
    p["thesis_status"] = copy.deepcopy(GOOD_STATUS); p["thesis_status"][0]["head"] = "Runway"
    assert any("Volume runway" in l for l in r28(p))                          # the head as that version printed it
    p["thesis_status"] = copy.deepcopy(GOOD_STATUS); p["thesis_status"][0]["point"] = True
    assert r28(p)                                                             # a boolean is not a point number
    assert any("no previous thesis version" in l
               for l in r_lines(plan.check(p, "Buy", review=True), "R28"))


def test_thesis_status_values_and_reasons():
    p = copy.deepcopy(BASE); p["thesis_status"] = copy.deepcopy(GOOD_STATUS)
    p["thesis_status"][1]["reason"] = "PM view differs"                       # differs, under twelve words
    assert any("12 words" in l for l in r28(p))
    p["thesis_status"] = copy.deepcopy(GOOD_STATUS); p["thesis_status"][0]["status"] = "fine"
    assert any("dropped" in l for l in r28(p))
    p["thesis_status"] = copy.deepcopy(GOOD_STATUS); p["thesis_status"][2]["status"] = "replaced by 7"
    assert any("replaced by" in l for l in r28(p))                            # no point 7 in the new pitch
    p["thesis_status"] = copy.deepcopy(GOOD_STATUS)
    p["thesis_status"][0].update(status="dropped", review_status="dropped")
    assert any("review_status" in l for l in r28(p))                          # the reviewer's scale has no dropped
    p["thesis_status"] = copy.deepcopy(GOOD_STATUS)
    p["thesis_status"][0].update(status="dropped", review_status="intact", reason="short")
    assert any("12 words" in l for l in r28(p))


# why: review_status is the reviewer's judgment, copied, not the analyst's paraphrase of it; with the review plan in
# hand code proves each one matches, so the record cannot show the reviewer agreeing when it did not
def test_review_status_must_match_the_review_plan(tmp_path):
    p = copy.deepcopy(BASE); p["thesis_status"] = copy.deepcopy(GOOD_STATUS)
    review = {1: "intact", 2: "broken", 3: "weakened"}
    assert r28(p, review_points=review) == []
    assert any("point 2" in l and "broken" in l for l in r28(p, review_points={**review, 2: "weakened"}))
    rp = tmp_path / "review_plan.json"
    rp.write_text(json.dumps({"thesis_points": [{"point": k, "status": v} for k, v in review.items()]}))
    note = tmp_path / "review.md"; note.write_text("# review\n")
    b = prev_brain(tmp_path)
    assert check(tmp_path, p, "--valuation-verdict", "Buy", "--review-note", str(note), "--brain", b,
                 "--review-plan", str(rp))[0] == 0
    rp.write_text(json.dumps({"thesis_points": [{"point": 1, "status": "broken"}]}))
    rc, out = check(tmp_path, p, "--valuation-verdict", "Buy", "--review-note", str(note), "--brain", b,
                    "--review-plan", str(rp))
    assert rc == 1 and "[R28]" in out
