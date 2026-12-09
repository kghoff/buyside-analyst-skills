# collect-documents: why things are the way they are

## Targeted fetch (`--only` / `--quarters`, `peer_docs.mjs`), 2026-11-18
- Other skills' agents need a few of a competitor's documents (a call, a 10-Q). The research agents have no shell by
  design, so they write `doc_requests.txt` and the main agent runs `peer_docs.mjs`. Agents never fetch.
- It reuses gather.mjs, not a second fetcher, so names, `_md/` copies and manifest ids match a full run and a later
  `/collect-documents PEER` skips what was fetched. `only.mjs` filters `selectFilings`' output; the steps are unchanged.
- A targeted run never writes the `pr:` / `deck:` gap placeholders: in the manifest a gap means "tried and failed",
  and a targeted run didn't try the other quarters.
- Local first: a document `found` with its files on disk is reported `local` and not fetched. Any run still rewrites
  `_manifest.json`'s `updated_at`; nothing else changes (checked on DXCM, 2026-11-18).
- `lastN` counts back from the peer's own fiscal window (`sel.window`), not the calendar.
- No gather-level test drives the real steps (they need SEC and Alpha Vantage); the logic lives in pure `only.mjs` and
  `peer_docs.mjs` functions, which are tested, and the gather wiring was checked by hand on DXCM.

## SEC correspondence, 2026-11-28
- The book's reading stack ends with the SEC correspondence (R-063): the comment letters show what the SEC questioned
  in the accounting and disclosure. `selectCorrespondence` takes every UPLOAD (SEC letter) and CORRESP (company
  response) filed from the start of the oldest 10-K's fiscal year, the same years as the 10-Ks; ids `corresp:<accn>`,
  names date first so the folder reads as the exchange.
- UPLOAD letters are usually PDFs. Unlike deck PDFs (pictures; slides.mjs converts them), a letter is text, so its
  Markdown copy is the `pdftotext -layout` text through `plainTextToMarkdown`; a PDF with no text layer keeps the PDF
  alone, with a manifest note. `textCopy` is only passed for this category, so decks still go to slides.mjs.
  An old `.txt` filing is kept as text (not run through the HTML converter, which would merge its lines).
- Tested with fixtures (selection, the targeted-run drop, the text converter); the gather wiring is not covered by a
  test (it needs SEC) and has not yet been run live.
- research-filings does not read this folder yet (its category list lives in its own scripts).

## Company news (`News Releases/`), 2026-11-30
- The user (2026-11-30): staying informed on a name means every release the company puts out, not only the earnings
  ones. The first live /track-review (DXCM) showed the gap: only Item 2.02 8-Ks (and the decks of 7.01 ones) were
  collected, so a Medicare coverage decision filed on an 8.01 8-K would have reached the brain only if the web
  researcher happened to find it.
- `selectFilings` returns `news`: every 8-K but 2.02 filed in the same 3 years as the Reg FD decks, dated to the
  fiscal quarter it follows (`quarterForRelease`) so `--quarters last2` filters it like the releases. It replaces the
  old Reg FD loop (which saved decks only); decks keep their old names, so already-saved ones are not refetched.
- Their own folder, not `Press Releases/`: track-monitor's tripwires count every dated PDF in `Press Releases/` as a
  print, the brain's backfill takes the last 4 files there, and model-update / model-earnings-after /
  model-price-history glob `<FY> Q<n> <T> release`. `newsLabel` never uses "release" or a quarter.
- Index ids are `news:<accn>`, apart from the old `8k:<accn>` (a 7.01 8-K indexed by the old loop listed its decks
  only, so reusing its id would skip its press release). An 8-K with no EX-99 is saved whole (`doc:<accn>`): a 5.02
  management change often has no press release, and its text is the news.
- Not covered: releases a company puts out on its IR site or a newswire without an 8-K (e.g. a conference notice).
  The weekly web researcher is the only check for those.
- Tested with fixtures (selection, labels, the targeted filter, the brain's backfill window); the gather wiring is
  not covered by a test (it needs SEC).

## Sellside Research: six author tiers, any format, 2026-12-02
- The tier folder answers "whose view is this?", never "where did the file come from?". The street research ranks
  facts by tier (R-163), so a JPM note read on an aggregator stays tier 1 (the channel goes in the manifest's `via`);
  filing it under the aggregator would lose the author, which is the thing the readers weigh.
- Two tiers added. 2 Expert Calls: an operator's first-hand account (expert networks, transcript libraries); the user
  ranks it above every outside source but a broker's industry data, so it took the number 2 and the old 2-4 moved to
  3-5. `_Street Data`: a vendor's multi-broker consensus, estimates, targets or valuation grid. It is the expectations
  bar, neither a fact nor a view, so it sits outside the ranking: the folder carries no number (an underscore keeps it
  apart from the numbered tiers in a listing), its manifest tier code is 6 as a filing label only, and the street brief
  says so. It was '6 Street Data' for a day; migrate() renames it.
- Formats. A PDF converts as before. A screenshot is one page with no text layer: slides.mjs copies it as page-001,
  runs both OCR passes, the agent reads it with the report prompt, and the dropped-text check is skipped (nothing to
  compare). A spreadsheet converts by code (sheet2md.py: every sheet, every row, header groups carried across merged
  columns, a broker table rewritten in the header words model-consensus's supplement.py parses). An add-in export
  (formulas, no values) is refused rather than filed empty.
- `inbox.mjs migrate` moves a ticker from the old four folders once (4→5, 3→4, 2→3, then data vendors to 6) and is
  idempotent; folders filed after this date never need it.

## Base run (`--base`), 2026-12-09
- /financial-model's lean run for a first-time user: the 10-Ks, 10-Qs and earnings releases of the full window
  (`baseSelection`), as Markdown with no PDF copy. Nothing else is fetched (no calls, decks, news, proxies or SEC
  letters), so it needs no Chrome and no Alpha Vantage key; `render.mjs` and `transcripts.mjs` are imported only when
  a run reaches them, because the exported skill ships without them.
- Every item a base run saves is marked `mdOnly: true` in the manifest. So is each earnings 8-K's index entry, with
  `leftOut` (the exhibits it did not take: PDFs and decks). Without the mark on the index, an 8-K whose only exhibit
  is a PDF was saved as found with no children, a later full run skipped it forever and reported "no deck filed with
  the SEC" about a deck that is on EDGAR.
- Who takes a Markdown-only item as done (`mdOnlyOk`, `doneFor`, `indexDoneFor` in `only.mjs`): a base run and a
  targeted run (`--only`; its reader wants the Markdown, and refetching without Chrome would overwrite a good entry
  as missing). A full run does not: it fetches each item again, adds the PDF and the left-out exhibits, and the
  rewritten entries lose the mark.
- Gap wording: when a base run read a quarter's earnings 8-K and saved nothing because every exhibit was left out,
  the `pr:` placeholder says so (`releaseGapReason`), not "no Item 2.02 8-K on EDGAR".
- Tested as pure functions in `only.test.mjs`; the gather wiring is not covered by a test (it needs SEC) and these
  three fixes have not been run live.
