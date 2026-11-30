---
name: model-momentum
description: The per-stock neighborhood check - adds the Momentum tab to a company model (TICKER_model.xlsx), or writes a note when there is no model yet. Measures the stock's GICS group (its sub-industry; thin groups, now rare, pull members outside the universe snapshot as extras, then step up to the industry or industry group, said why) against the S&P 500 on the book's three measures (12-1 and 3-month relative return, NTM estimate revisions with the group's NTM earnings change), places it in a quadrant (confirmed / early / peak on peak / off menu) with a label, sizes the group overlay long (R-055) and short (R-056), shows beta and R² to the group and to the industry group, the stock if the group falls 15%, the neighbors' returns, revisions and forward P/Es now and 90 days ago, three charts, yellow decoupling boxes kept on reruns, a run history and read-only cross-check flags against Valuation, Short Check and the pitch. Reads a monthly S&P 1500 universe snapshot (the S&P 500, 400 and 600) through lib/marketdata (refreshed first when over 35 days old). Code only, no agent. Optional; run any time, at any stage. Feeds Short Check's R-056 neighborhood cell. Use when the user runs /model-momentum TICKER or asks for the neighborhood check, group momentum, the stock's quadrant or the group overlay.
---

# /model-momentum

```bash
SK="<this skill's base directory>/scripts"      # the base directory is shown when the skill loads
SKILLS="<this skill's base directory>/.."
REPO="$(cd "<this skill's base directory>" && pwd -P)/../.."   # a symlinked install still finds lib/
RD=$(python3 "$REPO/lib/settings.py" research_dir)
```

Answers, for any listed stock at any stage of the work: which neighborhood is it in, how much of the stock is its
group, are the neighbors' numbers and multiples moving with it, and what size the group overlay allows. Code only, no
agent: the "what decouples it" question is a yellow box for the user or the later agents.

## Requirements
Node.js (the data layers in `lib/marketdata`) and `npm install` once in this skill's folder (its Yahoo client).
The first run on a Mac with no universe snapshot, or one over 35 days old, refreshes it first: about 25 minutes for
the S&P 1500. Say so before Step 2. The monthly job (`node "$SK/schedule.mjs" install`) keeps it fresh and then
builds market-momentum's screen; offer it once if `node "$REPO/lib/marketdata/universe-cli.mjs" status` shows no
recent snapshot.

Before Step 2, run `node "$REPO/lib/marketdata/universe-cli.mjs" status`. If it fails, is stale (over 35 days), or its
universe is not "S&P 1500" and the user wants the 1500 now, tell them the refresh takes about 25 minutes, run
`node "$SK/refresh_universe.mjs"` on its own in the background (`run_in_background`; a foreground Bash call is capped
at 10 minutes) and wait for it, then build. build.py's own refresh only runs when the snapshot is stale or missing.

## Step 1: Locate and check
1. `python3 "$SKILLS/model-ratios/scripts/locate_model.py" --ticker <T>` (or the path the user names).
   - Found: set `M` to it and `W=<model dir>/_model_work/model-momentum`.
   - `{"status": "build"}`: there is no model. Set `W="$RD/<T>/_model_work/model-momentum"` and skip to Step 2 with
     `--no-model`; Steps 3 and 4 are skipped. Tell the user the tab comes once a model exists.
2. If `~$<model file name>` exists next to `M`, ask the user to close Excel and wait.
3. `SHA=$(shasum -a 256 "$M" | cut -d' ' -f1)`. Never write to `M` before Step 4; keep no backup copies.

## Step 2: Build
- Model: `python3 "$SK/build.py" --model "$M" --work "$W" --ticker <T> --out "$W/out.xlsx"`
- No model: `python3 "$SK/build.py" --no-model --work "$W" --ticker <T>`

It prints the report's facts as JSON. If it stops, tell the user exactly what it says and stop. A ticker GICS cannot
classify stops with the override command: ask the user for its sub-industry, never guess, record it with that
command, then rerun.

## Step 3: Verify (model only)
`python3 "$SK/verify.py" --model "$M" --out "$W/out.xlsx" --work "$W"`. It must exit 0: every checked cell
recalculates to the value the code worked out, no error values, every other part of the workbook byte-identical. Look
at the PNG it names. On a problem, fix the cause; never copy a failing build over the model.

## Step 4: Copy over (model only)
`python3 "$SK/copyover.py" --model "$M" --built "$W/out.xlsx" --sha "$SHA" --work "$W"`. It refuses if the model
changed since Step 1 or Excel has it open, and promotes this run's `momentum.json` (the build wrote it as
`momentum.json.next`, so model-short and write-pitch never read a run that is not on the tab) and history row.

## Step 5: The note (every stage)
`python3 "$SK/note.py" --work "$W" --ticker <T> --out-dir "$RD/<T>/Momentum"`. Markdown + PDF; if the PDF cannot be
made (`pdf_skipped`), the Markdown stands: say why.

## Step 6: Report (plain English)
- The verdict: `quadrant` and `label`, the `overlay` (`long`, `short`), `rolling_over` (the value Short Check reads),
  `fall15` (the stock if the group falls 15%), `flip` (a 3-month flip since the last run is a re-underwrite trigger,
  R-055), and the `ranks` among the groups at the same level (this group ranked as measured here, ex-stock; other
  groups with all their members).
- Where it was written: `tab` (the Momentum tab, last in the workbook; `out` is the verified build) or the note only;
  `momentum_json`, the file model-short and write-pitch read (in place after Step 4; at once with no model);
  `short_cells`, the fixed cells model-short links to; `history_rows` (one row per universe snapshot).
- Judgment calls to name every time:
  - the level measured at (`level`, `group`, `members`) and `why` (thin sub-industry → extras → one level up);
  - `extras` in the group from outside the universe (rare with the S&P 1500) and every ticker `fetched` as an extra (the stock itself when it is not in
    the universe), with `extras_problems`: each fetched extra that is stale or lacks prices or estimates, and why;
  - `folds`: share classes of one company counted once (e.g. "GOOG folded into GOOGL: one company") and the stock's
    own other class dropped from its basket; say each one;
  - members left out for missing data (`left_out`: `m12_1`, `m3` without a full price window; `estimates` without a
    usable revision; `prices`, members with no prices in the snapshot, kept in the revisions but out of the returns);
  - the snapshot (`snapshot`: `as_of`, `age_days`, `stale`, `stale_reason`, `rejected`, `refreshed`, `universe`):
    say `stale_reason` whenever it is set (a newer run was rejected, even on a young snapshot) and that a refresh ran
    but did not replace it when `refreshed` is false after one; and its `survivorship` note: today's members only, so
    the history flatters the group;
  - each cross-check flag in `flags`, with the skill it names to rerun, and the `stage` the work is at;
  - the decoupling boxes kept from the last run (`users_kept`), or that they are empty and waiting. The boxes are for
    the user or the judgment agents (model-short, write-pitch) to fill: this skill does not scan the research reports
    for a catalyst or its date, so say that plainly too;
  - every line in `warnings`;
  - the house extensions (NOTES.md; the user approved them, they are not the book's numbers): the 1% revision band,
    the quadrant mapping (the 3-month sets the tape, the 12-1 labels it), 3+ members besides the stock, 104 weeks for
    beta and R², same-weight NTM now and 90 days ago, the overlay mapping, equal-weighted baskets.
- The build report's keys: `tab`, `out`, `momentum_json`, `snapshot`, `level`, `group`, `members`, `why`, `extras`,
  `fetched`, `extras_problems`, `folds`, `left_out`, `quadrant`, `label`, `overlay`, `rolling_over`, `fall15`, `flip`,
  `ranks`, `stage`,
  `flags`, `short_cells`, `users_kept`, `history_rows` and `warnings`.
- A reminder to open the file in Excel, where it recalculates.
