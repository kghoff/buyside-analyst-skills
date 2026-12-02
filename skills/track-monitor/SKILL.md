---
name: track-monitor
description: The weekly upkeep for one or more tickers, run on demand - what happened since we last looked. Catches up the company's documents (new filings, releases, calls) and the sell-side PDFs the user dropped in; measures the week through lib/marketdata (the price against the S&P 500 and the GICS sub-industry basket, model-momentum's equal-weighted members ex-stock; idiosyncratic days in daily sigmas; the group's quadrant); the Street (consensus EPS revisions, rating and target changes, short interest and days to cover, the next earnings date); the distance to the thesis's buy, no-brainer and trim levels; a web read of the period (headlines, analyst and investor views, short reports, trade press); the librarian files it all into the ticker's brain; tripwires that only suggest a next step (/track-review, /model-earnings-before, /write-pitch); a Markdown note and a CSV row in Monitor/. Never writes the model and never trades. Use when the user runs /track-monitor TICKER [TICKER ...] or asks what happened on a name since we last looked.
---

# /track-monitor

```bash
SK="<this skill's base directory>/scripts"      # the base directory is shown when the skill loads
MANUAL="$(cd "<this skill's base directory>" && pwd -P)/../../manual"   # resolves a symlinked install
REPO="$MANUAL/.."; LIBB="$REPO/lib/brain"; SKILLS="$REPO/skills"
RD=$(python3 "$REPO/lib/settings.py" research_dir)
```

The weekly expectations upkeep the book budgets 30-60 minutes per name for: what changed, in the price, the Street,
the documents and the debate, since the last look, and whether that calls for a re-underwrite.
**This skill never writes the model** (the weekly series lives in `Monitor/`, outside it; the model changes only in a
review) and never trades: every tripwire only suggests a step, and running it is the user's call. Judgment skill: the
librarian (a judgment agent) files the week into the brain. Plain English throughout; tell the user every judgment
call. Read `NOTES.md` before changing scripts.

## Requirements
Node.js and `npm install` once in this skill's folder (its Yahoo client). The group comes from the universe snapshot
that `/model-momentum` takes (monthly); this skill never refreshes it.

## Usage
`/track-monitor DXCM` or `/track-monitor DXCM SFM NKE`. Run steps 1-5 for each ticker in turn, then step 6 for all of
them at once (their web researchers run in parallel), then steps 7-10 for each ticker in turn.

For each ticker `T`:
```bash
TD="$RD/$T"; BR="$TD/Brain"; DAY=$(date +%F); W="$TD/Monitor/_work/$DAY"; mkdir -p "$W"
```

## Step 1: Preflight
1. No `$TD` folder: skip this ticker and tell the user to run `/collect-documents $T` first.
2. No `$BR/_ingested.json` (a brain never filled): follow `$LIBB/ingest.md` (that is, `lib/brain/ingest.md`) now with
   `MODE=backfill`, its `W` = `$W/backfill` and `MODEL` as in step 7. It seeds thesis version 1 from the pitch plan
   and asks the user for the position block.
3. `python3 "$LIBB/pages.py" position --brain "$BR"`: when `status` is empty, ask the user once (AskUserQuestion:
   long, short or watch; the default from the pitch's call; for long or short ask for the first fill: date, shares,
   price) and write the answer with `pages.py position --brain "$BR" --set-status <s> --since <date>`, then record the
   first fill with `pages.py trade --brain "$BR" --date <d> --side buy|short --shares <n> --price <p>`; later fills
   the user adds the same way. Never write it without the user's answer. Never ask when `status` is `closed` or the log
   already has trades (the log is the position). `STATUS` = the status.
   Then `python3 "$SK/tripwires.py" plan --brain "$BR" --csv "$TD/Monitor/monitor.csv"`: `run` false: skip this
   ticker and tell the user its `why` (also in the report); otherwise `STATUS` = its `status` (a closing run says so in the report:
   "closing run: the last row before the post-mortem"; it fires no long / short / watch tripwire).
4. `python3 "$LIBB/pages.py" versions --brain "$BR"`: `VDATE` = the newest version's `date` (empty when there is none:
   say so; the since-thesis measures and the levels are then empty, and no review-age tripwire runs).
5. `SINCE` = the `date` from `python3 "$LIBB/pages.py" last-log --brain "$BR" --kinds monitor` (the last run), else
   `VDATE`, else seven days before `DAY` (say which).

## Step 2: Raw catch-up
1. `node "$SKILLS/collect-documents/scripts/gather.mjs" $T --only calls,10-Q,10-K,releases --quarters last2`
   (timeout 600000 ms; on a timeout rerun the same command: it resumes).
2. If `node "$SKILLS/collect-documents/scripts/inbox.mjs" pending "$TD" sellside` lists anything (PDFs, screenshots
   or spreadsheets the user dropped in, broker notes and vendor exports alike), follow collect-documents' SKILL.md
   "Step 4: File sell-side research" (and its conversion step) for them: by the author's tier, the channel in `via`.

## Step 3: The group
`python3 "$SK/members.py" --ticker $T > "$W/members.json"`. It is model-momentum's group (the sub-industry's members
besides the stock, share classes folded; a thin group steps up a level and says why), read from the snapshot as it
is. On any failure it still writes `{"error": ..., "members": []}` and exits 1: tell the user what it says (a ticker
GICS cannot classify comes with the override command: ask the user for the sub-industry, never guess) and carry on.
The fetch then has no members, the group measures (relative to the group, idio days, the quadrant) are empty, and
the note's data notes say "no group measures" and why. `stale: true`: say the membership may be out of date (the
prices are still this week's). `revisions_counted` under the number of members: the quadrant rests on fewer names
than the group (the note says so).

## Step 4: Fetch
```bash
FROM=$(python3 -c "import datetime as d,sys;print(min(d.date.fromisoformat(x) for x in sys.argv[1:] if x)-d.timedelta(760))" "$SINCE" "$VDATE")
MEM=$(python3 -c "import json,sys;print(','.join(json.load(open(sys.argv[1])).get('members',[])))" "$W/members.json")
node "$SK/fetch_week.mjs" "$W" $T --members "$MEM" --from $FROM --since $SINCE
```
Market data only through this script (lib/marketdata). Exit 1 (`error` in `week.json`): tell the user why, skip
step 5 (no CSV row), run step 8 without `--row` (only the tripwires that need no market numbers run) and write the
note with the numbers missing (step 9's second form). A member that failed, or a Street or news failure, is recorded
in `week.json` and said in the note; it does not stop the run.

## Step 5: Numbers
`python3 "$SK/numbers_week.py" --week "$W/week.json" --brain "$BR" --thesis-date "$VDATE" --members
"$W/members.json" --csv "$TD/Monitor/monitor.csv" --out "$W/row.json"`. It only reads the CSV (for the last completed
run's row, where this week's period starts); the row is appended in Step 9, beside the brain's log entry, so a run
that stops before the note leaves neither and the next run covers its days.

Run the monitor after the close or at the weekend: during the session the last bar is partial, and its idio reading
is not redone the next week (the next period starts after that day). Early in the evening some group members may not
have posted the day's bar yet: the row then ends at the last close at least 90% of the group has posted, one day
behind the stock, and its data notes say so; that day is measured next week.

## Step 6: Web researcher (all tickers at once)
For each ticker, write the headlines (an empty list when the fetch failed):
```bash
python3 -c "import json,sys;json.dump(json.load(open(sys.argv[1])).get('news',[]),open(sys.argv[2],'w'),indent=1)" "$W/week.json" "$W/headlines.json"
```
Fill
`references/web_prompt.md` into `$W/web.assignment.md`:

| Placeholder | Value |
|---|---|
| `{MANUAL}` | `$MANUAL` |
| `{COMPANY}` | `company` in `$TD/_manifest.json`, else the ticker |
| `{TICKER}` | `$T` |
| `{SINCE}` | `$SINCE` |
| `{AS_OF}` | `$DAY` |
| `{DRIVERS}` | one line per driver from `python3 "$LIBB/pages.py" drivers --ticker-dir "$TD"` (`- <name>`), else `none recorded` |
| `{DEBATE_POINTS}` | each bull / bear point in `$BR/debate.md` once: its newest entry (the point's status is the newest entry's), kept when that entry says `rising`, one per line, verbatim; else `none recorded` |
| `{HEADLINES}` | `$W/headlines.json` |
| `{OUT}` | `$TD/Monitor/_web/$DAY` |

`mkdir -p "$TD/Monitor/_web/$DAY"`; `grep -o '{[A-Z_]*}' "$W/web.assignment.md"` must print nothing. Dispatch the
`street-researcher` agent (model sonnet): "Read `$W/web.assignment.md` and follow it exactly." With several tickers,
dispatch every name's researcher in one message and wait for every `WEB DONE`. Nothing saved is a finding ("no outside
source this period"), not a failure.

## Step 7: Librarian
1. `cp "$BR/debate.md" "$W/debate_before.md"`.
2. Follow `lib/brain/ingest.md` (`$LIBB/ingest.md`) step by step with `MODE=ingest`, its `W` = `$W/brain`, and
   `MODEL` = the `model` that
   `python3 "$SKILLS/model-ratios/scripts/locate_model.py" --ticker $T` prints (empty when it prints `build`). The
   sweep picks up everything new since the last ingest: the documents from step 2, the sell-side, the web excerpts
   from step 6 and last week's note. The librarian's flags end up in `$W/brain/flags.json`; when step 1 ran the
   backfill, add the entries of `$W/backfill/flags.json` to that list.
3. The debate this week (new or updated bullets):
   `grep -Fxv -f "$W/debate_before.md" "$BR/debate.md" | grep '^- \[' > "$W/debate_new.md" || true`.

## Step 8: Tripwires
`python3 "$SK/tripwires.py" --row "$W/row.json" --previous "$TD/Monitor/monitor.csv" --status $STATUS
--last-version-date "$VDATE" --ticker-dir "$TD" --flags "$W/brain/flags.json" --out "$W/trips.json"`.
Each trip only suggests a step: `/track-review` (a print since the last thesis version, a key driver turning, a
forecast assumption tested (R-909: the librarian found a source that settles the catalyst behind one), a
version 90+ days old; watch at the buy or no-brainer price; long at the trim level, an idio drop beyond 2.5 sigma, a
group flip; short in a group turning confirmed, days to cover rising, short interest past 10% of float) or
`/model-earnings-before` (a print within 14 days), `/write-pitch` (R-909: the librarian found the latest thesis
version resting on a misread assumption, `premise_wrong`) or `/model-street` (a vendor export filed in
`Sellside Research/_Street Data` since the last run, `street_data_new`: the Street Models tab and the brain's
expectations page are stale until it reruns).
A librarian flag counts as a key driver turning only when at least one of its entries is dated after `VDATE`: the
backfill files history the thesis already knew, and that is no reason for a review. A flag whose entries carry no date
still counts (the trip says "undated"). The note still lists every flag, and marks the old ones "(known at the last
thesis version)".

## Step 9: Note
`python3 "$SK/note.py" --row "$W/row.json" --trips "$W/trips.json" --flags "$W/brain/flags.json" --debate
"$W/debate_new.md" --week "$W/week.json" --members "$W/members.json" --status $STATUS --out-dir "$TD/Monitor"`.
Numbers missing (step 4 failed): `python3 "$SK/note.py" --ticker $T --day $DAY --problem "<the fetch error>" --trips
"$W/trips.json" --flags "$W/brain/flags.json" --debate "$W/debate_new.md" --thesis-date "$VDATE" --status $STATUS
--out-dir "$TD/Monitor"`.
It prints the note's path (`<as_of> <T> monitor.md`, Markdown only) and the chart's.

Then, only when the numbers came through, append the row and log the run, together (the CSV and the log never
disagree):
```bash
python3 "$SK/numbers_week.py" --append-only "$W/row.json" --append-csv "$TD/Monitor/monitor.csv"
python3 "$LIBB/pages.py" log --brain "$BR" --kind monitor --title "$DAY note"
```
The next run's period starts here. (When the numbers did not come through, neither is written, and the next run
measures from the last complete one.) A second run on the same day appends a second row with the same `as_of`; the
next week compares with the newest of them.

## Step 10: Report
One paragraph per name, in plain English: the note's conclusion line; the moves (since the last look, since the thesis,
against the S&P 500 and the group); what entered the debate; every flag and tripwire with its rule id, and when one
suggests `/track-review`, that running it is the user's call; every judgment call (the librarian's flags and anything
it could not anchor; members left out and why; a stale universe snapshot; missing fields; how `SINCE` was set); the
note's path.

## Failures (spec 8)
- Yahoo down: the CSV row leaves the missing fields empty and names them in its `missing` column; the note says so;
  the librarian still runs.
- The checker fails twice for the same librarian batch: stop that ticker and show the user the problems (ingest.md
  step 4.4); go on to the next ticker.
- A step this skill cannot finish is reported as not done, never skipped silently.
