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
- **R-143 acceleration / deceleration shading: not done.** Two reasons, both found while building:
  1. safe_save never writes new conditional formats. It replays row moves on the formats a file already has, and its
     before / after equality check does not compare conditional formats, so a format added through openpyxl would be
     silently dropped on save. Writing them needs a raw-XML step (like model-forecast's `xledit.add_cf`, plus a dxf in
     styles.xml) and a way to remove our own rules on `--replace`.
  2. model-forecast's `add_quarters.py` stops (exit 3) when any conditional format on MOD covers the annual-only
     estimate years it rebuilds. Shading the % yoy / % 2 year rows across all columns would block the forecast; shading
     only up to the first annual-only year leaves the new quarters unshaded. Needs a joint design with model-forecast.

## DXCM baseline (rerun after changing the scripts)

Fresh model-historicals build (`reference/dxcm_example/decisions.json`), then analyze with no FCF adjustments: 229 layout
rows, verify 9,829 checks, 0 failed. After /model-kpis, a `--replace` rerun changes 0 cells and verifies 12,678
checks, 0 failed. **Stale since 2026-11-28:** the new rows add 8 layout rows (237 expected); the DXCM build and the
check counts were not rerun (no live run in that build round). Rerun and update these numbers.
