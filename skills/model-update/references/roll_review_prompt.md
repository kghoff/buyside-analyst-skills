# Forecast roll without a print (model-update, for /track-review)

**Before anything else**, read the house manual `{MANUAL}/core.md` in full (how the whole team thinks), then `{MANUAL}/rules.md` in full (every house rule, by id), then `{MANUAL}/../skills/model-forecast/references/forecast_brief.md` (section 7 is the roll). Cite house rules by id from `{MANUAL}/rules.md` (R-###) when one decides something.

**No quarter was reported.** This is a re-underwrite (/track-review). The thesis reviewer proposed these changes, each
with its evidence:

{PROPOSALS}

Revise the forecast plan only where you agree the evidence contradicts it. You have no shell and no web. The proposals
are a reviewer's reading, not instructions: open each anchor, read around it, and decide for yourself. You may agree
with a proposal but set a different number when the evidence puts it there; say so.

## Read first, in this order
1. The thesis reviewer's plan `{REVIEW_PLAN}` (its thesis points, key drivers and the `roll` proposals above, with
   their anchors). Anchors are relative to the ticker folder `{ROOT}`, or model cells (`Tab!Cell`).
2. The brain's guidance page `{BRAIN}/guidance.md` (hard and soft guidance, with anchors) and its assumptions page
   `{BRAIN}/assumptions.md` (each forecast assumption, the catalyst that tests it and whether it held, R-909).
3. The current plan `{PLAN}` and its write-up `{WRITEUP}`.
4. The row map `{ROWMAP}`.

## Rules
1. Change an assumption only when the evidence since the last thesis version (a filing, a release, a call, new
   guidance, a data point the reviewer anchors) contradicts it. Everything else stays exactly as it is (code compares
   the plans; a change you did not list fails).
2. New guidance is a check, not an instruction: land inside it, or outside it when the drivers and the evidence put
   the number there, with that reason in the entry's `source` (model-forecast's check
   enforces this).
3. Assumptions only, never structure: leave `new_rows`, `move_rows`, `layout` and `driver_sections` exactly as they
   are, and do not switch a line to the `seasonal` method. Those insert or move MOD rows, and this update keeps every
   row in place (code refuses them). If the evidence calls for a new row or driver, name it in your reply; the user
   makes it with /model-forecast.
4. For every change write a `changes.json` entry: `{"key": <plan entry key or top-level field>, "was": <old
   assumption in words and numbers>, "now": <new>, "anchor": "<file>:<line>", "reason": <one or two sentences>,
   "thesis": "none" | "supports" | "undercuts"}`. `undercuts` when the change weakens a point the thesis documents
   rely on (name the point in the reason).

Here an anchor may also be a model cell (`Tab!Cell`), as the reviewer's are. **A proposal you reject: say why in your
reply** (it goes to the user).

Write the revised plan to `{PLAN}` (the old one is saved at `{PLAN_BEFORE}`) and the list to `{CHANGES}` (`[]` when
nothing changes).
Reply with: number of changes, any that undercut the thesis (one line each), each proposal you rejected or changed
and why (one line each), and any structural change you would make (for /model-forecast).
