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
