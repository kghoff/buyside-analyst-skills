# Ingest: filing new sources into a ticker's brain

The procedure `/track-monitor` and `/track-review` follow to run the librarian (manual/brain.md › Operations). Code finds
the sources, snapshots the brain, checks every batch and writes the log; the librarian (a judgment agent, no shell)
only reads sources and writes brain pages. Run it from the calling skill's SKILL.md, step by step.

## Variables the caller sets
| Variable | Value |
|---|---|
| `T` | the ticker |
| `RD` | `research_dir` from `lib/settings` |
| `TD` | `"$RD/$T"`, the ticker folder (every anchor is relative to it) |
| `BR` | `"$TD/Brain"` |
| `REPO` | the repo root, resolved through symlinks (`pwd -P`) |
| `LIBB` | `"$REPO/lib/brain"` |
| `MANUAL` | `"$REPO/manual"` |
| `W` | the caller's work folder for this run (for example `$TD/Monitor/_work/<date>/brain`) |
| `MODE` | `backfill` when `$BR/_ingested.json` does not exist (a brain never filled), else `ingest` |
| `MODEL` | the model workbook, or empty when there is none |

## Steps
1. **Skeleton.** `python3 "$LIBB/pages.py" ensure --ticker-dir "$TD" --ticker $T` and `mkdir -p "$TD/Analyst Notes"`
   (the user's own notes; the sweep files them like any source). `mkdir -p "$W"`.
   - **Backfill only:** if `$TD/Pitch/_work/plate.md` exists and `$BR/plate.md` still says `(none yet)`,
     `cp -p "$TD/Pitch/_work/plate.md" "$BR/plate.md"` (`-p` keeps its date): write-pitch's plate becomes the brain's front page.
2. **Sweep.** `python3 "$LIBB/sweep.py" new --ticker-dir "$TD" > "$W/sweep.json"` when `MODE=ingest`;
   `python3 "$LIBB/sweep.py" backfill --ticker-dir "$TD" > "$W/sweep.json"` when `MODE=backfill`.
   - **Backfill only:** write the `parked` list to `$W/parked.json` and mark it now, before any batch, so an
     interrupted backfill resumes as an ordinary ingest of only the unfiled sources:
     `echo '[]' > "$W/none.json"` then
     `python3 "$LIBB/sweep.py" mark --ticker-dir "$TD" --paths-file "$W/none.json" --parked-file "$W/parked.json"`.
   - No sources: `python3 "$LIBB/pages.py" log --brain "$BR" --kind $MODE --title "nothing new"` and go to step 7.
3. **Drivers.** `python3 "$LIBB/pages.py" drivers --ticker-dir "$TD"` prints the key drivers by the filings research's
   names (R-904) with each one's page. `{DRIVERS}` = one line per driver, `<name> -> <page>`; when the list is empty,
   `none recorded (file by topic in debate.md; say so in your reply)`.
4. **Each batch `i`** (`batches` in `sweep.json`, at most twelve sources each, oldest first):
   1. `python3 "$LIBB/pages.py" snapshot --brain "$BR" --out "$W/snap_$i"`; `mkdir -p "$W/batch_$i"`.
   2. Fill `$LIBB/references/librarian_prompt.md` into `$W/librarian_$i.assignment.md`: `{TICKER}`=`$T`,
      `{MODE}`=`$MODE`, `{MANUAL}`=`$MANUAL`, `{LIB}`=`$LIBB`, `{BRAIN}`=`$BR`, `{ROOT}`=`$TD`, `{DRIVERS}`,
      `{SOURCES}` (the batch's paths, one per line, as `- <path>`), `{OUT}`=`$W/batch_$i`.
      `grep -o '{[A-Z_]*}' "$W/librarian_$i.assignment.md"` must print nothing.
   3. Dispatch the `librarian` agent (model opus): "Read `$W/librarian_$i.assignment.md` and follow it exactly."
      Wait for `BATCH FILED`.
   4. **Check:** `python3 "$LIBB/check.py" --ticker-dir "$TD" [--model "$MODEL"] --before "$W/snap_$i" --writer
      librarian`. Problems: SendMessage the same agent with every line, wait for its fix, check again. **A second
      failing round stops the run**: show the user the problems and the batch; do not mark or log it (spec 8).
   5. **Mark and log:** write the batch's paths as a JSON list to `$W/batch_$i/paths.json`;
      `python3 "$LIBB/sweep.py" mark --ticker-dir "$TD" --paths-file "$W/batch_$i/paths.json"`;
      `python3 "$LIBB/pages.py" log --brain "$BR" --kind $MODE --title "<n> sources (batch $i)"`.
   6. `rm -rf "$W/snap_$i"`.
5. **Flags.** Merge every `$W/batch_*/flags.json` into `$W/flags.json` (one JSON list; a missing file counts as `[]`).
   The caller's tripwires and note read it.
6. **Backfill only, after the last batch:**
   - **Thesis version 1:** when `python3 "$LIBB/pages.py" versions --brain "$BR"` prints `[]` and
     `$TD/Pitch/_work/pitch_plan.json` exists, seed it from the pitch plan:
     `python3 "$LIBB/thesis.py" from-plan --brain "$BR" --plan "$TD/Pitch/_work/pitch_plan.json" --kind pitch`.
     It prints `{"version": n, "notes": [...]}`: relay the `notes` to the user (a pre-mortem or catalysts taken from an
     older plan's slides, or none in the plan).
     No pitch plan: say so; the first `/write-pitch` adds version 1.
   - **The position block (the user's):** when `pages.py position --brain "$BR"` shows no status, ask the user with
     AskUserQuestion. The default comes from the pitch plan's `call`: Long → `long`, Short → `short`, Watch → `watch`;
     `since` = the plan's `as_of`; for long or short ask for the first fill (date, shares, price). Write the answer with
     `python3 "$LIBB/pages.py" position --brain "$BR" --set-status <s> --since <date>`, then record the first fill with
     `python3 "$LIBB/pages.py" trade --brain "$BR" --date <d> --side buy|short --shares <n> --price <p>`; later fills
     the user adds the same way. Never write it without the user's answer.
7. **Report** to the caller: sources filed (per batch), sources parked (backfill), every flag in one line, anything the
   librarian could not anchor, and the checker rounds it took.

## Lint (track-review, before the review reads the brain)
Same variables. `pages.py snapshot --out "$W/snap_lint"`; fill `$LIBB/references/lint_prompt.md` into
`$W/lint.assignment.md` (`{TICKER}`, `{MANUAL}`, `{LIB}`, `{BRAIN}`, `{ROOT}`, `{DRIVERS}` as in step 3, `{TODAY}`,
`{OUT}`=`$W/lint`), grep for unfilled placeholders, dispatch `librarian` (model opus), wait for `LINT DONE`; check
exactly as in step 4.4 with `--before "$W/snap_lint"`; then
`python3 "$LIBB/pages.py" log --brain "$BR" --kind lint --title "<the reply's counts>"` and fold `$W/lint/flags.json`
into `$W/flags.json`.

Then a **full check**, without `--before`: `python3 "$LIBB/check.py" --ticker-dir "$TD" [--model "$MODEL"]`. It reads
every entry, so it catches anchors that went stale since they were written (a source re-converted, its lines moved).
Report its problems to the user in the review's judgment calls; they do not block the review.
