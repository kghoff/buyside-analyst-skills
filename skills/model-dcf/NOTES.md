# model-dcf: notes

Not read at runtime. Read before changing the scripts.

## Decisions
- **2026-11-28, house defaults say so (R-900).** The WACC and terminal-multiple input cells carry a note: the value
  is the house default (R-907: WACC 8%, terminal 10x, `dcfmath.WACC_DEFAULT` / `TV_MULT_DEFAULT`) and the user's
  input. No filing prints them, so the cell says where they come from. model-valuation's bear / base / bull cases never
  move them (R-191, decided D-A): its `scenarios.py` refuses `wacc` and `tv_mult` in a case.

## Open
- **G0.4: the DCF value is as of the end of year 0 but is compared with today's price (confirmed 2026-11-28, not
  fixed; needs the user's call).**
  - What the code does: `dcfmath.run` discounts year t's FCF by `1 / (1 + WACC)^t`, t = 1 for the first full year
    after year 0, and the equity bridge uses net debt at year 0's Q4 (an estimate). Year 0 is the fiscal year still
    in progress (the last `E` year with an actual quarter), and the title note says "valuation date = end of
    <year 0>". The tab then sets that value against the last Px Data close ("% return to value"), the reverse DCF
    solves value = today's price, and model-valuation's scenarios and tree compare their DCF values with today's
    price, all without rolling the value back from the year-0 end to the price date.
  - Effect: the value is overstated against today's price by (1 + WACC)^τ − 1, τ = years from the price date to the
    end of year 0. DXCM fixture (examples model, 2026-11-28): price date 2026-11-04, year 0 = 2026E (calendar year),
    τ = 0.156, WACC 8%: +1.2%. Defaults give $76.22 a share against $75.31 rolled back (−$0.91); the valuation
    fixture's $67.92 becomes $67.11; the DXCM baseline's $91.63 would be about $90.54. Right after a Q1 print (τ about
    0.6-0.65) the gap is about 5% at 8%. The reverse DCF's implied drivers are biased the same way (slightly too low).
  - Also: "end of <year 0>" assumes a December year end; for another fiscal year end the date is wrong too.
  - Proposed fix (for the user to approve): on the tab, a "Valuation date" row (year 0's fiscal year end, from MOD's
    Q4 period end), the price date already shown beside the price, and "Value per share at the price date" = value per
    share × (1 + WACC)^−τ; "% return to value", the reverse DCF and model-valuation's scenario values use it. Net debt
    stays at year 0's Q4 (it already holds the rest of year 0's cash flow). Mid-year discounting is a separate
    question and not part of this fix.
