---
name: model-multiples
description: Add the Multiples tab to a company model (TICKER_model.xlsx) - where the stock trades against its own history, the S&P 500 and its peers. Weekly history of P/E, EV/EBITDA, EV/GP, EV/Revenue and FCF yield with charts; P/E minus the S&P 500 and minus the core-peer median; a ranges table (1 / 5 / 10-year min, median, max, percentile) with the reverse P/E (the earnings power today's price implies); a forward table (today's price on each forecast year, with the Street's); a ranked comp sheet with an Include? toggle per peer, a scatter of next-year P/E against revenue growth with a line through the peers (below it = structurally underpriced on the multiple), and the subject's P/E against the core-peer median over time. Free path - trailing multiples from the model, Yahoo daily prices for 3-5 core peers (stooq only as a fallback), multpl.com for the S&P, Yahoo for comps - or paid path from FactSet / Bloomberg / CapIQ / Koyfin exports. Also writes the valuation brief that model-valuation reuses. Works for any listed company. Run after /model-forecast; rerun weekly or each print. Use when the user runs /model-multiples TICKER or asks for multiples, a comp sheet, P/E history charts or relative valuation.
---

# /model-multiples

Adds one tab, **Multiples**, that answers three questions: where has the stock traded (on its own and against the
market), where does it trade against its peers, and what does today's price imply. **Any company**: nothing here is
specific to one stock. Use plain English, and tell the user every judgment call. Read `NOTES.md` before changing scripts.

```bash
SK="<this skill's base directory>/scripts"      # the base directory is shown when the skill loads
SKILLS="<this skill's base directory>/.."
RD=$(python3 "$SKILLS/../lib/settings.py" research_dir)   # your research folder: research_dir in the settings file
```
Skills and agents are named here without a prefix. Installed as a plugin, Claude Code lists them as `buyside:<name>`.

## Requirements
- Node 18+, with the skill's packages installed once: `npm install --prefix "$SKILLS/model-multiples"`.
- Python 3 with openpyxl, PyMuPDF (`fitz`) and Pillow; pytest to run the tests.
- LibreOffice (see the README's setup for your platform) for verify's recalculation and picture.
- The separate edgar-xbrl-financials tool (settings `xbrl_cli`), schema 11 or later (its `employee_related_liabilities`
  field): Step 5 fetches every comp's SEC data with it. Without it the SEC table's cells are n/a with the reason.

## Step 1: Locate and check
1. `python3 "$SKILLS/model-ratios/scripts/locate_model.py" --ticker <T>` (or the path the user names). Set `M` to the
   model and `W=<model dir>/_model_work/model-multiples` (`mkdir -p "$W"`). All working files stay in `$W`.
2. The model needs MOD with forecast years, Px Data and Px Events. No Px Data: stop and say to run
   /model-price-history first.
3. If `~$<model file name>` exists next to `M`, ask the user to close Excel and wait.
4. `shasum -a 256 "$M"`: keep it for Step 7. Never write to `M` before then; keep no backup copies.
5. A Multiples tab already there is normal (rerun each print). The build replaces it and appends the new one as the
   last tab; tell the user to move it back once if they want it elsewhere.

## Step 2: Data mode
If `$W/mode.json` exists, use it. Otherwise ask with AskUserQuestion: "Do you have FactSet, Bloomberg, CapIQ or
Koyfin exports?" Options: "No: free data (Recommended unless you have a terminal)" / "Yes: I'll drop exports in".
Write `{"mode": "free"}` or `{"mode": "paid"}`. The paid path takes exported files only, never logins (a judgment
call: tell the user).

## Step 3: The valuation brief
`python3 "$SK/brief.py" --ticker <T> --out "$W/valuation_brief.md"` (add `--research-dir "$RD"` if the research
folder is not the setting's). The brief cuts the valuation-relevant sections of the newest filings and Street
research under a 15,000-word cap, split fairly across the sections: summary, key drivers, stock-vs-drivers and the
Street executive summary count double, the rest once. Read its industry and key-driver sections, not the whole
thing. Tell the user which sections the summary lists as cut or missing.

## Step 4: Pause: confirm the comps
The comp list starts from the company's GICS sub-industry, is pruned by business model, and adds look-alikes from
outside it, each with its group label (C12).
1. `python3 "$SK/candidates.py" --ticker <T> --work "$W"`. It asks the repo's GICS layer for the subject's
   sub-industry and its members (your overrides included) and writes `$W/candidates.json`. Exit 1 = the GICS layer
   could not answer (no data, no node, a timeout): pass its message on; for no data, run
   `node "$(cd "$SK" && pwd -P)/../../../lib/marketdata/gics-cli.mjs" refresh` and rerun. Tell the user any
   `warnings` (stale GICS data, an override, a subject outside the S&P 1500).
2. If `$W/comps.json` exists, run `python3 "$SK/comps_check.py" --work "$W"`. `comps OK`: show the list and ask
   whether to keep it. Otherwise name each problem; members new since the comps were chosen (each named in a
   "`<T>` is in the sub-industry but neither a comp nor pruned" line) get a keep-or-prune proposal; once the user
   decides, add each to `comps` or `pruned` (with its `why`) and update `gics` (code, name, `as_of`) from
   `candidates.json`, then go to item 5. A changed sub-industry code means proposing afresh.
3. Otherwise propose 8-16 comps:
   - **Sub-industry peers:** read `candidates.json` and the valuation brief's industry section. Keep each member that
     makes its money the way the subject does (group `"Sub-industry: <name>"`); **prune** every other member with a
     one-line business-model reason (a different customer, revenue model or margin structure).
   - **Look-alikes:** businesses outside the sub-industry the market prices like this one, group
     `"Look-alike: <label>"` with a `why`.
   - **A subject with no sub-industry** (`candidates.json` subject status `not_classified`, or no
     `sub_industry.code`: `members` is empty): propose look-alikes from the research reports and the web
     (model-industry's peers in `<model dir>/Industry P&L/peers/` are a good start), and say so.
   Also propose 3-5 core peers (the closest comparables, used for the P/E-vs-peers history). Ask with
   AskUserQuestion (first option "(Recommended)"): the kept peers, the pruned members with reasons, the look-alikes.
4. Write `$W/comps.json`: `{"subject": "<T>", "gics": {"code", "name", "as_of"} or null, "comps": [{"ticker",
   "group", "why"}], "pruned": [{"ticker", "why"}], "core": ["<T1>", ...], "files": {}}`. `gics` copies
   `candidates.json`'s subject `sub_industry` code and name and its `as_of`; it is `null`, with `pruned` empty, for a
   subject with no sub-industry. Write every ticker upper-case, spelled as `candidates.json` spells it (BRK.B, not
   brk-b): the build finds each comp's Yahoo snapshot by the ticker as written. Keep the `why` of every keep, prune,
   look-alike and core peer: Step 8 reports each one.
5. `python3 "$SK/comps_check.py" --work "$W"` must print `comps OK` before Step 5: every member kept or pruned with a
   reason, the labels right, the core peers among the comps. Fix the file and rerun until it does.

## Step 5: Data
**Free path**
1. `node "$SK/fetch_comps.mjs" "$W" <T> <every comp>`. Exit 1 = the subject failed (Yahoo returned no price or
   market cap): wait a few minutes and rerun once. If it fails again, stop and tell the user Yahoo has no data now;
   offer the paid path, or trying later. No endless retries. A failed comp stays on the sheet with its error. Soft warnings
   (missing currency or debt) keep the numbers; a currency different from the subject's blanks that comp's EV
   multiples. The ADV column is shares traded, in millions, not dollars.
2. `python3 "$SK/sp500.py" --work "$W"`.
3. SEC data for the subject and every comp (core peers included, since they are comps):
   `python3 "$SK/fetch_xbrl.py" --work "$W" --model-dir "<model dir>"`. It does all of the run's SEC fetching: it
   reuses model-industry's `<model dir>/Industry P&L/peers/<P>/xbrl.json`, then its own `$W/xbrl/<P>.json` if under 30
   days old, else runs the edgar-xbrl-financials CLI (settings `xbrl_cli`); it records each file in `comps.json`
   `files.<P>.xbrl` (or the error in `files.<P>.xbrl_error`) and prints them. Never fetch SEC data by hand or edit those
   two keys. A comp it could not fetch keeps its Street columns; its SEC cells are n/a with the reason. A subject that
   fails is a warning, not a stop (its SEC cells are n/a). A core peer that fails would stop the build (its weekly
   P/E needs the SEC earnings): rerun fetch_xbrl.py once; if it still fails, drop that peer from `core` (it stays on
   the comp sheet) and tell the user. Tell the user which ones failed and why. If every ticker fails with "not
   installed", the CLI is missing: say so with model-industry's install note.
4. Core peers' prices: `(cd "$SK/.." && { [ -d node_modules ] || npm install --silent; }) && node "$SK/fetch_prices.mjs" "<model dir>/Price Data" <core peers>`.
   It writes `<p>_us_d.csv` per peer (Yahoo: Close = traded price, used for P/E). Exit 1 = Yahoo failed for a peer:
   only then ask the user (AskUserQuestion) to download `https://stooq.com/q/d/?s=<p>.us&i=d` for the failed peers
   into `<model dir>/Price Data/` and **wait**. Tell them stooq's prices are dividend-adjusted, so those peers'
   historical P/E runs low if they pay dividends. Then
   `python3 "$SK/prices.py" --model "$M" --tickers <core peers> [--src DIR]`. It copies the files it finds into
   `<model dir>/Price Data/`, prints JSON, and exits 1 if any is missing or bad: ask the user for those once. If they can't supply one, drop that peer from `core`
   in `comps.json` (it stays on the comp sheet) and tell them. With one core peer left, "P/E − core-peer
   median" is against that single peer; with none, it is #N/A throughout. Say which.
5. Fill each core peer's price file into `comps.json`: `files.<P>.prices = "<model dir>/Price Data/<p>_us_d.csv"`.
   Add only the `prices` key to the entry fetch_xbrl.py wrote; leave its `xbrl` / `xbrl_error` as they are.

**Paid path.** Ask the user to drop one export for the subject and one per core peer into `$W/inputs/`, daily or
weekly, with date, price and NTM EPS at least (plus EV, market cap, NTM sales / GP / EBITDA / FCF, LTM FCF and the
S&P 500 NTM P/E where they have them). Fill `files`: `{"<T>": {"export": "<path>"}}` for the subject and each core
peer (add the `export` key; keep any other keys already there). One file holding several tickers is fine: the build
picks each ticker's rows. Semicolon files with decimal commas are read. Comps still come from Yahoo (free-path step 1)
and the SEC data still comes from fetch_xbrl.py (free-path step 3): run it after filling `export`.
- Headers are recognised by the usual vendor names. If the build stops with "write mapping.json" (a header it does
  not know, two columns that both look like one field, or a comma it cannot tell is a decimal or a thousands mark),
  read the file's header row, propose `{field: header}` for the fields at issue, show the user, and write
  `$W/inputs/mapping.json` as `{"<export file name>": {"date": "<header>", "price": "<header>", "eps_ntm": "<header>",
  ...}}`. Rerun the build. Fields: date, ticker, price, eps_ntm, sales_ntm, gp_ntm, ebitda_ntm, fcf_ltm, fcf_ntm,
  mcap, ev, sp500_pe.
- The build reports rows it skipped (no readable date). Pass them on.

## Step 6: Build and verify
1. `python3 "$SK/build.py" --model "$M" --work "$W" --ticker <T> --out "$W/out.xlsx"`. It never touches `M`. Keep the
   printed summary for the report: it lists dropped weeks, skipped charts, comp warnings, quarter notes (for example
   the EBITDA fallback) and dangling names. It stops with a clear message if MOD lacks a quarter column the history
   needs, or the overlays are non-GAAP and MOD has no non-GAAP EPS row: fix the model (or tell the user) and rerun.
   Paid path: it also stops when the export's units are not MOD's (it names the likely unit, e.g. dollars): ask the
   user to re-export in millions.
2. `python3 "$SK/verify.py" --model "$M" --out "$W/out.xlsx" --work "$W"`. It must print `"ok": true`. It
   recalculates in LibreOffice, compares every checked cell, scans for errors and proves every other part of the file
   is byte-identical. On failure, fix an obvious cause and rebuild once; never hand-edit the output.
   If it still fails, stop and do not copy over: show the user the first failed cells and errors in plain English.
   The model stays untouched.
3. Look at the PNG of the Multiples page it names (`$W/multiples.png`): charts drawn, no `#` errors except #N/A where
   a multiple is not meaningful, comp sheet filled.

## Step 7: Copy over
1. `shasum -a 256 "$M"` again. Changed since Step 1 = the user edited the model meanwhile: stop and rebuild from
   Step 6. If `~$<model file name>` exists, ask the user to close Excel and wait.
2. Unchanged: `cp "$W/out.xlsx" "$M"`. Then delete every copy of the model the run made (no backup copies): `$W/out.xlsx`, `$W/values/` (build's
   recalculated copy) and `$W/verify/` (verify's recalculation and PDF). Keep `$W/multiples.png`, `layout.json` and
   the data caches (`comps/`, `sp500.json`, `xbrl/`).

## Step 8: Report (plain English)
- Where the stock trades today: P/E and EV/EBITDA against their 5-year median and percentile; against the S&P 500
  and the core peers; the reverse P/E (the earnings power today's price implies if the stock traded at its 5-year low, median or high
  P/E; one plain sentence saying so the first time it appears).
- The comp sheet: where the subject ranks, the cheapest and most expensive comps, anything the scatter shows as off
  the line.
- The GICS starting point (summary `gics`, `pruned`): the sub-industry (name, code, date) and any `candidates.json`
  warnings (stale data, an override); how many members, kept, pruned and look-alikes; every kept member, every prune
  and every look-alike with its one-line reason; the core peers and why each; members new since the last run with the
  user's decision; any core peer dropped in Step 5 and why. A subject outside the S&P 1500 (`gics` null): say the
  comps came from the research and the web, not the GICS lists.
- The one-SBC-basis and quality table (summary `quality`): the subject's rank on each column against the
  included-peer median (`ranks`, `medians`), as observations (R-070: quality is judged against the sub-industry);
  per peer, the Street-basis P/E FY0 (summary `comps[i].pe0`) beside P/E TTM (GAAP) and SBC % of revenue
  (`quality.peers.<ticker>.pe_gaap` / `.sbc_pct`, None when n/a): where the Street basis flatters (R-110); every n/a and why (`na`), including comps fetch_xbrl.py could not fetch; `mod_roic` if the subject's SEC
  ROIC differs from MOD's by more than a point, or the build's warning when it could not compare them.
  Say that the TTM columns are trailing twelve months from the SEC filings and ROIC is the last fiscal year.
- The line through the peers (summary `line`): how many peers are on it, the P/E it gives at the subject's growth, the
  gap in turns, the growth the subject's P/E implies, and the reading (below the line = structurally underpriced on
  the multiple; under 3 peers or a line that doesn't slope up = no reading).
- The Include? toggles (column T of the comp sheet, yellow, 1 by default): any peer flagged at over 2x the peers'
  median P/E, any peer the user has left out (summary `left_out`, kept from their edit), and that flipping a cell to 0
  takes the peer out of the averages, medians, the line, the scatter and (for a core peer) the weekly peer median when
  Excel recalculates.
- The new chart of the subject's P/E against the core-peer median (TTM GAAP on the free path, NTM on the paid).
- Which E: the ranges table's Basis column says each row's basis (GAAP or non-GAAP, TTM or NTM); the forward EPS and
  P/E rows name the basis; the comp sheet's EPS and P/E are the Street's basis (usually adjusted).
- FCF: the FCF yield uses MOD's "FCF after SBC" row (stock comp counted as a cost). If the model has no such row the
  build warns, the yield falls back to plain FCF (SBC added back, so it runs high) and the 10% flag is off: tell the
  user to rerun /model-ratios. An FCF yield of 10% or more (after SBC) is shaded green: cheap in absolute terms, or
  the market expects FCF to fall. The paid path's FCF columns stay as exported and are labelled so; they are not
  flagged.
- Every judgment call:
  - free history is TTM, not NTM: for fast growers TTM P/E runs above NTM; the paid path is NTM and adds the NTM FCF
    yield;
  - the S&P comparison is trailing (free path);
  - Relative rows are GAAP vs GAAP: the S&P and XBRL peer figures are reported earnings (free path; on a non-GAAP
    basis the tab adds a GAAP P/E column for them). The paid path stays NTM vs NTM;
  - core peers count a quarter as known 45 days after quarter end (Q1-Q3) or 90 days (Q4), the latest SEC filing
    deadlines, so never early;
  - net debt = debt-like liabilities less cash and short-term investments; operating leases excluded;
  - R-110, SBC as a cost: on a non-GAAP basis the subject's EPS and EBITDA are /model-kpis's "(SBC as a cost)" rows,
    else the company's non-GAAP rows when their bridges add no SBC back, else GAAP (EPS, diluted; operating income +
    D&A). The build's `warnings` carry an "EPS: ..." and an "EBITDA: ..." line saying which and why (also the notes on
    the Basis cells); a warning that a figure still adds SBC back means an older model: tell the user to rerun
    /model-kpis. Comps stay on Yahoo's (the Street's) basis, labelled;
  - the scatter and its line use reported, not organic, revenue growth (Yahoo's next year vs this year);
  - the comp list: the GICS sub-industry's members first (the repo's GICS layer), pruned by business model with a
    reason each, then look-alikes with their group label;
  - the SEC table's numbers come from each company's own XBRL (no Yahoo definitions); ROIC on the last fiscal year
    because the quarterly balances miss 10-K-only fields; a capital field the company reported in some year but not
    in one of the two years used makes ROIC n/a, never 0 (a field it never reported counts as 0);
  - the paid path took exported files only.
- The build summary's warnings (dropped weeks, skipped charts, failed comps, currency mismatches, missing S&P column,
  skipped export rows, dangling names).
- That the Multiples tab is now the last tab, and a reminder to open the file in Excel, where it recalculates.
