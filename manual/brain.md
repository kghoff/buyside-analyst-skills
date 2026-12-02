# The brain: one ticker's memory

Read `core.md` (in full) and `rules.md` first; this file is the brain's schema. Every agent that reads or writes a
ticker's brain reads it after those two. It says what the brain holds, how an entry is written, who may write what, and
how the brain is kept up.

## 1. What the brain is

The team hands each other finished reports; the brain is what remembers how we got there: what each source said, when
we learned it, how a claim changed over time, and what the thesis said at each decision. It has three layers:

| Layer | Where | Who writes it |
|---|---|---|
| Raw sources | The ticker folder as it is: filings, calls, decks, events, sell-side, the research reports and notes, plus `Monitor/`, `Reviews/` and `Analyst Notes/` | The skills and the user. **Read-only to every agent that keeps the brain** |
| The wiki | `<research_dir>/<TICKER>/Brain/` | The agents named in section 5, through the operations in section 7 |
| The schema | This file | The user |

**The brain cites; it is never the source of a number.** Every fact in it points at the line, the cell or the
calculation it came from. An agent that needs a number follows the anchor to the raw source and reads it there (R-900).

Links are ordinary relative Markdown links, so the brain reads in any Markdown viewer; Obsidian with the research
folder as its vault resolves the links into the raw sources too. Nothing needs installing.

## 2. Pages

| Page | Holds |
|---|---|
| `plate.md` | The plate file (R-062): current conclusions on top (the call, the buy / no-brainer / trim prices, risk / reward, the catalyst path, sentiment, open questions), then links to everything below. Kept to about three pages |
| `thesis.md` | The **position block** (the user's: status, since, and the trade log of every fill), then the **dated thesis versions**, newest first. Versions are only ever added |
| `drivers/<driver>.md` | One page per key driver, titled with the filings research's name (R-904) and filed under the slug `lib/brain/pages.py drivers` prints: a dated evidence timeline (company, Street, numbers) |
| `debate.md` | Each bull and bear point: first seen, last seen, who holds it, status (rising / fading / resolved), the narrative stage (R-165) |
| `guidance.md` | Hard and soft guidance, breadcrumbs, long-term targets and their run-rate (R-150, R-151, R-107, R-279) |
| `management.md` | Management's language baseline across calls and its shifts (R-106) |
| `catalysts.md` | The dated calendar of events that can move the stock |
| `assumptions.md` | The team's own forecast assumptions, each with the catalyst that tests it and its status as the catalysts play out (R-909): the base case's choices ("no CMS decision in the base") that a print, a decision or a guide will prove or break |
| `expectations.md` | Point-in-time record, **written by code** (`lib/brain/expectations.py`, run by /model-street after each Street Models build): per run date, one row per compared line and period with our number, the consensus mean (and its high and low), each vendor model's estimate and Yahoo's EPS consensus where the Consensus tab's snapshot has it. Append only, never edited; the librarian may cite it, never write it; the post-mortem judges a call against it (what the Street believed on the day the call was made) |
| `sources/` | One short summary per ingested document or article |
| `index.md` | The catalog: one line per page with its link, a one-line summary and the date |
| `lessons.md` | The post-mortems' lessons, one tagged entry each (keep / stop / start, the decision it is about, the rules written out, the alpha bucket, the key driver, the narrative stage), kept for the portfolio-level review across names. Append only |
| `log.md` | Append-only: `## [YYYY-MM-DD] <kind> \| <title>` with kind `ingest`, `backfill`, `review`, `lint`, `monitor` (a /track-monitor run) or `postmortem` (a /write-postmortem run) |

Two files belong to code, not to any agent: `log.md` (written by `lib/brain/pages.py`) and `_ingested.json` (the
ledger of what the sweep has offered, written by `lib/brain/sweep.py`).

## 3. Entry format

**Timeline pages** (`drivers/*.md`, `debate.md`, `guidance.md`, `management.md`, `catalysts.md`, `assumptions.md`,
`lessons.md`) hold one bullet per fact:

```
- [YYYY-MM-DD] <text> [<anchor>] [<anchor>]
```

- The date is **the date the fact was published** (the call, the release, the note), not today. For a fact in a
  filing it is the filing's date.
- **Anchors**, one or more on every entry:
  - a document line: `[<path relative to the ticker folder>:<line>]` or a range `[<path>:<first>-<last>]`, Markdown
    only (read Markdown before PDF, R-902). It must point at a raw source: never into `Brain/`, never into a work
    file (a folder starting with `_` other than `_md` and `_web`, or a file starting with `_`);
  - a model cell: `[<Tab>!<Cell>]`, for example `[Multiples!F7]`. The plate's style from write-pitch is accepted
    too: a parenthesised list of cells, the first with its tab, for example `(Valuation!B3, DCF!C18)` or
    `(Short Check!B6-B8, B47)`;
  - a calculation: `(calc: <expression>)`, for example `(calc: (62+63.8)/2)`. A calc is not an anchor on its own: it
    sits beside the document or cell anchors of the numbers it uses. It holds numbers and `+ - * / ( )` only; each
    of its numbers is on a cited line, at least one always; the only exceptions are 1, and the constants 2, 3, 4, 12,
    100, 1000 and 1000000 used to multiply or divide (halves, quarters, months, three years, percent and units). The
    number the entry states is its result at the precision shown.
- **Quotes** are in straight double quotes and must appear verbatim at their anchor. A paraphrase is never put in
  quotation marks.
- **Numbers.** Every number in an entry appears on its cited line, or is the result of the entry's calc. The check
  compares values as printed without `$`, `,`, `%` or sign (filings print a negative as `(5%)`; `$5.2` is `$5.20`). Not
  figures: dates, rule ids (`R-165`), form names (`10-K`, `10-Q`, `8-K`), index names (`S&P 500`), labels (`thesis point
  2`, `driver 3`, `v1` but not `v 5%`), ordinals (`1st`), quarter labels (`3Q26`) and a bare year used as a period label
  (`2027 guide`, `by early 2028.`). An entry that cites a model cell is not checked number by number (the brain does not
  recalculate workbooks; write-pitch's own anchor check reads the model), so write a cell-anchored number exactly as the
  cell shows it.
- **One line per entry.** Code reads a bullet as one line; a continuation line is not checked and not read.
- "Not in the documents" is a finding: write it as an entry anchored to where you looked.

`sources/` summaries follow the same anchor, quote and number rules; their bullets need no date of their own (the
summary's header carries the source's date).

**The plate is not entry-checked by `check.py`.** It is the pitch analyst's front page: its numbers are checked
through the pitch plan by write-pitch's own anchor check, and its prose sections (open questions, the change log, the
replies to the PM) cannot all carry anchors. Cite in it with the anchors above all the same. `check.py` holds the plate
only to the permissions in section 5.

An **`assumptions.md`** entry carries its tags right after the date:
`<the assumption, as the forecast states it> · status: {open|holds|broken|changed} · test: <the catalyst that tests it,
dated when known>`, then the detail and the anchors. `open` when filed from the forecast write-up or a model-update
note; `holds` or `broken` when a source settles its catalyst (and the librarian flags `assumption_tested`); `changed`
when a later forecast or roll replaces it. Sources: the forecast write-up (`Forecast/`), the model-update notes
(`Model Updates/`) and the review notes; any source that settles a catalyst behind an open assumption.

A **`lessons.md`** entry is written by code from the checked post-mortem plan, one line per lesson, with its tags right
after the date:
`{keep|stop|start} · decision: <the decision it is about> · rules: <R-### (the rule written out)>, ... · bucket: <the alpha bucket> ·
driver: <the key driver> · stage: <the narrative stage> · <the lesson>`, then the anchors. The date is the post-mortem's,
not the decision's. The rules' own words are the book's, not a claim about the cited line, so `check.py` does not check
that part of the line for numbers or quotes; the lesson's own text is held to its anchors like any entry. A later
round trip's post-mortem adds its own dated entries; nothing is rewritten.

## 4. Page headings the code relies on

- `plate.md` starts `# <TICKER> plate` and its first section is `## Current conclusions`, except that after a post-mortem
  code adds a `## Closed` section above it (the closing date, the verdict line and links to the note and `lessons.md`).
  The pitch analyst's conclusions below it stay as the record.
- Every timeline page has a `## Timeline` section, newest entries last, and may have an `## Earlier` section: older
  entries condensed at lint into dated summary paragraphs that keep their anchors. Nothing is deleted: an entry
  leaves its place only by moving into `## Earlier` with every anchor it carried, and is changed only by appending
  `(superseded <YYYY-MM-DD> by [<anchor>])`. Code rejects any other removal or rewrite.
- A `debate.md` entry carries its tags right after the date:
  `{bull|bear} · {new|returning} · {rising|fading|resolved} · stage: {formation|validation|violation|reversal}`, then
  the point, who holds it and the anchors. "Returning" means the point was seen before (search `debate.md` first).
- A `sources/` page is named `<YYYY-MM-DD> <short name>.md` and opens with a prose header (what the source is, its
  date, its path; not bullets), then at most 15 anchored bullets.
- `expectations.md` holds one section per run date, `## [YYYY-MM-DD] model-street run (vendors: ...)`, each a single
  Markdown table (no bullets, so it is not entry-checked). Code replaces a same-day section and never touches an older
  one; every other writer is held off it by the permissions table.

## 5. Who may write what

`lib/brain/check.py` enforces this table on every write: it compares the brain with a snapshot taken before the
writer ran, and checks the entry rules above on the bullets the writer added or changed (on every page but the plate).

| Writer | May change |
|---|---|
| Librarian (judgment) | `sources/`, `drivers/`, `debate.md`, `guidance.md`, `management.md`, `catalysts.md`, `assumptions.md`, `index.md`, and `plate.md`'s `## Links` section only (it keeps the links current). **Never** the rest of `plate.md`, **never** `thesis.md`. Never deletes a page or an entry (section 4) |
| Pitch analyst (the one caller) | `plate.md` (its conclusions and the notes under them), never its `## Links` section. Never writes `thesis.md`: write-pitch's code adds the version from the analyst's plan (`lib/brain/thesis.py`) after the brain check, and a failed check is repaired by code (`pages.py restore`) |
| Code (post-mortem) | `lessons.md` (appended) and `plate.md`'s `## Closed` section only. **Never** `thesis.md`, never the position block, never another page. Never removes a lesson (section 4) |
| Thesis reviewer | Nothing in the brain. Its review note goes to `<TICKER>/Reviews/` (the raw layer), where the librarian ingests it; its per-point statuses reach the thesis version through the pitch analyst |
| The user | The position block in `thesis.md`; `Analyst Notes/` (raw) |
| Code | `log.md`, `_ingested.json`, the skeleton, thesis versions (rendered from the pitch plan), and `expectations.md` (appended by /model-street, one section per run date) |

## 6. thesis.md

**The position block** is the user's. It sits first:

```
## Position (yours)
status: long | short | watch | closed
since: YYYY-MM-DD
trades:
- YYYY-MM-DD buy 200 @ 64.20
- YYYY-MM-DD buy 100 @ 58.90
- YYYY-MM-DD sell 150 @ 96.10
- YYYY-MM-DD sell 150 @ 104.75
```

- One line per fill, oldest first. The sides are `buy` / `sell` for a long and `short` / `cover` for a short; a long
  and a short do not overlap in one log, and a sale or cover never exceeds the shares held. The user adds a fill with
  `python3 lib/brain/pages.py trade --brain B --date D --side S --shares N --price P` or types the line by hand; code
  rejects a malformed line and names its line in `thesis.md`. The shares and price are kept exactly as typed.
- Code works out shares held on any date, average cost and exit, the round trips (a round trip ends where the shares
  net to zero), realized profit per share and in dollars, and the money-weighted return
  (`pages.py summary --brain B`). Nobody types those.
- `closed` means the position is over, or that a name was passed on: the trade log must net to zero, and an empty log
  is a pass. For `closed`, `since:` is the closing date (a pass's end; a position's last trade unless the user gives
  another).
- The old `entry price:` line (DXCM and SFM were written with it) is read and ignored, never an error; a typed one is
  kept as the user's own note. Code now computes the average cost from the log.

The block defaults from the pitch's call (Long → long, Short → short, Watch → watch) and the user confirms it once.
The first fill and every later one are the user's. No agent changes it.

**A thesis version** is rendered by code from the pitch plan (and, after a review, the reviewer's per-point statuses);
no agent writes `thesis.md` by hand. Versions sit below the position block, newest first, and are **never edited**:
a post-mortem needs each version as it stood when the call was made. The shape:

```
## v<n> <YYYY-MM-DD> (<pitch|review>)
### Call
Call: <Long | Short | Watch>
Action: <the pitch's action line>
Price: <the price on the version's date>
### Levels
buy: <price, blank when none>
no-brainer: <price, blank when none>
trim: <price, blank when none>
### Thesis points
1. <head>
### Since the last version          (after a review: every point of the previous version once)
- v<n-1> point 1, <head as it was> — <intact | weakened | broken | dropped | replaced by <k>> (reviewer: <status>): <reason, when they differ or the point is dropped or replaced>
### Key drivers
- <name> — base view holds: <yes | no>; turning: <yes | no>   (after a review, from the reviewer's plan)
### Risks and tripwires
### Pre-mortem
### Catalysts
### Links
```

`v<n>` counts up from 1 with no gaps; the date is the plan's as-of date; `(pitch)` when write-pitch ran on its own,
`(review)` when a `/track-review` produced it. The levels are plain numbers (no `$`) so code can read them.

## 7. Operations

- **Ingest** (the procedure is `lib/brain/ingest.md`). A sweep, not wiring into every skill: `/track-monitor` and
  `/track-review` run it, so the brain catches up with whatever ran in between. Code lists the new Markdown sources
  (`sweep.py`), the librarian files them in batches of at most twelve, `check.py` gates each batch, and code marks
  them ingested and writes the log. A new source yields a `sources/` summary, timeline and debate entries, and flags.
- **Query.** Any agent, or the user in a chat, reads `plate.md` and `index.md` first, then drills into the pages, then
  follows the anchors to the raw sources for any number it uses.
- **Lint** (the librarian with `lint_prompt.md`, at the start of each review): contradictions between pages; claims
  superseded by a newer source or shown wrong by one that settles them (R-909; marked `(superseded <date> by <anchor>)`,
  dated the day it is marked, never deleted); key drivers with no entry in
  180 days; pages over length.
- **Backfill** (the first run on a name with no brain): the librarian ingests the latest research reports and notes,
  the pitch, the last four releases and calls, the newest 10-K and 10-Q, and the last twelve months of events,
  sell-side and the user's notes; everything older is recorded as seen and parked, not read. write-pitch's old plate
  becomes `plate.md`; thesis version 1 comes from the current pitch plan; the user confirms the position block.

## 8. Size

`plate.md` stays at about three pages: conclusions on top, links below, detail on the pages it links. A timeline page
over 150 bullets is condensed at lint: the oldest entries move into `## Earlier` as dated summary paragraphs that keep
their anchors. `lessons.md` is the exception: it is append-only and read whole by the portfolio-level review, so it is
never condensed (no `## Earlier`, no superseding). `sources/` summaries hold at most 15 bullets.
