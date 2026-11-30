# model-short notes

Why things are the way they are. Read before changing scripts.

## Origin
- Built 2026-11-18 from Chapter 12 (Short Selling). Spec docs/2026-11-18-model-short-design.md, plan
  docs/2026-11-18-model-short-plan.md (local). RED baseline docs/2026-11-18-research-short-red.md: a no-skill agent
  flipped the long R/R and skipped the FEV scorecard, short type, wedge, risk case, takeout, sizing and borrow.
- Same shape as model-valuation: context.py → short-analyst agent → plan.py + anchors.py → build.py (raw XML) →
  verify.py (one recalculation) → note.py. All math lives in shortmath.py; the tab's formulas compute the same things
  and verify.py proves they agree.

## Choices
- Peak margin is "TTM operating margin ÷ the 10-year FY peak" (✓ at 95%), not a percentile: MOD interleaves quarter
  and FY columns, so there is no contiguous range for a percentile; a ratio to MAX() works on any MOD.
- peak_ratio can exceed 1 (above 100%): the numerator is TTM, the denominator the peak of the prior ten fiscal years,
  so a TTM margin above every past full year reads as more than 100%. That is a ✓, not an error.
- Code ticks the rows numbers can answer (shortmath.THRESH), as live formulas; the agent may override with a
  >= 12-word reason (the cell then holds the agent's symbol and turns yellow). A ✓ / ✗ / ? the user types over a code
  tick survives a rerun. Only "✓" counts in the score (COUNTIF), so type the symbol.
- A user formula in a tick cell is kept too. build.read_tab reads a tick cell as "code's own formula" only when it is
  exactly code's formula for that row; any other formula is the user's, is kept as written, and counts at its
  recalculated value (from the values copy). The same holds for a formula in a yellow input cell.
- The revisions row needs two Consensus snapshots of one period (the "5. CONSENSUS SNAPSHOTS" block). The period is
  the one the Street is estimating now: in the latest snapshot, this year is its smallest fiscal year ("FY 26" as
  model-consensus writes it, or "FY 2026"); next year (+1y) is used, else this year when next year has only one
  snapshot. Not the largest label: model-consensus adds broker years past +1y (FY 28, FY 29 on a few estimates).
  Labels that are not FY-style: the latest snapshot's last period. That period's oldest snapshot vs its latest. It used to be the period
  with the most snapshots, which locks onto a reported year that is never revised again. With one snapshot it stays
  `?` until /model-consensus is rerun after the next print adds a second.
- No tick from a ratio over a loss or a fall: FCF conversion when 5-year net income sums to 0 or less, the
  incremental margin when TTM revenue did not grow, the peak-margin ratio when the best FY operating margin is 0 or
  less. Each is None in Python and `IF(base>0,...,NA())` in the formula, so the row shows `?` and verify still
  matches. (A guarded peak ratio only drops the "at its peak" half of the incremental-margin row.)
- A blank FY operating-income cell counts as 0 in the peak-margin ratio, as Excel's arithmetic does; a blank
  revenue cell is #DIV/0! there, so the ratio is #N/A (None).
- plan.py judges code's ticks at the plan's own inputs (shortmath.summary with the plan's hurdle), as build.py
  does, so a changed hurdle that flips the IRR-wedge row needs no override reason, and the old tick does. A judgment
  ✓ on a cell needs anchor_value, and catalyst soon = true needs a file.md:line anchor with its quote, so anchors.py
  checks both (soon = true moves the verdict toward an alpha short).
- The tick formulas (build.TICKF) take their lines from shortmath.THRESH. Changing a line or a tick formula changes
  the formula text, so an older tab's formula would read back as the user's and be kept forever: put the old text in
  build.LEGACY_TICKF (it then reads as code's). RULE (column F's text) is written by hand except the FCF line, which
  comes from THRESH: change the rest with THRESH.
- Renaming an input or tick label (column A) needs an entry in build.LEGACY_LABELS (old -> new), or a rerun loses the
  user's value under the old label; read_tab and the inputs_written.json record both go through it.
- Rerun limits (the tab is replaced whole each build):
  - only column B's inputs and ticks are read back; anything else typed on the tab (notes in other columns, extra
    rows, formatting) is dropped;
  - the tab is put back after Valuation (last when there is none), wherever the user had moved it;
  - a borrow rate given with --borrow last time reverts to "check with PB" unless --borrow is given again (the
    agent's value for that cell is the --borrow of this run);
  - a yellow cell the user cleared reads as blank, which build treats as "no value", so it is refilled with the
    agent's value (type a value there to keep it different).
- earn_move (median absolute idio move on earnings days) uses every earnings day in Px Events (every row whose Type
  contains "earn"), not just the last few. It frames the print move; it is not a tick.
- EPS basis is GAAP diluted (MOD's "EPS, diluted"); the tab's EPS / P/E labels and the note say so from
  context.json mod.basis (R-905), so B3 can change it in one place.
- A link to a blank cell on another tab is n/a (no link, the tick is `?`), not a 0: Excel shows a blank as 0, which
  would have ticked or unticked a row on nothing (commit 0f9ebc9).
- Verdict rule and house defaults: shortmath.verdict and shortmath.HOUSE; the brief (references/short_brief.md,
  section 13) copies both, and test_docs checks the brief names every row, type, bucket and verdict, and that the
  assignment's "short_brief.md, section N" references land on the right sections.

## Deviations from the plan's code (found by comparing the plan with what was merged; commit bodies carry no detail)
- build.py formulas changed so the tab shows #N/A (or a fallback) exactly where shortmath returns None, which
  verify.py requires (#N/A parity):
  - incr_margin: a non-number peak ratio counts as FALSE, not 0, inside the OR (`IF(ISNUMBER(E),E>=0.95,FALSE)`).
  - vs_dcf: the price is read through `N()`, so a blank or "n/a" price compares as 0 instead of erroring.
  - risk: the takeout premium enters the MAX through `IF(ISNUMBER(...),...,-1)`, as shortmath.risk_of does.
  - crowded: "n/a" unless both the short % of float and the crowded line are numbers.
  - borrow drag and risk budget: wrapped in IFERROR(...,NA()) so a text input gives #N/A, not #VALUE!.
  - P/FCF: #N/A unless FCF conversion is above 0 (shortmath.p_fcf).
  - the roll-forward path's EPS and price are computed from NTM EPS and the CAGR one step at a time, as the
    formulas chain them, instead of shortmath.roll_path.
- build.py reruns (user-kept values):
  - read_tab recognises code's own tick formula by exact text (code_formula), so a user's formula is not mistaken for
    code's (see Choices).
  - _math also resolves borrow and catalyst_soon, so a user's formula there counts at its recalculated value; the
    catalyst cell's "Y" test ignores case, as Excel's ="Y" does.
  - The header inputs (catalyst, takeout) are written as "Y" / "N", and the unique-label check covers every input
    and tick label, so a rerun finds each again by its column-A text.
  - build returns `warnings`: no inputs_written.json record (every differing yellow cell treated as the user's), and
    any yellow cell holding text where a number belongs.
  - The price ref is one constant (PRICE = $B$4) shared by the header and the tick formulas.
  - UNVERIFIED marks also cover smoke flags (`smoke[i]`) and the catalyst (`catalyst`).
- context.py: a Multiples link to a blank cell is dropped (above).
- verify.py: TRUE / FALSE compare as booleans whatever form LibreOffice returns them in (bool, 1 / 0 or text).
- tests/fixtures/plan_example.json: the reward case is a fall in price, not a rise (commit 5d5f606).

## Tests
- Tests use a ~50 KB synthetic fixture (tests/fixtures/make_fixture.py), never a real model; one slow test
  (test_recalc) recalculates in LibreOffice. The user asked for this after model-valuation's suite took a day. The
  fast suite (`python3 -m pytest -q -m "not slow"`) must stay under 30 s.
- lo.py has its own profile folder (model-short-lo-profile) so it never collides with another skill's run.

## The user's review changes (2026-11-18)
- The tab title no longer cites the chapter ("(Chapter 12, FEV)" dropped from A1). The note's cover still does.
- Yellow input cells are FFFFFF99, the same as the Valuation tab (was FFFFFF00).

## Book alignment changes (2026-11-28)
Decided in docs/phase2/audit-summary.md ("Decided"); evidence in docs/phase2/audit-short.md.
- FCF tick line 0.70 -> 0.75 (B6, R-085). The old `<0.7` formula is in LEGACY_TICKF so an old tab's tick is still
  code's on a rerun (the audit's rerun trap), and is replaced by today's formula.
- The wedge line input is labelled "Market return (wedge line)" (B5, R-317); value still 8%, plan key still `hurdle`.
  "IRR hurdle" is in LEGACY_LABELS, for the tab and for inputs_written.json, so a typed value under the old label is
  kept and reported in users_kept.
- The 1.4x alpha-short line is shown as a blue typed cell "Alpha-short R/R line (house, not the book's)" (B7, R-326)
  and the verdict formula reads that cell.
- `vs_algo` is a valuation test (R-173): ✓ only when the wedge > 0 AND the NTM P/E (GAAP diluted) is above
  shortmath.pe_line(3-year forward revenue CAGR from MOD). The book's pairs are on revenue growth, so a new
  rev_cagr3 metric; the forward CAGR matches the forward algorithm the wedge uses. pe_line is the top of the band the
  growth sits in (flat / declining 10x, 4-6% 17x, 8-10% 30x), straight between band tops in the gaps (0-4%, 6-8%),
  and None above 10% (the book's "30x+" has no top), which leaves the row `?` when the wedge is > 0. Band tops, not
  midpoints: a short calls a stock expensive only above everything its growth earns. The tab's formula is generated
  from PE_BANDS (build.pe_line_formula). The row shows the wedge (C), the P/E (D) and the line (E). The old
  wedge-only formula is in LEGACY_TICKF and the old label in LEGACY_LABELS.
- FCF conversion (B2, R-110): MOD's "FCF after SBC" row (model-ratios, found by label anywhere in MOD) over GAAP net
  income, so SBC is a cost on both sides. Without that row: FCF before SBC over non-GAAP net income (SBC added back on
  both sides; GAAP when there is no non-GAAP row), plus a context warning that build passes on in `warnings`. The fcf
  row is renamed "Weak FCF: FCF after SBC ÷ net income (5 years)" (old label aliased); column F names the basis used.
- R-905: NTM EPS, NTM P/E, the EPS CAGR and the print move labels name the EPS basis; the note has a basis line.
- R-056 minimal hook: plan field `neighborhood` (rolling over / confirmed / mixed / unknown; absent = unknown; any
  other value needs an 8-word reason), a yellow cell at row 12. The rule: a short verdict in a `confirmed`
  neighborhood with no dated catalyst becomes Watchlist. Alpha short already needs the dated catalyst, so in
  practice this turns a Filler short into Watchlist. The tab's formula only wraps the filler branch for that reason;
  shortmath.verdict states the general rule. No group data yet: the agent fills it from documents, else unknown.
- Brief: the stale "code lags" lines are gone; the points of maximum risk (R-295, the eight from the book's wrap-up
  chapter, which manual/core.md does not carry) are in the catalysts section; the leverage rule of thumb (R-083) is in
  the risk case. assignment.md cites sections 3, 5, 9, 11 and 13 of the rewritten brief.

## 2026-11-28: EPS with SBC as a cost (B3, R-110)
- context.run picks the EPS for the roll-forward and the P/E tests with `valbasis.py` (a copy of model-kpis's; keep
  in sync): the "(SBC as a cost)" row; else non-GAAP EPS when its bridge adds no SBC back; else GAAP diluted (the old
  fixed choice). `mod.basis.eps` / `eps_why` carry it to the tab (labels and a note on the NTM EPS label) and the note;
  an older model whose bridge adds SBC back keeps non-GAAP EPS with a warning. `rows.eps_gaap` keeps the GAAP row.
- The test fixture has no non-GAAP bridge, so its basis stays GAAP diluted; tests/test_context.py adds DXCM-like,
  software-like and older-model variants.

## Revisions read Consensus band 6 first (2026-11-29)
`revisions_band_links` takes the next fiscal year's (else this year's) EPS consensus 90 days ago vs now from the
Consensus tab's "6. CONSENSUS REVISIONS" band (Yahoo's own trend). SFM's two snapshots were both taken after the
October cut, so snapshot-to-snapshot read "no revision" and the agent had to override it; the band showed FY 27
−29.9%. The snapshot comparison stays as the fallback for a tab built before the band existed.

## R-056 reads the Momentum tab (2026-11-29)
- When the model has model-momentum's Momentum tab, the neighborhood cell (B12) is a green link on yellow to the tab's
  short-side overlay, `'Momentum'!$B$10` ("Overlay, short side (R-056)": rolling over / confirmed / mixed /
  unknown), never B11 (yes / no / mixed), because the verdict tests `TRIM(B12)="confirmed"`. context.py finds the
  rows by their column-A labels (B10 is model-momentum's layout.SHORT_CELLS["short"]; that file says to change
  context.py if it ever moves). The plan may not retype it (plan.py refuses a different word); the agent argues in
  `neighborhood.reason`, which goes into the cell's note and column G. No Momentum tab: unchanged ("unknown", or
  the agent's word with a reason).
- **Where the value comes from (the decision).** The tab's own short-side cell in the recalculated values copy
  context.py reads (it recalculates the model in LibreOffice first), because that is exactly what the link shows:
  the tab's verdict formula and shortmath must read the same word, or verify.py fails. model-momentum's
  `<model dir>/_model_work/model-momentum/momentum.json` (overlay.short, snapshot.as_of, quadrant, group.level) is
  the fallback for a tab whose formula cells hold no stored value (a fresh build never recalculated, e.g. when
  `--values` is a file that was not recalculated), and only when its snapshot date and ticker match the tab's typed
  "As of" (B12 there is typed text, so it always reads). It is also the cross-check: a different word in a
  same-date momentum.json is a context warning (the cell was changed by hand) and the tab wins. Only the promoted
  momentum.json is read, never momentum.json.next (model-momentum promotes it after its verify). No readable value
  on the tab and no matching momentum.json: no link (none on a guess), the neighborhood stays unknown, and a warning
  says why. The caller suggested momentum.json first; it was not chosen because the link reads the tab, and a value
  from a file the tab does not show could put the verdict formula and the Python verdict on different words.
- Rerun: code's link is recorded in inputs_written.json like any agent value, so it reads back as code's (not the
  user's) and is rewritten; a word the user types over it is kept (and the verdict counts it). `_math` counts code's
  link at context.json's value, since the values copy cannot hold the link's result before it is written. The
  build report and layout.json carry `neighborhood` {value, source, as_of}; the note prints the word and its source,
  never the formula. A model whose last build had no inputs_written.json and wrote "unknown" keeps "unknown" as the
  user's (the usual no-record rule, with its warning).
- Tests: the fixture's optional Momentum stub (make_fixture.add_momentum, rows 6-12 with the tab's labels; cached=False
  leaves the formula cells empty) and momentum_json(); conftest's momentum_case lays them out as a model folder.
  test_recalc has a second slow test: LibreOffice reads the link into the verdict (Watchlist).
