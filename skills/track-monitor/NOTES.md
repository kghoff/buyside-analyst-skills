# track-monitor: notes

Spec: `docs/superpowers/specs/2026-11-30-track-upkeep-design.md` section 4 (approved 2026-11-30). Book: Understanding ›
Building and Keeping Expertise ("getting in the flow"); Expectations › Numbers and Narrative; Owning › When to Sell,
The Group Overlay, Signal or Noise?

## Why it is built this way
- **It never writes the model (U-9).** The weekly series lives in `Monitor/monitor.csv` and the weekly notes; the model
  changes only in a review (`/track-review`). No step may call a workbook writer (`tests/test_docs.py`).
- **Judgment skill, one judgment agent: the librarian (U-14).** Its tags (driver, thesis point, bull / bear, new or
  returning, the narrative stage) are where pattern recognition starts. It runs through `lib/brain/ingest.md`, the one
  procedure both track skills follow; `lib/brain/check.py` gates every batch.
- **The web researcher reuses the street-researcher persona** (a mechanical role: it fetches and quotes) with its own
  assignment, `references/web_prompt.md`; it reads only core.md's one-page summary.
- **Code computes, the agents only judge.** The numbers, the tripwires and the note are code; nothing in them is typed
  by an agent.

## The group (P-4)
- `members.py` imports model-momentum's `group.py` (and `compute._sub`, `momentum.group_revisions`) live, so the
  monitor's basket is model-momentum's: the sub-industry's members besides the stock, share classes folded, a thin
  group stepping up a level. Run both suites after changing either.
- Membership comes from the monthly universe snapshot, which the monitor never refreshes (about 25 minutes); the
  prices are fetched fresh each week by `fetch_week.mjs`. A stale snapshot only changes who is in the basket, and the
  note says so.
- The model-momentum folder is appended to `sys.path`, not prepended: it has its own `note.py`, which must not shadow
  this skill's.

## The numbers (`numbers_week.py`)
- **The period** ("since the last look") starts at the close on or before the `as_of` of the last completed run's row
  in `monitor.csv` (dated on or before SINCE): last week's run already saw that close, so no day is counted in two
  weeks and none is missed. The row is written in Step 9 with the brain's monitor log entry, never in Step 5: a run
  that stops after the numbers but before the note would otherwise start next week's period at a row nobody read.
- **Run after the close or at the weekend.** During the session the last bar is partial (Yahoo's intraday bar); the
  next week's period starts after that day, so its idio reading is never redone with the full close. With no
  earlier row (a first run) it starts at the last close before SINCE (the last monitor log entry, else the thesis
  date). The since-thesis and year-to-date returns run from the last close before their start dates.
- **The row's end date: the last close most of the group has posted** (house line, user, 2026-11-30). On DXCM's first
  live run (the evening of 2026-11-30) 10 of 33 members had no bar for the day while the stock and the S&P 500 did;
  the windows ended at the stock's last close, so those 10 were left out of every short window (since, since-thesis,
  year to date, 3-month) and the group return rested on 23 names. Now the row ends at the latest of the stock's last 5
  closes that the benchmark has and at least 90% of the priced members have; with none, at the stock's last close.
  90%, not all, so one halted or stale member (DXCM's ITGR, last bar 2026-11-16) cannot hold the whole row back; it is
  left out and named as before. Everything in the row is measured to that day: as_of, the price, the windows, the
  distances to the levels, the idio days, and the 3-month and 12-1 group windows (this replaces the earlier cut at the
  stock's last close, which handled only the index posting a day early). When the end is before the stock's last bar
  the data notes say "measured to <end>, the last close most of the group has posted (the stock has <last>)". The
  next period starts after the row's as_of, so the stock's late day is counted next week, not lost. The two numbers
  are `END_SHARE` and `END_LOOKBACK` in numbers_week.py.
- **A first run flags idio days only in the last 7 calendar days** (house line): its period may run back months to the
  thesis, and flagging every old drop would set off the long tripwire for moves the thesis already knew. The note's
  data notes say so. A run whose period has no close yet (SINCE after the last bar) flags nothing.
- Relative moves are R-051's (1 + stock) / (1 + benchmark) - 1, against the S&P 500 total return (`^SP500TR`, SPY when
  Yahoo has none) and the equal-weighted group basket.
- **Idio days (R-274, R-175):** the stock's daily return minus beta x the basket's, in daily idio sigmas. Beta is on the
  104 weeks before the period; the sigma is the idio series' daily standard deviation over the 252 trading days before
  the period, so the week's own moves do not dilute it (model-earnings-after also measures a print against the days
  before it). The annual idio vol in the note is the daily sigma x 15.87.
- **Beta here differs slightly from the Momentum tab's.** model-momentum measures beta on the 104 weeks to its snapshot
  date; the monitor measures it on the 104 weeks before the period, so the period's moves do not feed the beta they
  are judged against.
- **The quadrant (R-052)** is model-momentum's: this week's 3-month and 12-1 group moves against the S&P 500 and the
  snapshot's group revisions (the snapshot is the only source of the neighbours' estimates). The short tripwire R-056
  reads it.
- **Missing data (spec 8):** a member, Street or news failure leaves its fields empty, names them in the CSV's
  `missing` column and says so in the note. When the stock or the benchmark cannot be fetched there is no CSV row: a
  row of blanks would hide next week's group flip (the tripwires compare with the newest earlier row).
- `monitor.csv` refuses to mix column sets: when the columns change, move the old file aside.

## The tripwires (`tripwires.py`)
Each only suggests a step; none acts. The book's lines: R-214 / R-215 (buy and no-brainer), R-301 (trim, a key driver
turning), R-055 (group flip, longs), R-056 (a short's group turning confirmed), R-320 (10% of float short; days to
cover). **House lines** (the user approved them in the spec review, 2026-11-30, except where marked): the 90-day
review age, the 2.5-sigma idio line (2 sigma until the user chose 2.5 on 2026-11-30), the 14-day earnings window (around the book's "about fourteen days", R-269), the
7-day window for idio days on a first run, and days to cover rising week on week (labelled "R-320 (rising: house
line)"; added in the chunk review).
- **How often the idio line fires:** at 2.5 sigma a one-sided drop has about a 0.6% chance a day, so with normal
  returns a long sees one about once in 30 weeks from noise alone (fat tails make it somewhat more often); at 2 sigma
  it was about once in 8-9 weeks, too many /track-review suggestions for a book of longs (user, 2026-11-30). The line is one constant, `FLAG_SIGMAS` in numbers_week.py (tripwires.py reads it).
- The long group flip uses model-momentum's boundary (`momentum.flip`: previous > 0 >= now). The short side reads the
  quadrant turning confirmed (R-056), not a 3-month flip, so it has no mirror.
- The "previous" row is the last completed run's: the newest dated on or before SINCE (that run's log day) and before
  this run's last bar. The row is appended only in Step 9, beside the monitor log entry, so the CSV and the log agree;
  the date cap is a second guard against a row from a run that never logged.
- R-056 on the first monitor row (no earlier row at all): a short already sitting in a confirmed group is flagged
  once.
- "Days to cover rising" compares Yahoo's `shortRatio` with the previous row's.
- Prints since the version are the distinct dates of the release PDFs in `Press Releases/` after the version's date
  (collect-documents saves one file per 8-K exhibit, so `... release 2026-01-12.pdf` and `... 2026-01-12 EX-99.2.pdf`
  are one print). **Decided by the user (2026-11-30):** a preliminary-revenue release (DXCM's January one) counts as a
  print.
- **A key driver turning counts only when it is news to the thesis** (user, 2026-11-30, after SFM's first live run):
  a librarian flag sets off R-301 only when at least one of its entries is dated after the latest thesis version
  (`--last-version-date`). On SFM the backfill, filling an empty brain from history, flagged four guide changes from
  before the 2026-11-29 version, and each suggested a review of something the thesis already knew. The date is the
  first YYYY-MM-DD in each entry (flags.json entries read "<page>: <date and first words>"). A flag with an entry that
  carries no date still counts (fail open), and the trip says "undated". With no thesis version every flag counts.
  The note's Flags section still lists every flag (it is the librarian's reading) and marks the old ones "(known at
  the last thesis version)", so the reader sees why they did not make the conclusion suggest a review.
- Without numbers (the fetch failed) only the print, driver and review-age tripwires run.

## The note (`note.py`)
`note.py` imports `numbers_week` (for the R-274 divisor and the benchmark names), so it needs model-momentum's scripts
beside this skill, like the numbers do.

Conclusion first: `**Review suggested:** ...` when any trip suggests `/track-review`, else
`**Nothing to do this week.**`; other suggestions (`/model-earnings-before`) on the next line. One chart since the
thesis date: the stock's price, the equal-weighted group and the S&P 500 (total return), rebased to 100, with buy and
trim drawn where the stock's price would reach them. matplotlib with the Agg backend.

This week's note is ingested by the librarian on the next run (it is written after the librarian, because it reports
what the librarian filed).

## Not yet
- No recorded replay case for `fetch_week.mjs` in `tests/marketdata-replay.test.mjs`: recording one needs a live Yahoo
  call, which waits for the user's OK. `tests/fetch.test.mjs` pins the shapes with a fake front desk.
- The backfill's thesis version 1 comes from `lib/brain/thesis.py` (write-pitch's chunk of this build).
- **A tested assumption (R-909, user 2026-11-30):** the librarian files the forecast's own assumptions on the brain's
  `assumptions.md` with the catalyst that tests each, and flags `assumption_tested` when a source settles one. It
  suggests `/track-review` under the same rule as a turning driver: only when an entry behind it is dated after the
  thesis version.
- **A misread premise (R-909, user 2026-11-30):** `premise_wrong` (the librarian found the latest thesis version
  stating our base wrong, as DXCM's v2 did on CMS) suggests `/write-pitch`, not a review: the evidence has not moved,
  the pitch misread our own files. It counts whatever its entries' dates, because the file that settles it (the
  forecast write-up) is usually older than the version it corrects.


## The trade log and the closing run (P-5)
The position block is a trade log, so the side follows the shares held (exact Decimal math, `pages.shares_held`), not
the typed status. A log that nets to zero runs one more time, so the last sale gets its own monitor row (the
post-mortem reads the price path from those rows); the run fires no long / short / watch tripwire, because a trim or
buy suggestion on a position we no longer hold is noise. Once a row is dated on or after the last trade, or the status
is `closed`, the name is skipped with a line in the report. This lets the user record the last sale, run
`/track-monitor` and set `closed` in either order. `tripwires.py plan` decides this in code, so the skill never guesses.
A closing run can repeat once when the row's `as_of` falls a day behind the sale (the group-posting rule); it is
harmless, and the post-mortem's 7-day gap check covers it.
