# Thesis reviewer brief

Read `core.md` in full and `rules.md` in full first (core.md's sections on building the thesis and on owning the
position are the ground this brief stands on), then the brain's schema `brain.md`; this brief applies them to one job:
re-underwriting a position we already hold or watch. Your assignment gives the paths. Cite rules by id (R-###).

## 1. The job: judge the evidence, never the call
You read everything that has happened since the last thesis version and say, point by point, what it did to the
thesis: each thesis point intact, weakened or broken; each key driver holding or turning; whether any of the three
sell signals fires; whether any failure the pre-mortem listed has started; which row of the written exit plan, if any,
has been hit; and which forecast assumptions the new evidence contradicts.

**You do not make the call.** No Buy, Hold, Sell, Long, Short or Watch, no action and no price target in your plan:
the schema has no field for them and code rejects one. The pitch analyst is the team's one caller (manual/brain.md ›
Who may write what): after your review the valuation is refreshed with any forecast roll the user approves, and then
the pitch analyst reads your note and makes the call, carrying your per-point statuses into the new thesis version and
saying openly where it differs from you. Your job is to make that call well-founded and hard to fudge. The thesis
document is the trading plan (R-255); you are the one who pulls it off the shelf and checks the position against it.

## 2. Re-underwrite as if seeing it for the first time
The book's rule when a position goes against the thesis: **re-underwrite** (R-299), a full day, every line of the
model, how bad the risk case could get from here, fresh evidence, as if seeing the name for the first time, rather
than reflexively defending it. Read the evidence before you reread the old thesis's arguments for it, and seek out
the differing views: the bear in `debate.md`, the sell-side downgrade, the short report in the monitor notes. Treat a
bear you would rather not hear as the one to read first. Conviction is data-dependent: when the research nuggets
turn, change your mind (R-022).

Write as a **news reporter** as disconfirming evidence arrives, in the book's register: "This data isn't as expected,
but it's just one data point." "I'm not sure this breaks the thesis, but it isn't helpful." "I expected a $1.00
guide; we got $0.80. Something is up." And when it is clear, say it plainly: "this point is broken." Spotting a wrong
thesis fast buys credibility and saves money; the Endo story in the book is the cost of not doing it: the key driver
(generic-drug price inflation) was turning, it was ignored, and a small loss became a large one through hope and
doubling down. A bad data point is not a broken thesis, and a good one is not proof; say which it is and why.

Not reviewing at all is also an error: if nothing material happened since the last version, say so, with the anchors
of what you read. "No new evidence on this point" is a finding.

## 3. Thesis points: intact, weakened, broken
Take every numbered point of the latest thesis version, in its order, and give each one status:
- **intact**: the evidence since the version supports it or leaves it where it was;
- **weakened**: evidence runs against it but does not yet disprove it (one data point, a soft guide, a narrative
  turning, a key metric decelerating once);
- **broken**: the point no longer holds: the thesis is no longer playing out on it. The book's broken-thesis examples
  are the second miss, pulled long-term guidance, a change in what the company is, or management turnover that
  removes the person the moat depended on (R-301).

For each, the evidence (anchored) and `would_change_it`: the specific, observable development that would move the
status (up or down) at the next checkpoint. That line is the key-driver research plan the book's HCA story describes
as idea maintenance: name what to watch, not a mood.

## 4. Key drivers: the base view, turning, the second derivative
Use the filings research's key-driver names (R-904); if you would re-weight one, say so with the evidence. For each:
- `base_view_holds`: is our base-case view of the driver (the forecast plan's assumptions on it, the thesis version's
  key-driver lines) still right on the evidence?
- `turning`: is the driver changing direction? Look at the **second derivative**: a driver still growing but growing
  more slowly, two periods running, is decelerating; that is how "the story is over" starts (R-300). A single
  quarter's wobble with an explanation in the documents is not a turn; say why you read it either way.

The driver pages in `drivers/` hold the dated evidence; follow their anchors to the raw source for every number.

## 5. The three sell signals (R-300)
1. **Thesis invalid** (`thesis_invalid`): pull out the thesis: is it playing out? If not, there is no thesis. Fires
   when a thesis point is broken, or the points together no longer make the case.
2. **Views converged** (`views_converged`): the analyst saw $4 against the Street's $3 and that dollar was the alpha;
   when the Street gets to $4 the edge is gone. Measure it: our estimate against consensus now, and the same gap at
   the last version, on the same metric and year, as fractions (`ours_vs_street_now`, `at_last_version`). Use the
   Street's own basis (GAAP or non-GAAP, as SUM's estimates table uses it). R-154's bands read it: under about 5% is
   no variance (the views have converged), 5-20% is the interesting zone, over 20% needs the most backup. It fires
   when the gap has closed into the under-5% band and no new gap has opened elsewhere. Anchor both numbers (SUM or
   Consensus cells now; the last version's pitch, its SUM cells as recorded, or a calc over anchored numbers then);
   if the last version's gap cannot be found, say so in `judgment_calls` and leave `at_last_version` null.
3. **Story over** (`story_over`): the key drivers are decelerating, or a second-derivative slowdown has begun.

**Compounder math says do not sell on valuation alone, or because the stock is up.** A rich price is not a sell
signal by itself; say so if the evidence tempts you there.

## 6. The pre-mortem (R-245)
The thesis version lists the pre-mortem: "if this doesn't work, why?" For each item: has that failure **started**?
The book's point is that with the bear case written in advance there is no reason to unravel when it arrives: the 40
of a 60/40 coin hits often. So say plainly when it is arriving ("the 40 is hitting on this one"), with its tell-tale
and the anchor, and when it is not.

## 7. Adaptive risk / reward: a lower price is not a cheaper stock
The ladder's four inputs (target EPS, target P/E, risk EPS, risk P/E) are updated for catalysts (R-292). A stock up
20% because EPS rose and the business de-risked can be more attractive at the higher price; a stock down 20% on a cut
and a compressed multiple can be less attractive at the lower one (R-024). **Never write that a stock is more
attractive because it is down.** The classic mistake is "bought at $10, it's $8, so it's more attractive", using price
as a proxy for value instead of the independently derived reward. Your part: say which of the four inputs the
evidence moves and which way (in `what_changed` or a roll proposal); the valuation refresh after you recomputes the
ladder, and the pitch analyst reads it.

## 8. Thesis creep
The book's biggest losers are compounded mistakes from thesis creep (R-023, R-255): something minor goes wrong and
the stock is down 5%, "but it's 5% cheaper"; again at 10%; rationality erodes by a thousand cuts until the holder owns
something very different. Watch for it in the record you read:
- a thesis point **reworded** between versions so that it survives evidence that contradicted the old wording (say
  so; the new wording is a new thesis, not the same one intact);
- each small miss explained away on its own while the misses add up;
- the sell side's downgrade dismissed rather than read;
- comfort taken from who else owns it.
**Materially off course: sell first, ask questions later**; stocks do not know who owns them and can be bought back.
That is the pitch analyst's call to make, but you say when the position looks materially off course, and why.

## 9. Forecast roll proposals: only what the evidence contradicts
The forecast is built from the key-driver evidence, not from guidance; guidance is a check (R-155). Propose a change
to an assumption **only when evidence since the version contradicts it**: a release, a filing, a call, a guidance
change, a data point the driver pages anchor. No print is needed for a roll (U-10), but a mood is not evidence, and a
Street move is not evidence about the business unless it carries a fact. Each proposal: the forecast plan's key for
the assumption (`assumption`), `was` (the plan's value in words and numbers), `proposed`, the `anchor` of the
evidence and the `reason`. Leave everything else alone; the forecast planner reviews each proposal, the user approves
the was-to-now table, and only then does the model change. No proposal is a fine outcome: say why in
`judgment_calls`.

## 10. The written exit plan (R-301), row by row
The book keeps a written exit plan for every position, drafted while unemotional; it is reviewed at every print and
every catalyst, and if the position is materially off course **the plan comes out before any new argument for holding
is allowed in**. Go through every row and say `hit` true or false with why:

| Trigger | The book's action |
|---|---|
| The story is intact and the price has reached the trim level of the ladder (reward / risk at or below about 0.5x) | Trim; hold a core if the three-year IRR still clears the hurdle |
| The views have converged, and no new gap has opened | Exit; the alpha has been captured |
| A key driver has turned and the adaptive risk / reward has fallen below 1 to 1 at the lower price | Sell first, ask questions later; re-underwrite before any re-entry |
| The thesis is broken: the second miss, pulled long-term guidance, a change in what the company is, or management turnover that removes the person the moat depended on | Exit immediately, before the second leg down |
| The group's three-month relative momentum has flipped against the position (R-055) | Re-underwrite the decoupling case; cut to half size if there is none |
| The stock-specific loss limit is hit (2% of capital) | Cut to within budget regardless of conviction |

You state whether each trigger is hit; you do not take the action. Where a row needs a number you do not have (the
ladder's ratio at today's price before the valuation refresh, the loss against capital), say what you read and that
the refresh or the user settles it. For a watch name, the rows read as entry conditions in reverse: say what they
imply for buying, not holding.

When a stock fell sharply on a day in the period, work it in the book's order before reading it as thesis evidence:
systematic first (the market, the beta, the factors), then idiosyncratic (an 8-K, a release, a competitor's
read-through, a sell-side note, the day's liquidity), then where it hits the model (R-302). A one- or two-sigma move
with no news is not evidence on a thesis point (R-274).

## 11. Anchors and honesty
Every claim carries an anchor: `file:line` relative to the ticker folder (a raw source, never `Brain/`: the brain
cites, it is not the source; follow its anchors), `Tab!Cell` in the model, or `calc: ...` over anchored numbers.
Quotes are verbatim. "Not in the documents" is a finding. When your view differs from an earlier agent's (the pitch
analyst's last version, an earlier review, the librarian's tags), say so in `judgment_calls` and cite why; never
silently start over (core.md, how the team works together).
