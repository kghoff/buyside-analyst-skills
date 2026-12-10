# model-historicals: notes

Not read by the skill at runtime. Two things worth keeping: how `assets/core_template.xlsx` differs from the user's
original template, and what still needs work. `reference/dxcm_example/` is a verified DXCM run to compare against
after changing the scripts (rerun DXCM with its decisions.json; expect 51 filings tie, 959 checks, 0 failures; its
spreadsheet predates the grey FY shading, so compare numbers, not formatting).

## Changes made to the house template (`assets/core_template.xlsx`); tell the user if you change more

1. **Added "Exchange Rate Effects" (row 104)** and included it in Net Change in Cash. Without it, ending cash can't
   tie for any company with foreign operations.
2. **Added a cash reconciliation block** (rows 109–114): Cash (BS) | Restricted Cash | Total Cash | Cash Check. It
   was in the DXCM example model, and it's the second hard check after the balance check.
3. **Net Income = Pre-Tax Income + Taxes** and **Tax Rate = −Taxes / Pre-Tax Income**. The template used EBIT,
   which skips the Interest Income/Expense rows. build.py also applies this fix automatically and logs it, if a
   template still has the old formula.
4. **Grey FY columns (build.py, Nov 3 2026):** every FY column (reported and estimate) gets the user's "Background 2, darker 10%" fill below the header, as in the DXCM example model. Rows with their own fill (section headers) keep it.
5. **INCOME STATEMENT on its own row (2026-11-06):** row 2 holds only the period headers (and "Units"). The
   INCOME STATEMENT title moved to a new row 3, like the DXCM example model, so /model-kpis can put KEY OPERATING
   METRICS above it. Every template formula was re-pointed. The DXCM rebuild still gives 51 filings tied, 959
   checks, 0 failed.
The user's original is still at `the user's Models/mod_template_core_financials.xlsx`.

6. **Superset template (2026-11-06):** `scripts/make_template.py <old template> <new>` rebuilds it from the LAYOUT and
   SUBTOTALS lists (150 rows, 117 roles; styles cloned from the user's rows). Sources for the extra line items:
   - SEC Regulation S-X Rule 5-02 / 5-03 captions (17 CFR 210.5-02, 210.5-03)
   - a count of the lines with numbers across a 43-company sample of standardised statements of non-financial companies
   - common 3-statement models: preferred stock, finance and operating
     leases, gains/losses on sale, impairments, financial investments, dividends
   The common non-GAAP add-backs in the SEC guidance (restructuring, impairment, acquired-intangible amortization,
   acquisition costs, litigation, gains/losses) each have their own GAAP row, so /model-kpis's bridges link to
   real lines. Label changes from the DXCM-specific wording:
   - "Accounts Payable & Accrued Liabilities" → "Accounts Payable"
   - "Current LT Senior Convertible Notes" → "Current Portion of Debt"
   - "Deferred Revenue / Other" → "Deferred Revenue"
   - "LT Senior Convertible Debt:" → "Long-Term Debt:"
   - "Stock Issuance / Repurchase" → "Stock Issuance / Employee Plans", plus "(-) Share Repurchases"

7. **Two-class EPS row (2026-11-17, ABT):** "(-) Earnings Allocated to Participating Securities" between Preferred
   Dividends and Net Income to Common (in its sum). Each cell is `=allocated to common - net earnings`, both printed in
   the EPS note, so EPS ties to the cent. extract.py fills a year only when the 10-K and every 10-Q print the allocation
   to the million (Q4 is FY - Q1 - Q2 - Q3); other years stay at zero and are listed in extract_report.md. The user's
   original template wasn't on this machine, so it was added with `make_template.py --from-superset <current> <new>
   PARTSEC=PREFDIV` (styles from the current superset; cell-for-cell identical apart from the new row and the NI to
   Common formula).

## Baselines (rerun after changing the scripts; numbers as of 2026-11-06)

| Company | extract | verify | What it exercises |
|---|---|---|---|
| DXCM (`reference/dxcm_example/decisions.json`) | 51 filings tie, 12 mapped-line calls | 1,105 checks, 0 failed, 12 diluted-EPS warnings (if-converted, 2024+) | one-decimal reporter, stock split, convertibles |
| MDT (no decisions) | 41 filings tie, 26 mapped-line calls (incl. rounding) | 1,085 checks, 0 failed | April fiscal year, no gross-profit line, whole-million rounding, NCI, restructuring / litigation / acquisition rows, held-for-sale, dividends + buybacks, derived Q4 shares (no Q4 releases gathered) |

DXCM differences vs the pre-expansion model, all intended:
- amortization of intangibles has its own row (it was folded into SG&A)
- buybacks are split from stock issuance
- equity-method income, investment gains and debt extinguishment have their own rows
- 2025 "Other current liabilities" sits in its own row
- the all-zero IS D&A row is gone

| ABT (2026-11-17, its `_model_work/decisions.json`) | 43 filings tie, 28 mapped-line calls | 1,017 checks, 1 failed (FY 25 basic EPS: two-class allocation printed only to $0.1B) | "Earnings" wording, dollars in millions with shares in thousands, balance sheet split over two pages, unlabeled total rows, zero-width year header rows, working capital with no heading, discontinued-operations subtotal, two-class EPS |

Rerun 2026-11-17 (after the ABT changes): MDT 1,095 checks, 0 failed; DXCM 1,105 checks, 25 failed. Both counts are the
same on the code before the ABT changes, and DXCM's failures are identical (pre-split EPS 2016-2019 off by about 4x, so
the split adjustment no longer lines up with the current DXCM folder). Not caused by the ABT work; still to fix.

`tests/` pins each mapping rule to the filing pattern it handles.

## Known limitations / next steps

- **Target layout of the finished model** (house default), top to bottom: KEY OPERATING METRICS (ALT DATA) →
  INCOME STATEMENT → NON-GAAP METRICS → BALANCE SHEET → ROIC, ROE, ROA → LEVERAGE & CASH CONVERSION → CASH FLOW
  STATEMENT → FREE CASH FLOW, all on MOD. Later skills insert into this; keep section titles in column A.
- **Tested on two companies** (DXCM, MDT). Still untested:
  - a company reporting **in thousands** (scaling exists in mdtables.py, but no real run yet)
  - **discontinued operations, preferred dividends, mezzanine equity, finance leases, capitalized software,
    equity-method income**: rules and template rows exist and are unit-tested, but no real filing has used them
  - a 52/53-week year (the derived Q4 shares are rougher when Q4 has 14 weeks)
  Expect to add label rules in `extract.py` (`map_is` / `map_bs` / `map_cf`). The subtotal tie-out will tell you
  which line is unmapped.
- Assumes the 10-Q column order [3M current, 3M prior, YTD current, YTD prior]. diagnose.py would catch a
  different order as false "restatements".
- Banks, insurers and REITs don't fit this template: extract.py detects them and stops (exit 3).
- Revenue and cost of sales are one row each; product / service / segment splits belong in the KPI rows
  (/model-kpis) or the user's ALT DATA area.
- Equity is one row (parent shareholders' equity); common stock / APIC / retained earnings / AOCI / treasury are
  not broken out.
- Segment changes are read two ways: a stated count ("three reportable segments") and the named list after a colon
  ("segments ... are: A; B; and C"). Nike never states a count, and ABT kept saying "four" while the names changed, so
  counts alone missed both. Lists containing a year or a long sentence are dropped (Nike's "operates in one industry:"
  and "Fiscal 2019 compared to ..." changed every year and would flag every year).
- MDT's diagnostics flag a segment change. The skill's policy is to stop and ask the user before building a real MDT
  model.
- Q4 shares depend on the earnings release having a share table; the fallbacks are logged.
- Restatements default to as-originally-filed. A "restated basis" option, using the company's reconciliation note,
  would be a good addition (DXCM ASU 2020-06: 2021 NI 154.7 as filed vs 216.9 restated).
- **Colour rule (confirmed by the user):** every core-financial input row is blue in every column, Q4 plugs and YTD
  differences included (except the orange derived cells below, since 2026-11-28). Blue means "reported number from the filings," not "typed constant." Subtotals and ratios
  are black, and links between sections are green. This is set by `INPUT_ROLES` / `color_for` in build.py and
  checked by verify.py.
- **safe_save grows `<dimension>`** (2026-11-18): row moves shifted it, but rows written below the old last row (model-
  ratios's FREE CASH FLOW section) didn't grow it, and read-only openpyxl readers stop at its last row. ABT's MOD said
  A1:BY469 with rows to 484. `put_cells` now grows it to cover every written cell. Test: `test_safe_save.py`.
- **Derived numbers are orange, not blue** (2026-11-28, the user's decision D-D; R-900). Derived Q4 share counts
  (4 x FY − (Q1 + Q2 + Q3), the last resort when no Q4 release prints them) and cells carrying a rounding plug
  (extract.py `plug_rounding`, the cash roll-forward rounding in FX, the quarterly-vs-YTD net income rounding in Other
  non-cash) used to be typed blue, so they looked like printed facts. Values unchanged; the cell is now orange
  (`FFC65911`, the same orange as model-update's placeholders: "not a printed number") with a note
  "derived, not printed: <how>". `build.derived_note` decides both the colour and the note; verify.py's
  `colour_exceptions` uses the same function and also fails a derived cell with no such note. Rerun on 2026-11-28:
  DXCM 1,105 checks, 0 failed, 0 colour exceptions, no orange cells (one-decimal reporter, Q4 releases for every
  year; the 25 pre-split EPS failures above no longer appear); MDT 1,095 checks, 0 failed, 0 colour exceptions,
  78 orange rounding-plug cells. Test: `tests/test_derived_cells.py`.

## 2026-12-04 - fixes from the NOW (ServiceNow) run
- mdtables.HEADS: the income statement may be titled only "Consolidated Statements of Comprehensive Income" (NOW prints one
  combined statement). A separate, short OCI statement is still skipped by min_rows.
- mdtables._scales: "(in thousands, except share and per share data)" with no unit for shares = share counts printed in
  units (scale 1e-6). NOW filings through Q3 2019.
- extract.map_cf: FX line "Foreign currency effect on cash, ..." is recognised; restricted cash printed as several
  "Restricted cash included in ..." component lines is summed (NOW 2026: current + other assets).
- build.apply_basis_plugs (also used by verify): when a filing's beginning cash differs from the prior year's ending cash
  (ASU 2016-18 adding restricted cash to the opening balance; a thousands -> millions switch), the difference goes into
  Exchange Rate Effects, tagged 'basis', orange with a "derived, not printed" note, and is logged. Q2/Q3 YTD carry the
  same plug so it nets out of the quarter.
- verify: Q4 net income vs a release printed in whole millions allows an extra $0.5M.
- Regression after these changes: DXCM, ABT, MDT, AAPL, NKE extraction unchanged (0 tie-out failures); a DXCM build with
  the reference decisions gives the same 25 verify failures as before (pre-existing: reference decisions vs the current
  DXCM folder).

## VVV (2026-12-09, a /financial-model run)

No filing tied on the first read. Tests: `tests/test_valvoline.py`.
- extract.map_is: a bare 'Sales' line before any cost or revenue line is revenue (it matched the selling-expense rule);
  'Net interest and other financing expense(s)' / 'Net interest expense' is interest expense.
- extract.map_cf: 'Total cash provided by (used in) operating / investing / financing activities' closes a section;
  '<Activity> cash flows from continuing operations' is a subtotal and '... from discontinued operations' a line in the
  block's Other row (already inside the printed total, so not the ESI `DISC_*` path); a discontinued-income line printed
  among the adjustments keeps its sign through the THC run's rule (the sign that ties the operating total);
  'Proceeds from sale of operations' is a divestiture.
- extract.map_bs: an equity total printed without 'Total' ('Stockholders' equity 185.6') inside the equity block;
  "stockholders' (deficit) equity" as heading and total.
- mdtables.is_heading: a statement heading may share its table row with the period caption ('| Consolidated Balance
  Sheets | At September 30 |'); a contents row ending in a page number is still not a heading (this broke DXCM's
  10-Qs until the page-number test was added: check a heading change against every ticker).
- mdtables.shares_from_release: 'Net loss on acquisition' is not net income.
- verify: the whole-million EPS rounding (fiscal 2021: 420 / 182 = 2.31 against a printed 2.30) is covered by the WAT
  run's eps_tol; a test here pins the VVV case.
- A sold business (discontinued from the fiscal 2022 10-K): the three fiscal 2022 10-Qs as filed include it and the
  10-K does not, so Q4 = FY - 9M is negative. `recast_from` the next year's 10-Qs fixes that year; earlier years stay
  whole-company, a break the report must name.
- Regression on all 45 research folders (decisions frozen, main against this change): identical except TNDM (2 failing
  filings to 0: 'Sales'), KR ('Sales' is revenue, 'Net interest expense' is interest expense; still no share counts)
  and JNJ (the balance sheet heading is now found; the other two statements still are not).

## UHS (2026-12-09, a /financial-model run)

Every 10-Q tied on the first read; no 10-K did. Tests: `tests/test_universal_health.py`.
- extract.map_bs: a property block whose net is printed only on unlabeled rows ('Property and Equipment' heading; land,
  buildings, equipment, leased property; accumulated depreciation; construction in progress; three unlabeled subtotals).
  A look-ahead at the heading asks whether the block prints a labeled net / total line; if not, its labeled lines are the
  PPE lines and add to the net (a contra line is subtracted whatever sign it is printed with). A block that prints its
  net line is read as before.
- extract.allocated_in_note: two-class EPS worded 'Less: Net income attributable to unvested restricted share grants',
  then 'Net income attributable to <company>—basic and diluted'. Without it basic EPS was 1 to 4 cents high in 14 periods.
- A hospital income statement (no cost of sales; salaries, supplies and other operating expenses) lands in Other
  Operating Expense with a 100% gross margin, as at THC: a template limit, said in the report, not fixed.

## JKHY (2026-12-09, a /financial-model run)

No filing tied on the first read (41 of 41, pre-tax income). Tests: `tests/test_jack_henry.py`.
- extract.map_is: 'Total Interest Income (Expense)' under 'Interest Income' and 'Interest Expense' is their subtotal. The
  non-operating subtotal rule asked for the subtotal's first word to match a line above ('Interest expense, net'); a line
  that starts 'total' and equals the lines above it needs no name match. The arithmetic still decides.
- Regression on all 56 research folders (decisions frozen, main against this change): only JKHY differs.
- The fourth-quarter releases print only the diluted share count; basic Q4 shares are derived (orange). Not a defect.
