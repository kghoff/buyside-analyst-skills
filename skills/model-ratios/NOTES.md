# model-ratios: notes

Not read by the skill at runtime. Read before changing the scripts.

## Layout (house default)

The analysis lives **in MOD**, nested in the statements, like the DXCM example model: analysis rows under
each line; ROIC, ROE, ROA and LEVERAGE & CASH CONVERSION between the balance sheet and the cash flow statement; FREE
CASH FLOW after the cash flow statement. It replaced the ANALYZED tab (2026-11-03 to 11-06).

How the inline write works:
- `recipe.build_layout` lists every MOD row once ("keep") with the new rows in between.
- `rowmap.remap_rows` moves the existing rows down in one pass and re-points every formula in the workbook. It uses
  the same tokenizer approach as /model-kpis's `xlmodel.py`; the two copies are kept separate on purpose, so each
  skill installs on its own.
- The new rows are then written into the gaps.
- `analyze_rowmap.json` (backup row → new row) lets verify.py prove every old row kept its values.

Other changes on 2026-11-06:
- ROE / ROA moved into the ROIC section.
- Invested capital became the user's "operating assets − non-interest-bearing current liabilities", with and without
  cash. The lines are chosen per company in `analyze_decisions.json`.
- Added capex % of sales, FCF conversion (FCF / net income) and growth rows on operating cash flow.
- The user's own DXCM FCF conversion divides by **non-GAAP** net income, which /model-kpis builds later. That isn't
  wired up yet; offer it.

## 2026-11-28: rows other skills read; tangible ROIC; acceleration shading not done

- **Shared contract: other skills find these rows by their exact column-B label in FREE CASH FLOW.** Don't rename them.
  - `FCF after SBC` = FCF − the cash-flow SBC row (+ its `% margin`). The SBC row is the add-back as filed (positive),
    so it is subtracted. R-110: the house never adds SBC back in a cash-flow number used for valuation (FCF yield,
    P/FCF, the Short Check conversion tick read this row; they fall back to FCF with a warning if it is missing).
    No SBC row in MOD → the row shows n.a. and the judgment calls say so (never FCF passed off as after-SBC).
  - `Capex / D&A` = −capex ÷ cash-flow D&A, a positive ratio per period (R-087: > 1 growing, ~1 maintaining, < 1
    under-investing). Capex is the capex line only, not capitalized-software adjustments.
  - `Net share change (diluted shares, % yoy)` (R-111: buybacks judged by the net change in the share count after SBC).
  - SKILL.md Step 2 now says SBC is never an FCF adjustment (it would be counted twice).
- **Tangible ROIC (B8, R-069).** `Invested Capital (tangible, ex goodwill & intangibles)` = the asset-based lines
  without GWI (model-historicals has one "Goodwill & Intangibles" row), averaged like the others, then
  `ROIC tangible (Invested Cap Avg) TTM`. Judgment call: built from the asset-based (with cash) invested capital, the
  house's first ROIC, so the two sit side by side on the same base. An outlier flag fires when average tangible capital
  is ≤ 0 (asset-light companies), where the ratio means nothing.
- verify.py checks all six new rows with its own maths (`tests/test_valuation_rows.py` tampers with each one).
- R-143 shading: first left undone (safe_save writes no new conditional formats; add_quarters stopped on formats
  over annual-only years). Built the same day, next section.

## 2026-11-28: growth shading on MOD (R-143, option A of docs/phase2/designs.md)

- `cf.py` writes live conditional formats on every `% yoy` / `% 2 year` row (found by column-B label each run, KPI
  rows included): soft green fill (C6EFCE) when growth accelerates, soft red (FFC7CE) when it decelerates. Fill only:
  MOD's font colours mean typed / formula / link.
- **Comparison rule (a decision):** "accelerating" = this period's growth above the period just before it. A quarter
  compares with the previous quarter's value of the same row (Q2 vs Q1; Q1 vs last year's Q4, skipping the FY and
  spacer columns), a fiscal year with the previous fiscal year. That is the sell-side meaning of acceleration (yoy
  growth stepping up quarter to quarter). The design's other reading, the same quarter a year earlier, was not taken:
  it compares growth rates a year apart and misses the turn the book wants shown. Equal or blank = no shade.
- **The formulas name no row:** `INDEX($1:$1048576,ROW(),COLUMN()-k)` (k = 1 for Q2-Q4, 3 for Q1, 6 for FY in the
  house layout). Every skill's safe_save shifts a conditional format's range on a row move but not its formula text;
  /model-kpis inserts its section above the balance sheet after this skill, so `E60>D60` would test the wrong rows.
  One block per (row, k) because k differs by column.
- **Not through safe_save (deviation from the design):** the design said safe_save learns to write the rules. But
  `tests/test_safe_save_copies.py` requires every copy to equal model-historicals' master, and model-kpis' copy was
  outside this build's scope. So `cf.fix` runs after safe_save, like modfill / notebox: only MOD's sheet part and
  styles.xml change (test). If safe_save ever learns it, do it in the master and every copy at once.
- **Ours vs the user's:** every formula carries `N("model-ratios growth shading")=0` (always TRUE). A rerun removes
  only rules with it, then rewrites; the two dxfs are reused, so styles.xml doesn't grow. model-forecast's
  add_quarters recognises the same marker (shared contract: change both or neither). rowmap's "conditional formatting
  not moved" warning ignores our rules.
- **Years with quarters only.** Annual-only estimate years (2027E | spacer | 2028E) are left unshaded; add_quarters
  repeats our areas into each new quarter block. On DXCM (scratch copy): 99 blocks; after add_quarters (2027E-2030E)
  the shading check still passes. LibreOffice renders the fills.
- verify.py checks every `% yoy` / `% 2 year` cell in a year with quarters has a green and a red rule against the right
  earlier column (own header arithmetic), fill only, and no rule sits on another row.

## DXCM baseline (rerun after changing the scripts)

Fresh model-historicals build (DXCM decisions; 51 filings, 0 failing tie-outs, historicals verify 1,105 checks, 0
failed), then analyze with no FCF adjustments, from the research folder's DXCM documents, on a copy in a temp folder
(2026-11-28): MOD 122 rows before, **249 layout rows**, verify **12,799 checks, 0 failed** (10,852 before the growth
shading checks). A `--replace` rerun gives the same.

**249, not 237: the 12 rows traced.** The old 229 was measured before the repo's first commit (v1.0.0) and can't be
reproduced. v1.0.0's own model-historicals and model-ratios (from git), on today's DXCM documents, give a 122-row MOD
with the same labels row for row and **241** layout rows; today's code on that MOD gives 249, and the label diff is
exactly this skill's 8 new rows (3 tangible ROIC rows; blank, FCF after SBC, % margin, Capex / D&A, net share change).
So nothing since v1.0.0 explains the 12; they come from the pre-v1 base. The likeliest source: base rows a pre-v1 build
didn't produce. Of today's 14 base rows outside the core template, `(-) Amortization of Intangibles` brings 6 layout
rows (itself + % yoy, % 2 year, % qoq, % of sales, bps yoy) and the other 13 one each, so for example that row plus
six plain ones. Not provable without the old build. Expected count from now on: 249. The post-/model-kpis `--replace`
rerun (last: 0 cells changed, 12,678 checks, 0 failed) was not repeated: it needs a /model-kpis run, which is an
agent step.

## --replace rebuilds rows in place (2026-11-29)
- The DXCM rerun stopped on `SUM!C22 refers into rows being removed`: SUM links MOD's "(+/-) Free Cash Flow" row, and
  --replace deleted every analysis row before rebuilding. A finished model could never rerun this skill.
- Now the layout is worked out on a scratch copy of MOD (other tabs removed, `remap_rows(lenient=True)`), and each old
  analysis row is matched to its rebuilt twin by (section, the line a growth / margin row measures, label, repeat n)
  (`analyze._keys`, `twins`). A matched row is emptied (`safe_save.log_clear`, replayed on the raw file too) and
  **moved** to its new row, so links follow it the way Excel moves rows; it is then rewritten. Twins must keep row
  order between the user's rows (raw rows can't be reordered); an out-of-order twin counts as removed.
- An old row with no twin is deleted as before, and a link into it still refuses before anything is written.
- verify.py: `analyze_rowmap.json` gains `"rebuilt"`; other tabs' links are expected to follow rebuilt rows; the
  "values unchanged" check stays on the user's own rows (a rebuilt row may change, e.g. FCF after SBC).
- A metric-labelled row ("% yoy", "% margin"...) holding a typed number is the user's, never this skill's
  (`analyze.typed_number`): DXCM's REVENUE BUILD has "% yoy" rows of typed growth inputs under US / International
  revenue (rows 90, 93) and a typed "% margin" under "Buybacks: 50% of FCF floor" (625). The old our_rows claimed
  them by label, so --replace would have deleted the user's forecast inputs; only the link refusal stopped it.
- `find_roles` skips titles containing "driver": /model-forecast's "INCOME STATEMENT DRIVERS" and "CASH FLOW &
  CAPITAL ALLOCATION DRIVERS" sections sit above the statements and were taken for them (SFM: CF start 196 instead of
  421), which put the ROIC section inside the income statement and found no balance-sheet roles. model-forecast's
  check.py already prefers the exact title; model-historicals' build.py / verify.py use the same prefix search but
  run before any forecast exists.
- --replace keeps a growth / margin row outside this skill's sections that today's recipe would not recreate (SFM's
  "% yoy" rows under the revenue build's store counts), and says so in the log, instead of deleting it.
- A rebuilt row keeps every cell; only a cell whose formula points into a removed row is emptied first
  (`safe_save.log_clear(ws, cells)`). /model-forecast types its estimates into rows this skill owns (SFM's finance-lease
  FCF adjustment row): a rebuild from scratch lost them (FY26E FCF 474.76 → 475.61, the user's FCF sensitivities
  moved with it; the first SFM rerun was rolled back from before_analyze.xlsx).
- verify compares other tabs' array formulas (Px Data) by their text, not as objects.
