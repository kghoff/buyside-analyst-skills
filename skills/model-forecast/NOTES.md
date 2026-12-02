# model-forecast: why things are the way they are

## The forecast beside its history (check.py `discipline`), 2026-11-28
- The book's forecast disciplines (R-129, R-136, R-138, R-141) are NOTES, never failures: a planner may have a real
  reason to go past the history, but the user must see the question. Each note shows the plan's `reasons` entry or
  "no reason in the plan". SKILL.md sends reasonless notes back to the plan agent once.
- Incremental operating margin reads model-ratios' "incremental margin" row under operating income when it has a
  number, else computes Δ operating income ÷ Δ revenue from the grid (same maths). The best of five counts only years
  where revenue grew: a falling year's decremental is not a bar to beat. A non-GAAP row is shown when the model has
  non-GAAP history (the house forecasts non-GAAP margins).
- Revenue growth band: the min–max of the last five actual years. A forecast below the band is noted too (R-129 asks
  for the band both ways); for a decelerating grower that note is usually answered with one `growth_band` reason.
- Hockey stick: growth stepping up more than 2 points (HOCKEY_STEP) after the first forecast year. Two points is a
  house choice: below it a driver build's mix and rounding move growth by a point or so without being a step.
- Ceiling check: SHARE_GAIN_MAX = 1.5. An implied share up by more than half in five years means the company outgrows
  its market by about 8% a year (1.5^(1/5)); with only about a fifth of companies sustaining 10% growth (R-137), that
  is the point where the plan should name the evidence. Over 100% is always a note. The thirty-year version runs the
  revenue identity's `long_run` rates against `market.long_run`, same threshold against the last forecast year.
- Growth in dollars is shown, not noted: a company growing at a steady rate adds more dollars each year by arithmetic,
  so a note on every year above the historical high would be noise.
- EBITDA in the headlines = GAAP operating income + |D&A| from the cash flow statement (R-120).
- Fewer than five forecast years is a problem (R-010), separate from check_grid so unit tests on small books still run.
- Guidance wording (R-155): the check's mechanics were already right (a miss needs `outside`); the words shown to the
  user now call guidance a check, and a test keeps "land inside" out of SKILL.md, check.py and plan_page.py.

## add_quarters and conditional formats (R-143 growth shading), 2026-11-28
- add_quarters used to stop on any conditional format covering the annual-only years, and silently left formats that
  ended at the last year with quarters short. model-ratios now shades every % yoy / % 2 year row up to that year, so
  the new quarters need the shading too.
- Carried along (`cf_extend`, raw XML on MOD's part after safe_save; the safe_save copies stay equal to the master):
  - model-ratios' rules, recognised by `RATIOS_MARK` (`N("model-ratios growth shading")=0` in the formula, model-ratios'
    `cf.MARK`: change both or neither). Each area inside the template block is repeated 6 columns on per new year;
    their formulas name no row or column (`INDEX($1:$1048576,ROW(),COLUMN()-k)`), so the formula check skips them.
  - a whole-row band: one area from the template's Q1 or earlier to its Q4 / FY / spacer, or to MOD's right edge,
    stretched to the same column of the last new block (a format over the whole row keeps covering the whole row).
- Anything else reaching the annual-only years still stops (exit 3) with "a conditional format on MOD covers <area>":
  guessing what a partial format should cover after the rebuild could misstate the user's intent.
- Checked on a DXCM scratch copy: model-ratios run, then add_quarters (2027E-2030E) written with 0 problems, and
  model-ratios' shading check passes on the result.

## Where we differ from the Street (step 5a), 2026-12-02
- The comparison with the Street runs AFTER the build, never before: the plan agent and the coverage reviewer are told
  the `_Street Data` folder and the Street Models tab are off limits (R-155, R-128). A first cut that has seen
  consensus drifts toward it; the house wants the evidence first and the gap explained second.
- It runs on the built copy in the temp folder (`$T/laid.xlsx`, the same bytes just copied to the model), so no
  reader ever opens the user's file; `$T` is removed at the end of 5a instead of 5.
- street_variance.py reads model-street's compare.json (the mapping and the vendors' values) and our values from the
  built copy's cached cells, recalculating a copy once if any is missing. Output: one table per period group, sorted
  by the gap to consensus, with the R-154 marks and the plan row's source as the reason. The write-up explains the
  gaps; nothing moves a number.
- Growth and margin lines: 50 bps is the write-up's attention line, not a band (R-154 sets none for margins).
