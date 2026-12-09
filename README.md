# buyside-analyst-skills

Claude Code skills for the fundamental buyside analyst. Augmented human-in-the-loop automation for taking a stock from raw filings to a pitch: collect
the documents, build and analyze the Excel model, research the company filings, research the Street expectations, forecast, value the stock and
make the call. Once you own it, they work each earnings print, keep the name up to date week by week, and remember
everything in a per-ticker memory folder.

## How it works

- **Code does the mechanical work.** Pulling ten years of filings, typing the model, tying the numbers. Every number
  typed into the model carries a note with its file and line, and code confirms the number is printed on that line
  before it is written.
- **Agents make the judgment calls, or you can override.** Key drivers, forecast assumptions, multiples, the
  verdict, the pitch. Every agent first reads the same core investment philosophy (`manual/core.md`, with every operating rule in
  `manual/rules.md`), so the whole team reasons from the same framework. 
- **You own the model.** You approve the forecast plan before your file changes. Every judgment lands in a yellow cell
  you can change, and a rerun keeps your change. If the file changes during a build, the skill stops.
- **The "brain" remembers.** Each ticker keeps a memory of what every source said, when we learned it and what the
  thesis said at each decision, so the next run starts from everything the team already knows.
- **Any company.** Nothing in the scripts or prompts is specific to one company. DXCM is only the example.

## Workflow

![The path to a thesis, then the cycles](assets/workflow.svg)

Thirteen skills form a thesis, run in order. Three more are recommended before the pitch. Everything else runs on a
calendar (each print, weekly, monthly) or only when needed. A **judgment** skill sends an agent to make calls you
hear about. Or you can override agent judgement and replace it with your own; a **mechanical** skill is code, with at most a helper agent that transcribes numbers.

### Form the thesis (required)

| # | Skill | Type | What it adds |
|---|---|---|---|
| 1 | collect-documents | mechanical | Every filing, release, call, deck and proxy, plus your sell-side and outside research (PDFs, screenshots, spreadsheets) filed by author tier, as original + Markdown |
| 2 | model-historicals | mechanical | 10 years of quarterly and annual statements (MOD tab) |
| 3 | model-ratios | mechanical | Growth, margins, returns, leverage, cash conversion and FCF under each line |
| 4 | model-kpis | mechanical | Non-GAAP reconciliations and company-specific operating metrics |
| 5 | model-price-history | mechanical | Daily prices, idiosyncratic moves and earnings reactions (Px Data, Px Events, Idio Chart) |
| 6 | research-filings | judgment | Report from the company's own documents: key drivers, forecast structure, Filings Charts tab |
| 7 | research-street | judgment | Report on where the sell side and investors differ from the company, and why |
| 8 | model-forecast | judgment | Driver-based quarterly 3-statement forecast; you approve the plan first |
| 9 | model-dcf | mechanical | 30-year key-driver DCF and reverse DCF; titrate market-embedded assumptions |
| 10 | model-multiples | mechanical | Where the stock trades: own history, the S&P 500, peers, comp sheet |
| 11 | model-valuation | judgment | Buy / Hold / Sell: 12-month risk / reward, 3-year IRR, bear / base / bull |
| 12 | model-summary | mechanical | SUM tab: the PM's one-page view, every number linked to its tab |
| 13 | write-pitch | judgment | The call, attacked by a PM agent; decks, a 2-page sheet, a thesis version in the brain folder |

### Recommended before the pitch

Run before write-pitch, which uses them when they are there. model-short needs model-valuation first.

| Skill | Type | What it adds |
|---|---|---|
| model-consensus | mechanical | Broker ratings, targets, estimates and revisions (Consensus tab) |
| model-momentum | mechanical | The neighborhood check: price action measured against peer momentum & the S&P 500 (Momentum tab) |
| model-short | judgment | The short check: scorecard, short type, verdict, borrow and sizing (Short Check tab) |

### Each print

Then rerun model-valuation, model-summary and write-pitch.

| Skill | Type | What it adds |
|---|---|---|
| model-earnings-before | judgment | The preview: the call, print risk / reward, set-up, implied move, frozen forecast |
| model-update | judgment | The reported quarter in MOD; you approve any forecast roll |
| model-earnings-after | judgment | The wrap: actual vs forecast, the move vs expected, the thesis checkpoint |

### Owning a position

| Skill | Type | What it adds |
|---|---|---|
| track-monitor | judgment | Weekly: new documents, the week's move, revisions, distance to your levels; files it all into the brain |
| track-review | judgment | The re-underwrite: each thesis point judged, forecast rolled, valuation refreshed, a new call |
| track-book | mechanical | Every pitched name on today's price in `_book.xlsx`; logs your trades |
| write-postmortem | judgment | After a position closes: bad luck or bad process, with lessons filed in the brain |

### Monthly, the market

| Skill | Type | What it adds |
|---|---|---|
| market-momentum | mechanical | Every GICS sub-industry and industry group in the S&P 1500, ranked by momentum, run monthly (`_market.xlsx`) |
| market-model | mechanical | The market's own model: S&P 500 P/E, implied risk premium, earnings vs multiple since 1991 |

Both run on a schedule once `node skills/model-momentum/scripts/schedule.mjs install` has been run: a launchd job on
macOS, a Task Scheduler task on Windows, the 1st of the month at 07:00.

### As needed

| Skill | Type | What it adds |
|---|---|---|
| financial-model | mechanical | The base model in one command: skills 1 to 4 on 10-Ks, 10-Qs and earnings releases only; also exported as a free standalone skill |
| model-industry | mechanical | Industry P&L and peer comparison tabs |
| model-resegment | mechanical | Carries a finished model across a change in reported segments |
| model-street | mechanical | Street Models tab: our forecast against the vendor models filed in Street Data (Canalyst, Visible Alpha) by driver, plus an actuals audit |

A skill's prefix says what it produces:

- `collect-` source document collection
- `model-` the Excel model
- `research-` a report
- `write-` a deliverable
- `track-` the upkeep of a position or the book
- `market-` whole-market work

## The brain

![The brain](assets/brain.svg)

Reports tell you where we ended up. The brain (`<research_dir>/<TICKER>/Brain/`) records how we got there.

- Each judgment skill leaves a note with its calls and assumptions in the ticker folder.
- track-monitor and track-review sweep the folder. A librarian agent files each new source into dated entries, each
  anchored to a document line or a model cell. Code rejects any entry whose number or quote is not on its line.
- write-pitch writes the plate (the current call, levels and catalyst path) and adds a thesis version. Versions are
  never edited.
- Each forecast assumption is stored with the catalyst that will test it, and marked holds or broken when it arrives.
- model-street appends a dated, code-written record of our numbers against the Street's by driver (consensus,
  each vendor model, Yahoo's EPS), so a call is later judged against what the Street believed that day.
- write-postmortem judges each decision on what was known that day and files the lessons.
- Every judgment agent reads the plate first.

The brain is plain Markdown: it reads in any Markdown viewer, and its pages link to each other.

## Example: DXCM

[`examples/DXCM/`](examples/DXCM/) holds a run on DexCom (DXCM) through the forecast, DCF, industry and consensus
tabs: the model and the filings research report.

![MOD tab](examples/DXCM/img/mod.png)
*The MOD tab: 10 years of quarterly and annual statements, with growth, margins and returns under each line.*

![Filings research report](examples/DXCM/img/report.png)
*The filings research report: about 100 cited pages from the company's own documents.*

![Idio Chart tab](examples/DXCM/img/idio_chart.png)
*The Idio Chart tab: price, valuation and stock-specific (idiosyncratic) moves against fundamentals.*

![Consensus tab](examples/DXCM/img/consensus.png)
*The Consensus tab: broker ratings, price targets, estimates and rating history.*

## Install

In Claude Code:

```
/plugin marketplace add kghoff/buyside-analyst-skills
/plugin install buyside@buyside-analyst-skills
```

Commands are `/buyside:<skill> TICKER`, e.g. `/buyside:collect-documents DXCM`.

### One-time setup

The skills need Python 3.10+ with the packages in `requirements.txt`, Node 18+, LibreOffice (recalculates and
renders the workbooks), Google Chrome (saves web pages as PDFs), poppler and tesseract (read and OCR PDFs), pango
(WeasyPrint prints the reports) and a settings file. Claude Code runs the skills in bash: on macOS the Terminal's, on
Windows Git Bash (which Claude Code itself requires).

**macOS**

1. `brew install --cask libreoffice google-chrome` and `brew install python node poppler tesseract pango`
2. `python3 -m pip install -r requirements.txt` (the `python3` the skills run)
3. The skills' Node packages, in the installed plugin folder (`/plugin` shows where it is):
   `for d in skills/*/; do [ -f "$d/package.json" ] && (cd "$d" && npm install); done`
4. The settings file: copy `settings.example.json` to `~/.config/buyside-analyst/settings.json` and fill it in.

**Windows**

1. In PowerShell: `winget install Git.Git OpenJS.NodeJS.LTS TheDocumentFoundation.LibreOffice Google.Chrome
   oschwartz10612.Poppler UB-Mannheim.TesseractOCR MSYS2.MSYS2`, and Python 3.13 from the Microsoft Store
   (`winget install 9PNRBTZXMB4Z -s msstore`; it provides the `python3` command the skills call; a python.org install
   needs the shim in step 3). If winget stops Chrome with "Installer hash does not match" (Google updates its
   installer before winget catches up), run `winget install Google.Chrome.EXE` instead. Open a new terminal, then
   check `where pdftotext` finds it; if not, add Poppler's `Library\bin` folder to your PATH. (The skills find
   Tesseract in `C:\Program Files\Tesseract-OCR` and LibreOffice in `C:\Program Files\LibreOffice` themselves. Do
   not add Tesseract's folder to PATH: it carries an older pango DLL that WeasyPrint would load instead of MSYS2's,
   and every PDF report would fail.)
2. Let Windows use long paths (filings have long names): in an administrator PowerShell,
   `New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" -Name LongPathsEnabled -Value 1 -PropertyType DWORD -Force`
3. In Git Bash, `python3 --version` must print 3.10 or later. If it does not (python.org's installer gives `python`
   and `py`, and Windows' own `python3` is a Store stub: turn that off under Settings › Apps › Advanced app settings ›
   App execution aliases), make a shim: `mkdir -p ~/bin && printf '#!/bin/sh\nexec py -3 "$@"\n' > ~/bin/python3`, and
   add `%USERPROFILE%\bin` to your user PATH.
4. In PowerShell: `setx PYTHONUTF8 1` (the documents are UTF-8; without this Python reads them as cp1252) and
   `setx WEASYPRINT_DLL_DIRECTORIES C:\msys64\ucrt64\bin`; then in the "MSYS2 UCRT64" shell from the Start menu:
   `pacman -S mingw-w64-ucrt-x86_64-pango` (WeasyPrint's pango).
5. In a new Git Bash: `python3 -m pip install -r requirements.txt`, then the Node packages as on macOS (step 3 there).
6. The settings file: copy `settings.example.json` to `C:\Users\<you>\.config\buyside-analyst\settings.json` and
   fill it in; the Chrome default already finds Windows' install (Program Files or your user folder).
   Keep `research_dir` short. The default `~/Desktop/Research` is fine: `~/Desktop` means the Desktop you see, also
   when Windows keeps it in OneDrive (`C:\Users\<you>\OneDrive\Desktop`).

Linux is untested; the macOS steps map to your package manager, and the defaults fall back to `google-chrome` and a
`soffice` on PATH.

| Setting | Required? | What it is |
|---|---|---|
| `sec_contact` | Yes | Your name and email. The SEC asks every client to identify itself. |
| `research_dir` | Yes (has a default) | Where each ticker's folder and model go |
| `alpha_vantage_keys` | No | Free Alpha Vantage API keys. Without one, call transcripts are skipped. |
| `chrome_path` | Yes (has a default) | Path to Google Chrome; the default is where each platform installs it |
| `xbrl_cli` | For model-multiples and model-industry | Path to the separate [edgar-xbrl-financials](https://github.com/kghoff/edgar-xbrl-financials) tool's `bin/cli.js`, which supplies peer financials |
| `market_data_provider` | No (default `free`) | `free` = Yahoo and Nasdaq, with Wikipedia for GICS. A paid provider once its adapter is added to `lib/marketdata/provider.mjs` |

**Sell-side and outside research.** The tools never download broker research. Drop what you have into
`<research_dir>/<TICKER>/Sellside Research/`, in any of three forms: a PDF (a broker note, an expert-call transcript, a
web piece printed to PDF), a screenshot of a data screen (PNG or JPG; one image is one document), or a spreadsheet
export (XLSX or CSV). collect-documents names each one, files it by the **author** of the view, never the channel it
came through (a JPM note read on an aggregator is still broker research; the channel is recorded as `via`), and
converts it to Markdown beside the original. The six tiers: 1 Broker Research, 2 Expert Calls (expert networks and
transcript libraries), 3 Independent Research (rating shops, quant ratings), 4 Independent Analysis (Seeking Alpha,
newsletters, fund letters, short reports), 5 News and Trade Press, and `_Street Data` (a vendor's consensus, estimates,
targets or valuation grid: the expectations bar, outside the fact ranking, so its folder carries no number). Folders filed before December 2026 used
four tiers; `node skills/collect-documents/scripts/inbox.mjs migrate <ticker folder> sellside` moves them once.
A paid data provider (FactSet, Bloomberg, ...) can supply prices, estimates, ratings and GICS instead of Yahoo and
Nasdaq once its adapter is written in `lib/marketdata/provider.mjs`. None ships today, and the research itself still
comes from this folder.

## Quick start

Run the numbered skills in order. Each one tells you what it decided when it finishes, and asks you to close the
model in Excel if it is open.

| Step | Command | Pauses to ask you |
|---|---|---|
| 1 | `/buyside:collect-documents TICKER` | Nothing. Drop sell-side PDFs, screenshots or spreadsheets into `Sellside Research/` and rerun to file them. |
| 2 | `/buyside:model-historicals TICKER` | Only if the company changed its segments |
| 3 | `/buyside:model-ratios TICKER` | Only if the analysis is already there (replace it?) |
| 4 | `/buyside:model-kpis TICKER` | Only if the sections are already there (rebuild?) |
| 5 | `/buyside:model-price-history TICKER` | GAAP or non-GAAP for the overlays |
| 6 | `/buyside:research-filings TICKER` | The as-of date and your notes or questions |
| 7 | `/buyside:research-street TICKER` | The as-of date and your notes or questions |
| 8 | `/buyside:model-forecast TICKER` | Your notes; then your approval of the forecast plan |
| 9 | `/buyside:model-dcf TICKER` | Nothing. The yellow inputs are yours. |
| 10 | `/buyside:model-multiples TICKER` | Free or paid market data; which comps to use |
| 11 | `/buyside:model-valuation TICKER` | Nothing. The agent's choices are yellow cells you own. |
| 12 | `/buyside:model-summary TICKER` | Nothing. The yellow boxes are yours; a rerun keeps them. |
| 13 | `/buyside:write-pitch TICKER` | Your notes; at the end, the unverified items to review |
| rec | `/buyside:model-consensus TICKER` | Nothing; rerun after each print |
| rec | `/buyside:model-momentum TICKER` | Nothing; the first run takes about 25 minutes to refresh the universe |
| rec | `/buyside:model-short TICKER` | Your prime broker's borrow rate, if you know it |
| print | `/buyside:model-earnings-before TICKER` | Only before overwriting something you typed |
| print | `/buyside:model-update TICKER` | Restated history (update it?); your approval of the forecast roll |
| print | `/buyside:model-earnings-after TICKER` | Only if the call transcript isn't posted yet. Rerun at T+7. |
| own | `/buyside:track-monitor TICKER [TICKER ...]` | Nothing; run weekly |
| own | `/buyside:track-review TICKER` | Your approval of the forecast roll; run when track-monitor suggests it |
| own | `/buyside:track-book` | Nothing. Tell it a fill ("bought 1000 DXCM at 64.10") to log a trade |
| own | `/buyside:write-postmortem TICKER [TICKER ...]` | Nothing. First log the last sale, run track-monitor that day and set the status to closed |
| month | `/buyside:market-momentum` | Nothing. Type only in the yellow Notes cells; your own tabs are kept |
| month | `/buyside:market-model` | First run only: the path to your earnings-vs-multiple workbook |
| opt | `/buyside:model-industry TICKER` | Which peers to include |
| opt | `/buyside:model-resegment TICKER` | Your approval of the new segment rows |
| opt | `/buyside:model-street TICKER` | Nothing. File a vendor model export (Canalyst, Visible Alpha) in `Sellside Research/` first. |

## Limitations

- **Not for banks, insurers or REITs.** model-historicals stops on them.
- **Per-broker estimates come only from reports you have.** Ratings and price targets are free; each broker's own
  estimates need its report in `Sellside Research/`.
- **Windows support is new.** The setup above and the full test suite (`run-tests.sh --full`) have been run on
  Windows 11, but the skills themselves have not yet been run end to end there. Keep a Windows laptop awake and
  plugged in during a long run: in Modern Standby (screen off) Windows slows background work almost to a stop.
  Linux is untested.
- **It takes time and Claude usage.** Each skill takes minutes to an hour and dispatches Claude subagents, which
  count against your Claude usage.

## About

Built by Kyle Hoff ([LinkedIn](https://www.linkedin.com/in/kyle-hoff-engineer)). MIT license; see [LICENSE](LICENSE).
