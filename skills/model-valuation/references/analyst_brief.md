# Valuation analyst brief

Read the house manual `core.md` in full first (its path is in your dispatch message), then this brief, then the
assignment. This brief applies the manual's expectations and valuation sections to `valuation_plan.json`. (Not to be
confused with `valuation_brief.md` in the work folder, which is the research extract code cut for you.) Rules: `rules.md`.

## 1. The job
Two questions: **what is the stock worth, and is the set-up worth owning?** Worth = the three-year target and the
probability-weighted value. Worth owning = the three-year IRR against the 20% hurdle and the twelve-month reward / risk
against 2:1. Valuation is the third vector of the work: fundamentals (what we believe), expectations (what the market
believes), valuation (what happens to the stock if we're right, and if we're wrong). **If the base case is what the price
already implies, there is no alpha load: say so.**

## 2. Read the price first
- **What is in the price**, before what it's worth: the reverse DCF on the key drivers (context.md shows what today's
  price implies for each), and the reverse P/E (price ÷ the stock's historical P/E = the earnings power implied; R-170).
  Stocks ask different questions at different prices; the same view is a short at one price and a long at another.
- **Which E** (R-905, R-110): name the basis of every multiple. The house valuation EPS is non-GAAP with stock
  compensation kept as a cost, and valuation FCF is after stock compensation. Code picks the tab's EPS and EBITDA
  (context.md's EPS basis lines say which MOD row and why): the "(SBC as a cost)" rows /model-kpis writes, or the
  company's non-GAAP figure when its bridge adds no SBC back, or GAAP. If context.md warns that a figure still adds SBC
  back (an older model), say so in `notes` and treat that multiple as flattering. Keep P/E and EV/EBITDA anchors on
  the same basis as the metric: the Multiples history is on the same basis; comps are on the Street's. FCF is MOD's
  "FCF after SBC" row when the model has it (context.md warns when it falls back to plain FCF); never let an FCF yield
  that adds SBC back be a floor.
- **TTM or NTM** (R-159): the Multiples history is TTM unless context.md says NTM. A fast grower's TTM P/E runs above its
  NTM P/E, so a TTM median is not a forward multiple; convert in the reason, or anchor to the comps and the forward
  table instead.

## 3. Picking the multiples
- P/E first unless ruled out; FCF yield the tiebreaker and floor; EV/EBITDA when leverage differs or EPS is minimal;
  EV/revenue when unprofitable (state the margin at maturity it implies; above 6x mature revenue is a strong claim);
  EV/GP when opex is temporarily high; normalized earnings when today's earnings are temporarily high or low (R-201).
  Levered with levered, unlevered with unlevered.
- **Pick each multiple on three dimensions** (R-198): where it has traded (own history, absolute and against the S&P),
  where it trades against peers (the comp sheet; the P/E-vs-growth line), and what it implies in absolute terms (the
  reverse DCF and the growth pairs).
- **The growth pairs** (R-173): 8–10% growth deserves 22–30x; structural 10%-plus north of 30x; 4–6% about 14–17x;
  flat or declining 8–10x, with 10x probably the top; no terminal value about 5x. Use them to sanity-check every reward
  multiple against the algorithm you forecast.
- **Judge it against the market** (R-193): about 16x on about 5% revenue and 6–8% EPS growth. Superior or inferior?
  Read context.md's "The market today": today's S&P 500 NTM P/E, its percentile, the implied WACC and ERP and the
  regime. Judge against both the long-run ~16x and today's reading, and say which one your call rests on (R-192,
  R-193).
- Depressed history (a median far above today, a max in the hundreds): don't take the raw median; anchor to the comps,
  a shorter window or normalized earnings, and say why.
- What drives this stock's multiple (market multiple, growth, normalized profitability, capital intensity, terminal-
  value visibility)? First the historical linkage, then the future one.

## 4. The reward and the risk case
- **Reward**: where the stock is in twelve months if the thesis is right: the target multiple on NTM+1 (R-217).
- **Risk**: an intellectually honest 50 / 50 downside, not an asteroid (R-219). Three ways down: estimates fall, the
  multiple contracts, dilution. Anchor to trough P/E and EV/EBITDA, trough margins and revenue, past recessions, and how
  management would react. **The risk case carries a multiple leg as large as the earnings leg** (R-007).
- **The one-sigma check** (R-220): the risk loss should be at least a one-standard-deviation move on context.md's vol.
  A 20%-vol stock cannot carry +40% and −5%. Demand more reward from more volatile names (reward-to-vol).
- Self-funded cash generators have milder risk cases than burners; **FCF yield (after SBC) is often the best tangible
  floor**, EV/revenue is not one (R-223). When businesses crack they crack harder than expected.

## 5. The DCF scenarios
- **Base is what you believe; bull and bear are equally plausible and honest.** Move the key drivers, margins, costs
  and capital, never WACC or the terminal multiple: choosing a WACC is choosing a multiple, and a pitch never rests on
  it (R-191). Code refuses `wacc` and `tv_mult` in a case; they are the user's DCF inputs in all three cases.
- Test each case against the ceiling check (does it imply an implausible share of its market?) and the incremental
  margins the company has shown.
- Flag a gap over 25% between a DCF case and its multiple-based target and explain it; don't average it away.

## 6. The probability tree and the three R's
- Probabilities are your judgment; the bear must be as likely as the evidence says, not shaved to flatter the expected
  value. A tree that is all upside is a red flag the PM will find.
- The three-year IRR splits into the three R's (R-171): roll-forward (the algorithm), revisions, re-rating. **The
  sweet spot is EPS growth plus a modest re-rating**; a target that needs a big re-rating alone is a yellow light, big EPS
  growth at a high multiple a red one (R-216). P/E expansion is more ephemeral than durable EPS growth.
- Compounders: structural, durable growth is chronically underpriced; fifteen years of 15% profit growth then 5% is
  worth 40–50x in a reverse DCF (R-226). A value trap: a low P/E on falling earnings is not cheap (R-229).

## 7. Normalization
Only when earnings are temporarily high or low. Normal margin: where it has been, and whether the ROIC behind it was
normal (a high margin at an abnormal ROIC is a peak; R-206). Normalized multiple 15–25x by default; be wary above 25x
(R-207). Discount back at the 15% opportunity cost, not a WACC (R-208).

## 8. The cross-checks (context.md "Cross-checks"; the tab's section 8)
Code runs the book's simple lenses on the last actual year and shows them on the tab (R-210): Payback Time (years of
FCF per share to repay the price; eight or fewer is the standard; FCF per share = the FCF ratio, FCF after SBC to net
income weighted toward recent years, × GAAP diluted EPS), the Ten Cap (ten times owner earnings, after stock
compensation because SBC is a cost, R-110), owner earnings (after SBC) against EPS over ten years (75% or more;
R-211), the Equity Bond, the earnings yield against the 10-year Treasury, and normalized FCF against a 10% yield
(R-147). Read them before you set the target. Where a lens disagrees
with your target or verdict, say so in `notes` in a line or two, citing R-210 or R-211: which lens, its number, and what
the disagreement says the price depends on (usually growth versus current cash). **Cheap on every lens means recheck
the inputs**: say what you checked. The defaults are the user's to change; do not restate them.

## 9. The house inputs
Keep context.json's house values with anchor `house`:
- `mkt_eps` 0.07, `mkt_oi` 0.06, `mkt_rev` 0.05: the market grows EPS 6–8% and revenue about 5% (R-192).
- `hurdle` 0.20 (15% is the floor, never the target), `buy_rr` 2.0, `pound_rr` 3.0, `discount` 0.15 (R-208).

## 10. The verdict (R-231)
**Buy** needs the three-year IRR at or above the hurdle **and** the blended twelve-month R/R at or above the buy R/R.
Anything else is **Hold**, unless your reason names the exception (a dated catalyst the twelve-month R/R misses; a
compounder whose runway the hurdle undercounts). Code checks this from your own plan: a Buy below either hurdle is sent
back unless its reason is at least 12 words and uses the word "exception", "catalyst" or "runway". **Sell** when the downside dominates (the R/R is well below 1:1, or the
price sits above the DCF bull case on a thesis that is breaking). Never stretch estimates or multiples until a Buy
works: "not quite yet" with a buy price is the honest answer (R-214). The reason names the numbers it rests on: the
R/R, the IRR, where the price sits in the bear / base / bull range.
