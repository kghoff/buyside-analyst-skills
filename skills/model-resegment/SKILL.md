---
name: model-resegment
description: Carry a finished company model (TICKER_model.xlsx) across a change in the company's reportable segments - the book's rule for a reporting change - keep the old rows (relabelled "(old)", with a note saying the quarter their reporting ends and where the change is printed), layer the new segment rows directly below them with the history the recast and later filings print (typed blue, every number checked against its line by model-kpis' own scripts; growth rows like the old block's), prove the new segment revenue adds up to the model's total revenue in every period and that every other cell on every tab is unchanged, keep the forecast and KPI plans in step, then hand the forecast re-plan to /model-forecast. A reader agent transcribes the change; the user approves the old-to-new table before the file changes. Mechanical; rarely needed. Use when the user runs /model-resegment TICKER, when /model-update or /track-review stops on a re-segment, when a new file lands in Segment Recasts/, or when the user says a company changed its segments.
---

# /model-resegment

Rare by design: companies re-segment every few years. At build time model-historicals and model-kpis stop and ask
on a segment change; this skill is for a model that is already finished (forecast, links, other tabs). **Any
company**: nothing here is specific to one stock. Plain English; tell the user every judgment call. Read `NOTES.md`
before changing scripts.

```bash
SK="<this skill's base directory>/scripts"      # the base directory is shown when the skill loads
SKILLS="<this skill's base directory>/.."
KP="$SKILLS/model-kpis/scripts"; FC="$SKILLS/model-forecast/scripts"
RD=$(python3 "$SKILLS/../lib/settings.py" research_dir)   # your research folder: research_dir in the settings file
```
Skills and agents are named here without a prefix. Installed as a plugin, Claude Code lists them as `buyside:<name>`.

**The book's rule (R-125):** keep the old reporting, mark clearly where it ends, layer the new reporting below and
drive the model off the new. This skill does the first three; driving the forecast off the new rows is a judgment, and
/model-forecast makes it with the user's approval (step 9).

**Hard rules** (as model-update):
- Everything is built in one temp copy (`$TMP`); the user's file changes **once**, at the end, after verify.py passes
  and a checksum shows they did not save it meanwhile. Never open it with openpyxl for saving; keep no backup copies.
- Every stop once `$TMP` exists removes it first (`rm -rf "$TMP"`).
- The plans other skills read (`forecast_plan.json`, `kpi_plan.json`, `kpi_values.json`) change only through staged
  copies, copied back right after the model.
- Never type a number a document doesn't print: every new cell is an accepted value from `kpi_check.py`.

Create a task list with these steps.

## 0. Preflight
1. `python3 "$SKILLS/model-ratios/scripts/locate_model.py" --ticker <T>` (or the path the user names): `MODEL` = its
   `model`, `SRC` = its `src`. `{"status": "build"}`: stop, there is no model (build it with /model-historicals; its
   segment stop then applies). `MD=$(dirname "$MODEL")`, `W="$MD/_model_work/resegment"`, `mkdir -p "$W"`.
2. No `~$<model file name>` lock file in `$MD` (else ask the user to close Excel and wait). `SHA0=$(shasum -a 256 "$MODEL")`.
3. Run /collect-documents for `<T>` (Skill tool) so the recast (`Segment Recasts/`) and the newest filings are on disk.
4. `TMP=$(mktemp -d)`.

## 1. Row map and the reader
```bash
python3 "$FC/modmap.py" rowmap "$MODEL" "$W/rowmap.md"
```
Fill `references/reader_prompt.md` into `$W/reader.assignment.md`: `{COMPANY}`, `{TICKER}`, `{SRC}` = `$SRC`,
`{ROWMAP}` = `$W/rowmap.md`, `{LAST}` = the model's last reported quarter (the last row-2 quarter label without an E),
`{PLAN}` = `$W/resegment_plan.json`, `{TRIGGERS}` = why this run started, in one paragraph: the stop message from
/model-update or /track-review if there was one (its `why` lines), the files in `$SRC/Segment Recasts/`
(`ls`), and the user's own words. Dispatch one agent (`subagent_type: general-purpose`, model sonnet): "Read
`<path>` and follow it exactly." Keep its id. (A mechanical role: it transcribes, so it does not read the doctrine.)

## 2. Check the plan, then ask once
```bash
python3 "$SK/plan_check.py" --plan "$W/resegment_plan.json" --model "$MODEL" --src "$SRC" --work "$W"
```
Exit 1 prints `problems`: send them to the same agent (SendMessage) and rerun until it exits 0 (it then writes
`$W/kpi_plan.json`). Then show the user one table and ask ONE AskUserQuestion (approve / change, with notes):
- the effective quarter and the evidence line (file:line);
- each old row (its label, section, last quarter on the old basis) → "(old), reporting ends <last>";
- each new row (label, units, kind, whether it must tie to revenue, growth rows);
- reconciling rows, and the agent's `notes` (every judgment call);
- for a profit-only change (`revenue_unchanged`), that no revenue row changes and the revenue tie will be skipped, with
  the cited line.
Notes go back to the agent; then this step again.

## 3. Values (model-kpis' own scripts, from its folder)
```bash
python3 "$KP/kpi_snippets.py" --src "$SRC" --work "$W" --plan "$W/kpi_plan.json"
```
A metric with 0 lines: send its patterns back to the step-1 agent, fix them in `resegment_plan.json`, rerun step 2's
check (it rewrites `kpi_plan.json`) and the snippets. Then dispatch readers exactly as model-kpis' SKILL.md, Step 3,
item 4 ("Read the values"): `general-purpose` agents with `model: sonnet`, up to 4 metrics each, at most 5 at a time,
with the **"Reader agent prompt"** from `$SKILLS/model-kpis/SKILL.md` (`{W}` = `$W`, `{SRC}` = `$SRC`, keys with
label, units, kind and definition from `kpi_plan.json`). Add one line to each reader's prompt: "These are the NEW
segments after a re-segment effective <effective>: take figures on the new basis (the recast and documents after
it); a period printed only on the old basis is not a value for these rows." Then:
```bash
python3 "$KP/kpi_check.py" --src "$SRC" --work "$W" --plan "$W/kpi_plan.json" --model "$MODEL"
```
Read `$W/kpi_check.md`. Rejected values go back to a reader once; whatever is still rejected stays out (report it).
`prefer_restated` is set on every new metric (the newest document wins: the new basis is the point).

## 4. Layer the new rows
```bash
python3 "$SK/layer.py" --model "$MODEL" --plan "$W/resegment_plan.json" --values "$W/kpi_values.json" --out "$TMP/r.xlsx" > "$W/layer_report.json"
```
A ValueError stops the step (`rm -rf "$TMP"`); what to do depends on its message:
- **values from documents printed before the new basis**: those figures are old-basis (a release from before the
  change printed the old segment under the same name). Remove each listed period from the reader's
  `$W/values/<key>.json`, rerun `kpi_check.py` (step 3) and this step. This gate catches a period whose only figure a reader found
  is old-basis (model-kpis' checker already prefers the recast when both are found).
- **already in <section>**: this re-segment was built before. If the user's model already shows the new rows (a run
  that finished but whose record step didn't), only record it: step 7.3, then report; otherwise show the message.
- **old rows not in MOD** / **no section**: back to step 1's agent with the message, then step 2.

## 5. Verify
```bash
python3 "$SK/verify.py" --before "$MODEL" --after "$TMP/r.xlsx" --plan "$W/resegment_plan.json" --values "$W/kpi_values.json" --report "$W/layer_report.json" --work "$TMP/v" > "$W/verify_report.json"
```
Exit 1: show the problems in plain English and stop (`rm -rf "$TMP"`; their file was never touched). A tie failure
usually means a segment line is missing from `new_metrics` (an "Other" line), a reader took the old basis for a
period, or the model's revenue for that period was restated: say which periods and by how much.
`tie_periods_checked` = 0 means no period has every segment row filled: say so (the tie proved nothing). A `tie`
line ("skipped: the change left revenue reporting as it was ...") is a profit-only re-segment the user approved in
step 2: say so in the report.

## 6. Stage the plans
```bash
python3 "$SK/sync.py" stage --plan "$W/resegment_plan.json" --values "$W/kpi_values.json" --out-dir "$TMP/sync" \
  --forecast-plan "$MD/_model_work/forecast/forecast_plan.json" --kpi-plan "$MD/_model_work/nongaap/kpi_plan.json"
```
(Missing plans are skipped and left out of the report.)

## 7. Replace the model
1. No `~$` lock file (else ask the user to close Excel), and `shasum -a 256 "$MODEL"` equals `SHA0`. If it changed,
   the user saved meanwhile: stop, `rm -rf "$TMP"`, tell them, and rerun from step 0.
2. `cp "$TMP/r.xlsx" "$MODEL"`; then each staged file the stage report lists: `$TMP/sync/forecast_plan.json` →
   `$MD/_model_work/forecast/forecast_plan.json`; `$TMP/sync/kpi_plan.json` and `kpi_values.json` →
   `$MD/_model_work/nongaap/`.
3. Record what was absorbed (track-review's re-segment guard reads it):
   `python3 "$SK/sync.py" record --work "$W" --plan "$W/resegment_plan.json" --values "$W/kpi_values.json" --src "$SRC" [--quarter <Q> ...]`
   with `--quarter` for each quarter whose /model-update stop sent the user here (none when the run started otherwise).
   It records every file now in `Segment Recasts/` (the reader was shown them all) and the ones the plan cites.
4. `rm -rf "$TMP"`.

## 8. Report
Tell the user, in plain English:
1. What ended and what started: each old row (now "(old)", reporting ends <last>) and each new row, with its periods
   filled (from the layer report's `rows` and `blank`: blanks after the first printed period are gaps the documents
   don't print; earlier periods are blank on purpose, never spliced).
2. The verify result: values compared, the tie (periods checked, all within rounding); whether model-ratios'
   growth shading was re-applied (the layer report's `shading`).
3. Every judgment call: the reader's `notes`, value conflicts and which figure won, rejected values, the section
   chosen, plans renamed (the forecast plan's renamed key count).
4. **Next, in order:** `/model-forecast <T>` (until it runs, the old rows still drive revenue; its planner revises the
   plan onto the new rows, and you approve it as usual); then rerun `/model-update <T>` for the quarter that stopped,
   or resume `/track-review <T>`. A later /model-update matches the new rows by their recast prior-year values.

## Reference
- `NOTES.md`: why things are the way they are.
- Spec `docs/superpowers/specs/2026-11-30-model-resegment-design.md` (local).
