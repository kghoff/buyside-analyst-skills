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
