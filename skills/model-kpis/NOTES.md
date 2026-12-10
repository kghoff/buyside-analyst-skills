# model-kpis: notes

Not read by the skill at runtime. Read before changing the scripts.

## Where it came from (2026-11-04)

Two claude.ai drafts, both built on DXCM (kept outside this repo):
`model-kpis` (v1) and `model-kpis-v2` (v2). Both ran end to end. Tested on the same DXCM inputs:

| | v2 | v1 |
|---|---|---|
| Full model (a copy of the DXCM model) | 227 checks, 0 failed | 230 checks, 3 failed (2021 EPS) |
| Equal to the user's hand-built section | 1,351 / 1,353 cells | 1,336 / 1,353 |

The skill is v2 (a plan file holds the judgment calls; `--replace`; notes on links and formulas; the user's labels) plus:

- **From v1:**
  - the old "Shares used … per share" + Basic / Diluted share layout, which fills Q3 17, Q4 17 and FY17 EPS.
    Q3 17 = $0.00 restated, which matches the release.
  - row-label notes
  - tokenizer-based formula shifting
- **New in the merge:**
  - **Row inserts update every tab.** Both drafts left the ANALYZED tab's `=MOD!F12` links pointing at the old
    rows, so it showed wrong numbers with no error. v2 also missed `MOD!` references on MOD itself.
  - *(removed 2026-11-06 with the ANALYZED tab)* **model-ratios's fingerprint is refreshed** when ANALYZED was untouched, so a later /model-ratios rerun
    doesn't stop with "edited". If the user did edit ANALYZED, the mismatch is left alone and model-ratios still
    asks them.
  - **Restatement-bridge tables are skipped.** These are tables with columns "As Previously Reported | Adjustment
    | As Adjusted". Both drafts read their columns as periods. That was the source of v1's 2021 failure (a 1.2
    add-back from the Q2 22 / Q3 22 decks) and of v2's 0.0 totals in the inventory.
  - **Shares, add-backs and reported EPS follow their column's GAAP basis.** If the same document's reconciliation
    for that column starts from a GAAP figure the model doesn't have, they are skipped too. This replaced v2's
    hand-written 2021 `exclude`.
  - **Year-to-date columns are never used for a quarter's shares, add-backs or EPS.** v2 could take a six-month
    add-back as a quarter's.
  - **Documents are classified by /collect-documents folder.** v2 read "Earnings Calls" as "earnings" and ranked every
    transcript as a press release.
  - **The verifier checks more:** other tabs, missing notes on typed and linked cells, and EPS to the cent. The old
    tolerance let a wrong 2021 add-back pass in Q2 21.
  - **/model-ratios skips the NON-GAAP and KEY OPERATING sections** (a change in its `roles.py`). Otherwise its
    income-statement row search ran into non-GAAP rows, and ANALYZED duplicated rows that already have their own
    analysis.
  - **The KPI scan + backfill** (kpi_scan → discovery agent → kpi_snippets → reader agents → kpi_check →
    kpi_build). The user chose "scan and fill all".

## Layout change (2026-11-06)

The user moved the DXCM example model to one MOD tab with the analysis nested in the statements, and asked that all skills
follow it. So:
- /model-ratios now writes into MOD (no ANALYZED tab). The fingerprint refresh in `xlmodel._shift_rows` existed
  only for that tab, so it was removed.
- KEY OPERATING METRICS goes above INCOME STATEMENT (the user's ALT DATA area). Models from before the change keep it
  before BALANCE SHEET, because their INCOME STATEMENT title shares the period-header row.
- The NON-GAAP METRICS header uses the user's lighter sub-section fill (theme 3, +25%), like the ROIC / leverage / FCF
  headers.
- Full chain on a fresh DXCM base model (base → analyze → non-GAAP): ng_verify 226 checks, all zeros; kpi_check
  231 values, 0 model problems. A /model-ratios `--replace` afterwards rebuilt MOD identically (0 cells
  differ), and its verify gave 12,678 checks, 0 failed.

## DXCM baseline (rerun after changing the scripts)

Inputs: a copy of the DXCM model (without the section), sources in the DXCM research folder,
`reference/dxcm_example/plan.json`, `kpi_plan.json` and `values/` (copy `values/` into the work folder and skip
the discovery and reader agents).

| Step | Expected |
|---|---|
| ng_extract | 874 candidates, 0 unresolved, 8 restatement bridges skipped |
| ng_build | 37 rows, 181 bridges, 4 log items |
| kpi_check | 231 values, 8 metrics, 0 rejected, 13 conflicts; `--built`: 0 model problems |
| ng_verify | 230 checks, 0 failed, 0 errors, 0 colour, 0 missing notes, 0 changed outside, 0 other tabs |

The section equals v2's reference plus the 2017 EPS cells, and the user's hand build except their Q4 15 / Q4 16 share cells.

**On the core model + ANALYZED tab** (model-historicals's `DXCM_model_skill_test.xlsx`, with /model-ratios run on it):
ng_verify 226 checks, 0 other tabs changed. /model-ratios rerun: no "edited" stop, 233 rows, 9,699 checks, 0 failed.

**KPI lessons from the DXCM run:**
- The reader took 2017 sensor revenue from the 2017 releases ("Sensor revenue"), but the 2018 releases redefined
  it as "Sensor & other revenue" and restated 2017. FY17 then summed to 513.6 vs the reported 515.6. `kpi_check
  --built` caught it. The fix: `"prefer_restated": [2017]` plus the restated quarters.
- The Q1 24 deck restated international organic revenue for 2021-23 (conflicts, original kept). It also gave
  FX-only history that older decks combined with acquired revenue.

## DXCM findings that will recur

- **Definitions drift, and companies restate the prior year.** In 2018 Dexcom began excluding non-cash
  convertible interest and restated 2017 ("As Adjusted"). In 2019 it began excluding business-transition costs
  and amortization, and restated 2018. Mixing original and restated quarters breaks the FY sum, so use
  `prefer_restated` for those metric-years.
- **New accounting standards restate GAAP too.** After ASU 2020-06 (2022), the 2021 comparatives were restated,
  but the model keeps 2021 as originally filed. The extractor skips any column whose GAAP start doesn't match the
  model.
- **Early years are patchy.** The 2015–16 releases only reconciled when there was an adjustment, and the Q4 15 /
  Q4 16 releases show full-year columns only. Those full years are typed.
- **Decks omit lines that are zero that quarter.** Releases rank first.
- **the user's hand-built model** has full-year share counts in the Q4 15 / Q4 16 cells. They should be cleared;
  the skill fills FY15 / FY16 EPS instead.
- **Stock split:** pre-split share counts are ×4 (`=94.1*4`), and pre-split EPS is checked ÷4.

## ABT (second company, 2026-11-17)

- **"Specified items" reconciliations** (`specified_candidates`, `spec_shares` in ng_extract.py): one table per period
  headed by a period token (3Q26, 12M24; 6M / 9M skipped), line items down the rows, As Reported | Specified Items |
  As Adjusted across, plus a captioned "Details of Specified Items" table split by category. Before this the
  extractor found 0 candidates for ABT. Tests: `tests/test_specified.py`.
  - Gross margin there is after intangible amortization; when GAAP margin + the printed amortization line equals the
    model's gross profit, the bridge starts there and drops the amortization category (not added back twice).
  - 2016-2020 tables start from earnings from continuing operations: the bridge starts at the model's net income and
    takes the model's discontinued-operations row out first (a link row in the plan, `sign: -1`).
  - Labels vary: "(Loss)", "(benefit)", "Net Earnings from Continuing Operations", "AsReported(GAAP)" run together.
- **Two-class EPS** (ng_build.py): optional EPS row `{"role": "item", "id": "partsec"}` = non-GAAP net income x the
  model's GAAP participating-securities share (formula, IFERROR - the Evaluator has no IF). It matched ABT's reported
  adjusted EPS in all 14 periods where the GAAP allocation is filled; the 12 left are years where it is 0.
- **Sell-side notes are their own document type** (`sellside`): "JPM earnings recap" matched "earnings" and was
  ranked as a company release in the KPI reading list.
- Result: ng_verify 156 checks, 12 failed (the two-class years above), all other counts 0; kpi_check 3,404 values,
  73 metrics, `--built` 0 model problems. DXCM: the new reader adds 0 candidates and 0 unresolved.
- KPI lessons: readers took pro forma figures (2016 St. Jude businesses, Exact Sciences' pre-close sales) as sales -
  tell readers "the company's own reported figures only" for dollars; comparable growth *rates* are fine with a note.
  A business moved between lines mid-year (ICM, Q2 19) breaks the FY sum: `prefer_restated` + the restated quarter.
- **Share label split over two rows** (2026-11-18): the Q4 20 - Q2 22 releases print "Average Number of Common Shares
  Outstanding" / "Plus Dilutive Common Stock Options 1,789" on two rows. `spec_shares` joins a label-only row to the
  next one. Missing it left Q4 20 and Q1 21 EPS blank (a year of /model-price-history's P/E chart); after: 159 checks,
  the same 12 failed.
- **ng_verify on a `--replace` rerun** reports thousands of cells "changed outside the sections" when the before copy
  already has KEY OPERATING METRICS (it aligns rows as if that section were new). A direct cell compare found 0
  changes outside NON-GAAP METRICS. Not fixed yet.

## 2026-11-28: MOD by name; Other Items note

- **Every script finds the MOD tab by name** (`xlmodel.mod_sheet`) and stops with a clear message if there is none.
  `analysis_rows.py`, `ng_build.py` and `ng_extract.py` used the first sheet; once /model-summary has put SUM first,
  a kpis rerun on a finished model would have read and inserted rows into SUM. The four scripts that fell back to the
  first sheet when MOD was missing now stop instead (a guess on the wrong tab is worse than a stop).
  `tests/test_mod_sheet.py` builds a SUM-first workbook and checks SUM is untouched.
- **SKILL.md** now says the book prefers each add-back on its own line and that grouping rare items in "(+/-) Other
  Items" is a house extension for readability. Splitting every recurring add-back out (the audit's G4.10) is deferred.

## Known limitations / next steps

- **A layout no reader knows is said, not passed over (2026-12-09, from the STE run).** `ng_extract.py` lists every
  release that prints a non-GAAP / adjusted figure in a table row but gave no candidate (`not_read` in
  candidates.json, a section in inventory.md, a `NOT READ` line). Before, such a run ended "candidates: 0", which
  reads as "the company publishes none". Known unread layouts on the day it was added: STE (metrics across the
  columns, a row of years beneath), GGG ("Net Earnings, as reported ... adjusted" rows) and about half of CE's releases.
- **Reconciliation blocks follow "GAAP X → adjustments → Non-GAAP X".** Non-GAAP opex by line, free cash flow
  and organic growth don't fit that pattern; the KPI step picks those up as company metrics instead.
- **Fiscal years come from file names**, as /collect-documents names them: year-first ("2026 Q3 ...") since 2026-11-06, quarter-first ("Q3 26 ...") in older folders. Both parse. The DXCM reference `values/` cite the year-first names.
- **Event decks** have no period in their file name, so they're used for KPI discovery and comparatives, not as
  a period's own document.
- **Bridges are written as explicit additions** (`=start+item+item`). Adding a row later means `--replace`.
- **Second company:** not yet tested on a company other than DXCM (see the build log in the spec for the MDT plan).

## 2026-11-28: SBC as a cost for valuation (B3, decision C9, R-110)
- **Why.** Whether "non-GAAP" adds SBC back differs by company and by metric. DXCM's non-GAAP net income bridge has
  no SBC item (its non-GAAP EPS already keeps SBC as a cost); its Adjusted EBITDA bridge adds SBC back. Software
  companies usually add it back in both. So nothing is assumed: `sbc_cost.py` reads the bridges ng_build wrote.
- **`sbc_cost.py`** (Step 2.3, after ng_build, before analysis_rows) writes, only where a bridge has an SBC item (a
  row labelled SBC / stock-based / share-based / equity-based compensation, `valbasis.SBC_ITEM`):
  "Adjusted EBITDA (SBC as a cost)" = Adjusted EBITDA - the SBC item(s), under Adjusted EBITDA and its analysis rows;
  "Non-GAAP EPS (SBC as a cost)" = (non-GAAP net income for diluted EPS - SBC x (1 - t)) / non-GAAP diluted shares,
  under Non-GAAP EPS, Diluted. t = the bridge's own non-GAAP rate when MOD has a non-GAAP pre-tax income and tax
  row, else the period's GAAP effective rate (sign read from the history: pre-tax + tax = net income means taxes are
  stored negative), held between 0% and 100% (a loss quarter's rate would otherwise go negative), 0 on an error.
  Every cell's note says which rate and its value. Forecast (E) columns carry the formula, guarded by IF(ISNUMBER())
  where the bridge is still empty, so they follow the forecast's SBC once /model-forecast fills the bridge (the
  forecast planner covers every NON-GAAP row and may write its own formula there; not checked here).
- An SBC line grouped into "(+/-) Other Items" is invisible to this: the plan must give SBC its own row (SKILL.md
  already says so). Rerun-safe: rows are rewritten in place; a row whose bridge no longer adds SBC back is removed.
- **`valbasis.py`** is the one helper that answers "which EPS / EBITDA does valuation price, and why" by label
  (canonical here; identical copies in model-price-history, -valuation, -multiples, -short, -earnings-before;
  `tests/test_sbc_cost.py` fails on drift). Order: the "(SBC as a cost)" row; else the non-GAAP row when its bridge
  has no SBC item; else GAAP. A model built before these rows whose bridge adds SBC back keeps the non-GAAP row with
  a warning (design point 3, "fallback to today's choice"); the pick order alone would have said GAAP.
- **ng_verify** runs `sbc_cost.check`: each row exists exactly when its bridge adds SBC back, and every actual value
  equals its definition recomputed from the parts. The Evaluator gained MAX / MIN / ABS for the tax-rate formula.
- Tests: `tests/test_sbc_cost.py` (DXCM-like: EPS unchanged, EBITDA lowered by SBC; software-like: EPS lowered by
  SBC x (1 - 20%) / shares; forecast columns; rerun; tax sign; verify; older-model fallback; copies identical).
- On a copy of the valuation test fixture (DXCM, 2026-11-28): one row, "Adjusted EBITDA (SBC as a cost)", in 68
  columns; no EPS row; check 45 values, 0 failed; fill convention clean.

## ng_verify on a rerun (2026-11-29)
- `compare_before` skips the NON-GAAP / KPI sections in the before copy too: it assumed the before copy had none, so a
  rerun (sections already there; SFM ran only sbc_cost.py) reported a byte-identical file as 20,791 cells changed and
  1,074 other-tab cells changed. Other tabs' array formulas compare by text.
- `section_cell_checks` holds colours and notes only to what this skill writes: reported columns, plus the
  "(SBC as a cost)" rows' formulas in every column. Other rows' estimate columns are /model-forecast's (its black
  links were 192 "colour exceptions" and 175 "missing notes" on SFM). Errors are still checked everywhere.

## prefer_restated and date-named documents (2026-11-30, found building model-resegment)
- `choose()` with `prefer_restated` picks the NEWEST document, ranked by the fiscal period in its name. A segment recast
  ("2026-07-15 X segment recast") and an investor event are named by date only, so they ranked below every dated
  document: in a conflict the quarter's own release (the old basis) beat the recast that restated it.
- Fix: `release_calendar` reads (publication date, fiscal period) from the release names ("2026 Q4 MDT release
  2026-06-03"); `newness` places a date-named document just after the newest release published on or before its
  date (after the whole year when that release is a Q4, so a July recast beats June's Q4 release and the FY 10-K).
  No dated releases: a recast counts as newest, anything else ranks last as before. Without `prefer_restated` nothing
  changed (the period's own document wins). Tests: `tests/test_choose.py`.


## 2026-12-06 - fixes from the NOW (ServiceNow) run
- ng_extract._scales: '(in thousands, except share and per share data)' = share counts printed in units (1e-6).
- ng_extract.scale_rows: a units line that is one of the table's own title rows ('| (in thousands, ...) |', NOW 2016-18)
  now sets that table's scale; before, only a units line outside the table did, so those tables stayed in thousands
  and were skipped as "GAAP start differs from the model".
- reported non-GAAP EPS: '... per share - basic' is skipped (NOW prints basic above diluted).
- non-GAAP diluted shares: 'Weighted-average shares used to compute net income per share - diluted' right under the
  non-GAAP EPS line counts (NOW from 2024 prints one count for GAAP and non-GAAP).
- metric_of: 'loss from operations' = 'income from operations' (NOW 2018: 'GAAP loss from operations' block).
- row-wise bridges in whole millions: a 1-3 unit gap between the lines and the printed total, or between the printed
  GAAP start and the model's (Q4 = FY - 9M), is rounding: it goes on a 'Rounding' line instead of rejecting the block.
- ng_verify EPS: when the share count is printed in whole millions, allow EPS x 0.5 / shares.
- Regression: ABT, MDT, SFM candidates identical before and after (848 / 988 / 750, 0 changed).

## VVV (2026-12-09, a /financial-model run)

Tests: `tests/test_valvoline.py`. Before: no adjusted EBITDA after fiscal 2022 and 4 periods of adjusted net income.
- clean(): lettered footnote marks ('(a)', '(b) (c)') are stripped like '(1)'. Labels in other companies' notes lose
  the letter; more tables pair a start with an end, so the 'did not add up' list can grow (CNXC) without any candidate
  changing.
- metric_of / from_continuing: a walk from 'income from continuing operations' (that label only: THC's 'Net loss from
  continuing operations, net of tax' is the shareholders' share after minorities and stays unread, as before) is a
  net-income walk; where the model's
  net income includes discontinued operations the bridge starts at the model's row and takes its
  discontinued-operations row out first (plan: a link row, `sign: -1`, as ABT).
- drop_subtotals: 'Total adjustments, after tax' = the pre-tax total + the tax line is a subtotal too.
- on_basis: a column whose net-income walk starts at the model's net income keeps its EPS and shares even when another
  walk in the document (a segment's operating income) does not match; never when a net-income walk itself is off (ESI decks).
- reported EPS: a row with two or more growth-percent cells (a highlights row) is skipped when the document also has a
  plain EPS row; one percent column is the row's own change and the row stays (USFD, SCL); a row whose outlook range is printed across cells ('$2.06 | — | $2.18') is skipped (the row only: RH
  prints the quarter's actual EPS in its outlook table); 'Continuing operations adjusted earnings per share' is the EPS row.
- Regression on every research ticker with a model (26, against snapshots of the models): no candidate lost, added or
  changed except footnote letters gone from labels (CRM, FMC, MDT, RH, SFM, SNDR); usable periods unchanged for every
  metric; the 'did not add up' list grows for CNXC (6 to 66: tables that now pair but do not foot) and shrinks by 2 for AVNT.
- ng_build: the default `style_from` names an R&D row; a company without one needs `style_from` in the plan (all five
  keys), and the EPS rows need the `sum` row even with nothing to add. Not fixed.
- kpi_check accepts only an em or en dash as a printed zero, not a plain hyphen (VVV Q1 17 release). Not fixed.
- Notes on link rows cite the linked row's number as it was when the section was built; a section inserted above later
  (KEY OPERATING METRICS) moves the row but not the number in the note. Not fixed.

## UHS (2026-12-09, a /financial-model run)

Tests: `tests/test_universal_health.py`. Before: 0 candidates from 46 releases ('NOT READ: 43 of 46').
- The layout: a 'Schedule of Non-GAAP Supplemental Information', one markdown table per period length (three, six /
  nine, twelve months), two columns each, holding a plain EBITDA walk from 'Net income attributable to <company>' and,
  below it in the same table, an adjusted net income walk in 'Amount | Per Diluted Share' columns whose header is split
  over two rows.
- blocks(): a plain 'Net income attributable to <holder>' row restarts a walk only when the next adjusted row is an
  EBITDA row and the holder is neither the minority nor 'common' (any wider and WEX, SCL, AVNT and THC gain junk walks
  from per-share and trend tables).
- main(): a two-column walk under a 'six months' / 'nine months' caption in its own table is year to date and skipped;
  'twelve months' in a Q4 document is the year. This also drops year-to-date tables that had been read as the quarter at
  SNDR (40 candidates) and PODD (8).
- interleaved reader (WEX's): the split 'Per' / 'Diluted Share' header; any 'attributable to <holder>' start and end;
  printed subtotals dropped; the GAAP diluted count from the EPS footnote stands in for an adjusted count.
- low_high_lines: the forecast table's 'Low | High' header is looked for in the first 8 rows (4 title rows sit above it).
- Left: the cash flow statement's 'Net income' still opens a walk that runs to the statistics table's 'Adjusted EBITDA'
  row (2 'did not add up' entries per release). A walk should not cross into another table; not fixed.
- sbc_cost matches 'stock compensation' in a plan row label: a tax-effect row named that way got an 'SBC as a cost' row.
  Name such rows otherwise. Not fixed.
- kpi_check has no way to accept a year the company prints that differs from its own four quarters (UHS patient days,
  3 to 19 in 1.4 million); they stay listed as model problems.

## JKHY (2026-12-09, a /financial-model run)

Tests: `tests/test_jack_henry.py`. Before: adjusted operating income for 6 periods of 41, 7 releases 'NOT READ'.
- metric_of: every leading basis word comes off ('Non-GAAP Adjusted Operating Income' is operating income), not just one.
- blocks(): a row tagged '(GAAP)' starts a walk when it is operating income too ('Operating income (GAAP)', fiscal 2022
  wording), not only net income.
- Side effects seen on the 37 research models: no candidate lost or changed anywhere. NOW gains 120 candidates under
  revenue keys its plan does not use (its constant-currency tables, 'GAAP subscription revenues ... Non-GAAP adjusted
  subscription revenues') and 70 'did not add up' entries; WEX gains 16 'did not add up' entries. JKHY's own per-segment
  tables ('Non-GAAP adjusted cost of revenue', 'segment income') now pair too: 92 'did not add up' entries, unused.
- Adjusted revenue has no GAAP row mapping here (`--gaap-rows` has no revenue), so it is tracked as an operating metric.
- kpi flows have no 'typed full year' option: a year the company prints that differs from its own quarters (JKHY segment
  revenue in fiscal 2021, after products moved between segments) stays the sum of the quarters and is listed as a
  model problem. Not fixed.
