# write-postmortem notes

Read before changing scripts. Spec: the write-postmortem design (2026-12-01), decisions PM-1..PM-12; the plan's
design choices P-1..P-7.

## The user's decisions (PM-1..PM-12), each with its why
- **PM-1** Position post-mortems only; the roster's quarterly industry winners and losers was dropped. The brain holds
  the record for a position, not for an industry.
- **PM-2** Closed positions and passes. An error of omission (a Watch name that ran) costs as much as a bad buy; a
  pass is measured from its first Watch version to the day the user closed it.
- **PM-3** Analyst plus challenger, one persona (`postmortem-analyst`). The two failures the job exists to catch,
  outcome bias and self-attribution, are the ones an author does not see in their own plan.
- **PM-4** No new market-data math and no price fetch. /track-monitor already records the weekly price, the group,
  the S&P 500, beta and consensus; a second source would give a second, disagreeing answer.
- **PM-5** The closing-day habit: /track-monitor on the day of the last sale is the closing row. A gap after the last
  row is reported as unmeasured, never filled in, because the monitor measures to today and cannot go back.
- **PM-6** The position block is a trade log (laddered fills). Average cost, the money-weighted return and the
  exposure weights need every fill; closed means the shares net to zero.
- **PM-7** The web through `street-researcher`, not on the persona. Saved, dated, verbatim excerpts keep the anchors
  and the hindsight rule checkable; a live web read on the analyst could not be checked.
- **PM-8** Lessons stay in the ticker's brain (`Brain/lessons.md`, tagged) so a later portfolio-level review can
  search every name for patterns. No house-wide index yet.
- **PM-9** Rules written out from `rules.md` by code wherever the user reads them, never an agent's paraphrase.
- **PM-10** The PDF is the deliverable: page one is the answer, sources are endnotes, it opens at the end of the run.
- **PM-11** One PDF per name on a batch run. Each name is its own record; a combined cover would mix them.
- **PM-12** Process-change proposals go to the user; the skill never edits `manual/`. Doctrine changes are the
  user's (CLAUDE.md).

## The plan's design choices (P-1..P-7)
- **P-1** Predictions are anchored by the analyst, not parsed by code. The Pitch copies are prose; a parser would be
  wrong silently. Code gives the realized side and lists the prediction files; `pm_check` checks the anchors.
- **P-2** Before the first monitor run, price-history's events (`_model_work/price_history/events.json`) are listed as
  "reaction not itemised by the monitor"; their idio moves live only in Px Events, which the digest exposes by cell.
- **P-3** The three R's use an NTM EPS blended from the monitor rows' FY1 / FY2 consensus (`f` = the share of the
  fiscal year left). It survives the fiscal-year roll without guessing when FY1 rolled, and it is point-in-time
  (R-159). With no consensus on a row the three R's are null, and the pack's caveats say "Three R's not measured"
  (the note and the report repeat it); there is no TTM fallback in this build (spec 5.3 names one: a follow-up).
- **P-4** No change to `sweep.py`: `Post-mortems/` is already swept, its `_web/` kept, its `_work/` skipped. The note
  enters the brain on the next sweep like any raw source.
- **P-5** track-monitor's closing run (a log that nets to zero runs once more if no row is dated on or after the last
  trade), then skips the name. The user can record the last sale, run the monitor and set `closed` in either order.
- **P-6** Process evidence may cite `thesis v<n>`, dated by that version. The decision's own thesis version is the
  main process evidence and lives in `Brain/`, which file anchors may not cite. A model cell never counts as process
  evidence: the model is today's, not the decision day's.
- **P-7** A raw source is dated with `sweep._date_of` (the name's date; else the fiscal quarter's release; else period
  end + 35 days). One dating rule for the brain and the post-mortem.

## The attribution identity
Per monitor row: stock `r`, S&P `m = (1+r)/(1+rel_spx)-1`, group `g = (1+r)/(1+rel_group)-1`; market `β·m`, group
beyond the market `β·(g-m)`, idiosyncratic `r-β·g`. The three add to `r` exactly. Compounded as
`Σ part_k · Π_{j<k}(1+r_j) = Π(1+r) - 1`, so the parts add to the period's return with no residual: a reader can
check the split adds up. A short flips the signs. A row missing a move or a beta keeps its total and names what it
assumed (in the pack's caveats), rather than dropping the week.

## The weekly-trade approximation
Our dollars weight each weekly row by the shares held at its start, priced at its start. A trade inside a week is
counted from the next row. Daily prices would fix it but would mean fetching prices (PM-4); the note states it as a
caveat instead.

## The outcome yardstick
The brief judges an outcome on the idiosyncratic return against the group (code's split, R-175, R-055): a house
reading. The book defines alpha against the market (R-008). The analyst says which it used for each decision and where
the two disagree, never blending them; the report repeats the yardstick, because it decides many cells.

## The hindsight rule
A decision's process is judged only on evidence dated on or before it; later evidence may explain the outcome, never
convict or acquit the process. `pm_check` enforces it on every `process_evidence` item: the stated date must be on or
before the decision and never earlier than the source's own date (no back-dating), the anchor must be `thesis v<n>`
or a raw source of that date, and a model cell or `evidence:<key>` is refused. Without code holding the line, the
agent's verdict would drift toward the P&L.

## Why the challenger is a fresh instance
The challenger is dispatched as a new `postmortem-analyst`, never a SendMessage to the analyst. An agent continuing
its own conversation defends its own plan; a fresh reader has only the files and the plan to go on, which is what a PM
reading the note has. It is hardest on wins, because a win is where a team stops looking.

## Why no prices are fetched
Everything comes from files the earlier skills wrote (PM-4). A post-mortem must be reproducible from the record; a
fresh fetch would differ from what the monitor saw on the day (revised consensus, adjusted prices) and the
attribution would not match the weekly notes the user already read.

## Anchors the plan may use
`<path>:<line>` (a raw source under the ticker folder, never `Brain/` or a work file; web excerpts in
`Post-mortems/_web/` count), `Tab!Cell` (actuals only), `thesis v<n>`, `calc: ...`, and `evidence:<key>`: a figure only
the evidence pack holds (the money-weighted return, the P&L, the drawdown). That last form exists because a realized
figure has no source line to point at; it is refused as process evidence (the pack is measured after the fact) and as
a lesson's anchor (the brain's entry check cannot resolve it). Numbers from the pack are written as `{a.b}`
placeholders and filled by `note.py`; code refuses a hand-typed attribution figure, so the note cannot disagree with
the pack. One exception, per plan item: a printed form that also stands on a line the same item cites by its own file
anchor is the source's number (the release says 1.3% too), not a retyped figure. An item with no file anchor, or only
`evidence:` or calc anchors, gets no such pass.

## The lesson gate
Each lesson becomes a line in `Brain/lessons.md`. `pm_check` writes every lesson as that line and runs the brain's
own entry check on it before anything renders, so a lesson that would fail `check.py` is caught while the analyst can
still fix it, not after the brain was written. Its anchor is one raw line or one cell; its text has no placeholder
(the brain does not fill them). Then `lessons.py append` writes them (a rerun adds none twice) and `check.py
--writer postmortem` gates the result: the writer may touch `lessons.md` (append only) and the plate's `## Closed`
section, nothing else.

## The verdict line has no numbers
`verdict.line` is copied to the plate's `## Closed` section, which nothing anchors and the note's placeholders never
reach. So it is words only (rule ids aside); the numbers live on page one of the note, filled from the pack.

## The render order and the restore
The note is written in `_work/<day>/note` and moved into `Post-mortems/` only after the brain accepts the run:
`Post-mortems/` is swept, so a note the brain refused must never sit there for the next ingest to file. The brain is
snapshotted (the snapshot is reused on a resumed render and removed only after the brain is accepted), the lessons
are appended and checked, and only then is the plate's `## Closed` section written and checked again. So a refused
lesson never leaves a `## Closed` section behind. `pages.py restore` keeps the plate's text outside `## Links` (it was
written for the pitch analyst's plate), so SKILL.md also copies the snapshot's `plate.md` back: a safety net for the
second check only. A refusal sends the plan back to the analyst (`state.py undo --step plan`), not a bare retry of
render, because the lesson or the verdict line is the analyst's to fix; the challenger then sees the revised plan. A
second refusal on the same day stops the name instead of looping. The log line carries `--day $DAY`, so a render
resumed on a later day still recognises its own line. The `## Closed` date is the closing date (the period's end),
not the run's date: it records when the position closed.

## Resume
`state.py` keeps one step log per run day (`Post-mortems/_work/<day>/state.json`); the three agent rounds are the
expensive part and are never redone. An agent id does not survive a session, so a resumed plan or challenge step
dispatches a new analyst pointed at the same assignment and the files already written.
Monitor rows are checked to chain (price move vs `ret_since`, 0.5% tolerance): a row measured from some other start leaves its move out of the attribution, so the stretch goes into `uncovered` and the caveats, never read as a measured zero.
