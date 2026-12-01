# market-momentum: why things are the way they are

2026-11-30: renamed from screen-momentum; workbook `_market.xlsx` shared with market-model; artifacts under `_market/`
(notes in `_market/notes/`, work files in `_market/work/market-momentum/`, the job's log `_market/refresh.log`).

Read this before changing the scripts. Spec: `docs/superpowers/specs/2026-11-30-screen-momentum-design.md` (local).

## Why mechanical
Code only, no agent, no doctrine reading: the screen measures and sorts; it does not pick stocks (Finding Ideas › The
Neighborhood Screen). The judgment is the user's (the yellow Notes) and the later skills'.

## Why the math is imported, not copied
`screen.py` imports model-momentum's `momentum.py`, `compute.py` and `group.py`, as model-valuation runs model-dcf's
code. It also loads two of its files by path under other names: `build.py` as `mm_build`, for `all_codes` only (one
GICS lookup, share classes folded), and `layout.py` as `mm_layout`, for `label_text` and `verdict_formulas` only (the Label cell's words and the
Quadrant / Label formulas); nothing else of either is used. One implementation: `test_screen_uses_model_momentums_math` fails if a copy of any of
the three modules appears here, and `test_measure_is_model_momentums` checks the screen's numbers against
model-momentum's functions called directly, to 1e-12.

The same math is not always the same answer. The screen measures each group with all its members; a stock's Momentum
tab measures the stock's group without the stock (plus extras, needing 3 besides the stock, stepping up a level when
thinner). In small groups, or where the stock dominates the group's earnings, the two quadrants can differ; SKILL.md
has the report say so.

model-momentum's folder goes at the **end** of `sys.path`: this skill has its own `layout.py`, `build.py`,
`verify.py`, `tabkit.py`, `xlsx.py` and `lo.py`, and those names must resolve to this skill's files.
`screen.all_codes` takes model-momentum's same-named helpers back out of `sys.modules` after loading its build
(`test_model_momentums_build_does_not_shadow_this_skills_modules`). Keep that discipline in any new script. The house
tab helpers (`xlsx.py`, `tabkit.py`, `lo.py`, `copyover.py`, `verify.py`) are copies, as usual.

## Why one workbook, updated in place
The screen is about the market, not a company, so it never goes into a company model: it has its own workbook,
`<research_dir>/_market.xlsx` (shared with market-model since 2026-11-30: each skill rebuilds only its own tabs). The Tracker's history (one quadrant and one forward P/E column per universe snapshot)
lives in that workbook, so the workbook is rebuilt in place rather than replaced: the build reads the existing
Notes and Tracker (`book.read_state`, columns found by header text), replaces only its four tabs by XML-part edits
(each put back at its old position), and checks every other part is byte-identical. Once it exists the workbook is
treated as the user's: shasum before the build and before copying over, the `~$` check, no backups, work files in
`<research_dir>/_market/work/market-momentum/`. openpyxl only makes the first, empty workbook (README only), a new file
of our own.

Our tabs are found by name. Type only in the yellow Notes cells: the four tabs are rebuilt every run (rows, columns
or text added there are dropped). A tab the user renamed or deleted cannot be read, so a new one is built and the
build warns, naming what is lost (Screen / Industry Groups: the Notes of the groups listed there; Tracker: the
history, with it the turned flags, and the Notes of the groups no longer listed; Leaders & Laggards: nothing). A
renamed one stays in the workbook as the user's; renaming it back (the new one deleted first) and rerunning recovers it.

## Typed measures; formula ranks, composite and verdict
The measures are blue typed values with the universe snapshot as their source note (on Leaders & Laggards and the
Tracker, with thousands of cells, the source sits in the column header's note). What is worked out from them on
Screen and Industry Groups is a black formula of the row's own cells, so the user can trace it in Excel:
- **pct 12-1 / pct 3m / pct breadth** (columns U:W): `IFERROR(PERCENTRANK.INC(<the measure's column over every ranked
  row>, <this row's measure>, 10), "n/a")`;
- **rank** (F, H, J): `IFERROR(RANK.EQ(<this row's measure>, <the same range>, 0), "n/a")`: 1 = strongest, ties share
  the better rank;
- **Composite** (O): `IFERROR(AVERAGE(U:W of the row) * 100, "n/a")`: AVERAGE skips an n/a, so a missing measure drops
  out, as Python's "mean over the measures present";
- **Quadrant / Label** (P, Q): model-momentum's `layout.verdict_formulas` (loaded by path as `mm_layout`, never
  copied) on the row's 3-month (G), 12-1 (E), Up (X), Down (Y) and group NTM change (L), with its n/a guards; its
  Label formula reads the quadrant from B6 (the Momentum tab's cell), swapped for the row's P cell. So a group's
  quadrant reads the same way here and on a stock's Momentum tab.

The ranges run from the first to the last ranked row (all five quadrant blocks; the block title rows are blank in
those columns, which PERCENTRANK.INC and RANK.EQ skip); thin groups sit below the range and hold no measures. Python
still sorts the blocks (`screen.composite`, `momentum.quadrant`) and works out the same values: `build.py` writes them
to `W/layout.json` and `verify.py` checks every formula cell recalculates to them in LibreOffice (relative 1e-6; text
exactly). The helper columns are **visible**, narrow and labelled at the right of Notes (with Up and Down as numbers,
since the Up / Down / Unch cell is text), so tracing needs no unhiding.

PERCENTRANK.INC(range, x, significance) for an x in the range = the count of values strictly below x / (count - 1)
(ties take the lower position; one value alone is 1). Excel cuts the answer to `significance` decimals (its
documentation: 6/9 = 0.666 at the default 3); LibreOffice rounds (0.667). At the default 3 the two disagree by up to
0.001, which verify would flag, so the formula passes **10**: the two then differ by at most 1e-10. Python
(`screen.percentrank_inc`) follows Excel, the user's application: it truncates at 10 decimals with integer
arithmetic, so 7/10 is exactly 0.7.

## Header notes
Every column header on the four tabs, and each block title (CONFIRMED ... TOO THIN, LONGS / SHORTS), has a hover note:
what it is, how it is computed, where it comes from, how to read it, the rule id where one applies. The texts live in
one place, `layout.HEADER_NOTES` (`{level}`, `{measure}`, `{date}`, `{src}` filled per tab), so they are reviewable
and tested (`test_every_header_has_a_note_that_says_what_it_means`). They are explanation notes on black text cells,
not typed-number source notes: nothing checks a header as a typed value (verify compares formula cells only). A
long note's box is sized to its text (`xlsx.note_box`, a change to this skill's copy of the helper), or Excel would
clip it at the old fixed five rows.

## The composite (a house extension)
Within each quadrant block the groups are sorted by a composite: the mean of the group's percentile ranks (0 to 1,
higher = stronger; PERCENTRANK.INC, above) on 12-1, 3-month and revision breadth, over the measures present, x 100.
Each measure's own rank is shown beside it. The book ranks on the three measures without saying how to combine them;
equal weights are the simplest reading. Ties share the better rank.
With the move to Excel formulas (2026-11-30) the composite's tie rule changed from the average position to
PERCENTRANK.INC's lower position, and a lone value now scores 1 (composite 100), not 50: tied breadth values pull a
composite down slightly, which can reorder groups within a block.

## House extensions (the user approved them; they are not the book's numbers)
- The composite (above).
- Revision breadth over the names with a usable revision (up / up + down + unchanged), not over every constituent
  as the book's formula reads: a member with no usable estimate is left out of the denominator.
- The 1% revision band, 3+ priced members to rank a group, equal-weighted baskets, the tape = the 3-month sign with
  the 12-1 as its label: model-momentum's, by import (its NOTES.md).
- Leaders and laggards ranked on 3-month relative return minus the group's (longs strongest first, shorts weakest),
  per sub-industry only: the ranking unit (R-050); industry-group blocks would list every member a second time.
- The Last quadrant column (and a turned group's `from`) is the newest earlier snapshot where the group had one of
  the four; thin, unknown and absent snapshots are skipped, so the cell carries that snapshot's date,
  e.g. "confirmed (2026-09-01)", rather than reading as last month's.
- Survivorship: the universe is today's index members, so every group's past returns are flattered; said on each tab
  and in the note.

## The universe read
Every member is read with `--since` 400 days before the snapshot (model-momentum's `RANK_DAYS`): the 12-1 window plus
slack. A 10-year read of the S&P 1500 is about 100 MB of JSON; `test_13_month_read_gives_the_full_reads_measures`
proves the short read moves no measure. The build stops when the read's `as_of` differs from the status's (the
snapshot changed during the run; rerun), as model-momentum's gather does. A snapshot of another universe (the older S&P 500
shape) is refreshed first, even when young (with a 1-hour timeout, as model-momentum's). The refresh takes about 25 minutes, longer than a foreground shell call,
so SKILL.md runs it on its own in the background before the build.

## styles.xml grows a little each run
Each run renders the workbook's styles with the tabs' styles added (`book.styles` → `W`), like model-momentum's tab:
the shared `Styles` writer appends rather than reuses some entries, so `xl/styles.xml` grows by about 3 KB a run
(measured on the fixture: 6.0, 9.2, 12.5, 15.7 KB over four runs; about 40 KB a year monthly). Harmless; the part
count does not grow. Fix it in the shared helper, not here, if it ever matters.

## The monthly job
`scripts/monthly.sh`, run by model-momentum's scheduled job (launchd on macOS, Task Scheduler on Windows): the refresh with `--scheduled` (a failure stops
everything), then two halves, each `build.py --scheduled`, verify, copy over only when verify passed: market-momentum's,
then market-model's (whose copy-over also publishes `_market/market_now.json`), then one note. Each half stands
alone: a failed half is named in the note ("Problems this month") and the other still lands, and the exit code is the
first failing step's. The note gets `--market` only when market-model's half landed and `--no-screen` when the
screen's did not (last month's `screen.json` is still in the work folder and is not this month's). `--scheduled` with
Excel open writes nothing and exits 0 with `skipped`: a skipped half is said in the note, not a failure; both skipped
means no note. A workbook saved during the run makes copyover refuse. The plist's PATH carries
python.org's framework `bin` and `/usr/local/bin` first, before node's folder (Homebrew's, which may hold a python3
without openpyxl) and `/usr/bin` (whose python3 has no openpyxl); the schedule test checks the first python3 on that
PATH is today's.
