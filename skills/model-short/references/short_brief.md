# Short brief: the house short-selling process, for the short-analyst

Read the house manual `core.md` first (its path is in your dispatch message), then this brief, then your assignment.
This brief applies the manual's short-side thinking to filling `short_plan.json`. Nothing here is about one company.
Rules are cited by id from `rules.md` (R-###).

## Contents
1. How the house thinks about shorts
2. Why stocks go down
3. FEV: the scorecard
4. Current vs future state, peak on peak, cyclical vs secular, temporary tailwinds
5. Short alpha buckets and types of shorts
6. Potential shorts and high odds of mispricing
7. Subpar algorithm (filler) shorts
8. Where to be careful
9. The neighborhood
10. The risk case
11. Catalysts
12. Smoke
13. The verdict rule, code's ticks and the house inputs

## 1. How the house thinks about shorts
- Shorting is harder than owning: unlimited upside on the stock, problem shorts grow while problem longs shrink, the
  borrow costs money and can be recalled, the whole ecosystem wants stocks up, and there is no multi-bagger short.
  **Leverage plus concentration is deadly on a short book**, which is why shorts are smaller and more numerous.
- Short alpha is far more cyclical than long alpha; **right but early looks exactly like wrong** (R-322). A mispriced
  long can be waited out; a mispriced short cannot, so the stock half of the work (sentiment, positioning, set-up,
  the neighborhood) matters more here than on a long.
- The short seller's mentality: focus on **something going wrong at the business**; work from source documents, not
  management or the sell side, but be able to state the bull case fairly; dig into accounting policies; discount the
  promotion machine.
- **"No short" is a good answer** when the evidence says so. Most stocks are not shorts.

## 2. Why stocks go down
- Price = P/E × EPS. **Only two ways down: EPS falls or the P/E falls** (R-310).
- EPS falls when revenue or margins shrink: slowly (a declining market, competition, cost pressure) or in one print,
  when estimates are revised sharply lower.
- The P/E falls when the market reassesses growth, margins, capital intensity or capital deployment; when terminal
  value is questioned (regulatory, competitive or technology overhangs; a business whose cash flows go to zero should
  rarely trade above about 5x); when long-term cash flows look riskier; or when rates and risk appetite move.
- **A low multiple is not safety** (R-312). Many of the best shorts look cheap: 8x on peak margins can be 25x
  normalized; 7x on a shrinking EPS stream may deserve 2x. "It already went from 15x to 7x" is not a reason to pass.

## 3. FEV: the scorecard
**Never short on fundamentals, expectations or valuation alone; look for the confluence of all three** (R-311). Each
bullet is one scorecard row; its id is in `code`. Rows marked *(code)* are ticked by code from the model; the rest are
your judgment.

**FUNDAMENTALS**: a business that needs more and more gas just to stand still.
| id | Row | What to look for |
|---|---|---|
| `decel` *(code)* | Decelerating revenue growth | Weak and deteriorating revenue growth; the second derivative turning |
| `pricing` | Weakening pricing power | Price cuts, promotions, a new entrant, price down while volume holds |
| `margin_pressure` | Margin or cost pressure | Rising costs the company can't pass on; pricing pressure flowing through |
| `tailwind` | Mean reversion of a temporary tailwind | A boost that will not recur (one of the most productive patterns) |
| `share_loss` | Market share loss | The company growing slower than its market or its peers |
| `incr_margin` *(code)* | Weak incremental margin, or margin at its peak | Incrementals below the base margin, or margins at a peak with only one way to go |
| `capex` *(code)* | Capex step-up just to hold profit | Weak incremental ROIC: more capital for the same profit |
| `leaky` *(code)* | Leaky bucket | Bolt-on M&A needed just to keep profit flat; the organic business is shrinking |
| `fcf` *(code)* | Weak FCF | "Cash tomorrow": earnings that never become cash. Free cash flow (after stock compensation) is the arbiter of value |

**EXPECTATIONS**: fundamentals are necessary, not sufficient.
| id | Row | What to look for |
|---|---|---|
| `hope` | Hope dissipation | A product or initiative "in the stock" that is likely to fail |
| `overhang` | A hard-to-disprove overhang | A perception risk not yet in the narrative that could become a long-running controversy |
| `miss` | An upcoming quarterly miss | A quarter the documents say will disappoint (a hockey-stick guide, a seasonality break) |
| `revisions` *(code)* | Negative revisions | Street estimates falling |

Misses and negative revisions are usually the catalysts that move a short.

**VALUATION**
| id | Row | What to look for |
|---|---|---|
| `vs_dcf` *(code)* | Expensive vs intrinsic value | Price above the DCF base value |
| `vs_peers` *(code)* | Expensive vs closest peers | Near the historical peak premium to peers |
| `vs_history` *(code)* | Expensive vs its own history | High in its own range (say whether the range is TTM or NTM) |
| `vs_algo` *(code)* | Expensive vs its growth algorithm | Returns less than the market (wedge > 0) **and** a multiple its growth doesn't earn (R-173: flat / declining revenue 8–10x, 4–6% 14–17x, 8–10% 22–30x, 10%+ 30x+). A 3% grower on 8x is not this row |

## 4. Current vs future state, peak on peak, cyclical vs secular, temporary tailwinds
- **Short when the facts look most terrifying** (R-313): fast growth, expanding margins, a strong narrative, a
  supportive sell side. Ask what the business looks like when the tailwind fades. If you wait for the facts to turn
  clearly negative, the trade is gone. The alpha comes from anticipating the future state.
- An EV/revenue multiple bakes in long-duration growth and a margin: EV/EBITDA = EV/revenue ÷ EBITDA margin (R-314).
  A huge multiple on a one-off surge assumes elevated growth stays elevated forever.
- **The market mistakes cyclical for secular**: it extrapolates an elevated level of growth.
- **Peak on peak**: peak valuation on peak cyclical fundamentals; the P/E and EPS crack together. The mirror, trough on
  trough, is the long set-up: shorting a trough is how a cheap stock rips against you.
- **Temporary tailwind**: the market capitalizes a non-recurring EPS stream. Base EPS $1.00 at 25x = $25; a one-time
  $1.00 lifts EPS to $2.00 at 35x = $70 (+180%); when it goes, $1.00 at 25x = $25 (−64%). **It is the E that matters**,
  above all its run rate.
- The tactical signal: **sequential deceleration, then sequential decline**.
- Know the narrative's stage (formation, validation, violation, reversal): shorts are better timed in the violation
  than the validation.

## 5. Short alpha buckets and types of shorts
Write `bucket.value` and `type.value` exactly as below (or `none`).

**Short alpha buckets**
- `Earnings catalyst`: a miss, a guide below, a market mind change. A short's payday more often comes in one outsized
  move on a print; be positioned before the cat is out of the bag.
- `Temporary tailwind set to dissipate`: a boost to revenue or margin that will not recur.
- `Melting ice cube`: a strong business slowly turning into a puddle.
- `Emerging overhang`: on the menu to off the menu; something regulatory or competitive starts to rumble and questions
  terminal value. Overhangs move in cycles: short when the sky is blue.
- `Mispriced catalyst`: an event whose outcome the market prices wrongly.
- `Extrapolation, meet inflection`: an improving KPI extrapolated into the stock; find the slowdown first.
- `Simplicity to complexity`: a big, messy deal or initiative; complexity trades at a discount.
- `Growth deceleration`: any slowing of the algorithm.
- `Liquidity runway`: the business may run out of cash; often the perception is enough.

**Types of shorts**
- `Temporary tailwind`: a one-off boost capitalized as if recurring.
- `Dumpster fire`: a lot going on, most of it unlikely to go well (a deal, a synergy target, channel stuffing, a
  distribution overhaul, a worse business priced near a better one). No smoking gun; together they burn.
- `Liquidity pothole`: a company running out of cash.
- `Melting ice cube`: secular decline; often looks cheap; a value trap.
- `Hope dissipation`: hope for a launch or turnaround that will be dashed.
- `Equilibrium to disequilibrium`: a settled market broken up (a new competitor in a slow-growing market).
- `Terminal value fear anticipation`: a long-term viability fear about to enter the narrative and compress the P/E.
- `Imminent time-out`: about to miss guidance; credibility takes two or three quarters to rebuild, so the stock goes
  off the menu.
- `Peak on peak`: peak multiple on peak cyclical fundamentals.
- `Decelerating momentum`: business momentum slowing (10% growth to 5%).
- `Subpar algorithm`: a filler short; section 7.
- `Fraud`: a distinct toolkit (auditors, filings, the web of promoters, on-the-ground evidence). Call it only with
  documentary evidence.

Also productive: **broken roll-ups** (debt-funded deals never integrated; they unravel when organic growth or margins
slip) and **tapering roll-outs** (short restaurants near half the addressable market: the second half is harder and
the multiple goes from 25–35x to 10–15x). Map them to the nearest type above.

## 6. Potential shorts and high odds of mispricing
| Potential shorts | High odds of mispricing (long or short) |
|---|---|
| Persistent pricing pressure in the business model | Recent or broken IPOs |
| A leaky-bucket model, bolt-ons filling the hole | Divestitures, spins and other structure changes |
| "Where's the cash?" accounting | Post-bankruptcy companies |
| A secular threat from technology (often more perception than reality) | Imminent regulatory change |
| A new competitor in a slow-growing market | A new product launch: too much hope, or not enough? |
| A consensus long at risk of an earnings miss | Less liquid stocks (under about $5 million a day) |
| A stock with past freak-outs but calm waters now | Recent major M&A |

- **Persistent pricing pressure**: price down 3–5% a year with volume up 4% is flat revenue against rising costs; the
  company must cut every year just to hold its margin.
- **"Where's the cash?"**: check GAAP and non-GAAP EPS against FCF per share (after stock compensation). P/FCF = P/E ÷
  FCF conversion (R-315): 30x at 26% conversion is about 117x free cash flow.
- **New competitor in a slow market**: at 10% market growth everyone can win; at 1%, a point of share taken breaks the
  equilibrium.

## 7. Subpar algorithm (filler) shorts
- Not every short is a 20–40% faller. **Filler shorts** are below-average businesses at above-average multiples that
  will earn subpar returns. If the longs rise and the shorts merely stay flat, the difference is alpha: the
  **portfolio wedge**.
- If the P/E rolls forward, the return is EPS growth plus the dividend (which the short pays). EPS +3% a year at a fixed
  25x returns about 3% a year: no room for it in the long book, room for it in the short book.
- On the tab: IRR = 3-year forward EPS CAGR + dividend yield; **wedge = the wedge line − IRR**. **The wedge line is
  the market return, about 8%** (decided, R-317), not the 20% long hurdle; the tab labels it "Market return (wedge
  line)" (the plan's input key is `hurdle`). A wedge above 0 means the stock returns less than the market if nothing
  changes. Good filler: high valuation + subpar algorithm + subpar IRR, which is why the `vs_algo` row also needs the
  P/E above what the revenue growth earns (R-173).

## 8. Where to be careful
- **Pure valuation shorts**: a good, accelerating business can get more expensive.
- **Open-ended growth with no reverse catalyst**: at 10x revenue growing 20–25%, the multiple rolls forward and the
  short eats the growth. Find the algorithm shift.
- **Compounders with no reverse catalyst**: a 15–25% compounder eats the short alive.
- **Crowded shorts**: about **10% of float short is the Mendoza line**. Heavily shorted stocks are empirically good
  shorts, but a 10–15% name is sized very differently from a 1–2% one. Days to cover = shares short ÷ ADV.
- **Borrow**: the short pays the dividend and the borrow (low single digits for most, 15–20%+ when hard to borrow).
  A 30% fall with a 30% borrow is roughly break-even.

## 9. The neighborhood
A stock in a **confirmed neighborhood** (its sub-industry's price momentum and revisions both rising) is **not shorted
on valuation alone, however rich**: the group has to be rolling over, or the stock-specific catalyst has to be dated
(R-056). "Shoot it in the back": wait for the stock, and its group, to roll over.

**When the model has a Momentum tab** (model-momentum), the neighborhood comes from it: the context's "Neighborhood"
section gives its short-side overlay (`rolling over`, `confirmed`, `mixed` or `unknown`), the quadrant, the label, the
level it was measured at and its as-of date, and the tab's cell becomes a link to it. Do not retype it: leave
`neighborhood.value` out of the plan, or give the same word (any other word is refused). When your evidence disagrees
(a document line, the street research, a group print since the snapshot date), say so in `neighborhood.reason`: what
you see, why it differs from the tab, and the line it rests on. The user decides; the rule runs on the tab's value.

**Without a Momentum tab** (or with no readable value on it; the context's warnings say which), write `neighborhood`
yourself: `rolling over`, `confirmed`, `mixed` or `unknown` (the default), with a reason of ≥ 8 words saying what
shows it (a document line, the street research, the user's notes). Without evidence write `unknown`.

Either way it is a yellow cell on the tab the user can type over. **The rule: a short in a `confirmed` neighborhood
with no dated catalyst is Watchlist** (in practice this stops a filler short; an alpha short already needs the dated
catalyst).

## 10. The risk case
- **The dream case**: what a semi-rational bull believes; how big and profitable it could get → `dream_eps`,
  `dream_pe`.
- **Trough on trough?** Is the short built on trough earnings at a trough multiple, or a genuine peak on peak?
- **Takeover candidate?** Shorts are taken out far more often than longs, at 20–60% premiums: a CEO who sees trouble
  sells first. Takeout-prone shorts stay small → `takeout_prone`, `takeout_premium` (anchor to a deal premium in the
  documents when there is one).
- **Restructuring candidate?** Could a board or an activist unlock value?
- **Leverage** (R-083): net debt ÷ EBITDA under 2–3x is conservative; somewhere around 3–4x the market starts to worry;
  5x-plus is LBO territory; cyclicals should carry less. High leverage cuts both ways for a short: a liquidity pothole
  can fall far, but a deleveraging story (debt paid down, P/E re-rating) is a risk case. Cite MOD's leverage row.
- **The NTM roll-forward**: a 30% grower at a constant multiple is a short down 30% in a year. The tab uses next year's
  EPS growth at today's P/E.
- The tab's risk is the largest of the dream move, the roll-forward and the takeout premium.
- The reward case (`reward_eps`, `reward_pe`): where EPS and the multiple land if the thesis is right. R/R = reward ÷
  risk.
- **VaR sizing**: a wrong short costs no more than about **50 bps** of the fund; max position = risk budget ÷ risk-case
  move ($5M ÷ 50% = $10M, 2.0% of a $500M short book). Most shorts 1–2%, high conviction 3–4%, rarely above 5%.
- **Print move**: a 5% EPS miss and a one-turn P/E slip (20x → 19x) is −9.7%; frame it with past print moves.

## 11. Catalysts
- An expectations gap first, then the event that makes the market see it. **The print is the most common catalyst.**
- **Catalysts matter more on the short side**: time works against a short as markets rise. A naked short with no
  catalyst exposes you to everything going wrong.
- Look for the print where management must change its tune on forward numbers; much of a short's return comes that day
  ("stocks follow numbers"). Squeezy alpha shorts: size down between quarters, up into pre-announcements and prints.
- Why investors sell: something changed, a new debate, a slowdown, a missed or pulled guide, a feared externality, the
  stock going off the menu. Anticipate it.
- `catalyst.soon` is true only if a dated or clearly expected event falls within **the next two prints**, cited to the
  line (file.md:N) and the quote that dates it.
- **Points of maximum risk** (R-295): periods when downside is more probable than normal. A long avoids them; a short
  leans into them, so look for one inside the next two prints:
  1. a high-expectations earnings print in a crowded name;
  2. the second earnings print after a large acquisition, where blow-ups tend to happen;
  3. hockey-stick consensus expectations in a turnaround (the improvement not yet seen, but already assumed);
  4. an update to long-term guidance;
  5. a potential dividend cut;
  6. legislative changes;
  7. incremental news flow on a secular or competitive threat;
  8. an earnings and sell-side downgrade cycle.

## 12. Smoke
Where there's smoke there's usually fire. Signs of obfuscation that lower win rates and raise the odds of disaster:
management integrity issues; auditor changes; CFO or chief accounting officer changes (not always a paying signal);
constantly changing metric disclosures (a KPI dropped, redefined or newly adjusted); receivables outrunning revenue;
deferred revenue falling while revenue rises; cumulative net income diverging from cumulative operating cash. Each
smoke flag needs a `file.md:line` anchor and the quote.

## 13. The verdict rule, code's ticks and the house inputs
**Scores.** Count the ✓ per dimension. A dimension **passes** at Fundamentals **≥ 5 of 9**, Expectations **≥ 2 of 4**,
Valuation **≥ 2 of 4**. Only ✓ counts. These counts are **house mechanics, not the book's numbers** (decided, R-311).

**The verdict rule** (code computes it, top to bottom; a different call needs a reason of ≥ 12 words, shown beside the
rule's verdict on the tab and in the note):
| Verdict | When |
|---|---|
| Alpha short | FEV confluence (all three pass), a catalyst within the next two prints, R/R ≥ 1.4x |
| Filler short | wedge > 0 (IRR below the wedge line), valuation passes, at least one fundamentals ✓; but Watchlist when the neighborhood is `confirmed` and there is no dated catalyst (R-056) |
| Watchlist | two of the three dimensions pass |
| No short | otherwise |

The 1.4x line is **a house line, not the book's** (the book's 1.4x is a sizing example) (decided, R-326); the tab
shows it as "Alpha-short R/R line (house, not the book's)". Say so if it decides the verdict.

**When code ticks** (`?` when the number can't be computed):
| id | Number (from context.md) | ✓ when |
|---|---|---|
| `decel` | TTM revenue growth minus TTM growth a year earlier | −1.0 point or worse |
| `incr_margin` | incremental operating margin (TTM vs prior TTM) and TTM margin ÷ the 10-year FY peak | incremental < TTM margin, or TTM at ≥ 95% of the peak |
| `capex` | TTM capex ÷ D&A | ≥ 1.5x |
| `leaky` | acquisitions ÷ cash from operations, last 20 quarters | ≥ 25% |
| `fcf` | FCF after SBC ÷ GAAP net income, last 20 quarters (context.md's basis; without MOD's "FCF after SBC" row: FCF ÷ non-GAAP net income, and a warning) | under 75% (R-085) |
| `revisions` | change in the Street EPS mean between the first and last Consensus snapshots of one period | −1% or worse |
| `vs_dcf` | price vs the Valuation tab's DCF base value per share | price above it |
| `vs_peers` | percentile of the P/E gap to the core-peer median (Multiples) | ≥ 70th |
| `vs_history` | percentile of the P/E in its own history (Multiples) | ≥ 70th |
| `vs_algo` | the wedge (wedge line − 3-year EPS CAGR − dividend yield), the NTM P/E and the P/E the 3-year revenue CAGR earns (R-173 band top: ≤ 0% 10x, 0–4% 10→17x, 4–6% 17x, 6–8% 17→30x, 8–10% 30x; none above 10%) | wedge above 0 and the P/E above that line |

Keep code's tick unless the documents show code is misreading the number (growth capex for a new plant, a one-off
acquisition); an override needs a reason of ≥ 12 words. The 75% FCF line is a prior judged against peers and the
company's own history (R-085): override `fcf` when the relative test clearly disagrees, and say so. If context.md warns
that MOD has no "FCF after SBC" row, conversion still has stock compensation added back: tick `fcf` by override when
conversion only clears the line because of that (R-110).

**House inputs** (each a yellow cell the user owns; keep anchor `house` unless a ≥ 12-word reason says why not):
| Input | Default |
|---|---|
| `hurdle` (Market return (wedge line)) | 8% (0.08) |
| `fund` (fund size, $M) | 1,000 |
| `bps` (risk budget per idea) | 50 |
| `short_book` (short book, $M) | 500 |
| `crowded_line` (short % of float) | 10% (0.10) |
| `print_miss` (EPS miss on a bad print) | −5% (−0.05) |
| `print_pe_slip` (P/E turns lost on a bad print) | 1.0 |

The borrow rate is the user's (their prime broker's quote); unknown shows "check with PB" and the drag at 5% and 20%.
