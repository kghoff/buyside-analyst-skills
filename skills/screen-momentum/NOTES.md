# screen-momentum: why things are the way they are

Read this before changing the scripts. Spec: `docs/superpowers/specs/2026-11-30-screen-momentum-design.md` (local).

## Why mechanical
Code only, no agent, no doctrine reading: the screen measures and sorts; it does not pick stocks (Finding Ideas › The
Neighborhood Screen). The judgment is the user's (the yellow Notes) and the later skills'.

## Why the math is imported, not copied
`screen.py` imports model-momentum's `momentum.py`, `compute.py` and `group.py` (and loads its `build.py` by path as
`mm_build` for `all_codes`), as model-valuation runs model-dcf's code. One implementation: a group's quadrant on the
Screen is the one a stock's Momentum tab shows for that group. `test_screen_uses_model_momentums_math` fails if a copy
of any of them appears here.

model-momentum's folder goes at the **end** of `sys.path`: this skill has its own `layout.py`, `build.py`,
`verify.py`, `tabkit.py`, `xlsx.py` and `lo.py`, and those names must resolve to this skill's files.
`screen.all_codes` takes model-momentum's same-named helpers back out of `sys.modules` after loading its build
(`test_model_momentums_build_does_not_shadow_this_skills_modules`). Keep that discipline in any new script. The house
tab helpers (`xlsx.py`, `tabkit.py`, `lo.py`, `copyover.py`, `verify.py`) are copies, as usual.

## Why one workbook, updated in place
The screen is about the market, not a company, so it never goes into a company model: it has its own workbook,
`<research_dir>/_momentum.xlsx`. The Tracker's history (one quadrant and one forward P/E column per universe snapshot)
lives in that workbook, so the workbook is rebuilt in place rather than replaced: the build reads the existing
Notes and Tracker (`book.read_state`, columns found by header text), replaces only its four tabs by XML-part edits
(each put back at its old position), and checks every other part is byte-identical. Once it exists the workbook is
treated as the user's: shasum before the build and before copying over, the `~$` check, no backups, work files in
`<research_dir>/_model_work/screen-momentum/`. openpyxl only makes the first, empty workbook (README only), a new file
of our own.

## Why typed values, not formulas
The screen is a table of measures, not a model: every number is a blue typed value with the universe snapshot as its
source note (on Leaders & Laggards and the Tracker, with thousands of cells, the note sits on the column header). No
data block, no formulas, so verify checks that LibreOffice opens and recalculates the workbook with no error values
and that nothing else changed; it has no expected values to compare.

## The composite (a house extension)
Within each quadrant block the groups are sorted by a composite: the mean of the group's percentile ranks (0-100,
higher = stronger) on 12-1, 3-month and revision breadth, over the measures present. Each measure's own rank is shown
beside it. The book ranks on the three measures without saying how to combine them; equal weights are the simplest
reading. Ties share the better rank.

## House extensions (the user approved them; they are not the book's numbers)
- The composite (above).
- The 1% revision band, 3+ priced members to rank a group, equal-weighted baskets, the tape = the 3-month sign with
  the 12-1 as its label: model-momentum's, by import (its NOTES.md).
- Leaders and laggards ranked on 3-month relative return minus the group's (longs strongest first, shorts weakest).
- Survivorship: the universe is today's index members, so every group's past returns are flattered; said on each tab
  and in the note.

## The universe read
Every member is read with `--since` 400 days before the snapshot (model-momentum's `RANK_DAYS`): the 12-1 window plus
slack. A 10-year read of the S&P 1500 is about 100 MB of JSON. A snapshot of another universe (the older S&P 500
shape) is refreshed first, even when young. The refresh takes about 25 minutes, longer than a foreground shell call,
so SKILL.md runs it on its own in the background before the build.

## styles.xml grows a little each run
Each run renders the workbook's styles with the tabs' styles added (`book.styles` → `W`), like model-momentum's tab:
the shared `Styles` writer appends rather than reuses some entries, so `xl/styles.xml` grows by about 3 KB a run
(measured on the fixture: 6.0, 9.2, 12.5, 15.7 KB over four runs; about 40 KB a year monthly). Harmless; the part
count does not grow. Fix it in the shared helper, not here, if it ever matters.

## The monthly job
`scripts/monthly.sh`, run by model-momentum's launchd job: the refresh with `--scheduled`, then (only on exit 0)
`build.py --scheduled`, verify, copy over only when verify passed, the note. `--scheduled` with Excel open writes
nothing and exits 0 with `skipped`; a workbook saved during the run makes copyover refuse. The plist's PATH carries
python.org's framework `bin` and `/usr/local/bin`, before `/usr/bin` (whose python3 has no openpyxl).
