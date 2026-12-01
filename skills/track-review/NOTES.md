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
every row in place; the rows are the old segments). Two guards, both through `resegment.py`:
1. **Before the write** (the coordinator's decision, 2026-11-30): track-review runs `/model-update --stop-on-resegment`,
   and model-update checks the quarter's own `match.json` (or `match_10q.json`) right after its match, before its
   actuals copy and its roll; on a stop nothing has been written.
2. **After the fact**, at the top of every pass of the prints loop: a `Segment Recasts/` file dated on or after the
   last thesis version (its name's date, else its modified time; a recast filed the same day counts), or a match
   file written since then that holds a new unplaceable line.
What counts as new: match.py files every line of a table whose columns it cannot tell apart under `no_layout`, and a
release's US | International | Total revenue table lands there every quarter. So only a label that the newest
earlier quarter's release match did not have stops the review, compared without dates, digits, footnote marks,
punctuation and case ("Balance at June 30, 2026" = "Balance at Sept. 30, 2026"; the month names are matched as whole
words, so "Market" stays). With no earlier quarter, or one with no unplaceable line at all, the lines are a warning
the user hears, not a stop: a first unplaceable table is not evidence of a re-segment. Only the release pass
(`match.json`) can stop: a 10-Q / 10-K pass (`match_10q.json`) only warns, because a filing's tables (dated
rollforwards, buyback months, exhibits; a 10-K has over a hundred such lines) change every quarter, and a stopped
10-Q match would block every later review. Full-year lines parked before a Q4 (`annual`) never count. The
re-segment work itself is /model-resegment (built 2026-11-30); the review ends and names it. Once it has carried a
re-segment into the model, its `_model_work/resegment/handled.json` lists the recast files (by stem) and quarters
absorbed, and `resegment.py` skips them (a warning, not a stop).

## Why the earnings skills are not rerun
/model-earnings-before and /model-earnings-after belong to a print: the preview is frozen before it, the wrap reads
the reaction days after. Rerunning them weeks later would write a preview for a print already known and a wrap with
the wrong reaction window. The reviewer covers each missed print's checkpoint from the documents and the brain.

## The step log
A review runs for an hour or more and stops at many gates (approvals, the Excel lock, a sub-skill's own stop).
`state.py` keeps `Reviews/_work/<day>/state.json`: the steps done with their facts, and every stop. A rerun asks
`next` and resumes there, so a model write is never redone and a gate is never skipped. Steps can only be marked done
in order (a later step done before an earlier one would let a resume skip the reviewer). The brain catch-up is two
steps, `monitor` and `lint`, so a lint that fails its check twice is retried without rerunning the monitor pass.
`VN` / `VDATE` are kept in the monitor step's facts because the pitch step adds a newer version: re-reading
`pages.py versions` after it would review against the wrong version.

Two writes can land before the log does (a session closed between the write and `state.py done`), so each checks
first: the roll reads `roll.py resumed` (the `finished.json` marker with the model's sha after the write; the sha
taken before the roll is kept in `roll/sha`), and the pitch step reads `pages.py versions` (a version above `VN`
means write-pitch already ran).

## The note's one path
write-pitch puts the `--review-note` path in the new thesis version's links. The draft (the review sections, before
the call) is therefore written at the note's final path, `Reviews/<day> <T> review.md`, and the note step overwrites
it with the full note, whose review sections are the same text: the version's link always points at the review that
produced it, never at a work file.

## Before and after
`values.py` reads the call and buy level from a thesis version and the IRR and blended R/R from the Valuation tab of
a recalculated copy, by their column-A labels (`IRR`, `Blended reward / risk`), as write-pitch's labels.py reads the
verdicts. The "before" is read at the review step, before the valuation refresh; the "after" at the note step, from
the version the pitch added. EPS rows in the note's before / after table are supported by note.py but values.py does
not fill them yet (no single label carries "our EPS" on the Valuation tab); the forecast changes table carries the
estimate moves.

## The non-print roll
model-update's roll machinery (plandiff, model-forecast's build scripts, `verify.moved`, and `verify.nonprint`: the
print roll's byte-identical-parts, unchanged-history, links and new-errors checks with no reported column) on the
model as it stands, with `roll_review_prompt.md`. The planner treats the reviewer's proposals as evidence to check, not instructions, and
says why it rejects any; the user approves the was-to-now table; `roll.py finish` does the single guarded write. A
declined roll is said as declined in the note. The forecast write-up (`forecast_writeup.md`) is /model-forecast's and
is not rewritten by a roll; the report says it predates the roll.

## The PDF's contents page
House rule: every report has a table of contents after the cover. research-filings' render.py puts the contents after
a `<div class="cover">` block, else first; note.py keeps the Markdown plain (title, conclusion line) and wraps those
two lines as the cover in a temporary copy for the PDF only, so the conclusion is on page one and the contents follow.
