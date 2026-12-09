# /model-consensus: notes

## Data sources (tested 2026-11-12)
- Yahoo via `yahoo-finance2` (quoteSummary `upgradeDowngradeHistory`, `earningsTrend`, `recommendationTrend`,
  `financialData`, `price`; `chart` for splits). The raw `query1/2.finance.yahoo.com` crumb route was rate-limited
  ("Too Many Requests"); the library route worked. Rating history goes back about 14 years with prior/current targets.
- Nasdaq `api.nasdaq.com/api/analyst/<T>/earnings-forecast` and `/ratings` (Zacks data): more periods (EPS only) and
  the covering-broker list. Optional.
- Not fetched: Finviz (empty page to scripts), Google Finance and Koyfin (no API; paid scrapers only). But a page the
  user prints or screenshots into Sellside Research is read: collect-documents converts it to Markdown tables, and
  `supplement.py` (firms of type `aggregator`, newest page per firm within 90 days) turns them into broker actions
  and consensus figures (`W/supplement.json`). build.py adds a broker row when Yahoo has no action in 12 months for
  that firm and replaces Yahoo's row when the page's action is newer (SFM 2026-11-25: Yahoo still had BofA at Buy
  from February while the page carried its 2026-10-29 downgrade; six covering brokers were missing from Yahoo
  altogether). Cell notes name the page and line. One "Consensus per <firm> (<date>)" row per page sits under the
  Street low / high row. The rating log, the average-target line and the snapshot history stay Yahoo-only: a page is
  a point in time, not a history. Unknown broker names on a page are skipped and reported, never guessed.
- Each broker's own estimates have no free source (FactSet, LSEG I/B/E/S, Visible Alpha are paid). They come only from
  reports the user drops into Sellside Research. The broker table's columns line up so a paid feed could fill them later.

## Decisions
- Covering = a Yahoo rating action in the last 12 months, plus analyst firms Nasdaq lists as covering (ratings.nasdaq_covering). Nasdaq-only firms get a broker-table row with rating/target blank and a note, and their reports are read for estimates.
- Firm types: bank / independent / specialist (analysts), rating shop / quant (separate box), other (non-research contributors such as "Company Forecast", kept out entirely). Rating buckets: Buy / Hold / Sell / Unrated (Not Rated, Suspended...).
- Post-split targets: Yahoo sometimes leaves the old target in pre-split dollars on a firm's first action after a split; ratings.py detects and fixes that. Yahoo "Adjusts" actions are labelled Maintains.
- Snapshot block Buy/Hold/Sell counts (Yahoo recommendation trend, all contributors) differ from the broker table's counts (firms with an action in 12 months); explain in the report if the user sees both.
- Chart: LibreOffice draws #N/A marker values as 0 (red row along the axis in the PNG); Excel leaves gaps. Not a bug.
- verify.py writes consensus.png (whole tab, very tall) and consensus_top.png (top section; read this one).
- Stale estimate = report more than 3 days older than the firm's
  last action, or 90+ days old. build.py recomputes it from the current snapshot on every build (estimates.is_stale),
  ignoring the flag stored in estimates.json, so a rerun weeks later greys out reports that have aged.
- Period mapping: estimates.py cut writes each label's period end date (Yahoo endDate for 0q / 0y / +1y) into
  estimates_plan.json "periods"; the reader maps a broker's columns by end month and gives each eps / revenue value
  a `period_end` ("YYYY-MM"); check rejects one more than 1 month off the label's end, and notes "period end not
  stated" when it is missing (accepted).
- Currency: revenue headers use the reporting currency (Yahoo financialData.financialCurrency), "($M)" only for USD.
  When it differs from the price currency (ADRs such as TSM, SAP) the P/E rows are left blank with a note, the price
  label says so and the summary warns. Upside is kept: Yahoo targets are in the price currency.
- Share-class tickers: Yahoo wants BRK-B (BRK.B returns an empty object, no error), Nasdaq wants BRK.B. fetch.mjs maps
  X.Y to X-Y for Yahoo only; foreign suffixes (SAP.DE) are untouched. No price, history or trend = exit 1, nothing
  written.
- verify.py reads the built tab itself: every typed number (number or date, not a formula) needs a note unless its
  block has a header note (layout.json "header_noted", written by build.py: row numbers, average-target helper, log,
  snapshots); typed numbers must be blue (stale broker estimates grey, layout.json "stale"), formulas never blue.
  The user's variance block (layout.json "user") is skipped.
- Dates are New York trading days (Yahoo stamps UTC).
- Targets before a split are divided by the split ratio (Px Data closes are split-adjusted).
- Average-target line: per day, mean of each covering analyst's latest target, typed (a formula for "latest target
  per firm as of each day" would be unreadable); a header note says how.
- Downgrade markers are red diamonds: Excel has no downward triangle.
- Variance table: the user's labels and inputs (columns B-H) are read from the old tab and written back; the variance
  formulas (I-K) are regenerated unless the user typed over one (a value, or a formula other than the skill's): then their
  cell is kept and named in the warnings. Same-sheet references inside the block move with it. A rerun puts the tab
  back at the position the user gave it.

## Limitations
- Fiscal year labels come from Yahoo's year-end month (the month of the "0y" period end; periods.fye_month), not from
  the MOD tab's end dates (the spec's "MOD end dates within 7 days" was not built). A year is named by the calendar
  year it ends in (a year ending Feb 2025 = FY 25; a 52/53-week year ending in a month's first week counts as the
  month before). Some retailers name it the prior year; build.py warns when the next-quarter label isn't a MOD
  column label, which is the only cross-check against the model.
- Yahoo's history covers the firms Yahoo's feed tracks; a covering broker missing there shows up only in Nasdaq's
  broker list (reported, not in the table).
- Rating shops are rarely in Yahoo; the box fills from the user's tier-2 reports.
- Consensus history starts with the first run; earlier revisions are not recoverable from free sources.

## DXCM baseline (2026-11-12, end-to-end on a copy of the DXCM model)
- 20 analyst firms with a Yahoo action in 12 months + 7 listed only by Nasdaq (Baird, Jefferies, Leerink Partners,
  Oppenheimer, Raymond James, William Blair, Wolfe Research); 18 Buy / 2 Hold / 0 Sell; average PT $92.00 vs Yahoo
  mean $98.58; price $81.25.
- Broker estimates from reports: J.P. Morgan (2026-10-29: Q4 26, FY 26, FY 27 EPS and revenue), BofA (2026-10-30:
  FY 26, FY 27). William Blair's only report (2025-10-17 deep dive) has no EPS/revenue table. 19 values typed, 0
  rejected. Rating-shop box: Argus, CFRA, Morningstar, LSEG StarMine, Schwab, SmartConsensus.
- 188 rating actions in the 5-year log; verify PASS, 5,433 formula cells; rerun kept typed variance inputs.
- MDT (April year-end) on a copy: labels Q2 27 / FY 27 / FY 28, 21 analysts + 5 Nasdaq-only, verify PASS.

## Formatting (house style, from hand edits on the DXCM tab, now built in)
- "Price:" (bold) sits in E3, right next to the price in F3; any currency caveat goes in G3.
- The broker table's column headers (Type .. Estimates from) are repeated in a blue header row right above the
  consensus rows (A and B blank, 32 pt tall).
- Header rows sized for their wrapped text: rating-shop box 34, chart data headers (R-V) 34, log 17, snapshots 51.
- A numeric rating-shop score (e.g. StarMine's 7) is written as a number, not text.

## Book alignment (2026-11-28)
- **Variance shading.** The variance block's level rows (any label `is_bps` says is not a margin, growth or rate)
  get conditional formats on I:K: beyond +/-20% (`VAR_FLAG`) a dark fill, then at or beyond +/-5% (`VAR_BAND`) green /
  red; the flag rules come first so they win. bps rows are never shaded. The same rule as SUM's Street variance, but
  the thresholds sit in the rules (this tab has no house-input cells; SUM's are yellow). A note on the variance
  header row says so. Shading is per row and follows the label, so a user's own level row is shaded too.
- **Which E.** The consensus mean / high / low EPS cells and the snapshot block's "EPS mean" header carry a note:
  Yahoo's consensus is each analyst's own basis, usually adjusted (non-GAAP, SBC added back); Yahoo does not say
  which. The row labels are unchanged (model-earnings-before finds "Consensus mean" by exact label).
- **Revisions band (2026-11-29, R-152: revisions drive prices; track direction, not level).** Band "6. CONSENSUS
  REVISIONS" sits below the snapshot block, one blank row down: model-summary, model-short and
  model-earnings-before walk the snapshot block's column A down to the first blank cell, and read "<Metric> mean"
  headers only on the snapshot header row, so the band disturbs neither. Columns A-L only (R-V hold the rating
  chart's data, which runs about 1,250 rows down). One row per period of the latest snapshot (0q, +1q, 0y, +1y):
  Yahoo epsTrend now / 7 / 30 / 60 / 90 days ago, % change over 30 and 90 days as formulas, and epsRevisions up /
  down over 7 and 30 days as printed. Yahoo's counts are not always nested (DXCM FY 26 on 2026-11-12: up 14 in 7
  days, 12 in 30), so none is derived from another. The % change divides by ABS(earlier figure), so the sign is
  the direction even when EPS is negative. Yahoo's downLast90days is left out (usually null).
- **Revision-history chart.** EPS consensus by date for this year and next (the latest snapshot's 0y and +1y
  labels): every snapshot's epsTrend.current plus the latest snapshot's four lookbacks, dated snapshot date minus n
  days. One point per date; an actual snapshot beats a lookback on the same date (it is what the Street printed that
  day). Older snapshots are matched by fiscal label, not Yahoo's period code, so a line stays one fiscal year across
  the year roll (before the roll, this year's FY was the +1y). Snapshots without epsTrend are skipped and counted
  (summary `revisions.skipped_no_trend`). Data in X-AA (W blank), chart under the revisions table in A-L, lines with
  point markers on a monthly date axis. EPS only: Yahoo has no revenue trend. When a paid provider is wired into the
  lib/marketdata provider slot, it can supply longer point-in-time consensus history (revenue too) here.
- **Variance-table ownership.** model-consensus writes the skeleton and never fills it; model-earnings-before fills
  it for the print being previewed (asking first if the user typed in it). SKILL.md said "never fill it" without
  naming who does; reworded.

## Street Models and vendor consensus (2026-12-02)
- The variance table's three "(key driver)" rows link the Street Models tab (/model-street) rather than typing the
  vendor's numbers again: one source of truth for driver-level consensus (the tab carries the typed value and its
  file / sheet / cell note); the Consensus tab only links it, so a rerun of either skill keeps them in step. Internal
  links MOD through compare.json's cell record; without that record the row links the tab's own Ours cell.
- Which rows are ours to refill: a label still "(key driver)", or a row whose Consensus cell links Street Models and
  whose label is one the tab still has. Anything else in those rows is the user's and is carried as before.
- Vendor snapshots live in `W/vendor_snapshots/`, not `W/snapshots/`: build.py loads every file in snapshots/ as a
  Yahoo-shaped snapshot. The table compares the two most recent of the newest vendor; periods match MOD labels with
  or without the forecast E (vendors print none).
- An estimate vendor (a Canalyst-style model) is never a consensus snapshot: it is one house's view (R-163).

## The variance table is filled, not a skeleton (2026-12-02, the user)
The user asked for Revenue, revenue growth, gross margin, operating margin, FCF and EPS to come from the forecast
rather than be typed. Internal cells link MOD (street.standard_fill finds the rows by label within section, the
modrows copy); consensus revenue and EPS link this tab's own Yahoo mean row; consensus growth divides that by last
year's actual in MOD; consensus margins and FCF exist only on the Street Models tab (Yahoo has none), so they link it
when present and stay empty otherwise. Basis: non-GAAP where both MOD and the vendor carry it (R-163, apples to
apples); EPS by evidence when cached values allow (the MOD row closest to the Street's FY mean). A cell the user types
is theirs: looks_generated() tells a link from a typed value, so reruns regenerate links and keep typed cells.
model-earnings-before recognises a linked table (status `linked`) and puts its grid on the Earnings tab.

## Nasdaq (Zacks) extra periods: basis check (2026-12-09)
Zacks prints its own "EPS before non-recurring items", which can be far from the adjusted EPS most brokers (and so
Yahoo) report. ServiceNow 2026-12-09: Zacks FY 26 2.11 vs Yahoo 3.95; its FY 28 (3.57, 4 estimates) and FY 29 (4.92,
1) entered the snapshot block, and SUM read them as Street EPS against our non-GAAP: +73% and +55% gaps that were
not real. `snapshots.nasdaq_basis()` now compares Zacks with Yahoo on the periods both carry (Yahoo's 0q / +1q / 0y /
+1y); any one more than 10% apart (`NASDAQ_BASIS_TOL`) and `rows()` leaves every Nasdaq-only period out, so those
Street years show n/a downstream. No shared period: kept, with a warning that the basis is unchecked. Never rescale
Zacks to Yahoo's basis: that would be an estimate nobody printed. The build summary carries `nasdaq_basis`.
