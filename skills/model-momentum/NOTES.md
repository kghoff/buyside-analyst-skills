# model-momentum: notes

Spec: `docs/superpowers/specs/2026-11-29-universe-and-model-momentum-design.md` (approved 2026-11-29). Book: Finding
Ideas › The Neighborhood Screen; Understanding › The Neighborhood Check; Owning › The Group Overlay. Rules R-050 to
R-056.

## Why mechanical
Every number and every verdict is a rule the code can apply: the three measures, the quadrant, the overlay. The one
judgment the book asks for, "what decouples this stock from its group, and when" (R-053 / R-054), is three yellow
boxes the user or the later agents (model-short, write-pitch) fill. No agent, no doctrine reading.

## House extensions (the user approved them 2026-11-29; they are not the book's numbers)
- **The 1% revision band:** a name is revised up when NTM EPS now is over 1% above 90 days ago, down when under -1%,
  else unchanged. The book says "revised up / down"; a band keeps rounding noise out of the count.
- **The quadrant mapping:** the 3-month relative return sets the tape (up or down); the 12-1 only labels it (in favor,
  turning, rolling over, out of favor). Numbers improving = more names up than down AND the group's NTM earnings up;
  deteriorating = more names down than up AND the group's NTM earnings not up; anything else, a tie in the counts
  included (decided 2026-11-29 on review), is "revisions mixed", placed by the group NTM sign. momentum.quadrant and
  the tab's formulas (layout.verdict_formulas) must change together; test_momentum evaluates the formulas against it.
- **3+ members besides the stock:** fewer and the group is noise. Thin sub-industry → its members outside the universe as
  extras (rare since the universe became the S&P 1500 on 2026-11-30: a name added to an index after the snapshot,
  or one the user classified) → still thin, the industry, then the industry group; the level and why are always said.
- **104 weeks** of weekly returns for beta and R² (enough points, recent enough); a rolling 52-week R² over 5 years.
- **Same-weight NTM:** NTM = w·FY1 + (1-w)·FY2 with w = days left in FY1 / 365, and the 90-day-ago NTM uses today's w,
  so the change is the analysts' revision, not the roll into next year.
- **The overlay mapping:** long full = confirmed (not revisions-mixed); wait or pair = off menu with the 12-1 also down
  (all against); half otherwise. Short: off menu = rolling over, confirmed = confirmed, the rest mixed.
- **Equal-weighted baskets:** a group's return is the mean of its members' returns, so one giant does not stand in
  for the group.
- **Survivorship:** the universe is today's members, so the 10-year charts flatter the group (the losers left). Said
  on the tab, in the note and in the report.

## The short-side cells are an interface
`layout.SHORT_CELLS` (B6 quadrant, B7 label, B8 level, B10 short overlay, B11 group rolling over, B12 as-of) are what
model-short links to for R-056. Never move them without changing model-short's context.py; `lay_out` asserts them.

## The tab (decided while building, 2026-11-29)
- Every visible number on bands 2-5 is a formula on the hidden data block (Z:AA, blue typed values with the snapshot
  as their source note), neighbors included. The verdict cells (quadrant, label, overlay long and short, rolling over,
  the stock if the group falls 15%) are formulas of the measures, so the rule shows and verify.py proves the formula
  lands on the Python value. History rows are typed records of earlier runs.
- A missing value is the text n/a in the data block; every formula tests ISNUMBER first (text > 0 is TRUE in Excel).
- **Hidden columns:** xlsx.Sheet writes widths only, and LibreOffice draws a width-0 column. build.py sets Z:AR (the
  data block and the chart series) to width 0 and adds `hidden="1"` to those `<col>` tags in the sheet XML
  (`hide_columns`). Columns AB:AL are empty.
- Charts: three, stacked from column J (build_parts.write_parts takes col0 / row0 / across; the copy says so). The
  chart series are weekly (10 years: about 520 points), not daily. They sit in hidden columns, so this skill's
  charts.py copy sets `plotVisOnly val="0"` (with 1, Excel draws the charts blank; LibreOffice draws them anyway).
- A missing value in the data block is the text n/a and still carries the block's source note.
- The decoupling boxes are found by their column-A label on a rerun; any non-empty value is kept (the build never
  writes a default there, so no record of what it wrote is needed).
- History: one row per universe snapshot, keyed by the snapshot's as_of: a rerun on the same snapshot replaces its
  row (compute.py), whatever day it runs. Build writes W/history.json.next and W/momentum.json.next; copyover
  promotes both after the copy, so model-short and write-pitch (which read momentum.json) never see a run that failed
  verify. With no model nothing is copied, so both are written in place at once.
- The universe is stage 1's `read` with no tickers: every member of the snapshot, no extras (extras come only when
  asked for by ticker). A stock outside the universe is fetched as an extra with its group's extras.
- **Two reads, not one** (2026-11-30, the S&P 1500): a 10-year read of 1,500 members is about 100 MB of JSON, and
  the ranks need only 13 months. build.gather reads every member with `--since` (the snapshot date minus 400 days:
  the 12-1 window is about 365 calendar days, plus slack for holidays) for the ranks, and only the stock, its group,
  the trade wind and their folded listings in full (104-week beta and R², 5-year rolling R², the 10-year charts, the
  group's P/E 90 days ago). The full rows and the full benchmark calendar (compute's windows) win the merge, so
  compute.result is unchanged; test_build proves the result equals one built from full reads.
- **The monthly job** (`schedule.mjs install`: a launchd job on macOS, a Task Scheduler task on Windows, the 1st at 07:00) runs market-momentum's
  `scripts/monthly.sh`: the universe refresh, then (only when it succeeds) the screen's build, verify, copy over and
  note (market-momentum's NOTES.md). On Windows the task runs Git Bash (`findBash`: `CLAUDE_CODE_GIT_BASH_PATH`, then a
  bash.exe on PATH outside System32, which is WSL, then Git's folders) as a login shell so `~/bin/python3` is found; the
  XML goes through `schtasks /Create /XML`. Written 2026-12-01 without a Windows machine: the XML and the Git Bash
  command line are unit-tested, the registration itself is not yet proven live.
- **Share classes** (review, 2026-11-29): two listings of one company (GOOG / GOOGL, FOX / FOXA, NWS / NWSA) count
  once. The company is Wikipedia's security name less its "(Class X)" / "(Series X)" (group.issuer; the GICS layer's
  classification and members both carry `security`). The stock's own other classes leave its basket; of a
  neighbour's classes the one in the universe is kept, else the first by sort; the same in the trade wind and the
  ranks. The folded listings' shares are added onto the kept row for the group's NTM earnings sum. This assumes
  Yahoo's sharesOutstanding is per class: check on the first live snapshot that GOOG + GOOGL shares ≈ Alphabet's
  total (if Yahoo reports the company total on each class, the fold double-counts and must stop adding). Every fold
  is in the report's `folds` and warnings. Checked live 2026-11-29: Yahoo's shares are per class (GOOG 5.58bn + GOOGL
  5.89bn), so the sum is right. The fold picks the kept class before the data is read; when the kept class has no
  estimates or prices on Yahoo and a folded class does (FOX vs FOXA, UA vs UAA on 2026-11-30), `compute._sub` takes
  them from that class (`borrowed` on the row): one company's classes trade together and share one EPS. Yahoo has no
  data at all for some classes (CWEN.A): the other class carries the company.
- **Members without prices** (stage 1 serves `prices: null` when a member's price fetch failed, a null row for a
  failed extra): kept in the revision measures and the neighbors table, left out of the returns, beta and R², and
  counted (`left_out.prices`, a warning naming them). After the read the 3+ rule is checked again on members with
  prices; too few and the group is chosen again with them known (one level up, or a stop with the reason).
- **The snapshot's health**: stale_reason (set even on a young snapshot when a newer run was rejected), rejected and
  age_days ride in momentum.json's snapshot and the report; a refresh that ran and was rejected (exit 0, refreshed
  false) is a warning; each fetched extra that is stale or has problems is in `extras_problems` and the warnings.
- **Cross-check reads**: Short Check's verdict (B5) is a formula; a model built by model-short and never recalculated
  has no stored value, so stage.py reads what model-short's `_model_work/model-short/layout.json` "expected" says B5
  recalculates to, else warns that the verdict is not readable until the model is recalculated in Excel.
  Valuation's verdict (B3) is a yellow input (a typed value), so it always reads. A Valuation Buy in an off-menu group
  is flagged whatever the long overlay (spec 4.4), worded by it (wait or pair vs half). The newest pitch is the
  newest Markdown by modified time.
- Warnings also name members whose NTM is one fiscal year only and any estimate or price not in USD.
- The note carries its own contents list after the cover and is rendered with `--no-toc`, so the Markdown alone
  meets the house rule when the PDF cannot be made; every h2 is `.nobreak` so a short note is not one page per section.

## Left for later
- Spec 4.4's "a catalyst and date in the research reports shown beside the decoupling box (by file and line)" is not
  built, pending the user's sign-off: the boxes are for the user or the judgment agents, and SKILL.md's report says
  the research reports are not scanned.

## Ranks (review, 2026-11-29)
The group ranks (compute.py) rank the numbers the user sees: the own group's row is always its measures as the tab
shows them (ex-stock, extras in, share classes folded); every other group at the level is measured with all its
universe members. The tab's A3 and the note say so.
