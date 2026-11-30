# model-multiples: notes

Not read at runtime. Read before changing the scripts. Spec: docs/2026-11-17-applied-valuation-design.md §2-3 (local).

## Pieces
| Script | Job |
|---|---|
| `multiples.py` | the chapter's arithmetic: ratios with the NM rule, window stats, reverse P/E |
| `brief.py` | the valuation brief; model-valuation copies it (keep in sync). Fair share of a 15,000-word cap per section |
| `subject.py` | subject quarters from MOD, as of Px Events release dates; weekly closes from Px Data |
| `peers.py` | core peers' TTM EPS from edgar-xbrl-financials JSON; stooq closes |
| `sp500.py` | multpl.com trailing S&P 500 P/E (parser checked against tests/fixtures/multpl.html) |
| `fetch_comps.mjs` / `comps.py` | one Yahoo call per comp; comp-sheet rows |
| `importer.py` | paid exports → weekly NTM rows |
| `engine.py` | the numbers; build.py writes the same thing as formulas; verify.py compares |
| `build.py` / `build_parts.py` | the tab; package plumbing |
| `charts.py` | line and scatter chart XML |
| `xlsx.py lo.py notebox.py` (from model-consensus), `modmap.py` (from model-dcf), `prices.py` (from model-price-history) | copies; keep in sync |

## Decisions (2026-11-17, with the user)
- Two data paths. Paid = exported files, never logins.
- Free history = TTM as known on each date (no hindsight), the same basis as model-price-history's P/E.
- A core peer's quarter is known 45 days after quarter end (Q1-Q3) or 90 days (Q4): the latest SEC deadlines, so never early.
- Comp list wider than the industry players; 3-5 core peers get history (stooq per peer). (Superseded 2026-11-28:
  sub-industry first, pruned by business model, then look-alikes with their group label; see below.)
- Comp sheet from Yahoo only (deviation from the spec's XBRL; one source per comp).
- Ranges use `_xlfn.AGGREGATE` (ignores #N/A); LibreOffice supports it, so verify.py's recalculation is a fair check.
  The percentile is an array formula.
- Raw Yahoo dollars typed as printed and shown in millions with format `#,##0,,`. Never rescale a typed number.
- Net debt excludes operating leases (model-dcf's rule). EBITDA = Adjusted EBITDA on non-GAAP, else OI + D&A (noted).
- A rebuilt tab is appended last (the old one is replaced); the user moves it.

## Review changes (2026-11-17)
- prices.py got a CLI that copies found files into `Price Data/` and exits 1 on missing or bad files: no silent gaps.
- brief.py splits its 15,000-word cap by weighted fair share (key sections weigh 2) and lists cut and missing sections.
- fetch_comps.mjs writes an error snapshot for a null price or market cap and exits 1 if the subject fails.
- Soft comp warnings keep the numbers; only a currency mismatch blanks EV multiples (no false blanks).
- The ADV column is shares (M), not dollars (the data is shares).
- importer.py splits multi-ticker exports by ticker, reads semicolon / decimal-comma files, and stops on ambiguous
  commas, duplicate field headers or unknown headers with a mapping.json instruction (no guessing); skipped rows are reported.
- subject.py fails loudly on a missing MOD quarter column or a non-GAAP basis with no non-GAAP EPS row.
- The EBITDA fallback is reported as a note (the user hears about it).
- build.py is rerun-safe over an existing Multiples tab, reports dropped weeks, skipped charts and dangling names,
  and the paid path adds the NTM FCF yield.
- The percentile is an array formula and AGGREGATE is written `_xlfn.` (Excel opens it without repair).
- verify.py must print `"ok": true` and renders a PNG of the Multiples page.

## Final review changes (2026-11-17)
- Relative rows are GAAP vs GAAP: the S&P and XBRL peer figures are reported earnings. subject.quarters always
  carries GAAP TTM EPS; a non-GAAP basis gets its own "P/E (GAAP)" weekly column (GAAP basis: the P/E column is it).
- Paid path: the S&P NTM P/E column is kept as is. Vendor NTM consensus is consistent across subject, peers and the
  S&P, so the relative rows stay NTM vs NTM.
- Paid path unit check: the export's latest NTM sales vs MOD's last actual FY revenue (no sales: its market cap vs its
  price × MOD's latest diluted shares; neither: a warning). Outside 0.2-5x stops the build, naming the likely unit.
- Paid peer P/E is a formula on the peer's typed NTM EPS column. Trailing FCF yield is labelled LTM on the paid path.
- A typed cell with no value is NA() in black and listed as a formula: it is not a number from a source.
- Free path: MOD's unit column for revenue and shares not looking like millions is a warning.
- Street EPS is the analysts' basis (usually adjusted); years match by name (Yahoo endDate year = MOD FY label).

## DXCM baseline
Acceptance run 2026-11-17 on a copy of the DXCM model, free data, GAAP basis (comps: PODD, TNDM, ABT, MDT, SYK, BSX,
ISRG, EW; core peers ABT, MDT, PODD; ABT XBRL from model-industry's peers folder, MDT and PODD fetched).
- verify: "ok": true, 14,353 cells checked, 0 failed, 0 errors, no other part changed.
- Weeks: 559, 2016-02-26 to 2026-11-04 (the model's Px Data ends 2026-11-04, so "Today" is that week's close, 88.48).
- Cross-checks: TTM P/E 34.933 = Px Data "P/E (TTM GAAP)" on 2026-11-04 exactly (88.48 / 2.5328); PODD P/E FY1
  18.673 = 147.71 / 7.91021 (Yahoo +1y EPS in comps/PODD.json); 5-year median P/E 81.755 recomputed by hand from the
  last 260 weekly values (percentile 13.8% counts values <= today).
- Forward P/E: 2026E 34.96x on EPS 2.531, 2027E 28.85x on EPS 3.067 (MOD forecast).
- Comps' P/E FY1: TNDM 182.4, ISRG 34.6, EW 31.4, DXCM 26.2, SYK 19.4, PODD 18.7, ABT 17.7, MDT 16.1, BSX 13.8.
- Warnings: "112 week(s) with neither a P/E nor an EV/Revenue were left out (no quarter known yet, or no data in the
  export)."

## The user's review changes (2026-11-18)
- **Line through the peers** (chapter 11, "Applying P/E multiples"). The scatter adds one unlabelled series of every
  peer's point carrying Excel's own linear trendline. A block under the comps does the same least squares as legacy
  array formulas (`SUM(IF(ISNUMBER(U),...))`). It gives the P/E the line puts on the subject's growth, the gap, the
  growth the subject's P/E implies, and a reading.
  - Under 3 peers or a slope ≤ 0 gives no reading: two points always fit exactly, and a downward line would call the
    fastest grower cheap.
  - The subject is never on its own line.
  - `comps.line_fit` is the Python twin, and verify.py checks the block, including the reading's text.
  - Growth is Yahoo's reported revenue growth. The user chose not to add an organic override column.
- **Include? toggle** (column T, yellow FFFFFF99 like Valuation, 1 by default).
  - Column U = P/E FY1 if included (#N/A otherwise and for the subject). The scatter's peer points and the trendline
    read U, so a 0 takes the peer off the chart and out of the fit when Excel recalculates.
  - Averages and medians are `AVERAGE(IF((T=1)*ISNUMBER(col),col))` array formulas (no longer AGGREGATE), and the rows
    are labelled "Average (included rows)".
  - A core peer's weekly P/E is `IF(T=1, ..., NA())`, so it leaves the peer median, rel_peer and their ranges.
    `engine.exclude_peers` mirrors that.
  - A rerun reads column T from the old tab (`read_includes`). Code only ever writes 1, so there is no
    inputs_written record: whatever is there is the default or the user's.
  - Code never leaves a peer out. It warns when a peer's P/E FY1 is over 2x the peers' median (`comps.outliers`).
- **Peer-median chart.** The subject's P/E (the GAAP one on the free path, so like for like) against the core-peer
  median, TTM free and NTM paid. There is no historical NTM consensus on the free path.
- With 9 charts free / 10 paid, the data block starts lower (`R_DATA`). model-short finds its Multiples cells by the
  ranges table's labels, which are unchanged.

## Yahoo prices (2026-11-18)
- **Core peers' prices come from Yahoo** (`fetch_prices.mjs`), not a stooq pause. stooq has no unadjusted price: its
  Close is dividend-adjusted, so a dividend payer's historical P/E runs low (ABT: the stooq close was 0.81x the traded price in Jan 2016).
  Yahoo's Close is the traded price; `peers.py` keeps reading Close, so no Python change.
- `pricecsv.mjs` and `fetch_prices.mjs` are identical to model-price-history's (test_scaffold checks it); both are thin wrappers over `lib/marketdata`, which holds the one copy of the fetch and the CSV writer.
  `test_scaffold.py` fails if they drift; change them there and copy here.
- Fallback: exit 1 means Yahoo failed for a peer; only then ask for stooq files for the failed peers, and tell the
  user those peers' P/E history runs low if they pay dividends. `prices.py` reads both (it ignores Adj Close).

## Book alignment (2026-11-28)
- **FCF after SBC.** The free-path FCF (weekly, the quarter block's TTM and the forward table) reads MOD's "FCF after
  SBC" row by label (`subject.FCF_SBC`, the last match; model-ratios writes it as FCF - SBC). A model without it falls
  back to the plain FCF row (SBC added back): a build warning, a note on the weekly FCF header, labels that say "SBC
  added back", and no 10% flag. The paid path's FCF columns stay as exported, labelled "(LTM, as exported)" / "(as
  exported)", never flagged.
- **10% FCF-yield flag.** Green fill at >= 10% (`build.CHEAP_YIELD`) on the ranges table's FCF yield Today cell (free
  path) and the forward FCF-yield row, only on FCF after SBC: a 10% yield on SBC-added-back FCF is not cheap. The
  threshold sits in the rule (this tab has no house-input cells); SUM keeps its own copy in a yellow cell.
- **Which E.** The ranges table has a "Basis" column (`basis_text`): GAAP / non-GAAP and TTM / NTM per row. Column-A
  labels and the weekly "P/E" / "P/E (GAAP)" headers are unchanged on purpose: model-earnings-before, model-short,
  model-summary and write-pitch find those rows and columns by exact label. The weekly EPS header says "EPS (TTM
  <basis>)" (paid: "EPS (NTM consensus)"); the forward rows say "EPS (<basis>)", "P/E (<basis>)", "FCF after SBC",
  "FCF yield (after SBC)"; the comp sheet's EPS and P/E headers say "(Street basis)" with a note (Yahoo's consensus,
  usually adjusted).
- **Comp list (C12).** SKILL.md Step 4: start from the sub-industry peers, prune by business model, add look-alikes
  from outside with their group label. (Since 2026-11-29 the sub-industry comes from the GICS layer; see below.)

## 2026-11-28: subject EPS and EBITDA with SBC as a cost (B3, R-110)
- `subject.eps_pick` / `ebitda_pick` (with `valbasis.py`, a copy of model-kpis's; keep in sync) choose the subject's
  P/E EPS and EV/EBITDA EBITDA on a non-GAAP basis: the "(SBC as a cost)" rows; else the non-GAAP rows when their
  bridges add no SBC back; else GAAP. Used by the weekly history (`quarters`) and the forward table. `basis_notes`
  puts an "EPS: ..." and "EBITDA: ..." line (and any older-model warning) in the build's warnings; the ranges table's
  Basis cells say the basis ("TTM EPS (<basis>)", "TTM, <EBITDA basis>") with the why as a note.
- Comps stay on Yahoo's basis, labelled "(Street basis)" (G4.4, equalizing peers' SBC, is later work). The relative
  rows stay GAAP vs GAAP.
- Tests: `tests/test_sbc_basis.py`; test_subject's two fallback tests now remove the pick from valbasis, not a role.

## 2026-11-29: the comp sheet from the GICS sub-industry, one SBC basis and quality (C12 + G4.4)
Spec: docs/superpowers/specs/2026-11-29-comp-sheet-gics-g44-design.md (local; docs/ is git-ignored).
- **Step 4** starts from `candidates.py` (the repo's GICS layer, `gics-cli.mjs lookup` then `members --include-user`:
  a ticker the user moved out of the group stays out). Every member is kept or pruned with a business-model reason;
  `comps_check.py` gates it, and on a rerun it catches members new since the comps were chosen and a changed code.
  A subject outside the S&P 1500 keeps the research / web route (`gics: null`).
- **The second table** ("ONE SBC BASIS AND QUALITY") sits under the line block, not beside the comp sheet: the
  charts occupy column V onward from row 3 to about row 98. Same tickers in the same order; the Include? toggles in
  column T drive its average, median and rank. Columns A-U of the comp sheet are unchanged.
- **One SBC basis (R-110):** P/E TTM on GAAP diluted EPS (SBC is a cost under GAAP), FCF yield after SBC, SBC % of
  revenue, plus EV/GP (the book's multiple the sheet lacked). The Street-basis P/E stays, labelled mixed basis. The
  user declined an adjusted forward EPS (it double-counts SBC for peers whose Street EPS already expenses it) and
  reading each peer's reconciliation (too heavy per run).
- **Quality (R-070, a house addition to the book's valuation-only comp sheet):** gross / operating margin, FCF margin
  and FCF conversion after SBC (TTM), ROIC and tangible ROIC (last fiscal year).
- **Why ROIC is fiscal-year:** the SEC tool's quarterly balances miss 10-K-only fields (lease ROU assets,
  intangibles, prepaids). In a 21-company sample a trailing-year average was clean for 2 of 18, fiscal-year balances
  for 15 of 21. A field present in some year but missing in one of the two used = n/a; absent in every year = 0.
- **Source rule:** every SEC column comes from the company's own XBRL (fetch_xbrl.py; model-industry's peer file,
  then a 30-day cache). No Yahoo definitions in these columns: no XBRL = n/a with the reason.
- **Typed vs formula:** the inputs sit in "SEC INPUTS"; every ratio is a black formula on them, checked by verify.py
  against quality.py.
  - **Fiscal-year inputs are blue** (printed in the 10-K): FY operating income, pre-tax income, tax, and invested
    capital as a blue sum of the printed fields, its note listing them. The TTM end date is blue too (the TTM
    block's endDate, the last quarter's period end).
  - **TTM inputs are orange** (2026-11-29, user-approved: not a reported number). edgar-xbrl-financials' computeTTM
    makes a flow prior FY total + this year's YTD − last year's same YTD, which no filing prints, and TTM diluted EPS
    is always its own net_income_loss / diluted_average_shares (it reads no per-share tag). Each note starts
    "derived, not printed:" and says how (a field the tool marks `derived: true` gives its formula). At a fiscal
    year end (`ttm.quarter` "FY FY<year>") the tool takes the 10-K's annual value as printed, so those inputs are
    blue; EPS stays orange. `quality.inputs` returns the set in `derived`; layout.json lists the cells in "derived".
- **The rank formula** tests ISNUMBER in its own IF before comparing: a #N/A peer inside a product poisons the SUM
  (found when LibreOffice returned #N/A for every rank).
- **Tests that find a ticker's row by scanning column A** take the first match: the new blocks repeat the tickers
  below the comp sheet. model-summary finds the comp sheet by its first "Ticker" header and the "Subject" label, so it
  is unaffected.
- The subject's ROIC note shows MOD's house ROIC (its ROIC-asset TTM row at the FY column) when it differs by more
  than a point. Margins are not compared with MOD: MOD's are fiscal-year, these are TTM. `qualsheet.mod_roic` finds
  the row with the same label patterns as model-price-history's `modmap.py` (a copy; keep in sync) and the column by
  the plain year label in MOD's header. A missing row, column or number is a build warning, never a silent skip; a
  fiscal year MOD labels differently from the SEC year (some non-December year ends) is one known cause.
- **quality.py's fiscal year** is the latest year with both an income statement and a balance sheet in the SEC data;
  ROIC also needs the year before's balance (average capital), else n/a. Every n/a or NM reason names the field or
  the denominator (e.g. "FY2025 balance has no operating_lease_rou_asset (reported in other years)", "NM: TTM gross
  profit is not positive", a tax rate outside 0-50%), so the report can pass it on.
- **Missing capital fields (the user chose the conservative rule, 2026-11-29):** a field the company reported in any
  fiscal year on file is required in both years used; absent in every year = the company has none (0). A field tagged
  years ago but not since (a company that stopped reporting a line) leaves ROIC n/a rather than counting it as 0:
  never assume a printed line went to zero.
- **A negative EV (net cash above market cap) gives a negative EV/GP**, which ranks best (lower is better): the same as
  the comp sheet's EV/Revenue, so the two tables agree.
- **fetch_xbrl.py does all of Step 5's SEC fetching** (subject, every comp, so the core peers too): Claude no longer
  runs the CLI by hand, and the step that adds core peers' `prices` must leave `xbrl` / `xbrl_error` alone. It writes
  the cache through a temporary file and keeps it only when usable (a TTM block and a fiscal year with both
  statements), so a bad pull never replaces a good cached file. File names and the CLI call use the upper-case ticker,
  as model-industry's peers folder does. Order (spec): model-industry's shared peer file first, at any age, then its
  own cache under 30 days, then a fresh fetch. Known limit: a years-old shared peer file beats a fresh fetch; rerun
  /model-industry (or delete that file) to refresh it.
- **A core peer with no SEC data stops the build** (`build.load_rows`, a named message): its weekly P/E history needs
  the SEC earnings, and silently dropping it would change the core-peer median the relative rows use. The user drops
  it from `core` (it stays on the comp sheet) or fixes the fetch. Other comps and the subject only get n/a cells.
- **Tickers in comps.json are upper-case** as the GICS layer spells them: comps_check compares normalized spellings
  (BRK-B = BRK.B), but the build finds each comp's Yahoo snapshot by the ticker as written.


## 2026-11-29: SEC ROIC counted the lease assets twice and missed accrued salaries (SFM 10.9% vs MOD 16.8%)
- **Found by** the subject's "MOD:" ROIC note. NOPAT matched to the cent; invested capital was 5,018 vs MOD's 3,269
  ($M, FY2025). SFM's 10-K prints PP&E 1,085,356, operating lease assets 1,652,732 and accrued salaries 96,017.
- **Cause 1 (this repo):** edgar-xbrl-financials adds operating_lease_rou_asset into property_plant_equipment whenever
  both exist (Morningstar's Net PPE; edgarFinancials.js), and quality.py added the lease assets again. Every comp
  with operating leases was affected, not only SFM. Fix: PP&E = the tool's figure − the lease assets (the printed
  PP&E), the lease assets on their own line.
- **Cause 2 (the tool):** its accrued_liabilities takes the first matching tag, so accrued salaries were dropped when
  both lines print. The tool now writes employee_related_liabilities (schemaVersion 11); quality.py subtracts it,
  except when that year's accrued_liabilities came from an employee tag (the same fact; read from provenance).
- **Stale files:** absent fields are left out of the tool's JSON, so a file from before schema 11 cannot say "no
  accrued salaries" from "written before the field existed". fetch_xbrl.py refetches anything below schema 11,
  model-industry's peer files included.
- **The note now places a gap:** when the subject's SEC ROIC is more than a point from MOD's, its note gives both
  average invested capitals and says whether the gap is in invested capital or NOPAT.
- Checked: on SFM's own SEC figures the fix gives MOD's invested capital to the dollar (FY2025 3,269,225,000;
  FY2024 2,948,809,000) and ROIC 16.78% (`test_sfm_reproduces_mods_house_invested_capital_to_the_dollar`).
