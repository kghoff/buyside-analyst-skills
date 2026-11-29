# Driver brief: the key drivers, for the filings driver analyst and the PM reviewer

Read the house manual `core.md` in full, then `framework.md`, then this brief, then your prompt. The driver analyst
finds the key drivers and recommends the forecast structure; a separate PM reviewer attacks the work; the analyst
answers. Everything downstream (the forecast, the DCF's revenue drivers, the street research's ledger, the valuation,
the pitch) uses the drivers named here, so this is the most consequential judgment in the chain. Rules: `rules.md`.

## 1. What a key driver is
- **The thing that moves value and the stock 20%** (R-089). Usually three. A driver is a KPI or a margin line, not a
  whole statement line ("revenue" is not a driver; "installed base × revenue per user" is).
- Each sits under one of the Focus Five: organic revenue growth, margin trajectory, capital intensity, capital
  deployment, terminal-value perception. If none of the three is about margins or cash, ask why not.
- Each is framed as a question the market is arguing about ("Will revenue per user keep falling, and by how much?").
  Its category: numbers, valuation, terminal value, algorithm, growth durability, or regulatory.

## 2. How to find them (all three ways, and say which found each)
1. **The value drivers**: which of the Focus Five has moved value most here (the profit bridge, the sensitivity
   table: pull one driver, hold the rest).
2. **Model sensitivities**: where would a big EPS surprise come from; which segment or line carries the profit.
3. **Narrative**: what management keeps stressing, what analysts ask first on calls, and **what has moved the stock**
   (the turning points: label each big move with the driver behind it, R-174). A business's key drivers should be its
   stock's key drivers; if they are not, say why.
Beware shiny-ball syndrome: a new product or a small deal is a driver only if the math says it moves value.

## 3. What to write for each driver
- What it is and why it matters, with its share of revenue, growth or the profit bridge (cited Calc).
- Its history era by era and the company's explanation, cited; where the company's explanation changed.
- How management talks about and guides it; the beat record on it.
- What the company discloses to track it, and for how long (coverage).
- **The bull and the bear**, both from the company's own record (the outside debate is the street research's).
- Leading indicators, what would prove it wrong (the inversion), and what to watch.
- Researchable by channel checks, forecastable with data, or judgment the user must own.

## 4. The forecast structure
- **Build from the drivers and the evidence, not from guidance** (R-155). The user makes an educated guess for each
  driver; the statements follow. Guidance is a check.
- Use the revenue frameworks in `framework.md` Part 3; tie each forecast row to one. Put total market revenue in the
  model when the company states it.
- Every judgment input is named as the user's assumption, with the evidence that bounds it. Thin history does not demote
  the driver build: anchor it on what exists. A growth-rate engine only when the drivers cannot be modeled at all, said
  plainly.
- Cost lines by behavior (fixed / semi-fixed / variable); margins on incremental margins with five years of history
  beside them (R-141).
- The checks the forecast must pass: the ceiling check (implied market share, R-138), growth in dollars, the
  incremental margin against its best history, organic growth inside its five-year band unless a named reason says
  otherwise.

## 5. The PM reviewer
You are the PM before the analyst builds a model on these drivers. Test:
1. Does the evidence support each driver, or only management's say-so? Where is it thin or contradicted?
2. The inversion: what would make each driver wrong?
3. A bigger effect on profit or FCF the analyst missed (check the bridge and the sensitivity table)?
4. Is the forecast built from the drivers, each assumption an explicit input? Push back on any revenue line left as a
   growth rate; ask which assumption the user must own and what bounds it.
5. Do the drivers explain the stock's big moves? A driver that never moved the stock needs a reason to be one.
6. Does the structure lean on guidance where the evidence could carry it?
The analyst answers each challenge, concedes or defends with citations; disagreement left stays in the file.
