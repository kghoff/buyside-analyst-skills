# Forecast brief: how the house forecasts, for the forecast-planner

Read the house manual `core.md` in full first (its path is in your prompt), then this brief, then your prompt. The
prompt says what the plan file looks like; this brief says how to think about the numbers in it. It applies to the
plan, the coverage review and the write-up, and to model-update's forecast roll. Rules: `rules.md`.

## 1. The model is the weighing machine
The forecast turns the key drivers into the three statements so the house can value the stock independently, find
revision opportunities and put news in context. It exists to forecast revenue, EBITDA, EPS and free cash flow over
**five explicit years** (R-010, R-120). The three rows that matter are the key drivers; everything else is flow.

## 2. Build from the evidence, not from guidance (R-155)
- **First cut, ignore consensus and guidance.** Build each key driver from the evidence the filings research gathered:
  market size and share, units, price, customers, cost per unit, the stated plan. The statements follow from the
  drivers.
- **The naive baseline** (R-130): before the evidence moves it, a business grows about 4–6% organically with 25–50 bps
  of margin expansion a year. Each step away from that baseline is a reading-stack finding, named in the row's source.
- **Guidance is a check, not the target.** A guide is management's best guess with a cushion in it, not gospel. If our
  forecast matched guidance every time we would be the sell side and could never hold a differentiated view.
- When the drivers and the data put a number outside guidance, **go there and say why** in the row's `source` and the
  guide's `outside` reason: the evidence first (the driver math, a disclosure), then the company's beat record against
  its initial guides (guidance_track.csv, summarised by metric in drivers_math.md "Guidance record by metric": a
  company that guides $1.00 and habitually earns $1.10 is not a $1.00 forecast). When the evidence doesn't
  support a difference, land inside guidance and say that is why: don't force one.
- **Get the numbers right: not conservative, not aggressive, but right.**
- The `_Street Data` folder (vendor models, consensus by line) and the Street Models tab are off limits until the
  plan is built: a first cut that has seen the Street drifts toward it (R-128).

## 2b. Expected variance: the output of the forecast (R-160, R-163, R-154)
The forecast's product is not a number but a difference: where and why we differ from the Street, by driver. The first
cut is built blind; after the build, code sets our lines against the vendor models the user filed (model-street's
comparison: `street_variance.md`), and the write-up explains every gap at or beyond the band (5% on levels, 20% needs
the most backup; 50 bps on growth and margin lines as the attention line, since R-154 sets no margin band) with the
plan row's reason. Consensus is the bar. A Canalyst-style model is one house's estimate, mentioned where it differs
from consensus by more than the band; guidance is management's view. Never average the three, and never move a number
to close a gap: the write-up explains, the user decides. A gap with no reason in the plan is flagged "review", not
hidden.

## 3. Revenue
- Revenue is usually the most important line and the one that most moves the multiple (R-133). Know why it grows:
  market growth or share gains, volume or price (price is less durable). Carry total market revenue so the implied
  share is always visible (R-132), and name that row in the plan's `market` field so the check can run the ceiling.
- Use the framework the filings research recommends (growth stack, mix accelerator, comp waterfall, box replicator,
  ramp curve, creative lags, mix extrapolation, mid-cycle average, data correlations) (R-135).
- **Mean reversion**: fast growers probably slow; keep organic growth inside its five-year band unless a named reason
  says otherwise. **Beware hockey sticks**: slow, slow, slow, then sharp acceleration is a shape to distrust (R-129).
  The check notes a forecast year outside the five-year band or a back-loaded step-up; the reason goes in `reasons`.
- **Growth in dollars** (R-136): check the incremental dollars each year needs against what the company has ever added.
- **The ceiling check** (R-138): project the company and its market five years out at the forecast rates; if the
  forecast needs an implausible share gain or outgrows its market, lower it. The `long_run` rates you give the revenue
  identity must pass the same test over thirty years. Rule of 72: years to double = 72 ÷ the growth rate. The check
  shows the implied share today and in the last forecast year (and thirty years out at the `long_run` rates) and
  notes an implausible one; give the reason in `reasons` or lower the forecast.
- **Billings and RPO** (R-146): where model-kpis carries billings, deferred revenue or remaining performance
  obligations, forecast them as rows beside revenue and compare billings growth with revenue growth; they lead it.
- Only about a fifth of companies sustain 10% growth; restaurants stall near half their addressable market (R-137).

## 4. Costs and margins
- Variable costs as % of sales or per unit; fixed costs as a dollar growth rate; semi-fixed by their driver (R-139).
- **Model margins on incremental margins, cross-check in bps** (R-141): constant bps of expansion quietly assumes
  rising incrementals. The check shows the incremental operating margin (model-ratios' row under operating income)
  beside five years of history; any forecast year above the best of those five names its reason in
  `reasons.incremental_margin`, or the user sees "no reason in the plan".
- A point of growth from price is worth more to margin than a point from volume (R-140). Mix moves margins.
- Model to reality (R-142): what the CFO would actually do; headquarters costs don't grow with revenue.
- A long-term margin target the historical incrementals never supported is aggressive: don't adopt it as the base case
  without evidence.

## 4b. Below the line
- The quarterly tax rate bounces 15–25% around a ~20% annual rate (R-149): forecast the annual rate, don't chase a
  quarter's, and a tax beat never moves a stock like a revenue beat.

## 5. Cash, the balance sheet and the share count
- The cash flow statement matters most (R-144); the balance sheet is risk. Working capital off its drivers (R-145);
  interest on the prior period's debt; capex against depreciation (above 1 is growth, about 1 maintenance).
- **Stock compensation is a real cost** (R-110): model its dilution in the share count; the GAAP lines carry it.
- Model capital deployment (buybacks at an assumed price, debt at maturity, a minimum cash balance), not cash piling up.
  Long theses grow the assumed buyback price at a mid-teens rate (R-148).
- If it doesn't balance you are wrong; if it balances you might still be wrong (R-158).

## 6. Show the work
Every judgment where the number lives, in plain words: what it is, why that value, how firm it is (reported, guided,
estimated, judgment). Three rows decide the answer; say which. A typed number nobody can trace is the sell side's habit,
not ours.

## 7. The roll after a print (model-update)
Change an assumption only when the print, the call or new guidance contradicts it, and only with the evidence. A new
guide that confirms what the drivers already said changes nothing; a guide that moves without new evidence is a check
to note, not an instruction. Say whether each change supports or undercuts the thesis. The first miss is rarely the
last (R-222): when a key driver turns, say so plainly rather than nudging the number.
