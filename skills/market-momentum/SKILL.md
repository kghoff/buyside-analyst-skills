---
name: market-momentum
description: The monthly neighborhood screen - every GICS sub-industry and industry group in the S&P 1500 ranked on the book's three measures (12-1 and 3-month return relative to the S&P 500, revision breadth with the group's NTM earnings change), grouped by quadrant (confirmed / early / peak on peak / off menu) and sorted by a composite within each block; leaders and laggards per sub-industry (members of the long groups strongest first, of the short groups weakest first, with NTM revision, forward P/E vs the group median and index); a tracker of each group's quadrant and median forward P/E per universe snapshot. Writes its four tabs into the market workbook <research_dir>/_market.xlsx (shared with market-model; each skill rebuilds only its own tabs), updated in place (the four tabs replaced, the user's Notes and own tabs kept), never a company model, plus the monthly market note, "<date> market pulse" (Markdown + PDF, in <research_dir>/_market/notes/). Uses model-momentum's math by import (the same math; the screen measures each group with all its members, a stock's Momentum tab its group without the stock, so in small groups the two quadrants can differ). Code only, no agent. Runs monthly from the scheduled job after the universe snapshot; run it by hand any time. Use when the user runs /market-momentum or asks for the momentum screen, the neighborhood screen, which groups are in favor, or group leaders and laggards.
---

# /market-momentum

```bash
SK="<this skill's base directory>/scripts"      # the base directory is shown when the skill loads
REPO="$(cd "<this skill's base directory>" && pwd -P)/../.."   # a symlinked install still finds lib/
RD=$(python3 "$REPO/lib/settings.py" research_dir)
P="$RD/_market.xlsx"
W="$RD/_market/work/market-momentum"
```

Ranks the market's neighborhoods (book: Finding Ideas › The Neighborhood Screen; R-050 to R-052). The screen does not
pick stocks: it says where to run the stock screens (the top neighborhoods for longs, the bottom for shorts). Code only,
no agent. No ticker.

Hover any column header (or block title) for what it means, how it is computed and where it comes from. On Screen and
Industry Groups the percentile ranks (pct columns at the right), ranks, composite, quadrant and label are formulas of
the row, so they can be traced in Excel.

The workbook is yours once it exists: type only in the yellow Notes cells; the four tabs (Screen, Industry Groups,
Leaders & Laggards, Tracker) are rebuilt every run (rows, columns or text you add there are dropped); put your own work
in your own tabs, which the screen never touches.

## Requirements
Node.js and model-momentum's `npm install` (the universe refresh runs from its folder); LibreOffice for verify.

## Step 1: The universe snapshot (before the build)
`node "$REPO/lib/marketdata/universe-cli.mjs" status`. If it fails, says `"stale": true`, or its `universe` is not
`"S&P 1500"`: tell the user the refresh takes about 25 minutes, then run
`node "$REPO/skills/model-momentum/scripts/refresh_universe.mjs"` **on its own, in the background**
(run_in_background: it is longer than a foreground call allows), wait for it to finish, and say what it answered
(`refreshed`, or why not). Only then go on.

## Step 2: Check the workbook
1. If `~$_market.xlsx` exists in `$RD`, ask the user to close Excel and wait.
2. If `$P` exists: `SHA=$(shasum -a 256 "$P" | cut -d' ' -f1)`. Never write to `$P` before Step 5; keep no backup
   copies. If it does not exist, the build creates it (a README tab only) and its `sha` is of that new file.

## Step 3: Build
`python3 "$SK/build.py" --work "$W" --out "$W/out.xlsx"`. It prints the report as JSON (also in `$W/screen.json`).
If it stops, tell the user exactly what it says and stop (a snapshot that changed during the run: rerun from Step 1). When `$P` existed, its `sha` must equal `$SHA`; if not, the
workbook was saved in between: rerun from Step 2. Otherwise set `SHA` to the report's `sha`.

## Step 4: Verify
`python3 "$SK/verify.py" --workbook "$P" --out "$W/out.xlsx" --work "$W"`. It must exit 0: the workbook opens and
recalculates in LibreOffice, every formula cell (`checked`) equals Python's value (`failed` empty), no error values on
the four tabs, every other part byte-identical. Look at the PNG it
names (the Screen tab); if `png` says "not rendered", tell the user why. Never copy a failing build over the workbook.

## Step 5: Copy over
`python3 "$SK/copyover.py" --workbook "$P" --built "$W/out.xlsx" --sha "$SHA"`. It refuses if Excel has the workbook
open or it changed since Step 2.

## Step 6: The note
`python3 "$SK/note.py" --work "$W" --out-dir "$RD/_market/notes"`: `<date> market pulse.md` + PDF, contents after the
cover; the screen's sections sit under "The momentum screen". If the PDF cannot be made (`pdf_skipped`), the Markdown stands: say why.

## Step 7: Report (plain English)
- What was written: the `workbook` (`created` on the first run), `out` (the verified build) and its `sha`; the
  `run_date`; the note.
- The picture: `groups` (ranked and thin per level), the `top` five of each quadrant block at both levels, and the
  groups that `turned` (each `from` / `to` quadrant, `from` being the newest earlier snapshot in the Tracker where the
  group had one of the four, dated by `from_date`: thin or unknown snapshots in between are skipped; a re-underwrite
  prompt for any position in them). The Screen's Last quadrant column shows the same, with its snapshot's date.
- Judgment calls to name every time:
  - the snapshot (`snapshot`: `as_of`, `universe`, `stale`, `stale_reason`, `refreshed`): say `stale_reason` whenever
    it is set, and that a refresh ran but did not replace it when `refreshed` is false after one; and its
    `survivorship` note: today's members only, so the history flatters every group;
  - groups too thin to rank (under 3 priced members: listed at the bottom, unranked);
  - `folds`: share classes of one company counted once (say each one);
  - `left_out`: members not classified by GICS (`not_classified`), without prices (`no_prices`: out of the returns,
    kept in the revisions) or without usable estimates (`no_estimates`: out of the revisions);
  - `notes_kept`: the groups whose yellow Notes were carried over (a group that left the list keeps its note on the
    Tracker); `tracker_columns`: the snapshots the Tracker now holds (a rerun on the same snapshot replaces its column);
  - every line in `warnings` (the note has them in their own section), among them any of the four tabs found
    renamed or deleted: a new one is built, and what was read from it (the Notes on Screen / Industry Groups, the
    Tracker's history and with it the turned flags) is lost unless the user renames it back and reruns;
  - the screen's quadrant vs a stock's Momentum tab: the same math (model-momentum's, imported), but the screen
    measures each group with all its members, while the Momentum tab measures the stock's group without the stock
    (plus extras, needing 3 besides the stock, stepping up a level when thinner); in small groups, or where the stock
    dominates the group's earnings, the two quadrants can differ: say so whenever the user compares them;
  - the house extensions (NOTES.md; the user approved them, they are not the book's numbers): the composite, the 1%
    revision band, 3+ priced members, equal-weighted baskets, the quadrant mapping, leaders (per sub-industry, the
    ranking unit) ranked on 3-month vs the group.
- The build report's keys: `workbook`, `out`, `created`, `sha`, `snapshot`, `groups`, `turned`, `top`, `folds`,
  `left_out`, `notes_kept`, `tracker_columns`, `warnings`, `run_date`. With `--scheduled` (the monthly job) and Excel
  open it prints only `skipped` (why) and `workbook`, writes nothing and exits 0.
- A reminder to open the workbook in Excel.

## The monthly job
model-momentum's `schedule.mjs install` (from the main checkout, never a worktree) runs `scripts/monthly.sh` on the 1st
at 07:00: the refresh with `--scheduled`, then, only when it exits 0, this skill's `build.py --scheduled`, verify and
copy over (only when verify passed), then market-model's same three steps, then one note (the market section first,
then the screen; a half that failed or was skipped is named in it, and the other half still lands). Every step is logged to `<research_dir>/_market/refresh.log`.
