---
name: write-postmortem
description: The post-mortem on a closed position (or a name we passed on) - bad luck or bad process? Reads the ticker's brain (every thesis version as it stood, the trade log, the dated entries, assumptions.md), /track-monitor's weekly record (Monitor/monitor.csv and the weekly notes), the reviews, the dated pitch, preview and update notes, and a read-only digest of the model; code measures the round trip (market / group / idiosyncratic attribution compounded from the monitor rows, time-weighted and weighted by the shares held, the three R's, the idiosyncratic days and their sources, every tripwire that fired and what followed, each fill against the plan's levels); a post-mortem analyst (judgment agent) asks the web researcher what the files cannot answer, then judges the thesis points, the key drivers, business or stock, where we were wrong, the pre-mortem against reality, discipline and a luck-or-process cell per decision on what was known that day; a separate challenger attacks it for outcome bias, self-attribution and hindsight; code checks every round. Writes one PDF per name (with its Markdown copy) in Post-mortems/, tagged lessons in Brain/lessons.md and a ## Closed section on the plate. Never makes a new call, never fetches prices, never writes the model. Use when the user runs /write-postmortem TICKER [TICKER ...] or asks for a post-mortem on a closed position or a pass.
---

# /write-postmortem

```bash
SK="<this skill's base directory>/scripts"      # the base directory is shown when the skill loads
SKILL="<this skill's base directory>"           # absolute: it fills {SKILL} in the assignments
MANUAL="$(cd "<this skill's base directory>" && pwd -P)/../../manual"   # resolves a symlinked install
REPO="$MANUAL/.."; LIBB="$REPO/lib/brain"; SKILLS="$REPO/skills"
RD=$(python3 "$REPO/lib/settings.py" research_dir)
```

The book's post-mortem (R-256, R-258): pull the original thesis off the shelf and ask where we were wrong, and why,
and whether it was bad luck or bad process; on wins too. Judgment skill: the post-mortem analyst judges, a second
instance of it challenges, code measures and checks. **It judges the past and makes no new call**; it fetches no
prices (everything comes from what /track-monitor recorded), never writes the model, never writes the position block
and never edits `manual/` (a lesson that says a house rule misled us is a proposal for the user). Plain English
throughout; tell the user every judgment call. Read `NOTES.md` before changing scripts.

## Usage
`/write-postmortem DXCM` or `/write-postmortem DXCM SFM`. Rare: every 6-12 months, on the names closed since the
last sitting. Run steps **preflight**, **catchup**, **evidence** and **questions** for each name in turn, then
**web** for all of them at once (their researchers run in parallel), then **plan**, **challenge** and **render** for
each name in turn, then one report.

What it needs, the user's own record: the trade log in the brain's position block, netting to zero, and status
`closed` (`python3 "$LIBB/pages.py" trade --brain "$BR" --date D --side buy|sell|short|cover --shares N --price P`;
`python3 "$LIBB/pages.py" position --brain "$BR" --set-status closed --since <closing date>`). A pass is `closed` with
no trades. The closing-day habit (PM-5): run `/track-monitor TICKER` on the day of the last sale; that run is the
closing row the attribution ends on.

For each ticker `T`:
```bash
TD="$RD/$T"; BR="$TD/Brain"; DAY=$(date +%F); PM="$TD/Post-mortems"; PW="$PM/_work"; W="$PW/$DAY"
WEB="$PM/_web/$DAY"; mkdir -p "$W"
```

## Resume (at the start and after every step)
`python3 "$SK/state.py" next --work "$PW" --day $DAY` prints `{"next", "done", "stops"}`. Run the step `next` names;
skip every step in `done` (its facts are there); `next` = null means this name is done: report it. A post-mortem
started on an earlier day: look for the newest `$PW/<date>/state.json` whose `next` is not null and ask the user
(AskUserQuestion) whether to resume it (then `DAY` = that date, `W="$PW/$DAY"`, `WEB="$PM/_web/$DAY"`) or start over
today. After a step: `python3 "$SK/state.py" done --work "$PW" --day $DAY --step <step> --facts '<JSON>'`. A step that
stops: `python3 "$SK/state.py" stop --work "$PW" --day $DAY --step <step> --why "<why>"`, tell the user where and
why, and go on to the next name; a rerun retries that step.

On a resume, read back what earlier steps found: `MODEL` from the preflight facts, `DIGEST` and `CHART` from the
evidence facts, the analyst's agent id from the questions facts. Every time (the pack is on disk):
```bash
read KIND START END < <(python3 -c "import json,sys;e=json.load(open(sys.argv[1]));print(e['kind'],e['period']['start'],e['period']['end'])" "$W/evidence.json")
```
An agent id from an earlier session can no longer be reached: the plan and challenge steps say what to do then.

## Step 1: **preflight**
1. No `$TD` folder: skip this name; tell the user to run `/collect-documents $T` first.
2. `python3 "$SK/evidence.py" --ticker-dir "$TD" --as-of $DAY --out "$W/evidence.json"`. It prints `{"out", "kind",
   "rows", "uncovered"}`, or `{"stop": "<why>"}` with exit 1. A stop is the record not being ready (spec section 3):
   `state.py stop --step preflight --why "<why>"`, tell the user in plain English what it means and what they can do,
   and skip this name. The usual ones:
   - status not `closed`: record the last fills with `pages.py trade` and set `closed` (commands under Usage); this
     skill never writes the position block for them;
   - the trade log does not net to zero: a fill is missing or mistyped (`pages.py summary --brain "$BR"` shows the
     round trips);
   - no thesis version, or none dated on or before the first trade: there is no recorded thesis to judge. Say that this
     is itself a finding (we owned it without a written thesis), not a crash;
   - a pass with no Watch version, or with no closing date.
3. Read `KIND`, `START`, `END` (the command under Resume). Tell the user each `uncovered` stretch as a warning: those
   weeks are not in the attribution, the three R's or the chart (PM-5: "no closing monitor run" means the last sale
   was never measured; it cannot be measured now, because /track-monitor measures to today). The run goes on.
4. The model, read only and optional: `python3 "$SKILLS/model-ratios/scripts/locate_model.py" --ticker $T`. `MODEL` =
   its `model`; empty when it prints `build` (then say so: there is no digest, and actuals are anchored to the
   releases).
5. `state.py done --step preflight --facts '{"kind": "<KIND>", "start": "<START>", "end": "<END>", "rows": <rows>,
   "uncovered": <the uncovered list's length>, "model": "<MODEL or empty>"}'`.

## Step 2: **catchup** (the brain catches up)
1. Follow `lib/brain/ingest.md` (`$LIBB/ingest.md`) step by step with `MODE=ingest` (`MODE=backfill` only when
   `$BR/_ingested.json` does not exist), its `W` = `$W/brain` and `MODEL` = `$MODEL`. Nothing new costs nothing (it
   logs "nothing new"). Keep the librarian's flags (`$W/brain/flags.json`) and anything it could not anchor for the
   report. A second failing check round for one batch stops this name: `state.py stop --step catchup`, show the user
   the problems.
2. `state.py done --step catchup --facts '{"sources": <n filed>, "flags": <n>}'`.

## Step 3: **evidence**
1. The pack again, now with the entries the catch-up filed: the same `evidence.py` command as in preflight (a stop
   now is handled the same way). Price-history's events file (for the stretch before the first monitor run) is found
   beside the model by `evidence.py` itself; none is a caveat in the pack.
2. The model digest (read only; the recalculated copy is deleted at once, house rule), only when `MODEL` is set:
   ```bash
   V=$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import lo; print(lo.recalc(sys.argv[2], sys.argv[3]))' "$SKILLS/write-pitch/scripts" "$MODEL" "$W/values")
   python3 -I "$SKILLS/write-pitch/scripts/digest.py" --values "$V" --out "$W/digest.md"
   rm -rf "${W:?}/values"
   ```
   `DIGEST` = `$W/digest.md`. No model, or the recalculation fails (`rm -rf "${W:?}/values"` all the same): `DIGEST` =
   `none`, and say so in the report (the analyst then anchors actuals to the releases, and price-history's events
   before the first monitor run have no idio moves to cite).
3. The chart: `python3 "$SK/chart.py" --evidence "$W/evidence.json" --monitor "$TD/Monitor/monitor.csv" --out
   "$W/$DAY $T post-mortem.png"`. It prints `{"png", ..., "why", "notes"}`: `CHART` = its `png` (null: no chart, and
   its `why` goes in the report); each of its `notes` (a week drawn flat for a missing move) goes in the report.
4. `state.py done --step evidence --facts '{"digest": "<DIGEST>", "chart": "<CHART or empty>", "chart_notes": [...]}'`.

## Step 4: **questions** (analyst, pass 1)
1. `mkdir -p "$WEB"`. Fill `references/analyst_prompt.md` into `$W/analyst.assignment.md`:

   | Placeholder | Value |
   |---|---|
   | `{MANUAL}` | `$MANUAL` |
   | `{SKILL}` | `$SKILL` |
   | `{TICKER}` | `$T` |
   | `{KIND}` | `$KIND` (`position` or `pass`) |
   | `{START}` | `$START` |
   | `{END}` | `$END` |
   | `{TODAY}` | `$DAY` |
   | `{EVIDENCE}` | `$W/evidence.json` |
   | `{BRAIN}` | `$BR` |
   | `{DIGEST}` | `$DIGEST` (`$W/digest.md`, or `none`) |
   | `{ROOT}` | `$TD` |
   | `{OUT}` | `$W` |
   | `{WEB}` | `$WEB` |

   `grep -o '{[A-Z_]*}' "$W/analyst.assignment.md"` must print nothing (the pack's lower-case placeholders such as
   `{attribution.time.idio}` are the agent's to use and stay).
2. Dispatch the `postmortem-analyst` agent (model opus): "Read `$W/analyst.assignment.md` and follow it exactly."
   Wait for `QUESTIONS WRITTEN`; keep its agent id.
3. `$W/web_questions.json` must be a JSON list (`[]` is fine); if it is missing or not a list, SendMessage the same
   agent once to write it.
4. `state.py done --step questions --facts '{"questions": <n>, "analyst": "<agent id>"}'`.

## Step 5: **web** (all names at once)
For each name with questions, fill `references/web_prompt.md` into `$W/web.assignment.md`:

| Placeholder | Value |
|---|---|
| `{MANUAL}` | `$MANUAL` |
| `{COMPANY}` | `company` in `$TD/_manifest.json`, else the ticker |
| `{TICKER}` | `$T` |
| `{QUESTIONS}` | `$W/web_questions.json` |
| `{OUT}` | `$WEB` (the excerpts are raw sources the analyst cites by line; the brain's sweep files them later) |

`grep -o '{[A-Z_]*}' "$W/web.assignment.md"` must print nothing. Dispatch every name's `street-researcher` agent
(model sonnet) in one message: "Read `$W/web.assignment.md` and follow it exactly." Wait for every `WEB DONE`; keep
each reply's counts (saved, blocked, failed) and the questions it could not answer for the report. A name with no
questions: say so, nothing is dispatched. For each name: `state.py done --step web --facts '{"questions": <n>,
"saved": <n>, "blocked": <n>, "failed": <n>}'`.

## Step 6: **plan** (analyst, pass 2)
1. SendMessage the analyst (the id from the questions step): "The web excerpts are in `$WEB`. Write the plan." (or
   "There are no web excerpts: <you asked no questions | the researcher found nothing>. Write the plan.").
   If that agent cannot be reached (a resumed session), dispatch a new `postmortem-analyst` (model opus): "Read
   `$W/analyst.assignment.md` and follow it exactly. Pass 1 is done (`$W/web_questions.json`); go straight to pass
   2. The web excerpts are in `$WEB` (or: there are none)." From here on that agent is the analyst.
2. Wait for `PLAN WRITTEN`; relay its four lines to the user now.
3. The check:
   ```bash
   python3 "$SK/pm_check.py" --plan "$W/postmortem_plan.json" --evidence "$W/evidence.json" --ticker-dir "$TD" --model "$MODEL"
   ```
   (leave out `--model "$MODEL"` when there is no model). `plan OK`: go on. Problems: SendMessage the same agent
   with every line, wait for `PLAN REVISED`, check again. **A second failing round stops this name**:
   `state.py stop --step plan --why "pm_check: <n> problems"`, show the user the problems, go on to the next name.
4. `state.py done --step plan --facts '{"analyst": "<agent id>", "rounds": <n>}'`.

## Step 7: **challenge** (a fresh instance attacks the plan)
1. Fill `references/challenger_prompt.md` into `$W/challenger.assignment.md`: `{MANUAL}`, `{SKILL}`, `{TICKER}`,
   `{KIND}`, `{START}`, `{END}`, `{TODAY}`, `{EVIDENCE}`, `{BRAIN}`, `{ROOT}` and `{WEB}` as in the questions step's
   table; `{PLAN}` = `$W/postmortem_plan.json`; `{OUT}` = `$W`. `grep -o '{[A-Z_]*}' "$W/challenger.assignment.md"`
   must print nothing.
2. Dispatch a **new** `postmortem-analyst` agent (model opus): "Read `$W/challenger.assignment.md` and follow it
   exactly." Always a new instance: never SendMessage the analyst for this; an analyst attacking its own plan is
   anchored on it (PM-3). Wait for `CHALLENGE WRITTEN`.
3. `grep -cE '^## (Attack [0-9]+|No attack)' "$W/challenge.md"` must print more than 0; otherwise SendMessage the
   challenger once to write its attacks under those headings. `## No attack` is an answer: tell the user what the
   challenger said it checked.
4. SendMessage the analyst: "The challenger's attacks are in `$W/challenge.md`. Answer every attack as your
   assignment's last section says." If the analyst cannot be reached (a resumed session), dispatch a new
   `postmortem-analyst` (model opus): "Read `$W/analyst.assignment.md`. Your plan is written
   (`$W/postmortem_plan.json`); go straight to its last section and answer the challenger's attacks in
   `$W/challenge.md`." Wait for `PLAN REVISED` (the counts conceded / defended / open).
5. The check, now with the challenge:
   ```bash
   python3 "$SK/pm_check.py" --plan "$W/postmortem_plan.json" --evidence "$W/evidence.json" --ticker-dir "$TD" --model "$MODEL" --challenge "$W/challenge.md"
   ```
   (no `--model` without a model). Problems: SendMessage the analyst every line, `PLAN REVISED`, check again. **A
   second failing round stops this name** (`state.py stop --step challenge`), shown to the user.
6. `state.py done --step challenge --facts '{"attacks": <n>, "conceded": <n>, "defended": <n>, "open": <n>}'`.

## Step 8: **render**
The note is written in the work folder and moves into `Post-mortems/` only after the brain accepted the lessons:
`Post-mortems/` is swept, so a note the brain refused must never sit there for the next ingest to file.
1. Write the run's own judgment calls as a JSON list of strings to `$W/calls.json`: the uncovered stretches, a
   missing digest or chart (and why), the chart's notes, the pack's caveats that say something was not measured, the
   catch-up's flags and what the librarian could not anchor, the web counts (blocked, failed, questions no source
   answered). The note prints them beside the analyst's.
2. The note and the PDF, into `$W/note`:
   ```bash
   python3 "$SK/note.py" --plan "$W/postmortem_plan.json" --evidence "$W/evidence.json" --ticker $T --day $DAY --out-dir "$W/note" --rules "$MANUAL/rules.md" --calls "$W/calls.json" --chart "$CHART"
   ```
   (no `--chart` when there is no chart; note.py copies the chart beside the note). It prints `{"md", "pdf",
   "pdf_skipped"}`: `MDN` and `PDFN` are the two file names, `PNGN` the chart's (the PDF may be null: `pdf_skipped`
   says why; tell the user).
3. The lessons, gated. Reuse the snapshot when it exists (a resumed render: it holds the brain from before the first
   attempt); it is removed only after the brain is accepted:
   ```bash
   [ -d "$W/snap" ] || python3 "$LIBB/pages.py" snapshot --brain "$BR" --out "$W/snap"
   python3 "$LIBB/lessons.py" append --brain "$BR" --plan "$W/postmortem_plan.json" --day $DAY --rules "$MANUAL/rules.md"
   python3 "$LIBB/check.py" --ticker-dir "$TD" --before "$W/snap" --writer postmortem
   ```
   `lessons.py append` prints `{"added": n}` (a rerun adds no lesson twice). Add `--model "$MODEL"` to `check.py`
   when there is a model. Problems: go to **Refused** below.
4. Only then the plate's `## Closed` section, checked again:
   ```bash
   VERDICT=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['verdict']['line'])" "$W/postmortem_plan.json")
   python3 "$LIBB/lessons.py" closed --brain "$BR" --day $END --verdict "$VERDICT" --rules "$MANUAL/rules.md" --link "[$PDFN](<../Post-mortems/$PDFN>)" --link "[$MDN](<../Post-mortems/$MDN>)" --link "[lessons](<lessons.md>)"
   python3 "$LIBB/check.py" --ticker-dir "$TD" --before "$W/snap" --writer postmortem
   ```
   The section's date is the closing date (`$END`); its links are relative to `Brain/` and name the files' final place
   (leave out the PDF link when there is no PDF). The verdict line holds no number (pm_check makes sure), because
   nothing anchors the plate. Problems: go to **Refused** below.
5. `brain OK` both times: move the note into place, log it once, clean up, open it:
   ```bash
   mv "$W/note/$MDN" "$W/note/$PDFN" "$W/note/$PNGN" "$PM/"      # only the files that exist
   python3 "$LIBB/pages.py" log --brain "$BR" --kind postmortem --title "$DAY $KIND $START to $END: <verdict.overall>" --day $DAY
   rm -rf "${W:?}/snap"
   open "$PM/$PDFN" 2>/dev/null || start "" "$PM/$PDFN" 2>/dev/null || true   # macOS / Windows; with no PDF, give the Markdown path instead
   ```
   Skip the log line when `python3 "$LIBB/pages.py" last-log --brain "$BR" --kinds postmortem` already prints `$DAY`
   (a resumed render logged it already).
6. `state.py done --step render --facts '{"md": "<$PM/$MDN>", "pdf": "<$PM/$PDFN or empty>", "lessons_added": <n>}'`.

**Refused** (either `check.py` printed problems): put the brain back, keep the snapshot, and send the plan back:
```bash
python3 "$LIBB/pages.py" restore --brain "$BR" --snapshot "$W/snap"
cp -p "$W/snap/plate.md" "$BR/plate.md"     # the safety net for step 4: restore keeps the plate's text outside ## Links
python3 "$SK/state.py" stop --work "$PW" --day $DAY --step render --why "brain check: <n> problems"
python3 "$SK/state.py" undo --work "$PW" --day $DAY --step plan
```
Nothing is deleted in `$PM` (nothing was moved there). The fix is the analyst's plan, not a bare retry of render:
tell the user the problems, then go back to the **plan** step with the problems as the analyst's message (SendMessage
the analyst every line: "The brain refused these lessons or the verdict line: fix them in the plan"; when it cannot
be reached, dispatch a new `postmortem-analyst` (model opus) told to read `$W/analyst.assignment.md`, that its plan is
written at `$W/postmortem_plan.json`, and to fix these problems in it), wait for `PLAN REVISED`, and run step 6.3's check and the steps
after it again (the challenger then sees the revised plan). A second refusal at render on the same day (the log's
`stops` already hold a render stop) stops this name: show the user the problems; do not loop.

The note enters the brain as an ordinary raw source on the next sweep (`Post-mortems/` is swept; its `_work/` is not).

## Report
One section per name, in plain English:
1. The verdict line and the overall cell (earned, bad luck, dumb luck or deserved); the business-or-stock cell.
2. The PDF's path (or the Markdown's, and why there is no PDF).
3. The attribution in one sentence, from `$W/evidence.json`'s `attribution`: what the stock did (`time.total`) and
   how much of it was the market, the group beyond the market and its own (idiosyncratic); for a position also what
   our dollars earned (`exposure`) and the money-weighted return (`trip.mwr`). Numbers from the pack only.
4. The top lessons (keep / stop / start), as written.
5. Every judgment call: the plan's `judgment_calls` (among them the yardstick the analyst used for each outcome: alpha
   against the group, or what a pass's stock did after each Watch version; if `judgment_calls` names none, say that it
   is missing), the librarian's flags and what it could not anchor, the run's own calls (`$W/calls.json`).
6. The open disagreements: every `challenge_replies` entry with `reply: open`, its attack and both sides. They go to
   the user, never blended.
7. The process-change proposals, each with its rule **written out**: `python3 "$SK/rules.py" --ledger
   "$MANUAL/rules.md" R-...` prints each rule's text and book section; quote them, never a bare id. Every rule id in
   anything else you relay (a lesson's rules) is written out the same way. The skill never edits `manual/`: changing
   the doctrine is the user's decision.
8. Anything unmeasured or skipped, and why: the uncovered stretches, the three R's when the pack says they were not
   measured (no consensus EPS on the monitor rows; no TTM fallback in this build), the pack's caveats (survivorship in the group
   before the first universe snapshot, trades inside a week approximated, returns per share and in dollars, not % of
   the book), a missing digest, chart or PDF, a name stopped (where and why, and that a rerun resumes there).

## Failures (spec section 8)
- A preflight stop (no brain, no thesis, not closed, a log that does not net to zero, no thesis before the first
  trade): said in plain English with what to do, and the name is skipped; the other names go on.
- Two failing check rounds for the same agent (pm_check on the plan or after the challenge; the brain check for a
  librarian batch): that name stops and the user sees the problems; a rerun resumes at that step.
- The brain check refuses the lessons or the plate section: the brain is restored from the snapshot (plate
  included), the note stays in the work folder, and the plan goes back to the analyst once; a second refusal stops the
  name.
- A step this skill cannot do is reported as not done, never skipped silently.
