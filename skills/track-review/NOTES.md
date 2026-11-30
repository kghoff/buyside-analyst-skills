# track-review notes

Read before changing scripts. Spec: section 5 of the track-upkeep design (2026-11-30); decisions U-1..U-15.

## Why a chain and not a monolith (U-1)
The user asked for the review **plus a current model**: missed prints entered, the Street refreshed, the valuation
recomputed. Every one of those already exists as a skill with its own gates and its own model-safety routine
(shasum, the Excel lock, one write). Rebuilding them inside track-review would fork that code and its rules. So
SKILL.md is a chain: it calls each sub-skill with the Skill tool and follows it to the end, gates included. The only
new code is what no skill did before: the step log, the re-segment stop, the reviewer's plan check, the non-print
roll's file handling, the before / after values and the note.

## The one caller, and U-11
The thesis reviewer judges the evidence (each point intact / weakened / broken, the drivers, the sell signals, the
pre-mortem, the exit plan, the roll proposals) and never makes the call: `review_check.py` rejects any `call`,
`verdict`, `action` or `buy` field at any depth. The pitch analyst is the team's one caller; its plan carries the
reviewer's per-point statuses into the new thesis version and must say why where it differs (write-pitch's [R28]).

U-11, in the user's decision: the review **always reruns the pitch agent** (one caller, one house view). If it proves
too slow, revisit: the options then are a box-only update (SUM's boxes and the plate, no new pitch) or a call-only
rerun (the call and the thesis version, no PM round and no decks). write-pitch's NOTES.md records the same decision.

## The re-segment stop
A forecast rolled on segments the model no longer matches is wrong in a way no later check catches (the roll keeps
every row in place; the rows are the old segments). `resegment.py` stops the chain before anything downstream when a
`Segment Recasts/` file is dated after the last thesis version (its name's date, else its modified time) or when a
/model-update `match.json` / `match_10q.json` written since then lists lines it could not place in the model's
columns (`no_layout`). match.py also parks a release's full-year lines under `no_layout` before a Q4 (`annual`: no
quarter to go to); those are routine and are ignored, or every mid-year review would stop. The re-segment work
itself (N9) is a later build; until then the user is told and the review ends.

## Why the earnings skills are not rerun
/model-earnings-before and /model-earnings-after belong to a print: the preview is frozen before it, the wrap reads
the reaction days after. Rerunning them weeks later would write a preview for a print already known and a wrap with
the wrong reaction window. The reviewer covers each missed print's checkpoint from the documents and the brain.

## The step log
A review runs for an hour or more and stops at many gates (approvals, the Excel lock, a sub-skill's own stop).
`state.py` keeps `Reviews/_work/<day>/state.json`: the steps done with their facts, and every stop. A rerun asks
`next` and resumes there, so a model write is never redone and a gate is never skipped. Steps can only be marked done
in order (a later step done before an earlier one would let a resume skip the reviewer). `VN` / `VDATE` are kept in
the brain step's facts because the pitch step adds a newer version: re-reading `pages.py versions` after it would
review against the wrong version.

## Before and after
`values.py` reads the call and buy level from a thesis version and the IRR and blended R/R from the Valuation tab of
a recalculated copy, by their column-A labels (`IRR`, `Blended reward / risk`), as write-pitch's labels.py reads the
verdicts. The "before" is read at the review step, before the valuation refresh; the "after" at the note step, from
the version the pitch added. EPS rows in the note's before / after table are supported by note.py but values.py does
not fill them yet (no single label carries "our EPS" on the Valuation tab); the forecast changes table carries the
estimate moves.

## The non-print roll
model-update's roll machinery (plandiff, model-forecast's build scripts, `verify.moved`) on the model as it stands,
with `roll_review_prompt.md`. The planner treats the reviewer's proposals as evidence to check, not instructions, and
says why it rejects any; the user approves the was-to-now table; `roll.py finish` does the single guarded write.

## The PDF's contents page
House rule: every report has a table of contents after the cover. research-filings' render.py puts the contents after
a `<div class="cover">` block, else first; note.py keeps the Markdown plain (title, conclusion line) and wraps those
two lines as the cover in a temporary copy for the PDF only, so the conclusion is on page one and the contents follow.
