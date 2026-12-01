---
name: track-book
description: The book and coverage tracker in <research_dir>/_book.xlsx - every name with a completed pitch (a thesis version in its brain), live on today's price - and the way to log a trade. Book (longs and shorts): price, call, 3-year target and IRR against the 20% hurdle, 12-month reward / risk / R/R, the buy / no-brainer / trim levels and the ladder rung, P/E on the Street's FY1 / FY2, FCF yield after SBC, max size (2% of the book over the risk case, A / B / C conviction), house average cost and return since entry, quadrant, GICS group, ADV, next earnings, a stale flag. Pipeline (watch names), Coverage, Exposure (counts by GICS group), Wedge (long vs short IRR), Calendar (90 days), History. Numbers copied from each model and thesis with source notes; today's price drives every formula; the user's conviction and notes are kept. No capital base: no weights or capital at risk. Also logs a fill said in plain words ("bought 1000 DXCM at 64.10", "sold 200 SFM yesterday at 52", "covered 500 XYZ") into the name's trade log, then refreshes. Code only, no agent. Use when the user runs /track-book, asks for the book, the portfolio, the coverage list, the wedge or position sizes, or tells you about a trade they made.
---

# /track-book

```bash
SK="<this skill's base directory>/scripts"
REPO="$(cd "<this skill's base directory>" && pwd -P)/../.."
RD=$(python3 "$REPO/lib/settings.py" research_dir)
P="$RD/_book.xlsx"; DAY=$(date +%F); W="$RD/_book/work/$DAY"; mkdir -p "$W"
```
Mechanical: code gathers and computes; judgment stays in each name's skills. Plain English; tell the user every
judgment call the report names. Read `NOTES.md` before changing scripts.

## Requirements
Node.js and `npm install` once in this skill's folder. LibreOffice (see the README's setup for your platform): the build
recalculates each name's model in it and verify recalculates the workbook; with none installed the build stops before
gathering anything and says how to install it.

## A trade (when the user tells you about a fill)
1. Read the sentence into ticker, date (today unless said; "yesterday" is fine), side (`buy`, `sell`, `short`,
   `cover`), shares and price. Anything missing or vague ("half", "some", no price): ask (AskUserQuestion), never
   guess. Several fills in one message: one call per fill, oldest first.
2. Read the fill back in one line and run
   `python3 "$SK/trade.py" --ticker T --date D --side S --shares N --price P`.
   `error`: say it in plain words (a malformed number, selling more than held, a long and a short in one log) and stop.
3. Say what it did: the fill; `note` (opening from zero sets the status by the side); `created_brain` (a bare brain,
   no backfill); `in_book` false = the name joins the workbook once it has a pitch.
4. `nets_to_zero`: ask whether to set the position `closed` (AskUserQuestion). Yes:
   `python3 "$REPO/lib/brain/pages.py" position --brain "$RD/T/Brain" --set-status closed`. Never without the answer.
5. Run the refresh below.

## The refresh
1. `~$_book.xlsx` in `$RD`: ask the user to close Excel.
2. `python3 "$SK/build.py" --work "$W" --out "$W/out.xlsx"` (it creates `_book.xlsx` with a README on the first run; one bad name never stops the run: its cells go blank and
   a problem line names why).
   Keep its `sha`. It stops, writing nothing, when Book, Pipeline or History has content but no header row (the row
   with `Ticker`, and `Date` on History, in the first 15 rows), or when `$RD/_book/archive.json` is not valid JSON:
   say the message and let the user fix it. A row or column the user inserted is fine. It recalculates each name's model once in LibreOffice (about a minute a name).
3. `python3 "$SK/verify.py" --workbook "$P" --out "$W/out.xlsx" --work "$W"` must exit 0 (every formula equals the
   Python value, no errors, every other part identical). Look at the PNG of the Book tab.
4. `python3 "$SK/copyover.py" --workbook "$P" --built "$W/out.xlsx" --sha <sha> --archive "$W/archive_pending.json" --to "$RD/_book/archive.json"`.
   It refuses while Excel has the workbook open or when it changed since the build; only after the copy succeeds does
   it move the departed names' cells into `archive.json` (a name already there is never re-dated).
5. Report from `$W/report.json` (keys `book`, `pipeline`, `closed`, `left_out_no_pitch`, `models`, `failed_prices`,
   `stale_prices`, `problems`, `stale`, `archived`, `restored`, `renamed_tabs`), in plain English:
   - the names on Book (longs, shorts) and Pipeline (watch), closed names, and names with a brain but no pitch
     (`left_out_no_pitch`: no thesis version yet);
   - the model each name used and how it was found. `$RD/_book/models.json` (`{"DXCM": "/path/model.xlsx"}`, the
     user's, ticker in any case) wins; else `locate_model.py` picked it. Confirm any located path the user has not
     seen before (it has picked the wrong file: an example model in a worktree); a wrong one goes in `models.json`;
   - every `problems` line (a missing level, price at the call, status, monitor row, model), each ticker by name.
     Among them: a status that is not one of long / short / watch / closed (shown on Pipeline, never matched loosely:
     the user fixes `Brain/thesis.md`); a watch whose call is Short (shown with the long formulas, P-6); a
     `models.json` path that does not exist; `could not gather (...)` (an unexpected error: the row is blank);
   - every failed price (`failed_prices`): that name's price-driven cells are blank. Prices are the last price: during
     market hours that is intraday, and the note on the price says so;
   - every old price (`stale_prices`, ticker: date): the last price is more than 3 calendar days old (a halted,
     delisted or renamed ticker); its cells use it, so say so;
   - the stale names (`stale`): the price moved more than 10% since the call, or the call is over 90 days old;
     suggest `/track-review`. The call's price and date come from the newest thesis version, not from SUM;
   - `archived`: tickers that left the book, whose conviction and notes go to `$RD/_book/archive.json` at the
     copy-over; `restored`: tickers back in the book whose archived conviction and notes were written back;
   - `renamed_tabs`: tabs with the Book headers under another name (a renamed Book or Pipeline). Tell the user their
     conviction and notes there were not carried (only the Book and Pipeline tabs are read), and a new tab was built;
   - a reminder to open the workbook in Excel (formulas recalculate on open).

## Not built (say so when asked)
Anything that needs a capital base: weights, capital at risk, exposure caps by group (R-057), position against daily
volume (R-297), the take-cover trigger (R-298).
