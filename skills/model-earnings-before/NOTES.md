# model-earnings-before notes

Why things are the way they are. Read before changing scripts.

## Origin
- Built from Chapter 13 (Earnings Season), first of three skills (model-earnings-before, model-update,
  model-earnings-after). Spec docs/2026-11-18-model-earnings-before-design.md, plan
  docs/2026-11-18-model-earnings-before-plan.md (local).
- Same shape as model-short: context.py → earnings-analyst → plan.py + anchors.py → build.py (raw XML) → verify.py
  (one recalculation) → note.py. All math lives in earnmath.py; the tab's formulas compute the same things and
  verify.py proves they agree.

## Choices
- The stance is the rule's (earnmath.stance), not the agent's: plan.py rejects a different stance. The user may type
  over it on the tab; a rerun keeps it and the note says "You changed this."
- P(upside) is the agent's probability of the upside case, so edge = P(upside) − implied PSUC compares like with
  like.
- Run-up = T-8 → T-1 close (seven daily moves); drift = reaction-day close → 7 trading days later (the chapter's NFLX
  "Drift (T+7)").
- The implied move is used only when Yahoo's earnings date is ahead of today: Yahoo shows the last date until the
  next is announced, and a straddle with no print in it is not a print move. The date is then estimated as last
  year's release for the same quarter + 364 days (same weekday) and is a yellow cell.
- "Documents since the last print" includes the print day itself (the release and call set the bar).
- The rating-change set-up row is the agent's (anchored to the Consensus log or the documents), not code's.
- Consensus means are typed (blue) into the variance table, not linked: the mean rows sit above the block and move
  when the broker count changes, and model-consensus carries B-H cells over as the user's on a rerun, so a link would
  point at the wrong row. The source is a text cell (column L of the header row) instead of a note: comments on an
  existing tab would touch its drawing parts.
- The variance gate: skeleton (model-consensus's labels, nothing in C-H) or ours (every B-H cell equals
  variance_written.json, placeholder labels included) → fill; anything else → the user is asked. model-consensus's
  "(key driver)" placeholder labels are renamed to the forecast plan's drivers without asking: they are its
  placeholders, not the user's words (every other cell that holds something is skipped unless the user chose to
  overwrite).
- Before writing into the Consensus tab, variance.put_cells writes out cell by cell every shared formula group it
  touches (a user's fill-down is stored as one master and children; overwriting the master orphans the children and
  Excel asks to repair the file). Copied from research-filings xledit.unshare, not imported (skills stay separate).
- On a rerun context.py reads the rule's thresholds (band 8) from the Earnings tab in the values copy, by their
  column-A label, numbers only, so code's answers and plan.py's stance check use the user's thresholds, not the
  house defaults; context.md says which came from the tab.
- A report date the user types as a real Excel date is written back as a date serial with a yyyy-mm-dd format
  (not text), and build._days reads a date, datetime, serial number or ISO text; the days-to-print formula already
  takes a number or text.
- The frozen forecast is re-frozen only for a new quarter (or --refreeze), so a rerun the day before the print keeps
  the pre-print view model-earnings-after compares against.
- The tab is rebuilt whole, so a rerun drops model-earnings-after's bands 9-15. For the same quarter that wrap is
  still live work, so build.py stops unless given --clear-after (model-earnings-after --rebuild puts it back from its
  saved plan); for a new quarter the wrap is history and goes without asking, since it lives on in the after-print
  note and the Call Notes tab (a separate tab the rebuild never touches).
- lay_out runs twice: the rule (band 1) and the set-up row read rows below them and the thresholds (band 8); pass 1
  finds every row, pass 2 writes the formulas. The layout never depends on the refs; build.py checks the passes agree.
- Formulas nest IF(ISNUMBER(x), test, FALSE) instead of AND(ISNUMBER(x), test): AND evaluates every argument, so an
  #N/A or text in x would turn the whole cell into an error.
- Px Data holds a daily and a weekly block in the same header row ("{T} close" twice): rates.py keeps the first
  (leftmost) match, the daily block.
- Cash is found by "cash and/& (cash) equivalents" (the house label is "Cash & Equivalents"); FCF by a row ending
  "free cash flow" in a section starting "free cash flow" first.
- The documents list starts at the last print's release date (Px Events "Event date"), not the reaction day: an
  after-close release is dated the day before its reaction.
- A warning (not a stop) when Px Events lists a full-results release for MOD's first forecast quarter: the actuals
  have not been entered yet.
- Rel. performance, the fallback price and NTM EPS use only complete data (last row with both closes; 4 forecast
  quarters), so Python and the formulas agree.

## Book alignment, 2026-11-28
- **Orientation (B10, decided C17, R-262).** Band 8 has a yellow "Orientation (offense / defense / neither)" cell,
  default neither (the three-year holder). The stance rule is unchanged. Under neither / defense the note opens on
  "What this print will tell us about the thesis" (points.checkpoint); on offense it opens on the net and the
  checkpoint follows the risk / reward. Band 1 has an "Orientation check" formula under the stance: an add under
  neither / defense shows earnmath.OFFENSE_FLAG, else "none" (it reads the stance cell, the user's, not the rule's).
  The label lives in earnmath.ORIENT_LABEL because model-earnings-after reads it by that label. Rerun-safe through
  resolve_values like every yellow cell; context.py reads the user's word into context.md, a word that is not one of
  the three falls back to neither with a warning.
- **Multiple leg (R-007).** plan.py: down_pe at or above today's P/E on our NTM EPS is a problem unless its reason has
  12+ words saying why the multiple holds.
- **Tax-rate row (R-149).** Band 4: -taxes ÷ pre-tax income for the quarter against the average of the last 20 actual
  quarters (the house template stores taxes negative). MOD without "Pre-Tax Income" / "Income Taxes" rows: the row
  shows #N/A and says so; the preview never stops for it.
- **Hockey stick on the consensus quarter (R-272).** The same three flags on the Consensus mean's next-quarter
  revenue, on the row right below ours. Revenue only: Yahoo's EPS mean is usually adjusted while MOD's EPS history is
  GAAP diluted, so an EPS row would test the basis gap, not the bar. The guide midpoint is not in context yet (U2).
- **Acceleration shading (R-143).** Conditional fills over band 4's B (yoy vs C) and D (2-year stack vs E): green
  accelerating, red decelerating. xlsx.py gained Styles.dxf_fill (the copy now differs from model-multiples by that).
- **Variance grid (R-154, R-905).** On the Earnings tab grid, level rows (not margins) get a fill at |variance| ≥ 5%
  and red over 20% (the >20% rule comes first so it wins). A note row now sits between the band 6 title and the grid
  header: the legend and the EPS basis; model-earnings-after finds the header by "Consensus" in column C rather than
  assuming the next row. The EPS basis is decided by evidence (context.eps_basis): the Street's current-year mean
  against MOD's GAAP and NON-GAAP METRICS EPS for that year, whichever is closer; with no non-GAAP EPS row it is
  "unknown", and the grid note, the Consensus block's note and the preview note say the bases may differ. The grid
  still compares GAAP diluted (switching the grid's basis is B3 / U2 work). The Consensus tab's block is not shaded:
  its variance formulas are model-consensus's.
- **Points of maximum risk (R-295)** are a checklist in earnings_brief.md section 14; the agent names the ones that
  apply in judgment_calls (not checked by code).

## 2026-11-28: the print R/R prices the valuation EPS (B3, R-110)
- Band 2's NTM EPS (and so "P/E on NTM EPS", the plan's multiple-leg check and the up / down cases) reads the EPS
  `valbasis.py` picks (a copy of model-kpis's; keep in sync): the "(SBC as a cost)" row, else non-GAAP EPS when its
  bridge adds no SBC back, else GAAP diluted. The label names the basis and a note says why; context.md too.
- Unchanged on purpose: the model checks (band 4's "EPS, diluted" is GAAP) and the variance grid, which compares with
  the Street on the Street's basis (apples to apples).
- Not fixed, flagged: `checks.ROLES["eps_ng"]` (the Street-basis evidence) matches `\beps\b` anywhere in NON-GAAP
  METRICS, so on a /model-kpis layout its first hit is "Non-GAAP Net Income for Diluted EPS" (a $M row), not the
  EPS row. Tests: `tests/test_sbc_basis.py`.
