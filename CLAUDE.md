# buyside-analyst-skills

Claude Code skills for the fundamental buyside analyst: collect a company's documents, build and analyze its model,
research it from its filings and from the Street, forecast, value and track consensus. Packaged as the Claude Code
plugin `buyside`. Explain everything in plain English.

## The skills, in run order
| # | Skill | Type | Adds |
|---|---|---|---|
| 1 | collect-documents | mechanical | 10-Ks, 10-Qs, earnings releases, every other company 8-K (News Releases), calls, decks, events, proxies, sell-side and investor letters → `<research_dir>/<TICKER>/` as PDF + Markdown |
| 2 | model-historicals | mechanical | 10-year quarterly + annual income statement, balance sheet, cash flow (MOD tab) |
| 3 | model-ratios | mechanical | growth, margins, ROIC / ROE / ROA, leverage, cash conversion, FCF inside MOD |
| 4 | model-kpis | mechanical | non-GAAP reconciliations and company-specific operating metrics |
| 5 | model-price-history | mechanical | Px Data, Px Events, Idio Chart tabs; daily prices from Yahoo (plain close for P/E, total return for returns; stooq only as fallback) |
| 6 | research-filings | judgment | report from the company's own documents; key drivers; forecast structure; Filings Charts tab |
| 7 | research-street | judgment | where sell-side and investors differ from the company, and why |
| 8 | model-forecast | judgment | driver-based quarterly 3-statement forecast (user approves the plan first); the write-up, with its assumptions and the catalysts that test them, copied to `Forecast/` for the brain |
| 9 | model-dcf | mechanical | 30-year key-driver DCF with reverse DCF and the % of EV covered by discounted FCF chart; the user owns the inputs |
| 10 | model-multiples | mechanical | where the stock trades: history, vs S&P, vs peers, ranges, reverse P/E, forward table, comp sheet with Include? toggles (comps from the GICS sub-industry, pruned with reasons), one SBC basis and quality columns from SEC filings, P/E-vs-growth line through the peers, P/E vs core-peer median chart (Multiples tab) |
| 11 | model-valuation | judgment | what it's worth and whether the setup is worth owning: the agent's Buy / Hold / Sell verdict, 1-3 multiples with reasons, 12-month R/R per multiple and blended, R/R ladder, 3-year IRR and the 3 R's, DCF bear / base / bull from an agent-run reverse DCF, probability tree, the book's cross-checks (Payback Time, Ten Cap, Equity Bond, bond comparison, normalized FCF), valuation note (Valuation tab) |
| 12 | model-short | judgment | short check: FEV scorecard, short type and bucket, verdict, IRR wedge, risk case, print move, crowding, borrow, VaR sizing (Short Check tab) + short note |
| 13 | model-earnings-before | judgment | earnings preview: call and stance by rule, print R/R and implied PSUC, set-up, model checks, base rates, implied move, guidance trail, variance grid, frozen forecast (Earnings tab) + preview note |
| 14 | model-update | judgment | the reported quarter into MOD from the release (8-K Ex. 99.1), old forecast held in orange placeholders until the 10-Q, the 10-Q gaps on a rerun, restatements on approval, new guidance for Filings Charts, and a thesis-aware targeted forecast roll the user approves, and an update note in `Model Updates/` for the brain; rerun each print |
| 15 | model-earnings-after | judgment | after-print wrap: actual vs frozen forecast, SFOT, move vs expected and implied, estimates and valuation before / after, IRR now, guidance and long-term pace, checkpoint and react call (Earnings bands 9-15), Call Notes tab, after-print note; rerun at T+7 |
| 16 | model-summary | mechanical | SUM tab, the first sheet: the PM's one-page view. Cap table with 3M ADV, NTM FCF yield, 3-year target and IRR, 12-month base and risk on the primary multiple, internal estimates vs Street on the Street's own basis (GAAP or non-GAAP by evidence, margins in bps) with Expected Delta and multiples per year, the probability tree, multiple ranges, the tactical R/R ladder. Every number links to its home tab; empty yellow boxes for write-pitch; conditional formatting on returns, IRR, R/R and Street variance |
| 17 | write-pitch | judgment | the pitch: an Opus analyst reads everything and makes the call, a PM attacks it; long PowerPoint deck, core deck (slides 1-10), 2-page pitch sheet, Markdown copy in Pitch/, SUM's write-pitch boxes |
| – | write-postmortem | judgment | the post-mortem on a closed position or a pass, from its brain and track-monitor's weekly record: market / group / idiosyncratic attribution compounded from the monitor rows (exposure-weighted from the trade log), the thesis scorecard, business or stock, a luck-or-process verdict per decision judged on what was known then, an analyst and a separate challenger; one PDF per name in Post-mortems/, tagged lessons in Brain/lessons.md, a ## Closed section on the plate; run every 6-12 months |
| – | model-industry | mechanical | optional: industry P&L and peer comparison tabs |
| – | model-resegment | mechanical | rare: carries a finished model across a segment change: old rows kept as "(old)" with where they end, new segment rows layered below from the recast (each number checked on its line), tie to revenue, plans kept in step; hands the re-plan to model-forecast |
| – | model-consensus | mechanical | optional: broker ratings, targets, estimates, rating history, consensus snapshots; rerun each print |
| – | model-momentum | mechanical | optional, run any time: the neighborhood check (Momentum tab, or a note when there is no model): the stock's GICS group vs the S&P 500 on 12-1, 3-month and estimate revisions, quadrant, overlay size long and short, beta and R² to the group, neighbors' revisions and multiples; feeds Short Check's R-056 |
| – | market-momentum | mechanical | optional, monthly: the neighborhood screen: every GICS sub-industry and industry group in the S&P 1500 ranked on the book's three measures, grouped by quadrant, leaders and laggards per sub-industry, a tracker of quadrants and forward P/E per snapshot, in the market workbook `<research_dir>/_market.xlsx` (shared with market-model, updated in place, never a company model) + a note; the monthly job runs it after the snapshot |
| – | track-monitor | judgment | weekly upkeep, run on demand: catches up documents and sell-side PDFs, measures the week through `lib/marketdata` (price vs S&P 500 and the GICS sub-industry basket, idiosyncratic days in sigmas, the group's quadrant, imports model-momentum's math live), Street revisions, short interest, distance to the thesis's buy / no-brainer / trim levels, a web read; the librarian files it into the ticker's brain; tripwires only suggest a next step; note + CSV row in Monitor/; never writes the model |
| – | track-review | judgment | the re-underwrite: catches up the brain, runs model-update per missed print, refreshes consensus and price history, a thesis reviewer judges every thesis point, key driver, the three sell signals, the pre-mortem and the exit plan (never the call), a user-approved forecast roll, the valuation refresh, then write-pitch makes the call and adds the new thesis version; review note in Reviews/; resumes where it stopped |
| – | market-model | mechanical | optional, monthly: the market's own model in the shared `<research_dir>/_market.xlsx`: Market (bottom-up S&P 500 NTM / trailing EPS and P/E, implied WACC on a fixed median company and ERP, P/E and ERP reads, regime, revisions, history since 1991), Market DCF (the user's 30-year sandbox, written once), Earnings vs Multiple (the yearly earnings / multiple split since 1991 as live formulas); feeds the valuation agent's context (`_market/market_now.json`); the monthly job runs it after market-momentum |
| – | track-book | mechanical | optional, run any time: the book and coverage tracker in <research_dir>/_book.xlsx (every pitched name live on today's price: IRR, R/R, ladder rung, P/E, FCF yield, max size, exposure counts, wedge, calendar, history; no capital base) and logging a trade into a name's trade log |

Type: **judgment** skills dispatch an agent that makes calls the user must hear about; **mechanical** skills are
code (any helper agent only transcribes or converts). See "The house doctrine" below.

Naming: `collect-` gathers raw material, `model-` adds to the Excel model, `research-` writes a report, `write-`
produces a deliverable (write-pitch: the pitch deck), `market-` is whole-market work, never a company (market-momentum, market-model), `track-` keeps a position up to date (track-monitor, track-review). A new skill takes the prefix of what it produces.

## Rules every skill follows
- Works for any listed company. Nothing company-specific in scripts, prompts or lists; DXCM appears only as an example.
- The user owns the model:
  - shasum it before the build and again before copying over it; changed = stop and rebuild
  - ask the user to close Excel if `~$<file>` exists
  - never write a live model in tests
  - keep no backup copies
  - working files go in `<model dir>/_model_work/<skill>/`
- Never save the user's workbook through openpyxl. Edit the XML parts, and check that every other part is byte-identical.
- Colours: typed numbers blue with a source note; formulas black; links to other tabs green; user inputs yellow;
  orange = **not a reported number** (a value no filing prints: a derived Q4 share count or rounding plug, or a forecast
  placeholder awaiting the 10-Q), and every orange cell's note says which and how ("derived, not printed: ...",
  "Update: forecast placeholder ...").
- Never type a number that isn't printed in a source. Readers cite file and line; a code check proves the number is on that line.
- Read Markdown before PDF. The company's own release is the primary source.
- Decide, keep going, and tell the user every judgment call. A call the user never hears about is the worst outcome.
- Every report or PDF has a table of contents after the cover.
- Settings come only from `lib/settings.*`; never hardcode them. The six settings are `sec_contact`, `research_dir`, `alpha_vantage_keys`, `chrome_path`, `xbrl_cli` (the path to the separate edgar-xbrl-financials CLI, which model-industry and model-multiples use; model-multiples needs its schema 11 or later) and `market_data_provider` (`free` = Yahoo / Nasdaq; a paid provider once its adapter exists in `lib/marketdata`).
- Market data (prices, quotes, estimates, ratings, options, short data, GICS classification) is fetched only through `lib/marketdata`, never by calling Yahoo, Nasdaq or Wikipedia from a skill script (tests enforce it). Shared helpers are copies, with four exceptions: `lib/settings`, `lib/marketdata`, `lib/brain` and the house manual in `manual/`.
- Every agent thinks from the house doctrine in `manual/` (see the next section); `tests/test_manual_wiring.py` enforces it.

## The house doctrine: judgment and mechanical skills
The agents are one mind, not a panel of independent thinkers: every one reasons from the user's own investment process
(the house book), distilled into the **house doctrine** in `manual/`:
- `manual/core.md`: how the team thinks (philosophy, the house seat and hurdles, the process, the vocabulary), with a
  one-page summary at the top.
- `manual/rules.md`: every rule and number in the book with an id (R-###), its book section and the skills it touches.
  Agents cite rules by id.

**Two kinds of skill.**
- **Judgment skills** dispatch an agent that makes calls the user must hear about (drivers, assumptions, multiples,
  verdicts, set-ups, the pitch). Today: research-filings, research-street, model-forecast, model-update,
  model-valuation, model-short, model-earnings-before, model-earnings-after, write-pitch, track-monitor, track-review, write-postmortem. Their agents: filings-analyst,
  street-analyst, street-researcher, forecast-planner, valuation-analyst, short-analyst, earnings-analyst,
  pitch-analyst, librarian, thesis-reviewer, postmortem-analyst. All were wired to the doctrine on 2026-11-28 (postmortem-analyst on 2026-12-01).
- **Mechanical skills** are code: they compute, build and check; any helper agent only transcribes numbers or converts
  pages. Today: collect-documents, model-historicals, model-ratios, model-kpis, model-price-history, model-dcf,
  model-multiples, model-summary, model-industry, model-resegment, model-consensus, model-momentum, market-momentum, market-model, track-book. Their house rules live in code and are audited
  against `rules.md`; their helper agents do not read the doctrine.
- Within a judgment skill, each agent role is either a **judgment role** (reads `core.md` in full, then its brief) or a
  **mechanical role** (reading documents, digesting, checking citations, visuals, fetching pages: reads only the
  one-page summary, plus its brief if it has one).

**Every judgment skill has the same shared structure:**
1. `SKILL.md` resolves the doctrine with `MANUAL="$(cd "<this skill's base directory>" && pwd -P)/../../manual"` (a
   symlinked install still finds it) and fills `{MANUAL}` in every prompt, or passes `$MANUAL` in the dispatch message.
2. A **brief** in `references/` (`<topic>_brief.md`) that applies the doctrine to this skill's one job: it opens by
   pointing at `core.md`, cites rules by id, never restates the whole manual, and is where skill-specific book material
   lives.
3. Every prompt or assignment opens with the read-first line: "**Before anything else**, read the house manual
   `{MANUAL}/core.md` in full ..., then `{MANUAL}/rules.md` in full ..., then <brief>" (judgment roles) or "... the one-page summary ..." (mechanical roles).
   The rules.md read was added 2026-11-30 (house-wide); it may be dropped later if it adds no value.
4. The agent persona in `agents/` names `core.md`, has no shell (and no web unless fetching is its job), and says when
   its view differs from an earlier agent's it says so and cites why.
5. The usual chain: code builds the context → the agent writes a plan with every number anchored (cell, document line or
   calc) → code checks the plan and the anchors → code builds, verifies and reports every judgment call. Judgments the
   user owns land in yellow cells and survive reruns.
6. Register every new prompt in `tests/test_manual_wiring.py` (`PROMPTS`, with its role and brief) and every new brief
   or schema in `NOT_PROMPTS`; the test fails on any unclassified reference file.

**When the doctrine changes:** philosophy goes into `core.md`, a rule or number into `rules.md`, and only then into briefs
and code. Where the book and a skill disagree, list the conflict for the user to decide; never blend the two. Doctrine
files must not cite chapter or section numbers of the book (`tests/test_no_chapter_refs.py`); name the section.

## Adding or changing a skill
Brainstorm → spec and plan in `docs/` (git-ignored, local only) → build with tests → `bash run-tests.sh --full` → update the
README skills table and this file's table (with its type). Then, for the doctrine:
- **Decide its type.** Judgment if any agent makes a call the user must hear about; otherwise mechanical.
- **Judgment skill:** give it the shared structure above. Before writing its brief, **re-read the book sections the
  skill covers** (the Markdown copy of the house book lives outside the repo; ask the user for its path if it is not
  known) and write the brief from them, not from memory or a course. Add any rule the book states that `rules.md`
  lacks, with its section and the skills it touches. A brief is only needed when the skill's job has material
  `core.md` doesn't already carry; when one is not needed, say so in the spec.
- **Mechanical skill:** find its rules in `rules.md` (search by the skill's code); every number and method the code
  uses follows them or is listed as a house extension the user approved. No doctrine reading for its helper agents.
- **Either kind:** any conflict between the book and the design goes to the user before the build, never blended.
- When a skill adds an agent, add its symlink too (skills and agents run from symlinks in the user's Claude folder).

## Layout and testing
- `skills/<name>/`: SKILL.md (what Claude follows), scripts/, tests/, references/ (prompts and briefs), NOTES.md (why things are the way they are; read it before changing scripts)
- `agents/`: the judgment skills' agents (filings-analyst, street-analyst, street-researcher, forecast-planner, valuation-analyst, short-analyst, earnings-analyst, pitch-analyst, librarian, thesis-reviewer, postmortem-analyst)
- `manual/`: the house doctrine (`core.md`, `rules.md`) every judgment agent reads first; `manual/brain.md` is the per-ticker brain's schema
- `lib/brain/`: the per-ticker brain's code (pages, sweep, thesis, checks, lessons.py for the post-mortem's lessons and the plate's ## Closed section) and the librarian's brief and prompts; track-monitor, track-review and write-postmortem use it; track-monitor imports model-momentum's math live, so a change there reaches it
- `lib/settings.py|mjs`: the settings file reader
- `lib/marketdata/`: the one market-data layer: free suppliers (Yahoo, Nasdaq; Wikipedia for GICS), the provider slot (`provider.mjs`) and the front desk (`index.mjs`). Python skills read GICS with `node lib/marketdata/gics-cli.mjs lookup|members|hierarchy|refresh|override` (JSON); snapshots live in `<research_dir>/_market/gics/` (see `lib/marketdata/NOTES.md`). The universe (S&P 500 prices, consensus EPS trend and valuation, a monthly dated snapshot in `<research_dir>/_market/universe/`) is read with `node lib/marketdata/universe-cli.mjs status|read` and taken by `skills/model-momentum/scripts/refresh_universe.mjs`. `tests/marketdata-replay.test.mjs` replays recorded Yahoo / Nasdaq answers through every fetch script.
- `bash run-tests.sh`: every suite plus `check-refs.sh` (no personal paths or names), skipping tests marked `slow`
  (they start LibreOffice); use it while working, and on one skill run only that skill's suite.
  `bash run-tests.sh --full` runs everything; run it before any merge. Both must end ALL PASS.
- A new test starts LibreOffice only when the recalculation is what it checks: share one recalculated copy per
  suite (a session fixture) and mark such tests `@pytest.mark.slow`.
  Personal terms to keep out of the repo go one per line in `.refs-blocklist` (git-ignored; check-refs reads it).

---

## Operating rules

These rules apply to every task in this project unless explicitly overridden.
Bias: caution over speed on non-trivial work. Use judgment on trivial tasks.

### Rule 1 — Think Before Coding
State assumptions explicitly. If uncertain, ask rather than guess.
Present multiple interpretations when ambiguity exists.
Push back when a simpler approach exists.
Stop when confused. Name what's unclear.

### Rule 2 — Simplicity First
Minimum code that solves the problem. Nothing speculative.
No features beyond what was asked. No abstractions for single-use code.
Test: would a senior engineer say this is overcomplicated? If yes, simplify.

### Rule 3 — Surgical Changes
Touch only what you must. Clean up only your own mess.
Don't "improve" adjacent code, comments, or formatting.
Don't refactor what isn't broken. Match existing style.

### Rule 4 — Goal-Driven Execution
Define success criteria. Loop until verified.
Don't follow steps. Define success and iterate.
Strong success criteria let you loop independently.

### Rule 5 — Use the model only for judgment calls
Use me for: classification, drafting, summarization, extraction.
Do NOT use me for: routing, retries, deterministic transforms.
If code can answer, code answers.

### Rule 6 — Surface conflicts, don't average them
If two patterns contradict, pick one (more recent / more tested).
Explain why. Flag the other for cleanup.
Don't blend conflicting patterns.

### Rule 7 — Read before you write
Before adding code, read exports, immediate callers, shared utilities.
"Looks orthogonal" is dangerous. If unsure why code is structured a way, ask.

### Rule 8 — Tests verify intent, not just behavior
Tests must encode WHY behavior matters, not just WHAT it does.
A test that can't fail when business logic changes is wrong.

### Rule 9 — Checkpoint after every significant step
Summarize what was done, what's verified, what's left.
Don't continue from a state you can't describe back.
If you lose track, stop and restate.

### Rule 10 — Match the codebase's conventions, even if you disagree
Conformance > taste inside the codebase.
If you genuinely think a convention is harmful, surface it. Don't fork silently.

### Rule 11 — Fail loud
"Completed" is wrong if anything was skipped silently.
"Tests pass" is wrong if any were skipped.
Default to surfacing uncertainty, not hiding it.
## Bug-Fixing Strategy

1. **Diagnose with `/investigate`** (gstack, if installed). Four-phase root cause analysis.
2. **Write a failing test.** Prove the bug exists. Use a pytest or vitest test in the skill's tests folder.
3. **Fix with a subagent.** Give it the failing test and specific files.
4. **Verify.** All tests pass, `bash run-tests.sh --full` ends ALL PASS.

---

## Skill routing (if these skills are installed)

When the user's request matches an available skill, ALWAYS invoke it using the Skill
tool as your FIRST action. Do NOT answer directly, do NOT use other tools first.
The skill has specialized workflows that produce better results than ad-hoc answers.

Key routing rules:
- Product ideas, "is this worth building", brainstorming → invoke office-hours
- Bugs, errors, "why is this broken", 500 errors → invoke investigate
- Ship, deploy, push, create PR → invoke ship
- QA, test the site, find bugs → invoke qa
- Code review, check my diff → invoke review
- Update docs after shipping → invoke document-release
- Weekly retro → invoke retro
- Design system, brand → invoke design-consultation
- Visual audit, design polish → invoke design-review
- Architecture review → invoke plan-eng-review
- Save progress, checkpoint, resume → invoke checkpoint
- Code quality, health check → invoke health
