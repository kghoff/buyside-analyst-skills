# buyside-analyst-skills

Claude Code skills for fundamental equity research. They collect a company's documents, build its Excel model, write
research reports from its filings and from the Street, forecast the business, value the stock, check it as a short,
work each earnings print and sum it all up on one page for the PM.

## Why

Most of the time on a new idea goes to mechanical work: pulling ten years of filings, typing the historical model,
reading every call and deck, and checking that the numbers tie. These skills do that work. The analyst keeps the
judgment calls: which drivers matter, what the forecast assumes, what the stock is worth. Every number Claude types
into the model is checked by code against the line in the source document it came from, and a number that fails the
check is not written. Each typed cell carries a source note.

## What you get

A full run on DexCom (DXCM) is in [`examples/DXCM/`](examples/DXCM/): the finished model and the filings research
report.

![MOD tab](examples/DXCM/img/mod.png)
*The MOD tab: 10 years of quarterly and annual statements, with growth, margins and returns under each line.*

![Filings research report](examples/DXCM/img/report.png)
*The filings research report (summary and a revenue page): about 100 cited pages from the company's own documents.*

![Idio Chart tab](examples/DXCM/img/idio_chart.png)
*The Idio Chart tab: price, valuation and stock-specific (idiosyncratic) moves against fundamentals.*

![Consensus tab](examples/DXCM/img/consensus.png)
*The Consensus tab: broker ratings, price targets, estimates and rating history.*

## Workflow

![Order of operations](assets/workflow.svg)

| # | Skill | What it does | Needs first | Adds |
|---|---|---|---|---|
| 1 | collect-documents | Collects every raw document for the company | Nothing | 10-Ks, 10-Qs, earnings releases, every other company 8-K (news), calls, decks, events, proxies, and the sell-side PDFs you drop in, as PDF + Markdown |
| 2 | model-historicals | Builds the historical model | collect-documents (runs it if missing) | 10-year quarterly + annual income statement, balance sheet, cash flow (MOD tab) |
| 3 | model-ratios | Analyzes the historicals | model-historicals | Growth, margins, ROIC / ROE / ROA, leverage, cash conversion, FCF inside MOD |
| 4 | model-kpis | Backfills non-GAAP and company KPIs | model-ratios | Non-GAAP reconciliations and company-specific operating metrics |
| 5 | model-price-history | Ties the stock price to fundamentals | model-kpis | Px Data, Px Events, Idio Chart tabs (daily prices from Yahoo) |
| 6 | research-filings | Researches the company from its own documents only | steps 1-5 | PDF report; key drivers; recommended forecast structure; Filings Charts tab |
| 7 | research-street | Compares outside views with the company's claims | research-filings | PDF report on where the sell-side and investors differ, and why |
| 8 | model-forecast | Builds the forecast from the key drivers | research-filings (research-street if done) | Driver-based quarterly 3-statement forecast in MOD (you approve the plan first); a write-up with its assumptions and the catalysts that test them, copied to `Forecast/` for the brain |
| 9 | model-dcf | Values the company | model-forecast, model-price-history | 30-year key-driver DCF, reverse DCF and a % of EV covered by discounted FCF chart; you own the inputs |
| 10 | model-multiples | Shows where the stock trades | model-forecast | Multiples tab: history, vs S&P, vs peers, ranges, reverse P/E, forward table, comp sheet with Include? toggles (comps from the GICS sub-industry, pruned with reasons), one SBC basis and quality columns from SEC filings, P/E-vs-growth line through the peers, P/E vs core-peer median chart |
| 11 | model-valuation | Says what it's worth and whether the setup is worth owning | model-dcf, model-multiples | Valuation tab: the agent's Buy / Hold / Sell verdict at the top, 1-3 multiples with reasons, 12-month R/R per multiple and blended, R/R ladder, 3-year IRR and the 3 R's, DCF bear / base / bull from an agent-run reverse DCF, probability tree, the book's cross-checks (Payback Time, Ten Cap, Equity Bond, earnings yield vs the 10-year Treasury, normalized FCF); valuation note |
| 12 | model-short | Checks whether there's a short, and what kind | model-valuation | Short Check tab: FEV scorecard with code and agent ticks, short type and alpha bucket, verdict against a fixed rule, subpar-algorithm IRR wedge, risk case and R/R, print move, short interest, borrow drag, VaR max position; short note |
| 13 | model-earnings-before | Prepares for the next print | model-valuation (model-consensus if done) | Earnings tab: the call and a stance by a fixed rule, print risk / reward and implied PSUC, set-up and blow-up flags, model checks on the quarter (stacks, seasonality, hockey stick), base rates and implied move, guidance trail, variance grid (fills the Consensus table, asking first if you typed in it), frozen forecast; preview note |
| 14 | model-update | Rolls the reported quarter into the model | the print (model-earnings-before before it) | The quarter's actuals in MOD from the earnings release, each matched to its row, tied out and noted; lines the release doesn't print keep the old forecast in orange placeholders until the 10-Q rerun fills them; restated history only on your yes; new guidance recorded for Filings Charts; a targeted forecast roll after a thesis read, which you approve as a was-to-now table; an update note in `Model Updates/` for the brain; ends with the list of skills to rerun |
| 15 | model-earnings-after | Wraps the print | the call and model-update (then the reruns it lists) | Earnings tab bands 9-15: actual vs the frozen forecast, SFOT, the move in sigmas against the expected and implied move, estimates and valuation before and after, IRR at today's price, guidance and long-term target pace, the thesis checkpoint and a react call; Call Notes tab (quarters side by side, near-verbatim lines with file:line); after-print note in Earnings Reviews; rerun at T+7 for the drift |
| 16 | model-summary | The PM's one-page SUM tab, first in the workbook | model-valuation (rerun each print) | SUM tab, the first sheet: the PM's one-page view. Cap table with 3M ADV, NTM FCF yield, 3-year target and IRR, 12-month base and risk on the primary multiple, internal estimates vs Street on the Street's own basis (GAAP or non-GAAP by evidence, margins in bps) with Expected Delta and multiples per year, the probability tree, multiple ranges, the tactical R/R ladder. Every number links to its home tab; empty yellow boxes for write-pitch; conditional formatting on returns, IRR, R/R and Street variance |
| 17 | write-pitch | Writes the pitch | model-summary | A long deck, a core deck (slides 1-10), a 2-page pitch sheet and a Markdown copy in `Pitch/`: one Opus analyst reads everything and makes the call, a PM agent attacks it; fills SUM's write-pitch boxes; anything unverified goes to speaker notes and the report |
| – | write-postmortem | Judges a closed position or a pass: bad luck or bad process? (optional, every 6-12 months) | track-monitor's weekly record through the exit; the trade log in the Brain netting to zero and status closed | From the Brain and the monitor rows (no prices fetched): the return split into market, group and idiosyncratic (time-weighted, and weighted by the shares you held), the thesis scorecard, business or stock, where we were wrong, the pre-mortem against what happened, discipline, and a luck-or-process verdict per decision judged only on what was known that day; an analyst writes it, a separate challenger attacks it for outcome bias and hindsight; one PDF per name in `Post-mortems/`, tagged lessons in `Brain/lessons.md`, a Closed section on the plate. Never makes a new call |
| – | model-industry | Builds the industry view (optional) | the model; research-filings | Industry P&L and Industry Comparison tabs from public peers |
| – | model-resegment | Carries a finished model across a segment change (rare) | the model; the recast in Segment Recasts/ (/collect-documents) | The old segment rows kept and marked "(old)" where their reporting ends; the new segment rows layered below with the recast history (every number checked on its line, growth rows); proof that the new rows add to revenue and nothing else moved; the forecast and KPI plans kept in step. Then /model-forecast re-plans on the new rows |
| – | model-consensus | Tracks the Street (optional) | the model; research-street | Broker ratings, targets, estimates, rating history, consensus snapshots, EPS revisions (7 / 30 / 60 / 90 days, up / down counts, revision-history chart); filed Google Finance / Koyfin pages fill brokers Yahoo misses |
| – | model-momentum | Checks the stock's neighborhood (optional, any time) | Nothing (a note only without a model) | Momentum tab: the GICS group vs the S&P 500 on 12-1, 3-month and estimate revisions, quadrant, overlay size long and short, beta and R² to the group, neighbors' revisions and multiples, three charts, yellow decoupling boxes, run history; a note at every stage; feeds Short Check's R-056 |
| – | market-momentum | Ranks every neighborhood in the market (optional, monthly) | Nothing (model-momentum's npm install) | The market workbook, `<research_dir>/_market.xlsx` (shared with market-model), updated in place: every GICS sub-industry and industry group in the S&P 1500 on 12-1, 3-month and revision breadth, grouped by quadrant and sorted by a composite; leaders and laggards per sub-industry; a tracker of quadrants and forward P/E per snapshot; your Notes and your own tabs kept; a monthly note. The monthly job runs it after the universe snapshot |
| – | track-monitor | Weekly upkeep of a name (optional, on demand) | The model and the earlier research help; `npm install` in its folder; model-momentum's universe snapshot | What changed since the last look: new documents and your sell-side PDFs, the week's price against the S&P 500 and the sub-industry basket (idiosyncratic days in sigmas, the group's quadrant), Street revisions, short interest, the distance to your buy, no-brainer and trim levels, a web read; the librarian files it all into the ticker's Brain; tripwires that only suggest a next step; a note and a CSV row in `Monitor/`. Never writes the model |
| – | track-review | Re-underwrites a position (optional, on demand) | track-monitor, the full chain | Is the thesis still intact? Catches up the Brain, reruns model-update per missed print, refreshes consensus and price history; a thesis reviewer judges each thesis point, key driver, the three sell signals, the pre-mortem and the exit plan (never the call); a forecast roll you approve; the valuation refresh; then write-pitch makes the call and adds the new thesis version; a review note in `Reviews/`; resumes where a stopped review left off |
| – | market-model | The market's own model: valuation, implied ERP and regime, the market DCF sandbox, earnings vs multiple since 1991 (optional, monthly) | Nothing (its own npm install; LibreOffice); the first run needs your FE earnings-vs-multiple workbook | Three tabs in `<research_dir>/_market.xlsx`: Market (bottom-up S&P 500 NTM and trailing EPS and P/E, implied WACC on a fixed median company and ERP, P/E and ERP reads and the regime, revisions, the history since 1991, seven charts), Market DCF (your 30-year sandbox, written once), Earnings vs Multiple (the yearly earnings / multiple split since 1991 as live formulas); `_market/market_now.json`, which the valuation agent reads. The monthly job runs it after market-momentum |
| – | track-book | The book and coverage tracker; logs your trades (optional, any time) | Each name's pitch (/write-pitch) and model; `npm install` in its folder; LibreOffice | `<research_dir>/_book.xlsx`, every pitched name live on today's price: Book (longs and shorts: 3-year IRR against the 20% hurdle, 12-month reward / risk / R/R, buy / no-brainer / trim levels and ladder rung, P/E on the Street's FY1 / FY2, FCF yield after SBC, max size by conviction, average cost and return since entry, quadrant, next earnings, stale flag), Pipeline (watch names), Coverage, Exposure (counts by GICS group), Wedge (long vs short IRR), Calendar, History; your conviction and notes are kept; no capital base, so no weights. Tell it a fill ("bought 1000 DXCM at 64.10") and it logs it in the name's trade log |

## Naming convention

| Prefix | What it produces |
|---|---|
| `collect-` | Raw material: documents on disk |
| `model-` | Additions to the Excel model |
| `research-` | A written research report (PDF) |
| `write-` | A deliverable such as a pitch deck |
| `market-` | Whole-market work, never a company (e.g. market-momentum, market-model) |

## Design principles

- **Every number is sourced and checked.** A typed number carries a note with its file and line, and code confirms
  the number is printed on that line. Formulas stay live formulas.
- **The analyst decides.** You approve the forecast plan before your file changes, and you own every valuation input
  in the DCF.
- **Any company.** Nothing in the scripts or prompts is specific to one company. DXCM is only the example.
- **Your edits are safe.** A skill never overwrites changes you made to the model. If the file changed during a
  build, it stops and rebuilds.
- **One house process.** Every agent reads the same house manual first (`manual/core.md`, with every rule and
  number in `manual/rules.md`), then its own brief, so the team reasons from one investment philosophy instead of
  each agent's generic habits.
- **Every judgment call is reported.** When a skill has to choose (a conflict between sources, an estimate, a
  reading of your notes), it decides, keeps going, and tells you.

## Install

In Claude Code:

```
/plugin marketplace add kghoff/buyside-analyst-skills
/plugin install buyside@buyside-analyst-skills
```

Commands are `/buyside:<skill> TICKER`, e.g. `/buyside:collect-documents DXCM`.

### One-time setup

1. Python packages: `pip install -r requirements.txt`, for the system `python3` (not `--user`: the scripts run
   with `python3 -I`, which ignores the user site-packages)
2. Node packages: run `npm install` inside `skills/collect-documents`, `skills/model-consensus`,
   `skills/model-short`, `skills/model-price-history`, `skills/model-multiples`, `skills/model-earnings-before`,
   `skills/model-earnings-after`, `skills/model-valuation`, `skills/model-summary`, `skills/model-momentum` and `skills/market-model` in the installed plugin folder (`/plugin` shows where it
   is).
3. LibreOffice (recalculates and renders the workbooks): `brew install --cask libreoffice`
4. PDF, OCR and report tools: `brew install poppler tesseract pango` (pango is needed by WeasyPrint)
5. Google Chrome, used to save web pages as PDFs.
6. The settings file: copy `settings.example.json` to `~/.config/buyside-analyst/settings.json` and fill it in.

| Setting | Required? | What it is |
|---|---|---|
| `sec_contact` | Yes | Your name and email. The SEC asks every client to identify itself. |
| `research_dir` | Yes (has a default) | Where each ticker's folder and model go |
| `alpha_vantage_keys` | No | Free Alpha Vantage API keys. Without one, call transcripts are skipped. |
| `chrome_path` | Yes (has a default) | Path to Google Chrome |
| `xbrl_cli` | For model-industry and model-multiples (its SEC table) | Path to the separate [edgar-xbrl-financials](https://github.com/kghoff/edgar-xbrl-financials) tool's `bin/cli.js`, which supplies peer financials |
| `market_data_provider` | No (default `free`) | Where market data comes from. `free` = Yahoo and Nasdaq (and Wikipedia for GICS sectors and sub-industries). A paid provider's name once its adapter is added to `lib/marketdata/provider.mjs`; anything it can't answer falls back to the free source and is labelled |

**Sell-side reports.** The tools never download broker research. Drop the reports you have access to into
`<research_dir>/<TICKER>/Sellside Research/` and collect-documents files and converts them. research-street and
model-consensus use them.

## Quick start

One ticker through the chain. Each skill tells you what it decided when it finishes.

| Step | Command | Pauses to ask you |
|---|---|---|
| 1 | `/buyside:collect-documents TICKER` | Nothing. Drop sell-side PDFs into `Sellside Research/` before or after and rerun to file them. |
| 2 | `/buyside:model-historicals TICKER` | Only if the company changed its business segments (how to handle the recast) |
| 3 | `/buyside:model-ratios TICKER` | Only if the analysis is already there (replace it?) |
| 4 | `/buyside:model-kpis TICKER` | Only if the sections are already there (rebuild?) |
| 5 | `/buyside:model-price-history TICKER` | GAAP or non-GAAP margins for the overlays. Prices download from Yahoo; only if Yahoo fails does it wait while you download the free price files from stooq |
| 6 | `/buyside:research-filings TICKER` | The as-of date and any notes or questions you have; at the end, whether to run model-forecast |
| 7 | `/buyside:research-street TICKER` | The as-of date and your notes or questions |
| 8 | `/buyside:model-forecast TICKER` | Your notes for the forecast; then your approval of the forecast plan |
| 9 | `/buyside:model-dcf TICKER` | Nothing. Fill in the yellow input cells yourself. |
| 10 | `/buyside:model-multiples TICKER` | How you get peer and market data (free or paid); which comps to use |
| 11 | `/buyside:model-valuation TICKER` | Nothing. The agent's choices are yellow cells you own; change any and a rerun keeps it. |
| 12 | `/buyside:model-short TICKER` | Your prime broker's borrow rate if you know it. The agent's choices are yellow cells you own. |
| 13 | `/buyside:model-earnings-before TICKER` | Only if you typed in the Consensus variance table (overwrite it?), or a same-quarter rerun would clear the after-print wrap |
| 14 | `/buyside:model-update TICKER` | Restated history (update it?); your approval of the forecast roll |
| 15 | `/buyside:model-earnings-after TICKER` | Only if the call transcript isn't posted yet (save it yourself or stop). Rerun at T+7 for the drift. |
| 16 | `/buyside:model-summary TICKER` | Nothing. The yellow cells (Street EPS basis, the bands, the write-pitch boxes) are yours; a rerun keeps them. |
| 17 | `/buyside:write-pitch TICKER` | Your notes or primary research for the pitch; at the end, the list of unverified items to review |
| opt | `/buyside:model-industry TICKER` | Which peers to include |
| opt | `/buyside:model-consensus TICKER` | Nothing; rerun after each earnings print |
| opt | `/buyside:model-momentum TICKER` | Nothing; the first run may take about 25 minutes to refresh the universe snapshot |
| opt | `/buyside:track-monitor TICKER [TICKER ...]` | Nothing; run weekly. It suggests, never trades or writes the model |
| opt | `/buyside:track-review TICKER` | Your approval of the forecast roll and of each sub-skill's gates; run when track-monitor suggests it |
| opt | `/buyside:write-postmortem TICKER [TICKER ...]` | Only to resume a post-mortem an earlier day left unfinished. First record the last sale (`pages.py trade`), run /track-monitor that day, and set the status to closed |
| opt | `/buyside:market-momentum` | Nothing; a refresh of the universe snapshot first takes about 25 minutes. Type only in the yellow Notes cells; the four tabs are rebuilt every run (rows, columns or text you add there are dropped); put your own work in your own tabs, which a rerun keeps |
| opt | `/buyside:market-model` | First run only: the path to your FE earnings-vs-multiple workbook (the history since 1991). The yellow inputs on Market and the whole Market DCF tab are yours; a rerun keeps them (`--reset-dcf` restores the sandbox) |

Every skill asks you to close the model in Excel if it is open.

## Limitations

- **Not for banks, insurers or REITs.** model-historicals stops on them.
- **Per-broker estimates come only from reports you have.** Ratings and price targets are free; each broker's own
  estimates need its report in `Sellside Research/`.
- **Mac-first.** Setup uses Homebrew, and the default Chrome path is the macOS one.
- **Output is Excel workbooks and PDF reports.**
- **It takes time and Claude usage.** Each skill takes minutes to an hour and dispatches Claude subagents, which
  counts against your Claude usage.

## Roadmap

- Margin consensus in `model-consensus`, for companies the Street follows on margins. model-summary picks up any new
  Street metric through its mapping table.

## About

Built by Kyle Hoff ([LinkedIn](https://www.linkedin.com/in/kyle-hoff-engineer)). MIT license; see [LICENSE](LICENSE).
