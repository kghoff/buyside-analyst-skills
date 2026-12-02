---
name: collect-documents
description: Collect every raw research document for a public company into one local folder (the first step of any company work-up: collect every raw document before reading any of them): 10 years of 10-Ks, 10 years of 10-Qs (the same fiscal years as the 10-Ks, plus the current year), earnings press releases, every other company release on an 8-K (News Releases), earnings call transcripts, investor decks, investor event transcripts, segment recasts, 10 years of annual proxy statements (DEF 14A) and the SEC correspondence (comment letters and the company's responses) for the same years, saved as PDF + Markdown; also files and converts the sell-side research PDFs the user drops into the ticker's Sellside Research folder. Use when the user runs /collect-documents TICKER or asks to gather/batch all filings and transcripts for a ticker.
argument-hint: TICKER [--out DIR]
---

# /collect-documents

```bash
SK="<this skill's base directory>/scripts"      # the base directory is shown when the skill loads
SKILLS="<this skill's base directory>/.."
RD=$(python3 "$SKILLS/../lib/settings.py" research_dir)   # your research folder: research_dir in the settings file
```
Skills and agents are named here without a prefix. Installed as a plugin, Claude Code lists them as
`buyside:<name>` (e.g. skill `buyside:model-historicals`, agent `buyside:filings-analyst`): use the name as listed.

Arguments: `$ARGUMENTS` (a ticker, optionally followed by `--out DIR`; default output root is `$RD`, the `research_dir` in your settings file (your Desktop's Research folder unless you changed it)).

## Step 1: Run the script (SEC + Alpha Vantage)

If `"$SKILLS/collect-documents/node_modules"` is missing, first run `npm install --prefix "$SKILLS/collect-documents"`.

```bash
node "$SKILLS/collect-documents/scripts/gather.mjs" $ARGUMENTS
```

Run it with the maximum Bash timeout (600000 ms). If it times out, rerun the identical command; it resumes from the manifest. If it exits non-zero, show the user the error and STOP; don't dispatch the agent.

File names put the fiscal year first (`DXCM 2024 Q1 10-Q`, `2024 Q1 DXCM release 2024-05-01`) so every folder sorts by date. The script renames any folder gathered with the old quarter-first names (`Q1 24 ...`) before it starts; to rename one without a rerun: `node "$SKILLS/collect-documents/scripts/relabel.mjs" <DIR>`.

Proxy statements: one annual DEF 14A per 10-K, labeled with the fiscal year it reports on (`DXCM 2024 proxy filed 2025-03-27`, the proxy that follows the FY2024 10-K). Special-meeting proxies, extra soliciting material (DEFA14A) and preliminary drafts (PRE 14A) are not collected (house default). A `proxy:` gap for the newest year usually just means it isn't filed yet; a rerun picks it up.

SEC correspondence: every SEC comment letter (form UPLOAD) and company response (CORRESP) filed from the start of the oldest 10-K's fiscal year, in `SEC Correspondence/` (`2023-07-10 DXCM SEC comment letter`, `2023-08-01 DXCM company response`). A PDF letter's Markdown copy is its text layer (`pdftotext`); a scanned letter with no text layer keeps only the PDF (its manifest note says so). Letters are released on EDGAR some weeks after a review closes, so a rerun can add new ones. Targeted runs (`--only`) never collect them.

Company news: every 8-K of the last 3 years but the earnings ones (a payer or FDA decision, a management change, a
deal, a Reg FD release) goes to `News Releases/` (`2026-11-19 DXCM 8-K 8.01 EX-99.1`; an 8-K with no press release
attached is saved whole, `2026-08-04 DXCM 8-K 5.02`), its decks to `Investor Decks/` as before. The names never read
like an earnings release, so the print logic (track-monitor, model-update) never counts them. A targeted run with
`releases` takes them too (the weekly /track-monitor asks for `last2`).

The first line of output is `TICKER → DIR`. Take DIR from that line; never build the path yourself.

## Step 2: Read the manifest

Read `DIR/_manifest.json`. Note:
- the company name
- the 12-quarter window (the quarters with a `call:` entry)
- the open script gaps: `pr:*` and `deck:*` ids with status `missing`
- the existing `agent:*` entries (a previous IR agent pass)

## Step 3: Dispatch the IR agent

If there are `agent:*` entries AND no open `pr:`/`deck:` gaps, skip this step and say in the report that a previous IR pass exists and no script gaps are open.

Otherwise dispatch ONE `general-purpose` agent with the prompt below, filling in the bracketed values.

> You are completing a buy-side research folder for {COMPANY} ({TICKER}) at `{DIR}`. SEC filings and Alpha Vantage transcripts are already there; don't touch them. Your job is the material that's only on the company's investor relations (IR) site or the web, for fiscal quarters {OLDEST_QUARTER} through {NEWEST_QUARTER}:
>
> 1. **Open gaps** the SEC didn't have: {OPEN_GAP_IDS_WITH_LABELS}. `pr:` ids are earnings press releases (save into `Press Releases/`), `deck:` ids are quarterly earnings decks (save into `Investor Decks/`). Fill each one with THAT SAME id (`--status found` plus its files), named like the gap's label, which puts the fiscal year first (e.g. `2024 Q3 {TICKER} deck.pdf`), or leave it alone if you can't find it.
> 2. **Investor events** in the window: investor/analyst days, capital markets days, product/strategy events, and major conference presentations by the CEO/CFO. For each, save a transcript if one is published (IR site, or a company-hosted page). If there's none, save the slides. If it's video only, register it as `missing` with the video URL and reason "video only, no transcript". Save into `Investor Events/` named like `2024-06-13 {TICKER} Investor Day.pdf`, with id `agent:event-YYYY-MM-DD-<slug>`.
> 3. **Segment recasts / reconciliations**: when the company re-segmented or published historical recast or reconciliation tables (often under "other documents", "financial information" or as an 8-K exhibit linked from IR). Save into `Segment Recasts/`, named with the date first (`2024-06-13 {TICKER} segment recast.pdf`).
>
> Already registered by a previous pass; don't redo these: {EXISTING_AGENT_IDS_OR_NONE}.
>
> How to save:
> - PDFs: `curl -L -A "Mozilla/5.0" -o "{DIR}/<Category>/<name>.pdf" "<url>"`. If `file` doesn't report a PDF, delete the file and register the item `missing` with the reason.
> - HTML pages (e.g. transcripts): save the HTML to a temp file, then `node "$SKILLS/collect-documents/scripts/convert.mjs" page.html "{DIR}/<Category>/_md/<name>.md"` and `node "$SKILLS/collect-documents/scripts/render.mjs" page.html "{DIR}/<Category>/<name>.pdf"`. Markdown copies always go in the category's `_md/` subfolder. Never type out document text yourself.
> - Register EVERY item you save or fail to find:
>   `node "$SKILLS/collect-documents/scripts/manifest.mjs" add "{DIR}" --id "<id>" --category "<Category>" --label "<name>" --status found|missing --url "<source url>" --file "<Category>/<name>.pdf" [--file "<Category>/_md/<name>.md"] [--reason "<why missing>"]`
> - Always register exactly one summary entry per category you searched: `--id agent:searched-events` (category `Investor Events`) and `--id agent:searched-recasts` (category `Segment Recasts`), with `--status skipped --reason "searched <where>; found N"`.
>
> Rules:
> - Every name starts with its year: `YYYY Qn ...` for a fiscal quarter, `YYYY-MM-DD ...` for a dated event, never `Q3 24 ...`, so each folder sorts by date.
> - Only save content you actually fetched. Never write a transcript or summary from memory.
> - Don't get around paywalls or logins. If something needs one, register it `missing` with the reason.
> - Never overwrite existing files.
> - Stop after about 40 items or 30 minutes.
> - Finish with a short list of what you found and what you couldn't.

## Step 4: File sell-side and outside research

Sell-side reports sit behind the user's own logins (brokerage accounts, research subscriptions, aggregators such as an expert-network transcript library or a consensus-data vendor), so the skill never downloads them. The user drops the files into `DIR/Sellside Research/` (the script creates the folder) in any of three forms, and this step files them. Never fetch these yourself, and never get around a login or paywall.
- a **PDF**: a broker note, a rating shop's report, an expert-call transcript, a web piece printed to PDF;
- an **image** (PNG or JPG): a screenshot of a data screen (a consensus or targets page). One image is one document; a screen that needs two screenshots is two documents, titled "... (1 of 2)" and "(2 of 2)";
- a **spreadsheet** (XLSX, XLSM or CSV): a vendor's export of consensus, estimates, targets or a valuation grid, saved as values (a sheet of live add-in formulas holds no numbers and is refused at conversion).

1. `node "$SKILLS/collect-documents/scripts/inbox.mjs" pending "DIR" sellside` lists the files not yet registered with their `format` (`pdf`, `image`, `sheet`) and what can be read from them: a PDF's page count, title and first-page text; a screenshot's OCR text (empty, with a `note`, when tesseract is missing: open the image); a spreadsheet's sheet names and first cells. If the list is empty, skip to step 5.
   A non-research reference document (a guide, a cheat sheet) is not a report: leave it out of the plan and tell the user.
2. From each file decide, and write to a temp `plan.json` as `[{"file", "date", "firm", "type", "title", "tier", "via"}]`:
   - `file`: exactly as `pending` printed it (it may include a tier folder).
   - `date`: the document's own date (YYYY-MM-DD): a report's publication date, a transcript's interview date, a data export's as-of date (not the download or print date).
   - `firm`: **the author of the view**, short name: JPM, Morgan Stanley, BofA, Goldman Sachs, William Blair, Morningstar, CFRA, Argus, Schwab, LSEG StarMine, SmartConsensus; for an expert call the network or transcript library (AlphaSense, Tegus, Third Bridge, GLG...); for a data export or screen the vendor (Visible Alpha, Koyfin, Google Finance...); for web pieces the outlet: Seeking Alpha, MD+DI, HME News, Reuters...
   - `via`: only when the channel differs from the author: a JPM note read on AlphaSense is `firm` JPM, `via` AlphaSense; a note from the user's own brokerage needs no `via`. The channel never changes the folder.
   - `type`, one of: `initiation`, `deep dive`, `industry`, `preview`, `flash note`, `earnings recap`, `rating change`, `event takeaways`, `survey`, `company report` (a standing full report such as Morningstar's or CFRA's), `quant rating` (a model-generated rating page: Schwab Equity Ratings, LSEG StarMine, Argus A6, SmartConsensus), `article` (an analysis or opinion piece: Seeking Alpha, Substack, newsletter), `investor letter`, `short report`, `news`, `expert call` (an expert-network interview or transcript), `consensus data` (a multi-broker export or screen: consensus, estimates, revisions, targets, a valuation grid, a tear sheet).
   - `title`: the headline as printed (blank for a quant rating with none); for an expert call the expert's role and the topic ("Former regional sales VP, competitor, on CGM pricing"); for a data export what it holds ("Consensus by line item, trend and dispersion"). If you can't identify the firm or date from the first page, read more of the file before guessing.
   - Vendor exports name no firm in the file: a Canalyst model's Front Page says "Company Model:" and names
     modelsupport@alpha-sense.com (firm `Canalyst`, type `financial model`, `via` AlphaSense, date = its "Updated"
     cell); a Visible Alpha export's header says "Source: consensus" or "Consensus Calculated" (firm `Visible Alpha`,
     type `consensus data`, or `preview` for an earnings tear sheet; date = its As Of / Consensus Calculated cell); an
     expert-call transcript names the network (firm `AlphaSense`, `Tegus`, ...; type `expert call`; the expert's seat
     in the title). A file already registered under the same date, firm and title is a duplicate: leave it out of
     the plan and tell the user.
   - `tier`: leave it out for firms ranked in the `FIRM_TIERS` list in `scripts/inbox.mjs` (the script knows them). Otherwise give it, by the author: `1` broker research (banks, research brokers, industry specialists), `2` expert calls (expert networks, transcript libraries: an operator's first-hand account), `3` independent research (rating shops, quant ratings), `4` independent analysis (Seeking Alpha, Substack, newsletters, fund/investor letters, short sellers, university student funds), `5` news and trade press, `6` street data (a vendor's multi-broker consensus, estimates, targets or valuation data: the expectations bar, which the street research keeps outside its fact ranking).
3. `node "$SKILLS/collect-documents/scripts/inbox.mjs" register "DIR" sellside plan.json` renames each to `<date> <firm> <type> - <title>.<ext>` (the original keeps its extension; every folder sorts by date), moves it into its tier folder (`1 Broker Research`, `2 Expert Calls`, `3 Independent Research`, `4 Independent Analysis`, `5 News and Trade Press`, and `_Street Data`, which carries no number because it sits outside the ranking), registers it with its tier and `via`, and records the original file name. It checks the whole plan first and renames nothing if any entry is wrong. Reports filed before tiers existed (still at the folder root) move with `inbox.mjs tidy "DIR" sellside`. A ticker filed before 2026-12-02 under the old four tiers moves to the six, once, with `node "$SKILLS/collect-documents/scripts/inbox.mjs" migrate "DIR" sellside` (it prints every move; running it again does nothing). Run it when `pending` or `tidy` complains about an old tier folder, and tell the user what moved.
4. Step 5 converts them. PDFs and images show up in `slides.mjs pending` like decks: use the report prompt below (not the slide prompt) for `Sellside Research` items; an image is one page with no text layer, so the reader works from the image alone and every number is checked against its OCR. A PDF's Markdown also gets a dropped-text check against its text layer; `finish` prints `thinPages` for pages that may have lost text. Look at those pages before reporting; after fixing one by hand, `node "$SKILLS/collect-documents/scripts/slides.mjs" recheck "DIR" "<id>"` redoes the check. Spreadsheets are converted by code, no agent: `python3 "$SKILLS/collect-documents/scripts/sheet2md.py" pending "DIR"` lists them and `python3 "$SKILLS/collect-documents/scripts/sheet2md.py" convert "DIR" "<id>"` writes every sheet as Markdown tables (a broker table is also written in the columns /model-consensus reads) and registers it. It stops on a workbook of formulas without values: ask the user to re-export it as values.

Report prompt:

> Convert sell-side research report pages to Markdown for a buy-side analyst. For each page number in {PAGES} of the report in `{WORK}`: Read the image `page-NNN.png` (NNN = 3-digit page number) AND the text file `page-NNN.txt` (the part before `----- OCR -----` is the PDF's own text layer; the OCR parts are only for numbers inside pictures). Write `page-NNN.md` in the same folder. Skip pages whose `.md` already exists. Do not write anything else. Read every page yourself; never copy one page's Markdown to make another.
>
> What to write for each page:
> - Prose: copy the wording from the text layer exactly. Never paraphrase, shorten or summarize. Rejoin lines broken mid-sentence and words hyphenated across lines. Use the image for reading order (in multi-column layouts read each column top to bottom, sidebar after the main text), headings (`##` / `###`), bullets and bold.
> - Tables (estimates, financial summaries, valuation, key data): Markdown tables with every row and column, numbers exactly as printed (keep $, %, parentheses, units, and estimate markers such as 2027E).
> - Charts: a line `Chart: <chart title> (<units>)`, then a Markdown table of the data labels printed on the chart. Only printed labels: never estimate a value from bar heights or axes; write "not labeled" where there is no label. Skip axis tick values.
> - Rating / price-target / key-data boxes: a small table or list, as printed.
> - The analyst block on the cover (names, titles, firm, phone, email): keep it, as printed. Running headers, footers and page numbers on later pages: skip.
> - A page that is only legal disclosures, analyst certification, rating definitions or ratings-distribution text: write exactly `[Disclosures page: legal text not converted; see the PDF]` and nothing else. If such a page also has a rating / price-target history table or chart, convert that table or chart, skip the legal text, and end the page with the line `[Legal text not converted; see the PDF]`. Methodology text (how a score or rating is built) is not legal text: convert it.
> - Photos or logos with no data: one line `[Image: short description]`.
> - Web pages printed to PDF: skip site navigation, ads, cookie notices and related-article lists; write only the article, and end the page with the line `[Legal text not converted; see the PDF]` if you skipped anything.
> - Don't add commentary, summaries or any number you calculated.
>
> Finish by listing the pages you wrote.

## Step 5: Convert slide decks and reports to Markdown

Earnings decks and investor event slides are PDFs whose charts and tables are often pictures. Claude reads each slide image and writes it as Markdown; a script checks every number against the slide's own text + OCR. Needs poppler (`pdftoppm`, `pdftotext`) and `tesseract` (on PATH, or on Windows in its install folder; the README's setup names the install for each platform).

1. `node "$SKILLS/collect-documents/scripts/slides.mjs" pending "DIR"` lists the decks, sell-side PDFs and sell-side images without a Markdown copy (reruns skip converted ones; `image: true` marks a screenshot, one page, read with the report prompt). If the list is empty, skip this step.
2. For each deck: `node "$SKILLS/collect-documents/scripts/slides.mjs" prep "DIR" "<id>"` (renders `page-NNN.png` + `page-NNN.txt` into its `work` folder; prints `pages` and `toRead`, the pages that aren't blank: only those need reading). Use a 600000 ms timeout; rerun if it times out (it resumes).
3. Split the slides into batches of at most 25 (one deck can be several batches; small decks can share a batch). Dispatch `general-purpose` agents with `model: sonnet`, at most 5 at a time, each with the prompt below.
4. When a deck's batches are all back: `node "$SKILLS/collect-documents/scripts/slides.mjs" finish "DIR" "<id>"`. It refuses if any slide is unwritten; dispatch an agent for the missing pages and finish again. It writes `<Category>/_md/<name>.md`, adds it to the manifest and deletes the work folder. Note each deck's `unconfirmed` count for the report.

> Convert slide images to Markdown for a buy-side model. For each page number in {PAGES} of the deck in `{WORK}`: Read the image `page-NNN.png` (NNN = 3-digit page number), and write `page-NNN.md` in the same folder. Skip pages whose `.md` already exists. Do not write anything else. Read every page image yourself; never copy one page's Markdown to make another, even if they look alike.
>
> What to write for each slide:
> - Every word and number printed on the slide, in reading order. The slide title as `### Title`.
> - Tables (reconciliations, guidance, segment data) as Markdown tables, every row and column, numbers exactly as printed (keep $, %, parentheses, units such as "($MM)"). If two tables sit side by side, write them as two separate tables.
> - Charts: a line `Chart: <chart title> (<units>)`, then a Markdown table of the data labels printed on the chart, by category or period (e.g. `| Quarter | Revenue | Organic growth |`). Only printed labels: never estimate a value from bar heights or axes; write "not labeled" if a bar or point has no label. Skip axis tick values.
> - Footnotes and source notes, as printed.
> - Photos, logos, diagrams with no data: one line `[Image: short description]`.
> - Don't add a slide-number heading, commentary, summaries or any number you calculated.
>
> Finish by listing the pages you wrote.

## Step 6: Report

Run `node "$SKILLS/collect-documents/scripts/manifest.mjs" render <DIR>`. Then tell the user:
- the folder path
- counts by category
- every gap (missing/deferred) by name with its reason
- slide decks converted, and each one with unconfirmed numbers (count), which the user should spot-check against the PDF
- sell-side reports filed (firm, date, type), and any page flagged for possibly dropped text
- if any transcripts are `deferred`, that rerunning `/collect-documents TICKER` later will finish them (reruns only fetch what's missing)

Never say "done" while hiding a gap.

## Targeted fetch (for other skills; not part of a /collect-documents run)

When another skill's agent needs a few of a peer's documents (a competitor's earnings call, 10-Q, 10-K or release),
don't run the full skill. The research agents have no shell, so they write requests and the main agent fetches:

```bash
node "$SKILLS/collect-documents/scripts/peer_docs.mjs" --requests <agent out dir>/doc_requests.txt --subject <TICKER>
```
- Request lines: `TICKER kinds quarters | why`, e.g. `DXCM calls 2026Q3 | CGM share`. Kinds: `calls`, `10-Q`,
  `10-K`, `releases` (comma-separated); quarters: `2026Q3[,2026Q2]` or `last2`. At most 6 lines; the subject's own
  ticker is refused (its documents are already collected).
- It runs `gather.mjs PEER --only <kinds> --quarters <q>` once per peer. Documents already in
  `<research_dir>/<PEER>/` come back `local` and are not refetched; the rest are fetched with the same names, `_md/`
  copies and manifest ids a full run uses, so a later full `/collect-documents PEER` skips them.
- It writes `peer_docs.json` next to the requests: `[{ticker, label, status, md, reason, why}]`, `md` absolute. Send the
  agent the `found` / `local` paths; it cites each by its label.
- Not covered (full run only): decks, investor events, segment recasts, proxies, the IR agent and sell-side filing.
  Transcripts count against the Alpha Vantage daily limit; a spent limit comes back `deferred`.
