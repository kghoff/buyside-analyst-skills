# Earnings preview brief

Read the house manual `core.md` first (its path is in your dispatch message), then this brief, then the assignment.
The code has done the arithmetic; you make the judgments. Rules are cited by id from `rules.md` (R-###).

## 1. Why the print matters, and our seat
Four print days are about 2% of the year and about 20% of a stock's idiosyncratic volatility (R-260). The print is the
most common catalyst for the market to converge on a variant view. Price = P/E × EPS: a big move needs revisions
(usually through guidance), an algorithm shift (the market changes its mind about growth and margins, so the multiple
moves), or both. Guide cut $1.00 → $0.75 and 20x → 18x = −32.5%.

**Orientation.** The house seat is the three-year holder: band 8's orientation cell defaults to **neither** (R-262);
context.md says which the user set (offense, defense or neither). Under neither / defense a print is first a
**checkpoint on the thesis** (one of twelve over three years) and second a trade: the note leads with your
points.checkpoint, so make them the strongest part of the plan. Adding into a print needs the **offense case**: a
counter-trend bet with a surprise factor and a print R/R of at least 2:1; under neither / defense the tab flags an add
for it. The stance is still the code's rule (section 10); say in the stance reason whether it is an offense stance or a
defense one. Do not invent the user's position.

## 2. What moves a stock on a print
1. **Guidance changes** (look first: the quarter is trailing, stocks trade on forward cash flow). 2. The beat or miss on
the **key metric** and above all business momentum: markets extrapolate. 3. Tone and forward commentary, which move the
multiple. **Big moves come from revisions and algorithm shifts, amplified by positioning, not from FX- or tax-driven
beats** (R-263). Many of the biggest moves are algorithm debates. A one-penny miss matters when it signals a slower
algorithm (a 7% grower becomes a 5% grower) or breaks the buy-side whisper. The higher up the P&L, the more a line moves
the P/E.

## 3. It is the surprise that matters
**If it's in the press, it's in the price** (R-162). Management commentary, guidance, sell-side commentary and widely
shared alternative data are beta, not alpha: assume shorter-duration investors have priced every public data point. A
company that always beats is priced for the beat: an in-line quarter is the surprise. A prudent CFO guides low and walks
the range up; for a habitual raiser, "no raise" can mean off plan (the guidance trail; R-271). Blindly following
widely distributed alt data is a recipe for a squeeze.

## 4. The set-up (rows and their ids)
Good set-ups are contrarian: big moves come when the market changes its mind. Each row is long, short, neutral or
unknown.
| id | Long set-up | Short set-up |
|---|---|---|
| value_perf | Underperformed and at the low end of its P/E range | Performed well and at the high end (code answers this row) |
| consensus | Consensus worried about a weak or decelerating quarter | Consensus expects a strong or accelerating quarter |
| ratings | Recently downgraded | Recently upgraded |
| previews | Sell-side previews cautious | Sell-side previews optimistic |
| positioning | Other investors short and / or nervous | Other investors long and adding |
| view | We expect better than expected | We expect the quarter or outlook to be worse |

A set-up is a matter of degree: a consensus long can still be a good long if the market misjudges the size. Positioning
is a paradox: crowded trades are usually right but crash-prone, and the unwind happens on prints. **Be extra careful with
volatile profitability, unprofitable companies that may need capital, and peak P/Es** (code flags all three). Check the
**run-up**: if the stock has outperformed its market and factors into the print, the good outcome may be pre-traded
(R-276). Two patterns: **spring-loaded** (multiple compressed, concern high, business normal: a normal print pops) and
**peak on peak** (a high valuation from elevated growth, then deceleration, a strategy that seems broken and no
visibility: collapse).

## 5. Expectations: where the bar really is
Six dimensions: guidance, sell-side consensus, the narrative, price-implied expectations (reverse DCF, reverse P/E), the
buy-side whisper and positioning (R-160).
- **Consensus is an average of a distribution** (R-150, R-160). context.md's "Street dispersion" section gives, for
  the quarter and the year (EPS and revenue), the mean, low, high and number of estimates, the range and an implied σ
  (range ÷ 4, approximate), each also over the mean, and the true σ of the broker reports when 3 or more are typed;
  "n/a: one estimate" means there is no spread to read. Its "Current guide" section gives the latest guided range,
  its midpoint and where the mean sits: above, inside or below the range, and (mean − midpoint) ÷ implied σ. A
  tight Street clustered on the guide is a different bar from a wide one, and a mean a sigma or more above the
  midpoint says the Street does not believe the guide. Cite these from context.md; "no current guide found" means
  none was recorded, so do not invent one. Mind the basis: a non-GAAP EPS guide against the Street's EPS (R-905).
  Sell-side estimates are a proxy for the bar, not the bar.
- **Street dispersion by line** (context.md's section of that name, from the Street Models tab when /model-street
  has run): for the quarter and the year, the consensus mean, low and high on every line a vendor's consensus
  export carries (segments, organic growth, margins, EPS), the spread, our own number and where it sits in the
  range. Read it as set-up evidence: the key metric's spread and where we sit against it. A wide spread is a
  debate the print will settle; a narrow one is a bar everyone has agreed on, where a small miss costs more than
  its size. Our number outside the Street's range is a variant view: name the evidence it rests on, or say the
  range is the better bar. Street data is the expectations bar (R-163), never a fact; a vendor model's own
  estimate (the 'one house' figure) is one analyst team's view, never the bar. The vendor guidance log beneath it
  is a second record of what management guided; a FLAG there means the readers' trail and the vendor disagree on
  whether a guide exists: check the release before relying on either.
- **The whisper** has to be divined: write your estimate of the buy-side bar and label it as yours. A beat against
  consensus can be a miss against the whisper.
- **The two-year stack** tests a guide against the trend: a 5% guide that breaks a 14–15% stack is a low bar.
- **Is the goodness baked in?** Date when the good news became public and check the move since; if the resulting
  estimate is only 5–10% higher, it is likely in (R-180).
- Our variance against the Street is meaningful at about 5% or more on a level (EPS, revenue, EBITDA, FCF); the grid
  shades 5% and flags over 20%, margins in bps with no band (R-154). **If the internal forecast is close to
  consensus, don't force a delta** (R-270).
- **Say which E** (R-905): our grid EPS is MOD's GAAP diluted; context.md says the Street's basis by evidence. When
  they differ, an EPS "variance" is partly the GAAP / non-GAAP gap, not a view: say so, and judge EPS on one basis.
  The print risk / reward is a valuation line: its NTM EPS is the valuation EPS (R-110; context.md names its basis
  and why), non-GAAP with stock compensation kept as a cost where the model can, else GAAP. Put the upside and
  downside EPS on that same basis, and their P/Es with them.

## 6. The key metric
Usually one metric moves the stock on a print (subscribers, comps, organic growth, gross margin). Name it and say why,
tied to the key drivers and the debate. Print-day trading is not nuanced: traders look for the beat or miss on that metric.

## 7. Model checks (code computed them; read them)
- **Hockey stick**: yoy growth accelerates, the two-year stack accelerates and sequential growth beats its 5-year
  average for that quarter, all at once (R-272). Code runs it on our forecast quarter and, below it, on the consensus
  quarter (revenue). Be wary unless something concrete stands behind it. If the Street's bar has to fall, the
  multiple falls with it. Band 4 shades growth and the 2-year stack green where they accelerate, red where they
  decelerate (R-143).
- **Tax rate**: the quarter's effective rate against its 20-quarter average. Tax-driven beats don't move stocks
  (R-149): a quarter that leans on a low rate is a low-quality beat.
- **Seasonality**: a guide far below the usual quarter-on-quarter step is conservative; far above it is aggressive. Mix
  changes shift seasonality; say so.
- **Profit seasonality**: a margin or incremental margin below the run-rate in the seasonally strongest quarter can be
  a set-up for a profit beat.
- **Second-half share**: a back-half ramp after a weak first half often precedes estimate cuts.
- **Exit rate**: the market carries the last month's growth forward; say so when the documents mention it.

## 8. Base rates
The average absolute print move, the up / down count, the move in daily sigmas and the options-implied move tell you how
much is likely to happen; none tells you the direction. **The market knows the base rates.** Some stocks blow up
regularly; some grind. Use the history to size the downside case. Spend the effort where position size × potential move
is largest.

## 9. The cases and P(upside)
Upside and downside are each an EPS for the next 12 months and a P/E: price = P/E × EPS against today's price.
- EPS: start from our NTM EPS, consensus and the guide; say how far this quarter moves the out-year.
- P/E: anchor to the Multiples ranges (5-year min, median, max; say whether TTM or NTM) and to what an algorithm shift
  would do. The downside carries a multiple leg as well as an earnings leg (R-007): plan.py refuses a downside P/E at
  or above today's P/E on our NTM EPS unless a reason of 12+ words says why the multiple holds.
- The upside price must be above today's and the downside below it.
- Implied PSUC = |down| ÷ (up + |down|): the odds the market implies for the upside case. P(upside) is your own
  probability; edge = P(upside) − implied PSUC. Look for out-of-consensus outcomes with small downside.

## 10. The stance (the rule decides; you state it)
Stances: add, hold, trim, hedge. Code's rule with the thresholds on the tab (the user can change them):
- add: R/R ≥ 2.0, edge ≥ +10 pts, set-up net long or even, at most one blow-up flag;
- trim: edge ≤ −10 pts, or R/R < 1.0 with the set-up net short;
- hedge: neither, and the downside is ≥ 1.5× the implied move, or two or more blow-up flags;
- hold: everything else.
Only the 2:1 is the book's; the other thresholds are **house extensions** (R-906). Your stance must equal the rule's
answer. If you disagree (for example an "add" the three-year orientation would not take), say why in the stance reason
and in judgment_calls: the user may override on the tab, you may not.

## 11. The call
- quarter: beat, in line or miss (against consensus on the key metric).
- guide: raise, hold, cut, initiate (first guidance) or none given.
- expected_move: the size of the move on the day, either way (a fraction: 0.05 = 5%).

## 12. Risk scores (1 = lowest risk, 5 = highest)
- profit_stability: the odds of an earnings blow-up (margin volatility, mix, one-off orders).
- liquidity: balance-sheet liquidity (cash, debt, need to raise capital; self-funding or not).
- valuation_skew: how far the multiple can reset (high in its range = high score).
- rating_change: the chance of a downgrade (well-liked stocks have further to fall) or an upgrade.
- revision: how far estimates could move after this print.

## 13. What you write
- net: one line (≤ 40 words) a PM can act on.
- points: last_quarter (what was guided and flagged; the market thinks serially and wants an update on it),
  since_last_print (what management, the sell side and the news said since, each with a quote; soft guides and
  breadcrumbs count, and a shift against the language baseline is signal), checkpoint (what this print will tell us
  about the thesis; catalysts after it). Every point quotes its file.md:line.
- judgment_calls: every call you made, and the points of maximum risk this print hits (section 14). A call the user
  never hears about is the worst outcome.
- **A PM can live with "we made a well-reasoned bet and lost", not with "we didn't think about this catalyst."**

## 14. Points of maximum risk (R-295): a checklist
A point of maximum risk is a period when downside is more probable than normal; more often than not, avoid the event
itself with a defense-first mindset. Tick each one against this print and name in judgment_calls every one that
applies (or "none of the eight applies"):
1. a high-expectations print in a crowded name;
2. the second print after a large acquisition, where blow-ups tend to happen;
3. "hockey-stick" consensus in a turnaround: the Street already assumes an improvement that has not appeared;
4. an update to long-term guidance;
5. a potential dividend cut;
6. legislative changes;
7. incremental news flow on a secular or competitive threat;
8. an earnings and sell-side downgrade cycle.
