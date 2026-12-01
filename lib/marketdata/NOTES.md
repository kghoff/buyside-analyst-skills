# lib/marketdata: notes

## GICS (2026-11-29)
Why it exists: the book reads the market by GICS (R-050: industry group = trade wind; sub-industry = comp set and
relative-rank universe; sector = regime only), and decision C12 starts every comp list from the sub-industry. The
user's K line on C12: GICS groupings change, so the data must be dated and refreshable.

- **Free source:** Wikipedia's S&P 500 / 400 / 600 lists (sub-industry names for about 1,500 names) joined by name to
  Wikipedia's GICS page (codes for all four levels). The join is exact after normalizing case, spaces and "and"/"&";
  a name that does not join stays null and is listed. Never guessed: a wrong sub-industry puts the wrong names on a
  comp sheet.
- **Outside the S&P 1500:** `not_classified` (the user's call, 2026-11-29; Yahoo's industry scheme is not GICS). The
  calling skill asks the user; `gics-cli.mjs override` remembers the answer, labelled "user-supplied", never counted
  as an official member.
- **Dating:** one folder per accepted refresh in `<research_dir>/_market/gics/`, kept (a same-day second refresh replaces that day's folder), with each page's Wikipedia
  revision id. Lookups refresh first when the newest is over 35 days old; when that fails they answer from the old
  snapshot flagged `stale`. Dates are New York dates: 35 days old is fresh, 36 refreshes.
- **Revisions:** the revision ids are read first, then each page is fetched at that revision (`oldid`), so the id the
  snapshot cites is the text that was parsed.
- **One attempt per run:** a process tries to refresh once, and every lookup in it shares that answer (success or
  failure). A lookup never refetches five pages, and with Wikipedia down it does not wait out the retries each time.
- **Sanity gate:** a refresh with any list under 90% of its size, under 150 sub-industries, other than 11 sectors or
  over 2% unjoined names is kept as `<date>.rejected/` and not used. A refresh rejected today is not retried until
  `refresh --force`; lookups say why they are stale and name that command.
- **Rows the reader can't read:** listed in `problems` and counted toward the 2% gate. An unclosed `{{` in one row
  cannot swallow the rows after it.
- **Tickers:** kept in dot spelling. BRK-B is read as BRK.B in lookups and overrides; answers carry `ticker: "BRK.B"`
  (the CLI's `lookup` output is keyed by the spelling asked, upper-cased).
- **Two lists, one ticker:** Wikipedia lags index migrations (CORT, EAT, FORM were in both the 400 and 600 lists on
  2026-11-29); the larger index is kept and the answer says so.
- **Provider:** an adapter may answer `classification`, `members`, `hierarchy`; the overrides sit on top.
- **Answer shapes** (the front desk's three answers; an adapter answers in these shapes or `{cannot: ...}`):
  - `classification(ticker)`: `ticker` (dot spelling), `as_of`, `stale`, `stale_reason`, then by `status`:
    - `official`: `index`; `sector`, `industry_group`, `industry`, `sub_industry` each `{code, name}`; `source_note`
      ("Wikipedia <page>, rev <id>"); `note` when the ticker is in two lists. A sub-industry name that did not join
      has null `code` and null upper levels, and the row carries a `problem`.
    - `user`: the same levels from the override, `note` "user-supplied <date>: <source>", and `replaced` (the answer
      it replaced, null if it was `not_classified`).
    - `not_classified`: `reason`.
  - `members(level, code, {include_user})`: `{level, code, name, as_of, stale, stale_reason, members: [{ticker,
    security, index, status}]}`; `status` is `official`, or `user` (with `note`, null `security` and `index`) when
    `include_user` is set.
  - `hierarchy()`: `{as_of, stale, stale_reason, rows}`, each row `{sector, industry_group, industry, sub_industry}`
    as `{code, name}`.
- **Crash leftovers:** a crash between the two renames of a same-day replace can leave a `.old-*` folder holding that
  day's snapshot. Readers ignore it and fall back to the previous day. Delete it, or rename it back to the date, by
  hand.
- **CLI exit codes:** `gics-cli.mjs` exits 0 whenever it answers, including a refresh that failed but has an older
  snapshot (the answer says so). It exits 1 only with no snapshot at all, or on a usage error.
- **Tests:** fixtures are trimmed pages from pinned revisions (`tests/fixtures/gics/revisions.json`, `trim.mjs`);
  `tests/gics-live.test.mjs` checks the live pages under `run-tests.sh --full`; `tests/gics-guard.test.mjs` fails if a
  skill script reads Wikipedia or `_gics` itself.

## The universe (2026-11-29)
Why it exists: the book's neighborhood (R-050 to R-056) measures a stock's group against the S&P 500 on three
measures (12-1 and 3-month relative return, revision breadth with the 3-month change in aggregate NTM EPS). That needs
prices and consensus estimates for every member of every group: roster D-e, and D-c across the group (model-consensus
band 6 already has D-c for one ticker). Spec: `docs/superpowers/specs/2026-11-29-universe-and-model-momentum-design.md`.

- **Universe:** the S&P 1500 since 2026-11-30: today's official S&P 500, 400 and 600 members from the GICS layer
  (the user's choice; the S&P 500 alone left thin groups needing extras). A ticker in two lists (an index migration)
  is one member: the GICS layer keeps the larger index; failing that, the first list seen. Each snapshot's
  `tickers.json` records each member's index and every `read()` row carries `index` ("S&P 500" / "S&P 400" /
  "S&P 600"; null for extras and for snapshots taken before 2026-11-30, which did not record it). Refresh refuses
  any other `--index` before fetching or writing anything: every read serves the store's snapshot as "the universe",
  so a different index in the same store would quietly become it (`allowOld` is a test-only escape that writes the
  older S&P 500 shape). Every answer carries the survivorship note: free data has no membership history, so past
  group returns leave out the names that dropped out and are biased up.
- **The switch rule:** a snapshot of a different universe than the one being built is never "young": the first
  S&P 1500 refresh runs at once even though the 2026-11-29 S&P 500 snapshot is young. Older S&P 500 snapshots
  stay as dated history and still read; their `universe` says "S&P 500".
- **Contents (raw only):** 10 years of daily close (P/E) and adjusted close (returns) per ticker; Yahoo's earningsTrend
  for the current and next fiscal year (consensus now and 7 / 30 / 60 / 90 days ago, up / down counts over 7 and 30
  days, analyst count, the year's end date); price, shares, market cap, trailing and forward EPS and P/E. No NTM
  blend, breadth, basket or quadrant here: those are model-momentum's (and market-model's own S&P 500 blend, from
  `read --no-prices`; it fetches ^GSPC and ^TNX itself through this layer, `skills/market-model/scripts/fetch_market.mjs`).
- **valuation.dividend_yield** (2026-11-30, for market-model): Yahoo's summaryDetail.dividendYield as a decimal; 0
  when the module came back without it (a non-payer); null when the module is missing. Snapshots before 2026-11-30
  have no such key.
- **Benchmark:** `^SP500TR` (S&P 500 total return; checked live 2026-11-29); SPY's adjusted close when it has no bars.
  No benchmark = no snapshot (relative returns would be meaningless).
- **Why prices are refetched in full each month, not appended:** Yahoo's adjusted close is rebased on every dividend,
  so an appended series would join two different bases. A full 10-year pull is about 0.2 s per ticker.
- **Why snapshots are kept forever:** consensus estimates cannot be fetched for a past date. Each monthly snapshot is
  also the start of the point-in-time NTM history (roster D-b) for the whole universe; the group's forward P/E history
  builds from it.
- **Dating, resume, gate:** New York dates; a read is stale over 35 days; the monthly job skips a snapshot under 25
  days old. A run writes `.partial-<day>/` one ticker at a time and resumes it the same day (an earlier day's partial
  is discarded: estimates from two days would mix). Only a row with both its prices and its quote counts as done, so
  a resume refetches the failures too. Gate: under 95% of members with prices or 85% with an EPS trend is
  `<day>.rejected/`, never read as data, and not retried that day without `--force`; the partial is kept, so that
  `--force` refetches only the failed tickers (an accepted snapshot removes it).
- **Stale prices are never served as current:** `prices/<T>.json` keeps the last series that arrived, so a ticker
  whose price fetch failed this run still has last month's file. Each snapshot's `tickers.json` records, per member,
  the last price date this run fetched (or null) and its problem lines; a read gives that member `prices: null`,
  `last_price: null` and its `problems` (every member row carries its own problem lines, so a null always comes with
  its reason). Extras rows follow the same rule.
- **Rejections show in reads:** `read()` and `status()` list `rejected: [{day, reasons}]` for rejected days newer than
  the snapshot served (up to `as_of` for a historical read), and `stale_reason` names them and the
  `refresh_universe.mjs --force` command, even when the served snapshot is young enough not to be stale.
- **Staleness of a historical read** is measured from the requested `as_of` (from today without one): a backtest asks
  whether the snapshot was current then, and measuring from today would flag every past read stale. Extras rows carry
  their own `age_days` and `stale` by the same 35-day rule. `as_of` before the first snapshot says so and names the
  first day (the CLI exits 1).
- **Circuit breaker:** 15 tickers in a row failing both their price and quote fetches means Yahoo is blocking, not
  that 15 names lack data; the run stops, writes no snapshot (so nothing is rejected), keeps the partial and says to
  rerun later with `--force` (a young older snapshot would otherwise make the rerun skip).
- **Extras:** tickers outside the S&P 1500 (a thin group's neighbours, for model-momentum; now rare) are fetched on
  demand into `extras/<day>/`, not gated, labelled `extra` with their own date (and `index: null`) in every read.
- **Who fetches:** `lib/` has no Yahoo client (each skill brings its own), so the refresh entry point is
  `skills/model-momentum/scripts/refresh_universe.mjs`; the monthly job (`schedule.mjs install`: launchd on macOS, a
  Task Scheduler task running monthly.sh in Git Bash on Windows) runs it.
  The job runs the first `node` on PATH outside a Homebrew Cellar folder (`/opt/homebrew/bin/node`, not
  `process.execPath`, which is a versioned Cellar path that `brew upgrade` deletes) and gets a PATH of its own (launchd
  gives a job almost none). `install` refuses from a git worktree (its `.git` is a file): the job would run a folder
  that is removed after the merge; install from the main checkout.
  Reads go through `universe-cli.mjs` (Python) or `universe.mjs` (Node); `tests/universe-guard.test.mjs` fails if a
  skill script names the store folder itself.
- **Timing:** the S&P 1500 takes about 25 minutes (about 1,500 tickers at the measured 0.9 s each). Measured on the
  first live run (the S&P 500, 2026-11-29): 503 tickers in 7 min 42 s (about 0.9 s a ticker with the 0.2 s gap), no throttling; 503 with prices, 501 with estimates (FOX and L have none on Yahoo). Yahoo's sharesOutstanding is per share class (GOOG 5.58bn + GOOGL 5.89bn), so model-momentum's share-class fold sums them correctly; its marketCap is the whole company on each class (unused).

## News headlines (2026-11-30)
- **news(ticker, n):** Yahoo search's news list (`title`, `link`, `publisher`, `providerPublishTime`), asked with
  `quotesCount: 0`; headlines only. The article is fetched by an agent (track-monitor's web researcher), never here.
  Replay cases `week-dxcm` and `week-bad` (recorded 2026-11-30) run track-monitor's `fetch_week.mjs` through it; the
  record / replay clients log and serve `search` like the other calls.
