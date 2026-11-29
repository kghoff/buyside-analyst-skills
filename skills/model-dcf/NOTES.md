# model-dcf: notes

Not read at runtime. Read before changing the scripts.

## Decisions
- **2026-11-28, house defaults say so (R-900).** The WACC and terminal-multiple input cells carry a note: the value
  is the house default (R-907: WACC 8%, terminal 10x, `dcfmath.WACC_DEFAULT` / `TV_MULT_DEFAULT`) and the user's
  input. No filing prints them, so the cell says where they come from. model-valuation's bear / base / bull cases never
  move them (R-191, decided D-A): its `scenarios.py` refuses `wacc` and `tv_mult` in a case.

## Fixes
- **2026-11-28, G0.4 fixed (the user approved the fix): the value set against today's price is rolled back to the
  price date.**
  - Was: year t's FCF is discounted t years to the end of year 0 (the fiscal year in progress), and that value was
    set against the last Px Data close ("% return to value", the reverse DCF, model-valuation's scenarios and tree)
    with no roll-back: overstated by (1 + WACC)^τ − 1, τ = years from the price date to the end of year 0 (+1.2% on
    the DXCM fixture, about 5% right after a Q1 print). The title note also said "end of <year>", a December year end.
  - Now: rows 19-22 of the tab are "Valuation date (end of fiscal <year 0>, year 0)" (typed, blue, its source in the
    note), "Years from the price date to the valuation date" = (C19 − D18) / 365.25 (D18 = the last close's date,
    live), "Value per share at the price date" = C17 / (1 + WACC)^τ, and "% return to value" on it. Row 17 is
    "Value per share at the valuation date". τ < 0 (year 0 already ended) rolls the value forward. The implied P/E
    at value, the reverse DCF (and its "Return to your value" column) and the "Your inputs" snapshot use the value at
    the price date. Net debt stays at year 0's Q4 (it already holds the rest of year 0's cash flow). Everything from
    the EPS block down moved 3 rows (EPS header 24, reverse DCF 33).
  - Where the date comes from (judgment call): MOD and Px Events record no period ends (the DXCM model's ASSETS row
    has three hand-typed dates, Q1-Q3 26 only, not a source). /collect-documents' `_manifest.json`, beside the model
    in `<research_dir>/<T>/`, names each 10-K's SEC period end in its id and its fiscal year in its label. Year 0's own
    10-K wins; else the year before's, one year on (same month end), or 52 weeks on when it doesn't end on a month
    end (a 52/53-week year; a 53-week year ends 7 days later, about 0.15% of value at 8%, and the cell's note says
    so). Nothing found = stop with a plain message; never December by default.
  - The 3-year high and low are set against the value at today's price date, not their own dates: they are price
    levels ("what would this price imply today"); rolling today's forecast back to a high three years ago would mix
    two times. Their dates stay as labels.
  - Python: `dcfmath.run` adds `value_at_price_date` when the context has `tau` (context.py always sets it);
    `value_at_price_date()` raises without it. `solve` solves and reports on it (`value_at_price_date`, `tau`,
    `valuation_date` in solved.json; `value_per_share` stays the year-end value). check.py compares τ (1e-9) and the
    value at the price date ($0.01) with dcfmath, and re-types the reverse rows against it ($0.02).
  - DXCM fixture (examples model, defaults, price $88.48 on 2026-11-04, valuation date 2026-12-31, τ 0.156): $76.22
    at the valuation date, $75.31 at the price date. The reverse DCF now asks a little more of each driver.
  - Mid-year discounting is a separate question, not changed.
  - A tab built before this reads back (inputs are found by label and year); model-valuation stops on it until
    /model-dcf is rerun (its row 21 is not "Value per share at the price date").

## Manifest lookup (2026-11-28)
- The valuation date's `_manifest.json` is looked for beside the model, then in `<research_dir>/<TICKER>/` (ticker
  from the house name `<TICKER>_model.xlsx`), because the user keeps working copies of models outside the research
  folder. The date's source names the manifest path used. Test:
  `test_manifest_found_in_the_research_folder_when_the_model_lives_elsewhere`.

## Book alignment
- **2026-11-29, G4.5 (the user chose it over capex % of revenue): invested capital grows with revenue (R-168).**
  - Was: capex after MOD = `capex_pct` x revenue, so reinvestment stayed a fixed share of revenue as growth faded.
  - Now: the `capex_pct` input row is `stc` (sales-to-capital: new revenue per dollar of net investment). After MOD,
    capex = D&A + (revenue - last year's) / stc, floored at 0 (`MAX(0, ...)` in the tab, `max(0.0, ...)` in dcfmath).
    D&A stays `da_pct` x revenue; working capital stays `wc_inc`; MOD years are links, with stc shown as a formula.
  - Default (judgment call, no invented constant): `dcfmath.stc_default` = revenue added over the 5 years ending at
    the last MOD year (rev_k - rev_k-5) / capex - D&A summed over those 5 years (actuals + forecast, so context.py now
    reads year 0's capex and D&A as `capex0` / `da0`). Not positive = year-0 revenue / net PP&E at year 0 (`ppe0`,
    MOD's ASSETS row "Net PP&E" or "PP&E, net" / "Property, plant & equipment, net"). Neither = ValueError, which
    solve.py turns into a stop asking for `--stc <value>` (kept as the user's) or a typed value. It is only computed
    when a stc year is not the user's. Held flat; the first input cell's note says which and the numbers.
  - DXCM example model: 4.44 (revenue +3,064.7 from 2025 to 2030E over capex - D&A of 690.5 in 2026E-2030E); the old
    default was capex 7.5% of revenue. With the example's old tab values kept, value per share at the year end is
    $72.72 ($71.85 at the price date).
  - Invested capital (judgment call): year 0 from MOD's "Invested Capital (minus cash)" (model-ratios' `IC_M`, ROIC
    section), because cash is in net debt and the DCF's FCF is unlevered. Else net PP&E + (current assets - cash -
    securities) - (current liabilities - current debt). Else the rows stay blank with a note. Rolled forward:
    IC_t = IC_t-1 + capex - D&A - wc (wc is the cash-flow line, so -wc is the increase in working capital). ROIC =
    NOPAT / average IC. The terminal-year ROIC is flagged red with "below WACC: growth destroys value" in the TV
    column. Model-ratios' IC includes goodwill and leases, which the roll-forward doesn't move except through D&A:
    a rough view, good enough to flag value-destroying growth.
  - Ceiling check (R-138): "Revenue added, $M" and "Years to double at this year's growth" (ln 2 / ln(rev / last
    year's), blank when not growing; exact rather than the rule of 72). Optional market block: yellow single cells
    market size (year 0, $M, blank = no check), market growth (blank = 0%, `N()` in the tab) and share ceiling (50%,
    `dcfmath.SHARE_CAP_DEFAULT`, a house extension the cell note admits); implied share = revenue / (size x (1 + g)^t);
    flagged red above the ceiling. These rows sit after "Cumulative PV % of EV", so rows 1-~45 (which model-summary,
    model-valuation and their anchors link to) did not move; only the MOD-check block and the chart moved down.
  - Market cells are single inputs like WACC (`build.SINGLE` maps input -> row); a blank one is never recorded in
    `inputs_written.json`, so a value the user types is always theirs.
  - Rerun safety: `read_inputs` finds an old "Capex % of revenue" row and returns it in `orphans` with `replaced_by:
    "stc"`, its values and which the user typed (by the build record). The row is dropped, stc takes its default, and
    `build.summary` (printed as `warnings` by build.py and solve.py) lists the old values. model-valuation stops on
    such a tab until /model-dcf is rerun (its layout check).
  - check.py also compares the capex and invested-capital rows with dcfmath. Tests: test_dcfmath (capex, default,
    fallback, stop, IC/ROIC, ceiling), test_context (IC start, fallback), test_build (formulas, flags, market rerun,
    old capex tab, slow recalculation equals dcfmath), test_solve (`--stc`).
- **2026-11-29, G4.3 (the user's decision): EV stays market cap + net debt.** context.py lists any non-zero
  balance-sheet row (ASSETS / LIABILITIES sections, at the cap-table quarter) whose label reads as preferred stock,
  noncontrolling / minority interest, equity-method or long-term investments (`context.EV_ITEMS`, not "Total ...")
  in `ev_warnings` with its value and % of market cap (last close x diluted shares). The text ("EV uses market cap +
  net debt; this company has <item> of $X (Y% of market cap); consider the full bridge (R-342)") goes on the net
  debt cell's note and in `build.summary`. No bridge rows were added. DXCM has none.
