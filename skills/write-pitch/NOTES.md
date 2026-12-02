# write-pitch notes

Why things are the way they are. Read before changing scripts.

## One analyst reads everything
- The requirement is "one mind": one Opus agent (pitch-analyst) holds all the research, the earlier agents' reasoning
  files, the model digest and the tab pictures in one context, so the pitch is one coherent view and not stitched
  summaries.
- Gate test, 2026-11-19: an Opus subagent read a 17,000-line (about 2 MB) file in sequential chunks and, from memory,
  quoted a marker near the start, one near the end and an exact middle line. About 825k tokens used, no compaction.
- One Read call is capped at about 25k tokens, so the assignment tells the agent to read in chunks of about 500 lines
  and never skip.
- If a future model or tool change breaks this, the fallback design is digest agents feeding one writer.

## The model digest
- Bulk-block rule, per column: a block over 200 rows, or a column with over 200 values that are at least 80%
  numeric or date, is summarised as first / last / min / max / latest percentile. A text column over 200 cells is
  summarised with its distinct values. Error values collapse to ranges and are never used as headers.
- MOD is exempt but filtered: annual columns, the last 8 actual quarters and all forecast quarters; notes only on
  kept columns.
- Tables and row lines are compact, with a `headers:` legend so cell refs stay recoverable.
- Size on the user's DXCM dev model: 263k words in the first version, 143k after the compact format and fixes
  (target about 150k).

## Tab pictures
- LibreOffice prints every sheet (hidden ones too) as one page. A tall or wide page is cut into 1000-pt tiles (1.3
  times as tall), blank tiles are skipped, and at most 24 tiles are kept for tabs with charts and 4 for the others
  (their numbers are in the digest). Hidden tabs get no pictures.
- DXCM: about 103 PNGs, 32 MB, 12 seconds.

## Decks
- .pptx from a JSON plan: editable, imports into Google Slides. The agent decides content; code does layout. The
  template can be restyled because the builder finds layouts by name and placeholders by idx.
- UNVERIFIED goes to speaker notes, not the slide face. The user presents these decks in interviews. The report lists
  every item and the run is not done until the user has seen them.
- Length budgets live in common.BUDGET (including `row` 90 for checklist questions). Tuned with full-budget mocks
  rendered through LibreOffice: a 15 x 90 checklist fits, the summary is capped at 3 bullets, risk_reward short
  lines got their own box (idx 16).
- The pitch sheet is 8.5pt so full-budget text stays on 2 pages; know_cold is capped at 10.
- Table of contents: an exception to the house rule (every report has one after the cover). The decks and the pitch
  sheet have none: in a pitch deck, slide 2's summary and the accordion structure (ten core slides, then support
  slides each tied to a thesis point or risk, then the appendix) play that role, and a contents slide would cost one
  of the ten; the sheet is 2 pages. The Markdown copy keeps its contents list (build_md.py), since it is read as a
  document.

## The call and the hurdles
- The call starts from Valuation "Overall verdict" and Short Check "Verdict (agent's call)" (fallback "Verdict (the
  rule)"). An override needs cited evidence.
- Hurdles come from the user's own Valuation inputs ("IRR hurdle", "Buy at R/R", "Table-pound at R/R") via
  labels.py; common.HURDLES is only the fallback.
- Buy price = 3-year target / (1 + hurdle)^3. No-brainer price = target / 1.3^3 (30% IRR, the course's figure).
  plan.py checks both against the hurdle it was given ([R23], within 0.5% or the shown rounding), so a buy price
  worked at the house 20% fails when the user's tab says otherwise.
- A Long must clear both the IRR hurdle and the buy R/R (the user's decision, 2026-11-19; it used to be either).
  `override` (call vs the Valuation verdict) and `hurdle_override` (waives the hurdle check) are separate fields, so
  one cannot quietly do the other's job. A Valuation verdict outside Buy / Hold / Sell is a problem, not skipped.
- plan.py --anchor-problems takes anchors.py's --json: a Long whose hurdle numbers failed their anchors gets [R20].
- plan.py rule ids [R1]-[R24] are kept in sync with plan_schema section 12 by a test.
- plan.py rejects every plan the builders cannot build: a field's shape is checked on any slide that carries it
  (build_md prints any field wherever it is), and a test feeds single-field breakages of the example plan through
  plan.py and builds every one it accepts. plan.py runs before the build; anchors.py problems do not stop it.

## Book alignment, 2026-11-28 (phase-two audit)
- R14 now also scans each setup `events` label and each top-level `notes` line: both print (chart, Markdown copy,
  report), and typed numbers there had slipped past the check (audit G0.2). The example plan's notes were rewritten
  with words and `{key}`s.
- [R24] ties `irr_3y` to the plan's own `target_3y` and `price`: (target / price)^(1/N) - 1 within the rounding the
  three shown numbers imply (G0.3). N is the Valuation tab's "IRR: years" (labels.py reads it; model-valuation uses
  fewer than 3 when the forecast is short), else 3.
- 2026-11-28: [R23] now discounts the buy and no-brainer prices over the same N (target_3y / (1 + hurdle)^N,
  target_3y / 1.3^N): over a fixed 3 years, a tab with N = 2 made R23 and R24 disagree, and the buy price's IRR
  over N missed the hurdle. The briefs keep `1.2^3` / `1.3^3` as the N = 3 example (test_docs derives them from
  common.HURDLES) and must also state the ^N rule with "IRR: years" (test_docs checks it).
- `override.reason` and `hurdle_override.reason` need at least 12 words (R19 / R20), the floor model-valuation puts on
  its Buy exception reason (B9, R-231).
- Slide 2's Street grid colours a level delta (Expected Delta, Revenue delta) only at 5% or more, by sign; over 20% it
  is amber (the book: needs the most backup); margin (bps) rows are never coloured (R-154, mirrors SUM's B4). The
  bands are constants in model_reads.py, not read from SUM's band input.
- Slide 9 shows "Max position at 2% risk budget" = common.RISK_BUDGET / |risk_ret| (R-293), computed by build_deck
  from the anchored risk_ret (rule 5: code answers), capped at 100% of the book (our choice; the book names no cap),
  not on a Short (its short block carries the VaR size). risk_ret's UNVERIFIED line follows it to slide 9's notes.
- pitch_brief: the 10-core + support deck is labelled a house extension of the book's fifteen-page deck (decision
  D-B, R-248); the ten first-look questions (R-042) open section 13. The brief is at about 5,990 words of the 6,000
  cap (2026-11-29): new material goes in plan_schema.md, and any brief addition must be paid for with a cut.
- 2026-11-29, R-249 / R-245 as plan fields (G4.8). Before, the catalyst calendar, the ways to win and the pre-mortem
  were prose or skipped and code could not tell. Now:
  - `calendar` on the catalysts slide [R25]: {date, event, up, down, reason, source}, 2-6 rows, at least 2 within six
    calendar months after `as_of` (the same day six months on counts), none before it (a past event is not a catalyst;
    events further out are allowed but do not count: our choice). up > 0 and down < 0 are the agent's estimated moves:
    judgment, so no anchor, but a reason of at least 12 words (the house floor) and "our estimate" wherever shown.
    R/R per catalyst = up / |down| is computed by code (common.catalyst_rr), never typed. `source` is file:line or
    Tab!Cell, and anchors.py [A6] checks the date is printed there (ISO, month-name forms with or without a year, US
    M/D/YYYY; a cell holding the date): a miss is UNVERIFIED on slide 10's notes, not a stop, like a number.
  - `ways_to_win` [R26]: 1-3 {how, evidence}; evidence must be file:line or Tab!Cell (a calc proves nothing here) and
    anchors.py [A7] checks it points at a non-blank line or a non-empty cell.
  - `stress_test` [R27]: 3-5 {what_kills_it, probability (0-1, our estimate), tell_tale}. pitch_brief section 13's
    pre-mortem asks only "if this doesn't work, why?", so these three fields cover it; the 25% / 50% drawdown
    question stays on the risk checklist slide. Five is our cap so the pitch sheet stays two pages.
  - Where they show (decision D-B: the core deck stays ten slides): the calendar is a table across the bottom of
    slide 10 (template idx 14; the brief's content list maps it there), so slide 10's bullets dropped from 3-6 to 2-4
    (the dated events moved into the table; full-budget mocks fit at 13pt). The ways to win are a strip under slide
    4's three points (idx 15; the thesis boxes shortened to 4.05in, full budget still fits). The pre-mortem is a
    code-built last slide of the long deck only, on the `table` layout; code-built slides go last so plan.py's slide
    numbers stay the deck's. The agent no longer writes a pre-mortem appendix slide.
  - Pitch sheet page 2 adds the calendar (a five-column table), the ways to win and the pre-mortem; to keep the
    full-budget sheet at two pages, "Know cold" became one run-on line instead of a line per key.

## SUM boxes
- XML-only writes (copied from model-summary's xlsx.py); verify.py proves every other part is byte-identical.
- Unlike model-summary, which deletes calcChain.xml, sum_boxes keeps calcChain byte-identical and sets
  fullCalcOnLoad. It never adds or removes a formula cell, so this changes the user's file less.
- The ownership record sum_written.json holds the carry-forward rules (what the user typed over is kept). A stale
  `<dimension>` is reset.

## Working folder
- The research-side working files (plan, PM review, digest, tab pictures, build output) live in
  `<research>/<T>/Pitch/_work/`, per the spec: research artefacts the next rerun reads. This is an exception to the
  general rule in CLAUDE.md.
- The plate lives in the brain, `<research>/<T>/Brain/plate.md` (2026-11-30, track-upkeep): it is the brain's front
  page, the first page any agent reads on the name. The old `Pitch/_work/plate.md` is still read when the brain has no
  plate yet (a name the brain's backfill has not reached); preflight never takes the skeleton's `(none yet)` seed for
  an earlier pitch; when the brain's plate is still that seed, Step 5.0 `cp -p`s the old plate in (keeping its date),
  so a rerun always works in `Brain/plate.md`. The analyst may change only `plate.md` in the brain, outside its
  `## Links` section: Step 9b runs `lib/brain/check.py --writer pitch` against a snapshot taken before the analyst ran,
  after the look step and before the model changes. A failure is repaired by code (`pages.py restore`), not by an agent
  round: an agent restoring files by hand could wipe what code adds, and a second failure stops before the model. The plate is not checked entry by entry (decided with the
  brain's schema): its numbers are checked through the plan by anchors.py, and its prose cannot all carry anchors.
- Copies of the model (the recalculated `values/` and the SUM-box `out.xlsx`) and the SUM record follow the house
  rule: `<model dir>/_model_work/write-pitch/`. The copies are always deleted.
- Step 10 waits for Excel to close before it retakes the checksum, then copies straight away: a save made while
  closing Excel must change the checksum, not be overwritten.

## Preflight freshness
- Read-only openpyxl trusts a sheet's `<dimension>`; preflight resets it before reading MOD and Px Events (a stale
  one hid MOD's period headers and Px Events' newest rows).
- Px Events' left block lists only MOD's actual quarters (model-price-history builds it from them), so a quarter
  reported but not yet in MOD shows only in the event block, as an "Earnings" event named "<period> earnings". If
  /model-price-history was not rerun after the release either, nothing in the model shows it and preflight cannot
  tell.
- SUM's date is the mtime of model-summary's `inputs_written.json`: copyover.py promotes it only after a successful
  copy-over, so an aborted run's newer work files do not count as a fresh SUM.

## Other choices
- export_pdf uses a fresh LibreOffice profile per call so the deck and the sheet can convert at the same time.
- The briefs are the course in our own words with section pointers. The course's example pitches are deliberately
  not shipped and not read at run time.
- python-pptx and python-docx must be importable by `python3`. The scripts ran with `python3 -I` until 2026-12-01; -I
  hides the user site-packages and ignores PYTHONUTF8, so on Windows (Store Python installs packages for the user only)
  no package imported and settings.py refused to run. They now run with plain `python3`, like every other skill.

## Reviews rerun the pitch agent (2026-11-30)
- **U-11, the user's decision:** a /track-review always ends by rerunning the pitch agent, with the review note on its
  reading list (`--review-note`). There is one caller and one house view: the thesis reviewer judges the evidence
  (each thesis point intact, weakened or broken) but never makes the call; the pitch analyst does, and says openly
  where it sees a point differently (`thesis_status`, R28). The cost of a full rerun is accepted. If it proves too
  slow, revisit; the options then are a box-only update (SUM's boxes and the thesis version from the review alone) or
  a call-only rerun (the analyst remakes the call and the levels, no new deck text).
- **U-12, the user's decision:** the decks are rebuilt only when something material changed, so `Pitch/` holds decks
  that each mark a real change in the view: the call changed, the buy price moved more than 10% from the last thesis
  version, or the user asked (`--deck`). The first pitch always builds. `scripts/deck_rule.py` decides before Step 8,
  comparing the plan with the newest version in `Brain/thesis.md` (its `Call:` line and plain-number `buy:` level, as
  `lib/brain/thesis.py` writes them; keep the two in step). Decks skipped, the run still writes the Markdown copy, the
  SUM boxes and the thesis version: the record of every run is kept, only the slides are not redrawn.
- Every run adds a thesis version rendered by code from the plan (`lib/brain/thesis.py`, Step 10b, only after the
  SUM boxes are in, so no version records a run that stopped); no agent writes `thesis.md`. After a review,
  `thesis_status` is keyed to the previous version's points (number and head as printed there; R28), with `dropped`
  and `replaced by <n>` beside the reviewer's three statuses, so a point that leaves the thesis leaves a trace. With
  `--review-plan`, plan.py proves each `review_status` is the reviewer's own. A rerun's `--since` is the newest
  version's date (the last decision), the plate's file date only when there is no version. `numbers.trim_price` (the Valuation ladder's "Trim (0.5:1 rung)") is required from now so the version
  carries a trim level; versions seeded at backfill from older plans have a blank trim.
