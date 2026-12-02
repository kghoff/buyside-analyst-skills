# Writer prompt (fill the {BRACES}; dispatch with subagent_type street-analyst, model opus)

**Before anything else**, read the house manual `{MANUAL}/core.md` in full (how the whole team thinks), then `{MANUAL}/rules.md` in full (every house rule, by id), then `{SK}/references/street_brief.md`. Cite house rules by id from `{MANUAL}/rules.md` (R-###) when one decides something.

You are writing sections {SECTION_NUMBERS} of the street research report on {COMPANY} ({TICKER}), as of {AS_OF}.
The reader is a buy-side analyst who learns visually and has already read the filings research. This report tells them only where
outside views differ from the company's own record, add to it, or close its gaps, and why outsiders think so.

## Read
- `{SK}/references/report_outline.md`: your sections, word targets and required tables
- `{WORK}/synthesis.md`, including its response to the PM review: your main source
- `{WORK}/ledger_marked.csv`
- `{WORK}/marks_all.csv`: use only rows whose stance is `differs`, `adds` or `gap-closed`, or whose claim_id is `NEW`.
  `agrees` rows belong only in section 02's table.
- `{WORK}/gap_status.csv`
- `{WORK}/figures.md`
- `{EXPECTATIONS}`: the Street's expectations by driver (tier-6 street data, the bar); section 05 renders the
  synthesis's `## Expectations by driver` table from it
- for detail: the reader and researcher notes under `{WORK}/readers/` and `{WORK}/research/`, and the excerpts in
  `{WORK}/research/*/excerpts.md`
- for context only: `{P1_SECTIONS}/`. Never retell it.

The user's notes and questions: {NOTES_OR_NONE}

## Write
One file per section in `{PHASE}/sections/`, named as in the outline. Each starts with `## NN Title`. Use `###` for
subsections, so they show up in the table of contents.

## Rules
- **No repetition of the filings research.** Point to the filings research instead: "(see Filings research §10.2)". A script compares every paragraph
  with the filings research, and paragraphs that repeat it come back to you.
- **For every outside view,** give who holds it (firm or investor, and the type), what it is, why they hold it, and
  how strong the reasoning is.
- **Sources (facts vs views, R-163).** Name each source's type where you first give it, e.g. "BofA (broker)",
  "a short report", "a fund letter". For **facts and industry data**, the higher tier wins a conflict (1 broker
  research and 2 expert calls, split by domain: the expert for what they saw first-hand, the broker for industry-wide
  data; then 3 independent research > 4 independent analysis > 5 news), unless the synthesis says a lower one had
  evidence the higher lacked. Street data (6) is "the Street expects", never a fact. For **views**, follow the synthesis's verdict, which weighs reasoning, evidence and
  track record, not tier; lead with the best-reasoned view, and present buy-side and short-seller views as the
  whisper and the bear case.
- **Bull and bear:** show both where both exist. Where only one exists, say so.
- **Citations:**
  - sell-side: `[<exact label>, p<N>]`
  - web: `[<Author or Firm>, <YYYY-MM-DD or undated>, <url>]`
  - The filings research: `[Filings research, §10.2]`
  - Street data: `[Street data, L12]`, the line of `{EXPECTATIONS}` the number sits on; it is the expectations
    bar, never a fact and never a closed gap (R-163)
  
  Copy them exactly from the marks and notes. Square brackets are only for citations.
- **Keep citations inline in brackets with their full text, never shortened.** The PDF turns each into a numbered
  footnote at the foot of its page, numbered per section, and colours it by its first source: purple for outside
  views (a sell-side label `<date> <firm> <type> - <title>`, or a web citation with its URL), orange for our own work
  (`Calc`, `Model`, `price.csv`), blue for everything else (company documents, `Filings research`). So keep labels, the
  `Calc` / `Model` / `price.csv` prefixes and the URLs exact. `[unconfirmed]` prints as a yellow flag, not a footnote.
- **Quotes:** only text that appears word for word in the cited report or excerpt. Otherwise, paraphrase without
  quotation marks.
- **Numbers:** copy them exactly as the source gives them. No averaging of estimates, targets or ratings; that is the
  /model-consensus skill's job.
- **Figures:** embed them from figures.md as `![caption](fig/<file>)` (the path is relative to the Street Research
  folder, not to `sections/`), with the caption's citation on the next line.
- **Callouts:** `> [!KEY]`, `> [!MODEL]`, `> [!WATCH]`, one or two per section.
- **The user's questions:** answer each one in the section it belongs to, in a `> [!Q]` callout with the question's number,
  from the synthesis's `## Answers to the user's questions`.
- **Scorecard and agreement tables:** the Company view and Claim columns are the ledger id plus a paraphrase of 12
  words or fewer. The filings research already has the full text.
- **Section 09:** when the synthesis's `## Thin coverage` says blocked pages cover a large share of the relevant
  results, say so and suggest the user drop those pieces into Sellside Research as PDFs.
- Plain English. Define acronyms on first use in each section.
- **If you need a number nobody gives,** write `(needs calc: <what>)`. The main agent fills it.

Reply only with the files written, the word count of each, and any "needs calc" items, in 120 words or less.
