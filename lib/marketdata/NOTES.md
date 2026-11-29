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
- **Dating:** one folder per accepted refresh in `<research_dir>/_gics/`, kept (a same-day second refresh replaces that day's folder), with each page's Wikipedia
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
