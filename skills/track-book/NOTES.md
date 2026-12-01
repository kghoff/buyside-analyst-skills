# track-book: why things are the way they are

Read this before changing a script. Spec: `docs/superpowers/specs/2026-12-01-track-book-design.md` (BK-1..BK-7, local
only). Plan: `docs/superpowers/plans/2026-12-01-track-book.md` (local only).

## The shape
- One workbook, `<research_dir>/_book.xlsx`, seven tabs (Book, Pipeline, Coverage, Exposure, Wedge, Calendar, History)
  plus a README. Code gathers each pitched name, fetches today's last price through `lib/marketdata`, and writes the
  tabs as raw XML parts in a copy (`book.write`, market-model's pattern). Every other part must come out
  byte-identical; the workbook is never saved through openpyxl (`book.create` uses it only to make a README-only
  file when none exists).
- Numbers the models fixed are typed values (blue) with a source note. Today's price drives the formulas.
- `bookmath.py` is the single source of the expected values: `layout.py` writes each formula and passes the same
  inputs to `bookmath`; `verify.py` recalculates in LibreOffice and compares (relative 1e-6). If a formula and
  `bookmath` disagree, one of them is wrong; never loosen the check.
- Name inclusion is by thesis version (a completed pitch). A brain with no version is `left_out_no_pitch`.
- trade.py writes one fill through `lib/brain/pages.py` (N8's checks stand: more than held, long and short overlap).
  No brain: a skeleton (`pages.ensure`), no backfill. Netting to zero is reported; the skill asks before `closed`.

## Copied helpers (keep in sync)
`xlsx.py`, `tabkit.py`, `kit.py`, `lo.py`, `book.py`, `verify.py`, `copyover.py` are copies from market-model /
model-multiples / model-earnings-before (each file's header line names its source and its changes). Not copied:
`lib/settings`, `lib/marketdata`, `lib/brain`.

## Plan decisions
- P-1 Opening a position sets the status by the fill's side without a question (N8's `add_trade` does it and returns a
  note). Reason: the side is the user's own instruction. Netting to zero still asks before `closed`.
- P-2 P/E is on the Street's FY1 and FY2 EPS (newest monitor row); FCF yield is on ours (SUM's NTM FCF after SBC per
  share). Reason: SUM's estimates grid moves with the model's year headers; our-vs-Street lives on SUM already.
- P-3 Quadrant, next earnings and Street EPS come from the newest monitor row only (newest by `as_of`). No row: blank
  with "run /track-monitor". Reason: every pitched name is monitored; a fallback reader per tab is code for a case that
  should not last.
- P-4 Live reward and risk prices are the primary multiple's (SUM's 12-month target and risk price); Valuation's
  blended R/R is copied beside them as of its date. Reason: a blend of several multiples cannot be re-priced from one pair.
- P-5 Shorts: reward price and Expected IRR from Short Check; risk price = Short Check's price x (1 + the largest risk
  case); risk budget 0.5% (R-321) not 2%; no ladder rung. Reason: Short Check is the short's home tab.
- P-6 Watch names go on Pipeline with the long formulas. Reason: a watch has been a prospective long every time so
  far. A watch on a short will read wrong.
- P-7 A departed name's conviction and notes go to `<research_dir>/_book/archive.json`. Reason: the house XML writer
  has no hidden-range support; a JSON file is readable. The build only writes `W/archive_pending.json`; `copyover.py
  --archive --to` applies it after the workbook copy succeeds, so a refused copy-over leaves no archive entry for cells
  still in the workbook. An archived name is never re-dated. A name that returns with no cells of its own gets the
  archived ones back (report `restored`) and leaves the archive at the copy-over, so leaving again archives its newer
  cells. A corrupt `archive.json` stops the build, like `models.json`.
- P-8 Model path: `<research_dir>/_book/models.json` (the user's, ticker in any case) wins; else
  `model-ratios/scripts/locate_model.py`. Every path used is in the report. A broken models.json stops the run with
  the file named; a path in it that does not exist is a problem line ("models.json path does not exist: ..."), never
  opened in LibreOffice and never replaced by the locator's pick. Reason: see the open finding below.
- P-9 Catalysts come from the newest thesis version's `### Catalysts` lines plus the monitor row's next earnings date.
  `catalysts.md` is not read: its entries are dated by publication, not by the event.
- P-10 The stale flag's age half is fixed at build time (a literal in the formula); the price half is live. Reason:
  `TODAY()` would make verify's expected values depend on the day the file is opened.
- P-11 Stale is measured from the call, not SUM: today's price moved more than 10% from the newest thesis version's
  `Price:` line (rounded to 6 places, so exactly 10% is not stale), or that version is over 90 days old. Column AJ is
  "Price at the call"; AK "Valuation date" is SUM's price date, informational. Reason: SUM's price links to the DCF
  tab's live price, so rerunning /model-dcf made the flag look fresh while the targets were old.
- P-12 Average cost is the running average-cost basis of the shares still held (an opening fill re-weights it; a sell
  or cover leaves it), computed in `gather.py` from `pages.round_trips`. Short 100 @ 30, cover 40 @ 25, short 40 @ 20
  gives 26.00; long 100 @ 50, sell 50 @ 60, buy 50 @ 40 gives 45.00. Reason: `trip_summary` averages fills no longer
  held (27.14 in the short example).
- P-13 Recorded, not built: the ladder rung has no "add" (thesis versions carry no add level); annual volatility,
  shares and net debt from the spec's sources table are not read. Nothing in the workbook uses them.

## Deviations the builders made (from the commits and docstrings)
- Prices are the last price: during market hours Yahoo's last bar is intraday, so the note says "Last price on
  <date>". `POLICY.prices` retries a dead ticker once instead of three waits (about a minute) per name.
- One bad name never stops the refresh: an unreadable trade log, levels line, monitor number, GICS call or locator run
  blanks that name's cells with a problem line. One `gics-cli` call serves every name. No LibreOffice stops once,
  before gathering. Problem lines also cover a missing Call line, an unset status and a SUM without its price date.
- `fetch_prices.mjs` is allowed to load `yahoo-finance2` (only to build the `lib/marketdata` client).
- A long whose risk price is above today's price has no R/R and no size. A test checks that every label read from SUM
  and Short Check exists verbatim in the tab that writes it.
- verify: only the tabs written this run are checked; the PNG is of the Book tab; the chart check stays and passes
  with no charts. copyover has no publish step.
- Exactly 10% is not stale (rounded in Python and in the formula).

## Review fixes (2026-12-01)
- keep.py finds each tab's header row by text in the first 15 rows (`Ticker`; History `Date` and `Ticker`) and
  matches columns by header text, so a row or column the user inserts is fine. Rows with an empty Ticker (or Date) are
  skipped. One of our tabs with content but no header row stops the build before any work: rebuilding over it would
  drop the user's cells without a word. A tab not ours whose header row holds every Book header is reported
  (`renamed_tabs`): its cells are not carried.
- The user's values are kept as typed: 0 is a value; a formula (`=...`) is written back as a formula and the
  Conviction size it drives has no expected value (Python cannot know what the formula returns; verify skips it).
- History is sorted by (date, ticker); a date the user typed as a real date reads back as ISO text.
- A status outside long / short / watch / closed is a problem line and the row goes on Pipeline (never matched
  case-blind). A watch whose newest call is Short is a problem line (P-6).
- A name gather.name cannot handle (any unexpected exception) is a skeleton row (ticker only, version fields None)
  with "could not gather (<type>: <e>)"; every tab writer handles it.
- A last price more than 3 calendar days old is in `stale_prices` and a problem line.
- Calendar lists Book and Pipeline names only (not closed ones).
- The 3-year IRR hurdle colours (20% green, under 15% red) are for long and watch rows only: a short's IRR is the
  stock's own. Formulas and conditional-format ranges take column letters from `layout.C`.
- Exposure's COUNTIFS matches the industry group as well as the sub-industry: two "unclassified" sub-industries in
  different groups are two rows, each counted once.
- `lib/brain` is appended to `sys.path` (repo rule: a skill's own modules always win).

## Cost
Each pitched name costs one LibreOffice recalculation of its model (about a minute). Fine at a handful; revisit near
30 names (cache the SUM and Short Check values per model hash, or read the saved cached values when they are fresh).

## Open items for the user
- Locator (P-8): on 2026-12-01 `locate_model.py DXCM` picked an example model inside a Desktop worktree (the most
  recently saved `dxcm_model*.xlsx`), not the user's model. Put the user's path in `_book/models.json`. A locator fix
  is a separate item.
- write-pitch sizes with `full_size = 0.02 / vol`; the book (R-293) sizes as 2% over the risk case. track-book follows
  R-293. The conflict is on the user's cleanup list; the two are not blended.
- Not built: anything that needs a capital base (weights, capital at risk, exposure caps by group R-057, position
  against daily volume R-297, the take-cover trigger R-298).
