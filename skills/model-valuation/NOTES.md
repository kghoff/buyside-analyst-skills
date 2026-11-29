# model-valuation: notes

Not read at runtime. Read before changing the scripts. Spec: docs/2026-11-17-applied-valuation-design.md §4 (plus §2
brief, §5 testing, §6 judgment calls); plan: docs/2026-11-17-model-valuation-plan.md (both local).

## Pieces
| Script | Job |
|---|---|
| `valmath.py` | the chapter's math, pure: targets, R/R, ladder, IRR and the 3 R's, tree; `METRIC` fixes the pairing |
| `metrics.py` | NTM / NTM+1 / year-3 blocks from MOD's forecast quarters, volatility, growth CAGRs |
| `context.py` | `context.json` + `context.md` for the agent: metrics, the DCF bridge, tab dumps, brief, house defaults |
| `scenarios.py` | expands the agent's compact driver sets into model-dcf inputs; checks the case shape |
| `scenario_eval.py` | the model-dcf bridge, its own process only: `context` / `eval` / `typecheck` |
| `plan.py` | shape and rule check of `valuation_plan.json` |
| `anchors.py` | every anchor checked against its cell, research line or forward sum |
| `build.py` | the Valuation tab by raw-XML editing; keeps the user's yellow cells; writes `layout.json` |
| `verify.py` | recalculate, compare, errors, byte-identity, colours, pairing, DCF re-type, anchors, PNG |
| `note.py` | the valuation note, MD + PDF (research-filings' `render.py`) |
| `crosscheck.py` | section 8, the book's cross-checks: MOD rows by label, the defaults, the math (pure), context.md lines |
| `fetch_treasury.mjs` | the 10-year Treasury (Yahoo ^TNX through `lib/marketdata`'s `treasury10y`) into `W/treasury.json` |
| `xlsx.py lo.py modmap.py notebox.py brief.py subject.py` | copied from model-multiples; keep in sync |

## Decisions (2026-11-17, with the user)
- **Yellow means the agent chose it and the user owns it.**
  - Each yellow cell has a note with the agent's value, its anchor and a one-line reason.
  - A **Reasoning** column (H) runs beside every section.
  - **No approval pause.**
  - A rerun keeps the user's value. A yellow cell is the user's when it differs from what the last build wrote
    (`inputs_written.json`) or holds a formula. The note then says what the agent suggested.
- **The agent works the reverse DCF itself.** It writes `scenarios_try_<n>.json` (base / bull / bear driver sets).
  `scenario_eval.py` runs them through model-dcf's `dcfmath` and `solve` (the same math as the DCF tab). The agent
  revises, for up to 5 rounds, and records why each round changed.
- **1–3 multiples, P/E first unless ruled out; never one in isolation.** Levered metrics are paired with equity value
  and unlevered metrics with EV. Code fixes the pairing (`valmath.METRIC`), and the plan check rejects anything else.
- **The agent reads context, not whole reports.**
  - It reads the valuation brief (`brief.py`, a copy of model-multiples'). It is reused if it is newer than both
    reports.
  - It may Grep or Read the full reports for specifics. Every research number it uses cites `file:line`.
- **Anchors** come in four kinds, all checked by `anchors.py`:
  - **a cell** (`Multiples!F42`): the cell must hold `anchor_value`;
  - **a research line** (`Filings Research/<file>.md:123`): the line must print `anchor_value`;
  - **`house`**: allowed only for the house inputs, which come from chapter 11's defaults;
  - **`judgment`**: allowed only for blend weights, tree probabilities and the long/short switch. A `judgment`
    anchor needs a reason of at least 12 words.

  An input's `value` may differ from its `anchor_value`, for example a 22x reward multiple anchored on a 26.2x
  trough. The reason says why. This is how "never type a number that isn't printed in a source" holds for agent
  judgments: the anchor is printed in a source, and the step away from it is explained.
- **model-dcf is imported, not copied.**
  - `scenario_eval.py` puts `../../model-dcf/scripts` first on `sys.path` and is only ever run as its own process.
    model-dcf's `build`, `context`, `xlsx` and `lo` would otherwise collide with model-valuation's own modules of the
    same names.
  - Why: the spec requires "the math matches the DCF tab exactly", and a copy could drift. Every other shared helper
    is copied, per the house pattern.
- **model-valuation's `lo.py` has its own LibreOffice profile** (`model-valuation-lo-profile`). The DCF re-type check
  runs inside the model-dcf process and uses model-dcf's `lo.py` (a known shared-profile issue, logged in NOTES).
- **NTM is quarterly.**
  - NTM is the sum of MOD's first four forecast quarters; NTM+1 is quarters 5–8 (chapter 11.5: "forward quarters
    five through eight").
  - The 3-year metric is quarters 13–16. With fewer forecast quarters, the IRR horizon becomes the last full year
    available. The tab and the note say so.
  - MOD needs ≥ 8 forecast quarters, or the skill stops.
- **Today's price, net debt and diluted shares link to the DCF tab** (C18, C14, C16), so both tabs use one bridge.
  Annualized volatility is an array formula over Px Data's last 253 closes.

## Review decisions (2026-11-17)
- **An out-of-date DCF tab stops the run** (it used to be a warning). `scenario_eval.py context` sets `stale` when the
  tab's value per share is more than $0.02 from what its inputs give, or when its input rows and year columns are not
  where model-dcf's `build.layout` puts them for the current forecast plan (each input's label on its row, each input
  year in its column, and no `orphans` from `read_inputs`). build and typecheck type into the cells the layout names,
  so an older layout (e.g. fewer revenue drivers) would put the scenarios in the wrong cells. `context.py` raises
  SystemExit with the reason before writing context.json.
- Anchors gained a fifth kind, the **forward sum** `ntm:<metric>`, `ntm1:<metric>` or `y3:<metric>` (metric `eps`,
  `rev`, `gp`, `ebitda` or `fcf`), checked against the MOD sums in context. Risk metrics anchor here. Cell anchors
  match to the decimals the agent wrote.
- **One multiple:** a plan with a single multiple must carry a `notes` entry starting `One multiple:` that says why
  one is enough (the "never one in isolation" rule, made checkable).
- `judgment` is also allowed on `normalization.years` (the years to discount back are rarely printed).
- A house input the agent changes from chapter 11's default needs a reason of at least 12 words.
- User inputs flagged as the user's stay theirs on every rerun, not only the first one after they changed them.
- No `inputs_written.json` record (first run over an older tab, or the record was deleted) = every yellow value that
  differs from the plan is treated as the user's, and the build warns.
- The test fixture is the repo's DXCM example model.
- Tests share LibreOffice work per session (the suite took 12m49s when each test did its own): `fixture_values` (one
  recalculation), `work_base` (context.py once; each test gets a copy via `copy_work`) and `noted_base` (one build +
  verify). Files that need a recalculated work folder are marked `slow` (run-tests.sh --full).
- `scenario_eval.py` appends its own folder to `sys.path` after model-dcf's (theirs win on shared names), and its
  stale check recalculates under `W/dcf_stale/`.
- The note reads every number from verify's recalculated file (layout.json refs, else the tab's column-A labels) in the
  cell's own number format, so a label renamed in `build.py` shows as "n/a" in the note: rename both together.
- The plan has no field for a gap-flag explanation; the agent writes it in `notes` (assignment.md), and the note
  quotes each note naming the case or "gap". None found = the note says so instead of staying quiet.
- The note always has `## 6 Earnings power` (saying "not used" without normalization) so the numbering has no hole.

## Known issues
- The DCF re-type check uses model-dcf's `lo.py` and its LibreOffice profile, which other skills share: don't run two
  skills' verifies at once.
- `subject.py`'s messages say model-multiples (it is a copy).

## DXCM baseline
End-to-end run, 2026-11-17, on a scratch copy of the user's model. The Multiples tab was built first (free path);
the DCF tab was rebuilt with /model-dcf because the forecast plan had gained a revenue term since it was built.
- **Inputs:** price $88.48 (Px Data, 2026-11-04). NTM EPS $2.886, NTM+1 $3.592. Vol 37.7%. DCF tab $91.63.
- **Multiples:** P/E primary (0.7), EV/EBITDA secondary (0.3); FCF yield left out because rebates flatter FCF.
  The agent rejected the 5- and 10-year medians (81.8x P/E), which were set on depressed earnings. It anchored to
  the 1-year window and the comps instead: this was the run's pass criterion.
- **12-month roll-forward:**
  - Blended reward $100.36 (+13.4%).
  - Risk $58.20 (−34.2%).
  - R/R 0.4x, below the hurdle.
  - The 1σ check flags the risk case as inside one standard deviation.
- **3-year IRR:** 11.2% on P/E, made of +20.7% a year EPS growth and −7.8% a year re-rating.
- **DCF:** bear $49.94, base $85.41 (WACC raised to 8.5%), bull $135.23. Two rounds; round 2 trimmed the bull's
  terminal multiple to 11x. Bull vs the blended reward is flagged as a gap over 25%.
- **Tree:** probability-weighted $88.38; today's price sits at 45% of the range.
- **Checks:** plan and anchor checks clean; verify ok, 118 cells checked, 0 failed, DCF re-type within $0.02. The
  note is 4,036 words (MD + PDF).
- **Known cosmetic issue:** two long labels in section 6 are cut off at column A's width.

## Overall verdict (2026-11-18, the user's ask)
- The agent writes `verdict: {value: Buy | Hold | Sell, reason}`. It goes in row 3 (A3 label, B3 yellow, H3 reason),
  above section 0, so no row below moves and model-short's label lookups are unaffected.
- **Agent only, no code rule** (the user's choice). The per-multiple and blended R/R verdicts (`valmath.verdict`)
  stay as they were. plan.py is the only guard: one of the three words, and a reason of at least 12 words.
  Superseded in part 2026-11-28 (B9, below): a Buy must clear both hurdles or name its exception.
- It is a `judgment` input like any other (`plan_inputs` adds it), so the user's own verdict survives a rerun.
- It leads the note's cover.

## Book alignment (2026-11-28)
- **House market growth (B1, decided C1, R-192):** `context.HOUSE` has `mkt_rev` 0.05, `mkt_oi` 0.06, `mkt_eps` 0.07
  (the market grows revenue about 5% and EPS 6-8%). The brief's §9 hand override is gone; the code matches.
- **Buy needs both hurdles (B9, decided C2, R-231):** `plan.py` prices the agent's own plan the way build does
  (`plan.headline`: valmath on NTM+1, the risk metric and the year-3 metric; net debt and shares from context.json's
  `dcf`, which context.py now keeps) and refuses a **Buy** whose 3-year IRR is below the hurdle or whose blended R/R
  is below `buy_rr`, unless the reason is at least 12 words and uses "exception", "catalyst" or "runway". A keyword
  check is crude but explainable, and the agent's reason is still read by the user. It checks the agent's values, not
  the user's later edits (the user's verdict cell is theirs). A Buy that cannot be priced (numbers missing) is a
  problem, not a pass. The baseline's verdict was the agent's call alone (2026-11-18); this is the book's rule on top.
- **Cases never move WACC or the terminal multiple (D-A, R-191):** `scenarios.expand` refuses `wacc` and `tv_mult`
  ("cases move the drivers; WACC and the terminal multiple are the user's DCF inputs"). The assignment's example and
  the brief say so; the fixture plan's bull (12x exit) and bear (9% WACC) were re-run without them (bull $103.26,
  bear $67.15). The section-6 WACC and terminal-multiple rows stay and now show the user's values in all three cases.
  The DXCM baseline above (base at an 8.5% WACC) predates this.
- **Prices set in advance (R-214, R-215, R-291):** section 5 has "Buy price" (= the 3-year target ÷ (1 + hurdle)^N)
  and "No-brainer price" (= target ÷ 1.3^N, `valmath.NO_BRAINER_IRR`), after "IRR vs hurdle". A new block
  "4d. Ladder levels set in advance (blended)" follows the ±15% grid with "Trim (0.5:1 rung)", "Buy (2:1 rung)" and
  "Tactical no-brainer (3:1 rung)" (`valmath.LEVELS`): the entry where blended reward / risk is exactly k,
  (reward + k × risk) ÷ (1 + k) (a short: (risk + k × reward) ÷ (1 + k)). Other skills link these labels; keep them.
  The levels sit in their own block after a blank row, so model-summary's rung reader (numeric column A under 4c)
  is unaffected. The k values are the book's, fixed, not `buy_rr` / `pound_rr`. The note quotes both prices and the
  levels.
- **EPS labels name the basis (R-905):** every non-input label with EPS says "non-GAAP EPS" or "GAAP EPS" (Px Data's
  basis, `build.eps_name`); input labels ("P/E: risk EPS") stay as they were, because a rerun finds the user's values
  by them. The note's section 2 says which EPS it is and that non-GAAP usually adds SBC back. B3 (EPS with SBC as a
  cost) will change `build.BASIS`'s words. The brief §2 no longer says the model's EPS is "GAAP diluted".
- **FCF after SBC (B2 consumer):** `metrics.fcf_row` takes MOD's "FCF after SBC" row under FREE CASH FLOW, by label;
  without it, plain FCF (SBC added back) and a warning in context.md and context.py's printed `warnings`.
- Fast tests for the new rows build sections 2, 4c/4d and 5 into a `W` without LibreOffice (`test_levels.py`); the
  slow `test_note` checks the note quotes them.

## DCF value at the price date (2026-11-28, G0.4 in model-dcf's NOTES)
- model-dcf values the company at the end of year 0 and now rolls that back to the price date. `scenario_eval`
  reports **the value at the price date as `value_per_share`** (context and eval; `value_year_end` beside it), so the
  section-6 "DCF value per share" row, % vs today's price, the gap flags and the tree's `dcf_*` links all compare like
  with like. The label stays "DCF value per share" (model-short reads it); its note says "at today's price date".
- `refs.vps`, the stale check and typecheck read model-dcf's "Value per share at the price date" row (`vps_px`).
  `_layout_problems` stops on a tab without that row (one built before the fix) and says so first.
- Fixture numbers moved: the user-input DCF $67.92 at year end is $67.11 at the price date (τ 57 days / 365.25 at
  8%); the example plan's final cases are now bear $66.35, base $82.79, bull $102.03 (were $67.15 / $83.79 /
  $103.26). The Bust anchor (the 3-year low in the reverse table) moved from DCF!$C$40 to DCF!$C$43 with the rows.
- Test fixtures put a `_manifest.json` (DXCM's 10-K period ends) beside the model: model-dcf's valuation date needs it.

## 2026-11-28: EPS and EBITDA with SBC as a cost (B3, R-110)
- `metrics._rows` prices the P/E's EPS and EV/EBITDA's EBITDA through `subject.eps_pick` / `ebitda_pick`
  (`valbasis.py`, a copy of model-kpis's): the "(SBC as a cost)" rows; else the non-GAAP rows when their bridges add
  no SBC back; else GAAP (EPS, diluted; operating income + D&A). Px Data on GAAP stays GAAP. An older model whose
  bridge adds SBC back keeps the non-GAAP row, with a warning in context.md.
- `metrics` carries `eps_text`, `ebitda_text`, `basis_why`; context.md prints them, the note's basis line is
  `basis_why`, and the tab's NTM EPS / EBITDA labels carry them as notes. Labels themselves are unchanged (reruns find
  rows by label).
- context.md's FCF line now looks for the FCF warning by text: it used to read "any warning" as "plain FCF", which the
  new EPS / EBITDA warnings would have tripped.
- analyst_brief.md section 2 no longer says the EPS still adds SBC back; it says code picks the basis and what to do
  when context.md warns. subject.py stays in sync with model-multiples' (the FCF lines already differed before this).
- Tests: `tests/test_sbc_basis.py` (incl. the DXCM reference model: non-GAAP EPS, Adjusted EBITDA with a warning).

## 2026-11-29: capital grows with revenue (G4.5 in model-dcf's NOTES)
- model-dcf's `capex_pct` input is now `stc` (sales-to-capital: capex = D&A + new revenue / stc after MOD). It comes
  through `dcfmath.COST`, so `dcf.names` carries it with no code change here; cases may still move it (D-A: cases
  move drivers, margins, costs and capital). The assignment explains it (higher stc = less capital per growth dollar).
- model-dcf's tab gained single-cell inputs (market size, market growth, share ceiling). `typecheck` skips every
  single cell (`years == [None]`) except WACC and the multiple, which it types itself; `_layout_problems` finds a
  single input's row through `build.SINGLE`.
- A DCF tab that still has "Capex % of revenue" is stale (`read_inputs` returns it in `orphans` with `replaced_by`);
  the stale message names it first. Test: `test_a_dcf_tab_with_the_old_capex_row_stops_the_bridge`.
- Fixture numbers moved (the fixture's DCF tab keeps the reference model's old inputs, except capex, which is now
  stc at its default 4.44): user-input DCF $72.72 at year end, $71.85 at the price date (were $67.92 / $67.11); the
  example plan's final cases are now bear $70.92, base $87.57, bull $106.95 (were $66.35 / $82.79 / $102.03).
- build.py's section 6 has no capex label, so nothing there changed.

## Book alignment: the cross-checks on the tab (2026-11-29, G4.6; R-210, R-211, R-147)
The book's simpler lenses used to live only as words in the brief, so nothing showed a target they would reject. They
are now section 8 of the Valuation tab ("8. Cross-checks (the book's simple lenses)"), after the tree, so no row other
skills read moves (model-summary reads the tree between its header and "Probability-weighted").
- **What it shows** (on MOD's last actual fiscal year, green links; formulas live; `crosscheck.results` is the value
  verify demands):
  - Payback Time: FCF per share = the FCF ratio × the last actual year's GAAP diluted EPS (see the 2026-11-29 fixes
    below), the book's sum of the next 8 years at the FCF growth rate, the years to repay today's price (year by year,
    linear within the last year, never past 50), "over 8 years (R-210)".
  - Ten Cap: owner earnings = operating cash flow - SBC - maintenance capex + the tax provision (after SBC: see the
    decision below), × 10 ÷ diluted shares of the same year; today's price vs it.
  - Owner earnings (after SBC) ÷ EPS for each of up to ten actual years (the valuation EPS row,
    `metrics.rows["eps"]`), the years under 75% and "under 75% in n of N years (R-211)". The book says "consistently"; code names the count rather
    than invent a "persistent" cut-off.
  - Equity Bond: BVPS, retained (clamped to 0-100%) × ROE, 5 years (the book's horizon), future EPS × historical P/E, discounted at the
    IRR hurdle cell (the book's 15-20% opportunity cost; the hurdle is the house's 20%), and the return a year.
  - Bond comparison: NTM EPS (valuation basis) ÷ price against the 10-year Treasury (typed blue, note with the close's
    date and the fetch date; "not fetched: ..." when the fetch failed). The book also names T-bills and corporate
    bonds: only the 10-year is fetched.
  - Normalized FCF (R-147): normal revenue × (cash margin before working capital, after SBC per R-110 - maintenance
    share × capex %), per today's diluted share, yield against the 10% absolute-cheapness line.
  - A summary: each lens says cheap / not cheap / n/a; "cheap on every lens: recheck inputs (R-210)" when every lens
    with an answer says cheap (a lens without data does not block the flag; the count row shows how many answered).
- **Yellow inputs, code's defaults** (`crosscheck.INPUTS`; note "Default: ... | anchor book" or "anchor house
  extension, not in the book"). They go through `resolve_inputs(extra=...)`, so a user's value survives reruns like
  the agent's inputs. The book's: maintenance share 70% of capex. House extensions (the user decides; listed in the
  report): FCF growth = MOD's FCF CAGR from the last actual year to FY+3 (0% when it has none); ROE = the median of
  MOD's ROE over up to ten actual years; retained share = 1 - dividends / net income, clamped to 0-100% (100% with no dividend row);
  historical P/E = the Multiples tab's 10-year median P/E; normal revenue = the last actual year's; cash margin and
  capex % = medians of the last 5 actual years.
- Typed constants (blue, with the rule in the note): 8 years, 10x, 75%, 5 years, 10%.
- MOD stores '(-)' rows negative (capex, the tax provision), as model-dcf assumes; the formulas rely on it.
- A model missing operating cash flow, capex, tax, net income or equity rows gets a one-line "Cross-checks not run"
  and a context warning; the build goes on.
- verify's `crosscheck` reads the recalculated tab and checks the lenses' own definitions (FCF per share = FCF ratio
  × GAAP EPS, payback years repay the price, Ten Cap = 10 × owner earnings per share, the flag matches the lenses), on top of the usual compare.
- The agent reads context.md's "Cross-checks" lines and says in `notes` where a lens disagrees with its target
  (analyst_brief.md section 8).
- Tests: `tests/test_crosscheck.py` (fast: the book's formulas, MOD collection on the reference model, the section,
  the Treasury row and its failure, verify's guard); `test_build.test_users_cross_check_input_survives_rerun` (slow).
  The Multiples stub in conftest gained the real ranges table rows (A20:E21) and work_base a recorded treasury.json.

### Section 8 fixes against the book and the reference implementation (2026-11-29)
The user checked section 8 against the book (Valuation › The Cross-Checks) and their reference implementation
(the user's own reference implementation of these calculators; its 10-year Equity Bond horizon is superseded by the
book's 5, kept). Four changes, each in `crosscheck.py` and in the tab's formulas (verify demands both agree):
1. **Payback FCF per share = FCF ratio × GAAP diluted EPS.** The book: "The FCF ratio (free cash flow to net income)
   uses a ten-year weighted average that leans on recent years". FCF ratio = FCF after SBC ÷ net income over the
   years with net income > 0 among the last ten actual years, weighted 1..n oldest to newest. The linear weights are a
   house extension (the book names no scheme; the cell note says so). EPS = MOD's GAAP diluted EPS row
   (`subject.find_rows` "eps_gaap", by label), the EPS that matches net income, not the valuation EPS. The tab shows
   the year table (FCF, net income, ratio, weight = COUNT of ratios so far) and the ratio as SUMPRODUCT ÷ SUM, the
   years used, and the EPS link. Plain FCF where MOD has no "FCF after SBC" row, as before, noted on the ratio.
   Was: one year's FCF after SBC ÷ diluted shares.
2. **Years to payback**: the reference implementation's convention, not the continuous log solution: add up FCF per
   share × (1+g)^i year by year (i from 1, up to 50); in year i where the sum reaches the price, years = (i - 1) +
   (price - sum before year i) ÷ year i's FCF. None within 50 = "never pays back". Excel: a helper row finds i in
   closed form (ROUNDUP of the log solution, NA past 50), then the linear step. No FCF per share = "n/a" (lens n/a).
3. **Retained share clamped to 0-100%** (the reference clamps): the default (1 - dividends ÷ net income; its note says
   when it was clamped) and, simpler than rejecting, any typed value: a "Retained share used (clamped to 0-100%)" row
   the growth reads, so a user's 150% visibly shows as 100%.
4. **Owner earnings deduct stock compensation (decision, replaces the earlier flag for the user).** The book's owner
   earnings keep SBC added back (operating cash flow adds it). The user decided on 2026-11-29, consistent with R-110
   and decision C9 (SBC is a cost), that owner earnings = operating cash flow - SBC - maintenance capex + tax
   provision, in the Ten Cap and every year of the owner-earnings-vs-EPS history (R-211). SBC is MOD's operating
   activities add-back row (positive). A model with no SBC row keeps the book's version: the row is labelled "the
   book's version", column C says so on the tab, and the warning reaches context.py's and build's warnings.
- verify's crosscheck now also checks FCF per share = ratio × GAAP EPS and the payback years under the linear
  convention.
- DXCM fixture (price $88.48, defaults), before → after: FCF per share $2.66 → $2.02 (ratio 97.7% over the 7
  profitable years 2019-2025 × GAAP EPS $2.06); Payback price $33.89 → $25.72; years 14.4 → 16.6 (the linear
  convention alone moves 16.61 to 16.60); owner earnings $1,438M → $1,279M, Ten Cap price $35.47 → $31.54; owner
  earnings vs EPS under 75% in 1 → 2 of 7 years; Equity Bond sticker $49.91 unchanged (retained 100%, no clamp).


## A run clears the last run's scenario tries (2026-11-29)
`context.clear_tries` removes `scenarios_try_<n>.json` and `scenarios_result_<n>.json / .md` at the start of every run.
On SFM the agent's write of try 2 failed and the last run's try 2 (which moved WACC) was evaluated and refused, a
wasted round; worse, build.py takes the highest-numbered result, so an old run's round 5 would have beaten a new run's
final round 4. The last valuation_plan.json stays (context compares against it).
