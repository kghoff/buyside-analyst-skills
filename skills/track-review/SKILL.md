---
name: track-review
description: The re-underwrite of a position - is the thesis still intact? Catches up the ticker's brain (a /track-monitor pass, then the librarian's lint); runs /model-update once per print missed since the last thesis version (stopping the whole review if the company re-segmented); refreshes /model-consensus and /model-price-history; a thesis reviewer (judgment agent) judges every thesis point intact / weakened / broken, each key driver, the three sell signals, the pre-mortem and the written exit plan, and proposes forecast changes, every claim anchored, never making the call; a non-print forecast roll the user approves; the valuation refresh (/model-momentum, /model-dcf, /model-multiples, /model-valuation, /model-short, /model-summary); then /write-pitch with the review in hand, which makes the call and adds the new thesis version; and a review note (Markdown + PDF) in Reviews/. Resumes where a stopped review left off. Use when the user runs /track-review TICKER, or asks whether a thesis is still intact.
---

# /track-review

```bash
SK="<this skill's base directory>/scripts"      # the base directory is shown when the skill loads
SKILL="<this skill's base directory>"           # absolute: it fills {SKILL} in the assignment
MANUAL="$(cd "<this skill's base directory>" && pwd -P)/../../manual"   # resolves a symlinked install
REPO="$MANUAL/.."; LIBB="$REPO/lib/brain"; SKILLS="$REPO/skills"
RD=$(python3 "$REPO/lib/settings.py" research_dir)
T=<TICKER>; TD="$RD/$T"; BR="$TD/Brain"; DAY=$(date +%F)
RW="$TD/Reviews/_work"; W="$RW/$DAY"; RR="$W/roll"; mkdir -p "$W"
```

The book's re-underwrite (R-299): every line of the model, the risk case from here, fresh evidence, as if seeing the
name for the first time. Judgment skill: the librarian keeps the brain, the thesis reviewer judges the evidence, the
forecast planner revises the forecast, and the pitch analyst makes the call. **The reviewer never makes the call**;
the review **always reruns the pitch agent** (U-11), the team's one caller. Plain English throughout; tell the user
every judgment call, the sub-skills' included. Read `NOTES.md` before changing scripts.

Usage: `/track-review DXCM`, on demand or when /track-monitor suggests it. It is long and stops at every gate the
sub-skills have (their approvals, their model-safety routines). Every sub-skill keeps its own rules: shasum, the
Excel lock, one write.

## Resume (at the start and after every step)
`python3 "$SK/state.py" next --work "$RW" --day $DAY` prints `{"next", "done", "stops"}`. Run the step `next` names;
skip every step in `done` (its facts are there); `next` = null means the review is finished: show the report. A
review started on an earlier day: look for the newest `$RW/<date>/state.json` whose `next` is not null and ask the
user (AskUserQuestion) whether to resume it (then `DAY` = that date, `W="$RW/$DAY"`) or start over today. After a
step: `python3 "$SK/state.py" done --work "$RW" --day $DAY --step <step> --facts '<JSON>'`. A step that stops:
`python3 "$SK/state.py" stop --work "$RW" --day $DAY --step <step> --why "<why>"`, tell the user where and why, and
end the run; a rerun retries that step.

Set once per run (and again on a resume):
```bash
python3 "$SKILLS/model-ratios/scripts/locate_model.py" --ticker $T    # {"model", "src"} or {"status": "build"}
MODEL=<its model>; MD=$(dirname "$MODEL"); MWF="$MD/_model_work/forecast"; UW="$MD/_model_work/update"
```
No model (`build`): stop; tell the user to run /model-historicals and the chain first. On a resume after step
**monitor**, `VN` and `VDATE` come from the `monitor` step's facts (`since_version`, `since_date`), never from
`pages.py versions` (the pitch step adds a newer version); `NV` comes from the `pitch` step's facts.
`NOTE="$TD/Reviews/$DAY $T review.md"`: the review note's one path (the draft in the pitch step, the full note in
the note step).

## Step 1: **monitor** (the brain catches up)
1. Read `$SKILLS/track-monitor/SKILL.md` and follow its Steps 1-9 for `$T` alone, with its own variables (its own
   `W` under `Monitor/_work/`): the backfill if the brain was never filled, the raw catch-up through
   /collect-documents, the week's numbers, the web researcher, the librarian (`lib/brain/ingest.md`), the tripwires
   and the monitor note. Keep its tripwires and the librarian's flags for the report.
2. `python3 "$LIBB/pages.py" versions --brain "$BR"`: `VN` = the newest version's `n`, `VDATE` its `date`. No version:
   stop (there is no thesis to review; run /write-pitch first).
3. `state.py done --step monitor --facts '{"since_version": <VN>, "since_date": "<VDATE>", "monitor_note": "<path>",
   "flags": <n>}'`.

## Step 1b: **lint**
1. Follow the "Lint" section of `lib/brain/ingest.md` (`$LIBB/ingest.md`) with its `W` = `$W/brain` and `MODEL` =
   `$MODEL`: `lint_prompt.md` to the `librarian`, `check.py --writer librarian` (two failing rounds stop the review:
   `state.py stop --step lint`; a rerun retries the lint only, not the monitor pass), the log entry, then the full
   check, whose problems go in the report's judgment calls.
2. `state.py done --step lint --facts '{"flags": <n>, "full_check_problems": <n>}'`.

## Step 2: **prints**
Loop, oldest print first:
1. `python3 "$SK/resegment.py" --ticker-dir "$TD" --since $VDATE --update-work "$UW"` (the second guard: a recast
   file /collect-documents brought in, or a re-segment an earlier /model-update run let through). `"stop": true`:
   `state.py stop --step prints --why "<the why lines>"`; tell the user, in plain English, each `why` line and that
   the model needs the re-segment work first (`/model-resegment $T`, then `/model-forecast $T`, then rerun this
   review), so nothing downstream runs: no review, roll, valuation or pitch on segments the model no longer matches.
   End the run. A re-segment /model-resegment already carried into the model (its `handled.json`) only warns. Tell the user every `warnings` line (lines
   model-update could not place, with no earlier quarter to compare them with) and go on.
2. `python3 "$SKILLS/model-update/scripts/locate.py" --model "$MODEL" --src "$TD" --ticker $T --work "$UW"` (as
   /model-update's Step 0.4):
   - `print` or `tenq`: run `/model-update $T --stop-on-resegment` (Skill tool) and follow it to the end, its
     approval gates included (the restatement question, the roll's was-to-now table). With the flag it checks the
     quarter's match for a re-segment right after matching and stops before writing anything (the first guard). Note
     the quarter and the mode; then go to 1 again. If /model-update stops (a re-segment or any other stop), stop here
     too (`state.py stop --step prints --why "<its reason>"`), saying where it stopped; on a re-segment, tell the user
     the model needs `/model-resegment $T` (then `/model-forecast $T`, then rerun this review) and that nothing
     downstream runs. If `locate.py` names the same
     quarter and mode right after a finished /model-update, stop: it did not take, and looping would not help.
   - `none`: the model is current. `state.py done --step prints --facts '{"quarters": [<each quarter and mode run>]}'`.

The earnings skills (/model-earnings-before, /model-earnings-after) are not rerun: they belong to a print; the
reviewer covers each missed print's checkpoint from the documents.

## Step 3: **street**
`/model-consensus $T`, then `/model-price-history $T` (Skill tool; follow each to its end, its gates included).
`state.py done --step street --facts '{}'`.

## Step 4: **review**
1. The model as it stands, recalculated (read only; the copy is deleted at once, house rule):
   ```bash
   V=$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import lo; print(lo.recalc(sys.argv[2], sys.argv[3]))' "$SKILLS/write-pitch/scripts" "$MODEL" "$W/values")
   python3 -I "$SKILLS/write-pitch/scripts/digest.py" --values "$V" --out "$W/digest.md"
   python3 "$SK/values.py" --values "$V" --brain "$BR" --version $VN > "$W/before.json"
   rm -rf "$W/values"
   ```
   `before.json` is the note's "before" column: v`VN`'s call and buy level, and the Valuation tab's IRR and blended
   R/R as they stand before the refresh.
2. Fill `references/assignment.md` into `$W/review.assignment.md`:

   | Placeholder | Value |
   |---|---|
   | `{MANUAL}` | `$MANUAL` |
   | `{SKILL}` | `$SKILL` |
   | `{TICKER}` | `$T` |
   | `{TODAY}` | `$DAY` |
   | `{SINCE_VERSION}` | `$VN` |
   | `{SINCE_DATE}` | `$VDATE` |
   | `{BRAIN}` | `$BR` |
   | `{ROOT}` | `$TD` |
   | `{DRIVERS}` | the names from `python3 "$LIBB/pages.py" drivers --ticker-dir "$TD"`, comma-separated, else `none recorded` |
   | `{MONITOR_NOTES}` | one line `   - <path>` per `$TD/Monitor/<date> $T monitor.md` dated on or after `$VDATE`, else `   - none since the version` |
   | `{NEW_SOURCES}` | one line `   - <path>` per file in `$BR/sources/` modified on or after `$VDATE`, else `   - none filed since the version` |
   | `{DIGEST}` | `$W/digest.md` |
   | `{PLAN}` | `$MWF/forecast_plan.json`, or `none` when it does not exist |
   | `{OUT}` | `$W` |

   `grep -o '{[A-Z_]*}' "$W/review.assignment.md"` must print nothing.
3. Dispatch the `thesis-reviewer` agent (model opus): "Read `$W/review.assignment.md` and follow it exactly." Wait
   for `REVIEW WRITTEN`; keep its id.
4. `python3 "$SK/review_check.py" --plan "$W/review_plan.json" --ticker-dir "$TD" --model "$MODEL"`. Problems:
   SendMessage the same agent with every line, wait for `REVIEW REVISED`, check again. **A second failing round
   stops the review**: show the user the problems (`state.py stop`).
5. Relay the reviewer's five lines to the user now. `state.py done --step review --facts '{"intact": n, "weakened":
   n, "broken": n, "signals": [...], "proposals": n}'`.

## Step 5: **roll**
Only when `review_plan.json`'s `roll` is not empty; otherwise `state.py done --step roll --facts '{"roll": "none
proposed"}'` and say so. The forecast changes only after the user approves the was-to-now table (U-10).
0. **Resume first:** `python3 "$SK/roll.py" resumed --model "$MODEL" --work "$RR"`. `"status": "done"` (the roll was
   written and the model is as it left it): `state.py done --step roll --facts '{"roll": "approved", "changes": <its
   changes>, "resumed": true}'` and go on; never write it twice. `"changed since"` (written, then the model changed):
   tell the user and ask (AskUserQuestion) whether to count the roll as done (the default) or stop. `"none"`: go on.
1. No `~$<model file name>` in `$MD` (else ask the user to close Excel and wait).
   `python3 "$SK/roll.py" prepare --model "$MODEL" --mw "$MWF" --work "$RR"`. Exit 1 (no forecast
   plan): tell the user, `state.py done --step roll --facts '{"roll": "no forecast plan"}'`, and go on. Then
   `shasum -a 256 "$MODEL" | cut -d' ' -f1 > "$RR/sha"` (kept on disk, so a resumed session still has it).
2. `python3 "$SKILLS/model-update/scripts/modmap.py" rowmap "$MODEL" "$RR/rowmap.md"`.
3. Fill `$SKILLS/model-update/references/roll_review_prompt.md` into `$RR/roll.assignment.md`: `{MANUAL}` =
   `$MANUAL`, `{PROPOSALS}` = one line per `roll` entry (`- <assumption>: was <was>, proposed <proposed> (<reason>)
   [<anchor>]`), `{REVIEW_PLAN}` = `$W/review_plan.json`, `{ROOT}` = `$TD`, `{BRAIN}` = `$BR`, `{PLAN}` =
   `$RR/forecast_plan.json`, `{PLAN_BEFORE}` = `$RR/forecast_plan.before.json`, `{WRITEUP}` =
   `$MWF/forecast_writeup.md` (or `none`), `{ROWMAP}` = `$RR/rowmap.md`, `{CHANGES}` = `$RR/changes.json`. No
   placeholder left (grep as above). Dispatch `forecast-planner` (model opus): "Read `$RR/roll.assignment.md` and
   follow it exactly." Keep its id and its reply (the proposals it rejected and why go to the user).
4. `python3 "$SKILLS/model-update/scripts/plandiff.py" check --old "$RR/forecast_plan.before.json" --new
   "$RR/forecast_plan.json" --changes "$RR/changes.json"`: problems go back to the agent until it prints `ok`.
5. `changes.json` is `[]` (the planner agreed with no proposal): nothing to write; tell the user its reasons;
   `state.py done --step roll --facts '{"roll": "no change", "rejected": n}'` and go on.
6. The dry run: model-update step 6's commands on a temp copy of the model as it stands (no actuals step):
   ```bash
   FC="$SKILLS/model-forecast/scripts"; MU="$SKILLS/model-update/scripts"
   TMP=$(mktemp -d); cp "$MODEL" "$TMP/a.xlsx"; R="$TMP/roll"; mkdir -p "$R"
   python3 "$FC/move_rows.py" --model "$TMP/a.xlsx" --plan "$RR/forecast_plan.json" --out "$R/moved.xlsx" --work "$R" > "$RR/move_report.json"
   python3 "$FC/build.py" --model "$R/moved.xlsx" --plan "$RR/forecast_plan.json" --out "$R/after.xlsx" > "$RR/build_report.json"
   python3 "$FC/check.py" --before "$R/moved.xlsx" --after "$R/after.xlsx" --plan "$RR/forecast_plan.json" --work "$R" --report "$RR/build_report.json" > "$RR/check_report.json"
   python3 "$FC/layout.py" --model "$R/after.xlsx" --plan "$RR/forecast_plan.json" --out "$R/laid.xlsx" --work "$R" > "$RR/layout_report.json"
   python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import verify; print(verify.moved(sys.argv[2], sys.argv[3]))' "$MU" "$TMP/a.xlsx" "$R/laid.xlsx"
   python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import verify; print(verify.nonprint(sys.argv[2], sys.argv[3], work=sys.argv[4]))' "$MU" "$TMP/a.xlsx" "$R/laid.xlsx" "$TMP/v"
   cp "$R/forecast_headlines.md" "$RR/headlines.after.md"
   ```
   `verify.nonprint` is the print roll's gate without a reported column (two recalculations): every part but MOD's
   byte-identical, MOD unchanged outside the forecast columns, every other tab's MOD link on its line and period, no
   new error cells. Any build error, `check.py` exit 1, layout exit 1, `rows_inserted` in the build report, a moved
   line or any `verify.nonprint` problem (either of the last two pythons prints anything but `[]`) goes back to the
   agent; then 4 and 6 again. Two failing rounds: `rm -rf "$TMP"`,
   stop (`state.py stop`) and tell the user (their file was never touched).
7. `python3 "$MU/plandiff.py" page --changes "$RR/changes.json" --old-head "$RR/headlines.before.md" --new-head
   "$RR/headlines.after.md" --guide "No print: see Brain/guidance.md" --out "$RR/approval.md"`. Show the path, paste
   the changes table (undercutting changes first, in bold), the proposals the planner rejected with its reasons, and
   the two headline tables; ONE AskUserQuestion: approve / change (notes) / decline. Notes go to the same agent, then
   4, 6 and 7 again.
8. Approve: `python3 "$SK/roll.py" finish --model "$MODEL" --built "$R/laid.xlsx" --sha "$(cat "$RR/sha")" --mw
   "$MWF" --work "$RR"`, then `rm -rf "$TMP"`. It writes `$RR/finished.json` (the model's sha after the write) for a
   resume. It refuses while Excel holds the file or when the user saved the model meanwhile: `rm -rf "$TMP"`,
   `state.py stop --step roll --why "<its error>"`, tell the user (their file was not touched; a rerun redoes the
   roll on the model as it then is). `state.py done --step roll --facts '{"roll": "approved", "changes": n,
   "rejected": n}'`.
   Decline: `rm -rf "$TMP"`, `mv "$RR/changes.json" "$RR/changes.declined.json"` (the note then says the user declined
   the roll), done with `{"roll": "declined"}`.
   The forecast write-up (`$MWF/forecast_writeup.md`) is /model-forecast's and predates the roll: say so in the
   report when a roll was written (the approval page and the note hold the changes).

## Step 6: **valuation**
In order, each with the Skill tool and followed to its end with its own gates: `/model-momentum $T`, `/model-dcf $T`,
`/model-multiples $T`, `/model-valuation $T`, `/model-short $T` (only when the model has a Short Check tab:
`python3 -c "import sys; sys.path.insert(0, sys.argv[1]); import check; print('Short Check' in check.sheets_of(sys.argv[2]))" "$LIBB" "$MODEL"`
prints `True`; otherwise say it was not run), `/model-summary $T`. A sub-skill that stops stops the review
(`state.py stop`). Keep each one's judgment calls for the report. `state.py done --step valuation --facts '{"ran":
[...]}'`.

## Step 7: **pitch**
0. **Resume first:** `python3 "$LIBB/pages.py" versions --brain "$BR"`. When the newest `n` is above `VN` (from the
   monitor step's facts), the pitch already ran and added its version (the session stopped before the step log was
   written): `NV` = that `n`; skip to 3.
1. The reviewer's findings as a draft note, written at the note's final path `$NOTE` (the review sections only; the
   call is the pitch analyst's). Step 8 overwrites it with the full note, whose first sections are the same, so the
   thesis version's link to the review stays right:
   `python3 "$SK/note.py" --draft --plan "$W/review_plan.json" --ticker $T --day $DAY --out "$NOTE"` (add `--changes
   "$RR/changes.json"` when that file exists, `--roll declined` when `$RR/changes.declined.json` does).
2. `/write-pitch $T --review-note "$NOTE" --review-plan "$W/review_plan.json"` (Skill tool; both paths
   absolute, as `$RD` is). The review always reruns the pitch agent (U-11): it makes the call against the refreshed
   valuation, the PM attacks it, it carries the reviewer's per-point statuses into the new thesis version and says
   openly where it differs; decks per its deck rule (U-12). Follow it to the end.
3. `python3 "$LIBB/pages.py" versions --brain "$BR"`: the newest `n` must be above `VN` (`NV` = it); if not, the
   pitch did not add a version: stop and say so. `state.py done --step pitch --facts '{"version": NV, "decks": "<built
   or not, and why>"}'`.

## Step 8: **note**
1. The "after" column, from the refreshed model and the new version (read only; the copy is deleted):
   ```bash
   V=$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import lo; print(lo.recalc(sys.argv[2], sys.argv[3]))' "$SKILLS/write-pitch/scripts" "$MODEL" "$W/values")
   python3 "$SK/values.py" --values "$V" --brain "$BR" --version $NV > "$W/after.json"
   rm -rf "$W/values"
   ```
2. Write every judgment call the sub-skills reported (steps 1-7) as a JSON list of strings to `$W/calls.json`.
3. `python3 "$SK/note.py" --plan "$W/review_plan.json" --ticker $T --day $DAY --out-dir "$TD/Reviews" --before
   "$W/before.json" --after "$W/after.json" --calls "$W/calls.json"` (add `--changes "$RR/changes.json"` when it
   exists, `--roll declined` when `$RR/changes.declined.json` does). It writes `$NOTE` over the draft and prints the note's path and the PDF's (`pdf_skipped` says why there is none: tell the user).
4. `python3 "$LIBB/pages.py" log --brain "$BR" --kind review --title "$DAY v$VN to v$NV: <the conclusion line>"`.
5. The note enters the brain: follow `lib/brain/ingest.md` with `MODE=ingest`, its `W` = `$W/brain_after` and
   `MODEL` = `$MODEL` (the sweep finds the note in `Reviews/`).
6. `state.py done --step note --facts '{"note": "<path>"}'`.

## Report
In plain English: the note's conclusion line; the thesis-point table (point, status, the one-line evidence); the sell
signals; forecast changes (approved, rejected and why: the user's and the planner's); valuation and the call before
and after; the deck decision; every judgment call from every step (the librarian's flags and lint findings, the full
check's problems, each sub-skill's calls, the reviewer's, the pitch analyst's disagreements with the reviewer);
anything skipped and why (a Short Check not run, a roll not proposed, a PDF not made); when a roll was written, that
the forecast write-up (`forecast_writeup.md`) predates it; the note's path.

## Failures (spec 8)
- A sub-skill stops: the review stops (`state.py stop`), says where, and resumes there on a rerun.
- The checker fails twice for the same agent (librarian or reviewer): stop and show the user.
- A re-segment: stop before anything downstream; the user runs /model-resegment, /model-forecast, then this review again.
- A step this skill cannot finish is reported as not done, never skipped silently.
