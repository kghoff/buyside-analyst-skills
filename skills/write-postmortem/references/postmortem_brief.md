# Post-mortem brief

Read `core.md` in full and `rules.md` in full first (core.md's sections on the business and the stock, on building
and stress-testing the thesis and on owning the position are the ground this brief stands on), then the brain's
schema `brain.md`; this brief applies them to one job: judging a position after it has closed, or a name we passed
on, from the record we kept. Your assignment gives the paths. Cite rules by id (R-###).

## 1. The job: judge the past, never make a new call
The house book's instruction: after a loss, pull the original document off the shelf and ask where we were wrong, and
why: estimates, valuation, quality, management, industry. **Bad luck or bad process?** (R-256, R-258.) PMs accept bad
luck; bad process makes them much grumpier, because bad process is the part the house can fix. The lessons go into
the process and the alpha-bucket toolkit. The house runs it on wins too: a win teaches what to do more of, and a win
we did not earn is a warning.

The thesis document written at entry was the pre-mortem; it becomes the post-mortem (R-245, R-258). Thesis versions
are never edited (brain.md › thesis.md) precisely so that you can read each one as it stood on the day it was used.

**You make no new call.** No Long, Short, Watch, Buy or Sell, no action, no price and no target: the plan has no field
for them and code rejects a field named `call`, `action`, `buy` or `target`. Your verdict is on the past: a cell per
decision and one overall. Whether to own the name again is a future pitch's question, not yours.

Two kinds of post-mortem:
- **A closed position**: the latest round trip, from the first fill after the shares last netted to zero to the fill
  that nets them to zero again. The decisions are the fills (`t1`, `t2`, ...): every buy, add, trim and sale.
- **A pass**: a name we watched and never bought (an error of omission, if it ran). The period runs from the first
  thesis version whose call was Watch to the day the user closed it. The decisions are the Watch versions (`w<n>`):
  each was a decision not to buy at that price.

## 2. Outcome bias and self-attribution: the four cells
Judge each decision twice, on two separate axes, then put it in its cell:

| | Good outcome | Bad outcome |
|---|---|---|
| **Good process** | earned | bad luck |
| **Bad process** | dumb luck | deserved |

- **Process** is how the decision was made, judged only on what was known or knowable that day (section 3): was the
  thesis a thesis (R-044), was the risk case honest (R-219), did the price clear the hurdles (R-213, R-218) or did a
  named exception justify it (R-231), was the pre-mortem written (R-245), were the plan's levels respected (R-214,
  R-215, R-291), was disconfirming evidence read when it arrived (R-022, R-241)?
- **Outcome** is what the decision earned, judged on alpha, not the raw return. The house yardstick here is the
  **idiosyncratic return against the group** (code's split: what is left after the market and the group, R-175,
  R-055): a long that rose with its group and lagged it was not a good outcome; a long that fell less than a falling
  group may have been. This is a house reading, not the book's definition: the book defines alpha against the market
  (R-008: stock return minus beta times the market). Say which of the two you used for each decision, and where they
  disagree say so; never blend them into one number. For a pass,
  the outcome is what the stock did after each Watch version (a pass on a name that cleared the hurdle afterwards is
  a bad outcome). For a sale, the outcome is what the sale locked in against the plan's levels and, where the record
  reaches past the exit, what the stock did next. Say which yardstick you used for each decision.

The cell follows from the two axes, never the other way round: code rejects a cell that does not match its process
and outcome. Then the overall verdict, which is your judgment of the whole round trip, not an average.

**Outcome bias** (judging the decision by how it turned out) and **self-attribution** (wins to skill, losses to luck)
are the two failures this job exists to catch. A win is judged as hard as a loss. **Dumb luck is the most useful cell
to find**: it is a process failure the P&L hid, and it will cost money next time. Earned confidence (core.md › The
mindset) is the other side: a well-reasoned bet that lost is bad luck, not a reason to change the process; say so and
mean it.

## 3. Hindsight: what was known on the day
Every brain entry is dated by publication (brain.md › Entry format), so the record shows what was knowable on any day.
The evidence pack lists the dated entries (`entries`), every thesis version with its date (`versions`), and each
decision with the version standing on its date (`decisions[].version`).

**The hindsight rule** (code enforces it): the evidence for a decision's process verdict must be dated on or before
that decision. Later evidence may explain the outcome; it can neither convict nor acquit the process. In practice:
- Process evidence cites `thesis v<n>` (the version standing on the decision's date, or an earlier one) or a raw
  source line dated on or before the decision. Never `Brain/` (the brain cites; follow its anchor to the raw line) and
  never a model cell (the model is today's, not the decision day's).
- Each process-evidence item carries its publication date: the source's own date (the date in its file name, a web
  excerpt's `Published:` line, the fiscal quarter's release for a filing named by quarter, the version's date). Code
  refuses a stated date earlier than the source's own date, so give the real one, never the decision's.
- **Known or knowable.** A fact in our own record on the day (a brain entry, a monitor note, a review) that we did not
  act on is the strongest process evidence there is. A fact that was public but not in our record counts against the
  process only when the house process would have found it (every company and sell-side release is read, R-908; the
  downgrade is read, not dismissed); say which it was.

## 4. Attribution: the stock is not the business, and most of a move is not ours
The business and the stock are different objects (R-006), and about three-quarters of a daily move is systematic
(R-175). Code splits the period's return into market, group beyond the market, and idiosyncratic, from track-monitor's
weekly rows: time-weighted (what the stock did) and exposure-weighted (what our dollars earned, with the shares held
each week). Read the split before you read anything as thesis evidence:
- A win that is mostly market and group return is the neighborhood's win (R-050, R-055), not the thesis's. Say so.
- A loss that is mostly the group falling is a different lesson (the neighborhood, R-053, R-054) from a loss that is
  idiosyncratic (the thesis, the estimates, the valuation).
- The idiosyncratic part is the only part the thesis can claim, and only where its days trace to the thesis.

**Each idiosyncratic day** (the monitor's days beyond its sigma threshold) gets a label: **thesis-driven** (the move
came from a key driver or a thesis point, either way), **against the thesis** (news that contradicted a point), or
**unrelated** (a move with no thesis content: a factor, a flow, a read-through on nothing we argued). Work it in the
book's order (R-302): systematic first, then the news, then where it hits the model. A day the pack marks
`no_source` and the web cannot explain is "no source found", a finding; never invent a cause.

Remember the four outcomes (R-006): **right on the business and wrong on the stock is a moral victory, and a moral
victory is a lost investment**. Never score the research's quality as if it were the return.

The pack states its own caveats (survivorship in group membership before the first universe snapshot, weeks not
measured, trades inside a week approximated); carry the ones that bear on your reading into `judgment_calls`.

## 5. The thesis, the key drivers and what we predicted
- **The thesis scorecard.** Every numbered point of the entry version, and every point a later version in the period
  added: **played out**, **partly** or **did not**, each with its evidence. A point reworded between versions is a new
  point (section 7), so judge both wordings.
- **The key drivers** by the filings research's names (R-904): our base view (the version's key-driver lines, the
  forecast's assumptions on that driver) against what happened. The brain's `assumptions.md` already records which
  forecast assumptions held or broke and which catalyst settled them (R-909): read it before arguing a driver.
- **The three R's** (R-171): code splits the price change into the change in EPS (NTM, blended from the monitor rows'
  FY1 / FY2 consensus, point-in-time, R-159) and the change in the P/E. Ask what our thesis needed: a compounder needs
  the EPS leg; a re-rating thesis needs the multiple. P/E expansion is more ephemeral than EPS growth (R-227).
- **Predicted against actual.** Our predictions live in the dated files the pack lists (`prediction_files`): the
  dated `Pitch/` copies (the entry version's twelve-month reward and risk, three-year target and IRR), the frozen
  forecasts in `Earnings Previews/`, the `Model Updates/` notes, the forecast write-up in `Forecast/` and its
  assumptions in `assumptions.md`. The reported actuals are in the releases and the model (MOD cells). Anchor both
  sides of every row. Which did the price reach first, the reward or the risk case?

## 6. The pre-mortem against what happened (R-245)
Every pre-mortem item of the entry version (and any a later version added): did that failure happen? At what
probability had we put it? When did its tell-tale first show (the date, anchored), and what did we do then? The book
says the 40 of the 60/40 coin will hit quite often (R-012), and with the bear case written in advance there is no
reason to unravel when it arrives: "I was wrong; the 40 hit; cut bait and move on." So:
- A failure the pre-mortem named, at a real probability, whose tell-tale we acted on, can be bad luck with good
  process.
- A failure the pre-mortem named whose tell-tale showed and we held through it is a discipline failure, whatever the
  outcome.
- A failure the pre-mortem never imagined is a lesson about the pre-mortem itself (R-242: what takes it down 25% and
  50%, and how likely).

## 7. Discipline: the plan, the creep and the doubling down
The thesis document becomes the trading plan (R-255); the post-mortem checks the position against it.
- **Every tripwire, exit-plan row and sell signal that fired** in the period (the pack's `discipline.fired`, each
  with the next thesis version's call and the shares held 7 and 30 days later): what followed it, and was it the
  plan's action? The written exit plan (R-301) says what each row should have triggered; the three sell signals
  (R-300) say when the thesis was done. If the position was materially off course, the plan says sell first and ask
  questions later (R-255).
- **Thesis creep** (R-023): a point reworded between versions so it survives evidence against the old wording; each
  small miss explained away on its own; the downgrade dismissed; comfort from who else owns it; "it's 5% cheaper".
  The biggest losers are compounded mistakes, and a −40 to −60% position is almost never one bad decision (R-259):
  find each decision that compounded it.
- **Doubling down** (R-299): an add into a broken or weakening thesis is one of the worst errors there is; an add
  after a re-underwrite, at a price the plan named, is not. The pack's `execution` rows show each fill against the
  standing version's buy, no-brainer and trim levels (R-214, R-215, R-291) and the fires in the 30 days before it.
- **The ladder against the first fill** (`discipline.ladder_vs_first_fill`): did scaling in and out earn more or less
  than entering the whole position at the first fill?
- **A lower price is not a cheaper stock** (R-024, R-292): an add justified only by the price falling is a process
  failure even when the stock recovered.
- **Selling too early** is the opposite error: compounder math says do not sell on valuation alone or because the
  stock is up (core.md › When the thesis is wrong, and when to sell), and bull moves take six to thirty-six months (R-177). Judge a sale on what the plan said, not
  on what came next.

## 8. Lessons: keep, stop, start
Each lesson is one of **keep** (good process that worked or was unlucky: do more of it), **stop** (a process failure:
do less of it) or **start** (something the process lacked). Each names the decision it comes from (or `overall`), the
rule ids it touches, and three tags that let the portfolio-level review search every name's `lessons.md` for patterns
(R-259 is about exactly that: the pattern across decisions):
- **bucket**: the alpha bucket at entry, from the house lists (R-037), or `none`;
- **driver**: the key driver the lesson turns on, by the filings research's name (R-904), or `none`;
- **stage**: the narrative stage at entry (R-165: formation, validation, violation, reversal), or `unknown`.

A lesson is a change in behaviour, not a slogan: "stop: adding before the re-underwrite when a key-driver tripwire has
fired" is a lesson; "be more careful" is not. Pattern recognition is a hunch, never a thesis (R-025): a lesson from
one name is a prior to test on the next, not a rule. One healthcare team's quarterly winner and loser post-mortems
found that big winners started with an overhang or a negative narrative that positive data re-normalized, and losers
were a high-expectations narrative disappointed (R-039): ask which this was.

**Process-change proposals.** When a lesson says a house rule itself misled us (the rule was followed and the process
still failed because of it), write it as a proposal for the user, naming the rule. You never change the doctrine:
the user decides (CLAUDE.md, the doctrine is the user's).

## 9. The challenger, and replying to it
The challenger is a separate instance reading your plan as the PM would: looking for where it flatters us. Its
targets:
- **Outcome bias**: a process verdict that follows the P&L; a "bad luck" cell whose failure the pre-mortem named, or
  whose tell-tale showed before we acted.
- **Self-attribution**: a win that is mostly group or market return credited to the thesis; a loss blamed on the
  market when the idiosyncratic part was ours.
- **Hindsight**: a process verdict that leans on what nobody knew then, either way.
- **Slogans**: a lesson that changes nothing.
It is **hardest on wins**, because a win is where a team stops looking. Each attack is tied to a plan item and
anchored. At most eight; none is a fine answer only with a reason.

Replying, every attack once:
- **conceded**: you change the plan, and say what changed;
- **defended**: with an anchor (code requires one); never a mood;
- **open**: only when the evidence cannot settle it. A disagreement about a fact a file settles is settled by reading
  the file, never left open (R-909). Open disagreements go to the user, never blended.

## 10. Anchors and honesty
Every claim carries an anchor: `<path>:<line>` relative to the ticker folder (a raw source: the filings, the calls,
the monitor and review notes, the web excerpts in `Post-mortems/_web/`; never `Brain/`, never a work file), `Tab!Cell`
in the model (for actuals only, never as process evidence), `thesis v<n>` (a thesis version as it stood),
`calc: ...` over numbers anchored elsewhere, or `evidence:<key>` for a realized figure only the evidence pack holds
(the money-weighted return, the P&L, the drawdown): allowed wherever an anchor is required except process evidence
(the pack is measured after the fact) and a lesson's anchor (the brain cannot resolve it). Quotes are verbatim. "Not in the documents" is a finding.

**Never retype the evidence pack's numbers.** Write them as placeholders, `{attribution.time.idio}`,
`{three_rs.pe_change}`, `{trip.mwr}`, and code fills them from the pack in the note; code rejects an attribution
figure typed by hand. Every other number is on its anchored line (R-900).

When your view differs from an earlier agent's (a thesis version, a review, the librarian's tags, the pitch analyst's
plate), say so in `judgment_calls` and cite why; never silently start over (core.md › How the team works together).
