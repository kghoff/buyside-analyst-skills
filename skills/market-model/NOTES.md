# market-model: why things are the way they are

Read this before changing a script. Spec: `docs/superpowers/specs/2026-11-30-market-model-design.md` (local only).

## The shape
- Three tabs in the shared `<research_dir>/_market.xlsx` (market-momentum owns the other four). Each skill rewrites
  only its own tabs, as raw XML parts in a copy (`book.write`), and every other part must come out byte-identical
  (checked in `book.write` and again in `verify`). The workbook is never saved through openpyxl; `book.create` makes a
  new README-only file with openpyxl only when none exists.
- Code types only inputs (blue, each with a source note); everything derived is a live formula whose value Python
  also works out (`dcfmath`, `decomp`, the layout modules), written to `W/layout.json`. `verify` recalculates in
  LibreOffice and compares every formula and link with an expected value, on the tabs written this run only. Cells
  formatted as dates carry no expected value (openpyxl reads them back as datetimes).
- `W/layout.json` "tabs" is what verify checks: on a rerun Market DCF is not written, so it is not compared. Its
  numbers are the user's, and comparing them with the defaults would fail every rerun after they typed.

## The course DCF and the Q7 calibration
- `dcfmath` is the course workbook's MARKET DCF in Python: revenue grows from year 2; the margin adds its bps from
  year 2 to 29 and holds in year 30 (the course sheet's AF24 = 0); invested capital starts at year-1 NOPAT ÷ ROIC and
  grows with operating profit; capex is a share (75%) of next year's change in invested capital (year 30 repeats 29);
  FCF = NOPAT + capex; TV = multiple × year-30 FCF; net debt is 35% of EV at 5.5%; P/E = price ÷ year-1 EPS. The
  course defaults give 17.05x at 8% (`test_course_defaults_at_8pct`).
- The implied WACC reads off a fixed median company (U10): the book's median S&P company (4.5% growth, 15% margin
  + 5 bps, 25% tax, 15% ROIC, 10x terminal) on those mechanics. It reads 14.9x at an 8% WACC, where the book's own
  run gave about 16.5x; so a 16.5x market reads about 7.5% here (not the book's 8%). Decided 2026-11-30 (Q7): the
  inputs are kept as the book gives them, nothing is tuned, and the Market tab says so in its calibration note.
  Every year is read on the same company, so the history's swings are unaffected; the level is offset.
- The WACC grid runs 4% to 14% by 0.25%. The implied WACC interpolates between the bracketing rows with
  `MATCH(x, P/E, -1)`, which needs the P/E positive and strictly falling (`test_grid_spans_4_to_14_pct_and_falls`).
  Yellow inputs that break that stop the build naming them (`layout_market.lay`), and a live "Grid check" cell says
  CHECK in Excel when the user changes them without a rerun. Outside the grid: the edge value, flagged.

## The bottom-up S&P 500 (marketmath)
- A member's NTM EPS blends FY1 and FY2 by the months left in FY1. The index's earnings are Σ EPS × shares over the
  members that have it, its P/E Σ cap ÷ Σ earnings over the same members, and index points = the ^GSPC level ÷ that
  P/E (how an index aggregate EPS is quoted). Negative EPS is kept, as an index aggregate does.
- A member's cap is its own price × its own shares, never Yahoo's `market_cap`: that field is the whole company on
  every share class while shares are per class, so GOOG / GOOGL would count the company's cap twice against earnings
  counted once.
- EPS in another currency is left out of the sums (it would add earnings in the wrong unit) and listed in `left_out`.
  Coverage counts only dollar caps in its denominator (a foreign cap would add a foreign amount to dollars).
- Dividend yield is cap-weighted over the members with a known yield: a 0 is a non-payer and stays a 0; null
  (unknown, or a snapshot before the field existed) is left out of the weights, and none known reads n/a.
- Revisions: the index NTM change over 30 / 90 days uses the same construction on `d30` / `d90` over the names with
  both; breadth = (names up − names down) ÷ names counted, on FY1's 30-day up / down counts.

## History, the splice and the basis labels
- 1991-2025 year-ends come from the user's FE file at seed time (FactSet from 1999, I/B/E/S-linked before; FE's
  column E as used, its methodology text in each note). The 10-year yields are ^TNX year-end closes, fetched once and
  typed. From 2026-11 our own bottom-up series: one monthly row per universe snapshot on the Market tab (a rerun on
  the same snapshot replaces its row; an older snapshot stops before anything is fetched), a YTD row on Earnings vs
  Multiple, and each finished calendar year added in January from December's last ^GSPC close and the snapshot
  nearest Dec 31 within 45 days either side (none that near: the build stops; add it by hand or refresh).
- Every history row carries its basis ("FE: FactSet", "FE: I/B/E/S-linked", "own, bottom-up (Yahoo)"). The splice
  block puts FE's last FactSet point (2026-11-17) beside our first row with the gap in NTM EPS: two constructions,
  said, not blended.
- The build checks every year-end row has its price, NTM EPS, trailing EPS and 10-year yield before any tab is laid
  out, and stops naming the year, the field and where it came from (the seed file, or the Earnings vs Multiple tab).

## FE's data never in the repo
FE's numbers are FactSet- and I/B/E/S-derived: they go from the user's FE file into the user's workbook at seed time
and nowhere else. No seed JSON in git, no FE numbers in tests or fixtures (the build tests use synthetic rows).
`test_decomp.py::test_reproduces_fe` checks our formulas reproduce FE's published figures only when `FE_WORKBOOK`
points at the user's file; otherwise it is skipped. The file's path is passed on the command line, never written in
code or docs.

## What a rerun keeps
- Market: the yellow inputs (bands and the median company), read by label within the INPUTS block (`state.read`);
  the monthly rows (basis "own ..."); FE's splice point. Rebuilt every run around them.
- Earnings vs Multiple: the typed year rows (with their notes), the small-move threshold and the three periods.
- Market DCF: the sandbox is written once (first run) and never again unless `--reset-dcf`, which restores the course
  defaults. Its row 15 links `'Market'!$B$9` (today's market NTM P/E): that NOW row is pinned
  (`test_ntm_pe_row_is_pinned`), because the sandbox is not rewritten when the Market tab's layout changes. Moving
  the NTM P/E row on the Market tab would leave every existing sandbox pointing at the wrong cell.

## Charts
12 in all: Market 1-7, Earnings vs Multiple 8-10, Market DCF 11-12 (10 on a rerun that keeps the sandbox). `verify` fails on a chart whose values range holds
no number after the recalculation. Chart 7 (revisions) has one monthly row at first: with one row it uses a category
axis (a date axis draws an empty plot); LibreOffice's recalculated copy may flip an axis flag, so only verify's data
check matters there. The PNG of the Market tab is picked from the whole workbook's PDF by tab position (a copy
without the other tabs would turn Market's links into #REF!, and LibreOffice prints hidden tabs too).

## Earnings vs Multiple: the user's formatting
- 2026-11-30: the user's hand formatting of the tab is now the code's, reproduced on every build (`layout_decomp`,
  pinned in `test_layout_decomp`): the SUMMARY split under "Cumulative, point-to-point" (rows 20-23, the log changes
  shown as whole %) and "Year-by-Year" (25-30); bottom borders on rows 7 and 13; ANNUAL DECOMPOSITION from row 33
  (heads 34, centred, 64 pt; base year 35); a dotted line over the YTD row; the attribution shares (G:I) grey; the
  user's column widths, zoom 125 and no frozen panes; the three charts where the user put them. The rolling 10-year
  multiple share chart was removed at the user's request (its column U stays). Excel's re-save names our fonts Aptos
  Narrow and offsets the chart corners a little inside their cells; both are left as the code writes them.

## House extensions (approved by the user 2026-11-30; labelled on the tab)
- ERP band edges: fear above 6%, euphoria below 3% (house lines from the book's anchors: 26x peaks ≈ 2% ERP, the
  2008-09 9x trough ≈ 11%). The P/E bands (14x / 22x) are the book's normal range (R-192).
- The combined regime: both reads agree → that regime; otherwise "mixed: P/E says X, ERP says Y".
- The bottom-up NTM EPS construction and its splice with FE's FactSet series.
No conflict with the book: R-192's fixed house inputs stay; the reading feeds only the valuation agent's context
(model-valuation's "The market today", missing or over 45 days old said, never silent).

## The monthly job
market-momentum's `monthly.sh` runs this skill's build (`--scheduled`), verify and copy-over (which also publishes
`_market/market_now.json`) after the momentum half; each half stands alone. The note's market section is written by
market-momentum's `note.py` from `W/market.json`.
