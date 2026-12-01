---
name: market-model
description: The market's own model in <research_dir>/_market.xlsx (shared with market-momentum; never a company model) - three tabs. Market: where the S&P 500's valuation stands (bottom-up NTM and trailing EPS and P/E from the monthly universe snapshot, the 10-year yield, the implied WACC on a fixed median company and the equity risk premium, a P/E read and an ERP read with a combined regime, dividend yield and the market proxy return, NTM EPS revisions and breadth, the algorithm against the book, the splice with FE's FactSet series, the history since 1991, seven charts). Market DCF: the user's 30-year market DCF sandbox (FE's market DCF rebuilt, inputs yellow; written once). Earnings vs Multiple: the S&P 500's yearly move split into earnings and multiple since 1991, as live formulas, with the summary by period, attribution and three charts. Code only, no agent. Monthly from the scheduled job after the momentum screen; run it by hand any time. Feeds the valuation agent's context (_market/market_now.json). Use when the user runs /market-model or asks where the market trades, the market P/E, the implied ERP or WACC, the market regime, the earnings-vs-multiple decomposition or the market DCF.
---

# /market-model

```bash
SK="<this skill's base directory>/scripts"      # the base directory is shown when the skill loads
REPO="$(cd "<this skill's base directory>" && pwd -P)/../.."   # a symlinked install still finds lib/
RD=$(python3 "$REPO/lib/settings.py" research_dir)
P="$RD/_market.xlsx"
W="$RD/_market/work/market-model"
```
Whole-market work (book: Philosophy › Earnings or the Multiple?; Expectations › Where Market Returns Come From;
Valuation › The Market's Multiple). Code only, no agent. No ticker. Every number on the tabs is a formula over typed
inputs (hover any blue cell for its source); yellow cells are yours and survive reruns; Market DCF is never rewritten
unless you ask (`--reset-dcf`).

## Requirements
Node.js and this skill's `npm install`; LibreOffice for verify.

## Step 1: The universe snapshot
`node "$REPO/lib/marketdata/universe-cli.mjs" status`. Stale or missing: as market-momentum's Step 1 (the refresh
takes about 25 minutes; run it in the background).

## Step 2: First run only: the seed
If `$P` has no Earnings vs Multiple tab, ask the user for the path to their FE earnings-vs-multiple
workbook and run `python3 "$SK/seed.py" --fe "<path>" --out "$W/seed.json"`. Say what it read (years, the FE point).
FE's numbers go only into the user's workbook; never copy them anywhere else (not into the repo, a test or a note).

## Step 3: Check the workbook
`~$_market.xlsx` in `$RD`: ask the user to close Excel. If `$P` exists: `SHA=$(shasum -a 256 "$P" | cut -d' ' -f1)`.

## Step 4: Build
`python3 "$SK/build.py" --work "$W" --out "$W/out.xlsx" [--seed "$W/seed.json"] [--reset-dcf]`. If it stops, say
exactly why and stop (a year-end row missing an input names the year, the field and where it came from; yellow
median-company inputs that leave the WACC grid not falling name the inputs). Its `sha` must equal `$SHA` (else the
workbook was saved meanwhile: rerun from Step 3). On a first run (no `$P` before), take `SHA` from the report.

## Step 5: Verify
`python3 "$SK/verify.py" --workbook "$P" --out "$W/out.xlsx" --work "$W"` must exit 0 (formulas and links = Python
on the tabs written this run, no errors, every chart with data (12 on a first run, 10 when Market DCF was kept), other
parts identical). Look at the PNG of the Market tab (`png`).

## Step 6: Copy over and publish
`python3 "$SK/copyover.py" --workbook "$P" --built "$W/out.xlsx" --sha "$SHA" --publish "$W/market_now.json" --to "$RD/_market/market_now.json"`.
Exit 3: the workbook was copied (the tabs are updated) but the reading was not published; say so, and once the cause is fixed
copy `$W/market_now.json` to `$RD/_market/market_now.json` (rerunning copyover would refuse: the workbook changed).

## Step 7: Report (plain English)
Read `$W/market.json`: the build report's keys plus `now`, the reading itself (`level`, `ntm_eps`, `pe_ntm`,
`percentile`, `tnx`, `implied_wacc`, `erp`, `pe_read`, `erp_read`, `regime`, `chg30`, `chg90`, `breadth`,
`ntm_growth`, `div_yield`, `proxy_return`, `coverage`, `splice_gap`, and `calibration`: `pe_at_8pct` and
`wacc_at_16_5x` for the median company as the inputs stand). Take every number below from it; never retype one.
- The reading: the date, S&P 500 level, NTM P/E and its percentile, the 10-year, the implied WACC, the ERP, both reads
  and the regime ("mixed" says which read says what), revisions and breadth, NTM EPS growth and the proxy return.
- Judgment calls to name every time: the median company's calibration (`now.calibration`: 14.9x at 8% on the book's
  inputs, where the book's own run gave about 16.5x, so a 16.5x market reads about 7.5%; decided 2026-11-30, nothing
  tuned; say so if the user's yellow inputs moved it); the ERP
  band edges are house lines; our series is a Yahoo bottom-up, not FactSet: the splice gap; `left_out` members (no
  valuation, EPS in another currency, no NTM, no trailing) and the coverage; `years_added` (a finished year added
  from our own snapshot nearest Dec 31: its date); every `warnings` line; whether Market DCF was written (first run or
  `--reset-dcf`) or left as the user had it.
- A reminder to open the workbook in Excel.

## The monthly job
market-momentum's `scripts/monthly.sh` (installed by model-momentum's `schedule.mjs install`) runs this skill's build
(`--scheduled`: Excel open means skipped, nothing written), verify and copy-over after the momentum screen, then one
note whose market section comes from `$W/market.json`. A failed half is named in the note; the other still lands.
