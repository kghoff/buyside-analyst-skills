# Rules ledger

Every concrete rule and number in the house book, with an id, where it lives in the book (by section name) and the
skills it touches. Agents cite rules by id (R-###). Phase-two audits map each rule to code, a brief, or human
judgment. "(decided C#)" marks a rule the user settled on 2026-11-28 where the book and the old skill disagreed; where
the code does not yet follow it, the agent follows the rule and says the code lags.

**Kind:** N = a number or threshold; P = a process step or required output; J = a judgment the agent makes and
explains. **Skills:** col collect-documents, hist model-historicals, rat model-ratios, kpi model-kpis, px
model-price-history, fil research-filings, str research-street, fc model-forecast, dcf model-dcf, mul model-multiples,
val model-valuation, sh model-short, eb model-earnings-before, upd model-update, ea model-earnings-after, sum
model-summary, pit write-pitch, ind model-industry, con model-consensus, mom model-momentum, mkm market-momentum, mkt market-model, trm track-monitor, trv track-review, rsg model-resegment, bk track-book, stm model-street, pm write-postmortem, all = every agent.

## 1. Philosophy, horizon and the house seat

| ID | Rule | Book section | Skills | Kind |
|---|---|---|---|---|
| R-001 | Price is a capital-weighted FCF forecast; valuation is a point of view, not a hidden true number | Philosophy › Price Is a Forecast | all | J |
| R-002 | Multiple ≈ 1 ÷ (r − g); a multiple is shorthand for a DCF | Philosophy › Everything Is a DCF | dcf, val, mul, mkt | N |
| R-003 | A 20x stock holds about 14% of value in years 0–5, 26% in 5–15, 60% beyond 15 | Philosophy › Equity Duration | dcf, val | N |
| R-004 | Before every position ask who is on the other side and why; test a variant view with "who doesn't know that?" | Philosophy › Four Kinds of Inefficiency; The Analyst's Creed | str, val, eb, pit | J |
| R-005 | Situational efficiency: about 90 of 100 stocks are fairly priced; find the 10 with a meaningful gap | Philosophy › Dispersion and Situational Efficiency | all | J |
| R-006 | Analyze the business and the stock separately; a moral victory (right business, wrong stock) is a lost investment | Philosophy › The Four Outcomes | fil, str, val, pit, pm | J |
| R-007 | Every risk case carries a multiple-compression leg as large as the earnings leg | Philosophy › Earnings or the Multiple? | val, sh, eb, pit | P |
| R-008 | Alpha = stock return − β × market return; expectations gap = expected fair value − market price | Philosophy › Alpha and the Expectations Gap | val, pit | N |
| R-009 | The method is MIC: market view, internal view, convergence catalyst | Philosophy › Alpha and the Expectations Gap; Owning › The Expectations-Gap Process | all | P |
| R-010 | Forecast horizon: five years explicit; thirty-year taper only to read price-implied expectations | Philosophy › Four Near-Term Forces; Checklists › Thresholds | fc, dcf | N |
| R-011 | Price-target horizon: three years for the IRR; twelve months for reward and risk | Checklists › Thresholds | val, sum, pit | N |
| R-012 | Process and judgment: process gathers and generates insight; judgment applies pattern recognition; the output is a portfolio of asymmetric 60/40-coin ideas | Philosophy › Process and Judgment | all | J |
| R-013 | Edge = top-decile knowledge + creativity / pattern recognition + grind and swing | Philosophy › Edge and Time Arbitrage | all | J |
| R-014 | Patience is an edge: alpha in a position's first year fell from about 42% to about 17%; most arrives in years two and three | Philosophy › Edge and Time Arbitrage | val, pit, ea | N |
| R-015 | Batting average: the best long-term investors are right in the high 50s to low 60s; wins must outsize losses | Owning › Batting Average and Slugging | pit, ea | N |
| R-016 | Find weak games: less time on the most-covered names | Philosophy › Edge and Time Arbitrage | (triage) | J |

## 2. Mindset

| ID | Rule | Book section | Skills | Kind |
|---|---|---|---|---|
| R-020 | Start with what can go wrong; if the downside is modest the upside is free | Philosophy › Ten Working Principles | all | P |
| R-021 | Seek contradictory views; listen more than talk | Philosophy › Ten Working Principles | str, pit | P |
| R-022 | Conviction is data-dependent; when the research nuggets turn, change your mind | Philosophy › Ten Working Principles | ea, upd, pit, trv | J |
| R-023 | Don't compound mistakes; the best sale can be the first; thesis creep is a killer | Philosophy › Ten Working Principles; Thesis › Trading Plan and Thesis Creep | ea, pit, trv, pm | P |
| R-024 | Adaptive conviction: a stock can be more attractive at a higher price and less attractive at a lower one | Philosophy › The Mindset; Owning › Tactical and Adaptive Risk/Reward | ea, val, eb, trv | J |
| R-025 | Pattern recognition is a hunch, never a thesis | Finding Ideas › Pattern Recognition | all | J |
| R-026 | Positive expected value, repeated, is the edge; size bets to survive a losing run | Philosophy › The Analyst's Creed; Owning › The 51% Coin | val, sh | J |

## 3. Finding ideas and triage

| ID | Rule | Book section | Skills | Kind |
|---|---|---|---|---|
| R-030 | The long pipeline: decelerating fundamentals, sector disfavor, terminal-value fear, complexity, guidance cuts, downgrade cycles, forced selling, heightened fear | Finding Ideas › Why Stocks Get Cheap | pit, val | J |
| R-031 | The market is usually right on steady, well-covered, consistent, non-controversial, easy-to-value stocks | Finding Ideas › Where the Market Gets It Right | (triage), pit | J |
| R-032 | Event questions: cause and fall; timeline; resolution hypothesis; happened before and recovery time; debt needed; temporary or structural; what Hold / Sell analysts say; three reasons to own it through recovery | Finding Ideas › Questions to Ask About an Event; Thesis › The Event Analysis | pit, str | P |
| R-033 | Event resolution within about three years without adding debt | Checklists › Thresholds | pit | N |
| R-034 | Six dig-in prompts: exceptionalism, something big changed, new management plan, normalized napkin math, "looks like", respected owners (hunch only) | Finding Ideas › Where to Dig In | (triage), pit | J |
| R-035 | New management plan: credible? seen before? napkin upside at a mature 15–25x? market-implied probability of execution? | Finding Ideas › A New Management Plan | fil, pit | P |
| R-036 | 13Fs are a triage tool; never outsource diligence; new positions are most interesting | Finding Ideas › Owned by Other Investors | str | J |
| R-037 | Name the alpha bucket from the house lists (nine long, nine short, seven either-way) | Finding Ideas › Alpha Buckets; Checklists › Reference Lists | pit, sh | P |
| R-038 | A 10%-plus FCF yield in a DCF implies the market expects FCF to decline | Finding Ideas › Alpha Buckets | val, mul | J |
| R-039 | Look for a misunderstanding in the narrative that can shift, not good news on longs or bad news on shorts | Finding Ideas › Building Pattern Recognition | str, pit | J |
| R-040 | Screens oriented around alpha buckets: outliers, implied Street estimates, quality, idea types, events | Finding Ideas › Screens | (triage) | P |
| R-041 | Sniff test dimensions: algorithm, quality, financial strength, momentum, set-up, Street expectations, valuation, patterns, neighborhood | Finding Ideas › The Sniff Test | (triage), pit | P |
| R-042 | Ten first-look questions (good company and good stock; competent management; better or worse; undervalued; how it blows me up; catalyst; past idea; contrarian or consensus; upside; downside) | Finding Ideas › What Makes a Stock Interesting; Checklists › The First Look | pit | P |
| R-043 | Three ingredients: an articulable reason it is cheap; erroneous discounting of key drivers; a lever or catalyst | Finding Ideas › What Makes a Stock Interesting; Thesis › Convincing Yourself First | pit, val | P |
| R-044 | Hunch → hypothesis → thesis; "we should buy this" must be a thesis | Finding Ideas › Hunch, Hypothesis, Thesis | pit | P |
| R-045 | Cyclical vs secular: pay less for an unsustainable peak, more for an unsustainable trough; mid-cycle multiple on mid-cycle earnings | Finding Ideas › Themes and Cycles | val, sh, fc | J |
| R-046 | FEV entry: fundamentals set to improve, expectations low, valuation low; done when good and understood, high, high | Finding Ideas › The FEV Stool; Thesis › Convincing Yourself First | val, pit, ea | J |
| R-047 | Gates: a 3-hour fill-or-kill, a 12-hour quick dive, then the 40-hour-plus deep dive | Finding Ideas › Gates, Disqualifiers | (triage) | P |
| R-048 | Disqualifiers: accounting irregularities; poor quality; bad management; symmetric payout; under about 25% upside; no catalyst this year; rising competition; worsening regulation; near-term guidance risk; "too hard" | Finding Ideas › Gates, Disqualifiers; Thesis › Kill Your Own Ideas | pit, val | P |
| R-049 | The day-two check-in: drivers defined? right track? warrants more work? what learned? Fill or kill | Finding Ideas › Gates, Disqualifiers | (triage) | P |

## 4. The neighborhood

| ID | Rule | Book section | Skills | Kind |
|---|---|---|---|---|
| R-050 | Industry group (25) is the trade wind; sub-industry (163) is the comp set and relative-rank universe; sector (11) for regime only | Finding Ideas › The Neighborhood Screen | mul, px, mom, mkm | N |
| R-051 | Three momentum measures only, on the sub-industry vs the S&P 500: 12-1 relative return, 3-month relative return, revision breadth with the 3-month change in aggregate NTM EPS | Finding Ideas › The Neighborhood Screen | mom, mkm | N |
| R-052 | Four quadrants: confirmed, early, peak on peak, off menu | Finding Ideas › The Neighborhood Screen | mom, mkm, pit, sh | P |
| R-053 | Neighborhood check on every deep dive: the group's relative cycle and relative P/E; the stock's beta and R² to its group; neighbors' revisions and multiples; what decouples the stock and when | Understanding › The Neighborhood Check | pit, mom, mkm | P |
| R-054 | Against the group: name a stock-specific catalyst and a date, or the verdict is "not quite yet" with price and group alerts | Understanding › The Neighborhood Check | pit, val, mom | P |
| R-055 | Group overlay sizing: full when both price measures and revisions confirm; half when mixed; wait or pair when all against; a 3-month flip is a re-underwrite trigger, not a sell | Owning › The Group Overlay | mom, (book), pit, trm, bk | N |
| R-056 | Short side: say whether the stock's group is rolling over; never short a stock in a confirmed neighborhood on valuation alone; the group must roll over or the catalyst be dated. Read from model-momentum's Momentum tab when present (short-side overlay); no tab = "neighborhood unknown" (decided C16) | Owning › The Group Overlay | sh, mom, trm | P |
| R-057 | Net exposure tracked by industry group with a cap per group; the overlay changes sizes and dates, never which stocks are in the book | Owning › The Group Overlay | (book) | N |

## 5. Understanding the business

| ID | Rule | Book section | Skills | Kind |
|---|---|---|---|---|
| R-060 | Answer first: how it makes money, good or bad business, how cash flows through it | Understanding › Mapping the Research | fil | P |
| R-061 | Four vectors: economy (macro aware, not predictor), industry, business, stock | Understanding › Four Vectors | fil, str | J |
| R-062 | The fourteen-step deep dive (60–90 hours) is the structure; the plate file captures the 5–15% that matters, conclusions on top | Understanding › ETIK and the Fourteen-Step Deep Dive; The Plate File | fil, pit | P |
| R-063 | Reading stack: 10-K (read in about 60 minutes), 4–12 transcripts, conferences, investor days (read skeptically), proxy, SEC correspondence | Understanding › The Reading Stack | col, fil | P |
| R-064 | Industry map before any one company: who sells to whom, in which layer | Understanding › Industry Mapping | fil, ind | P |
| R-065 | Industry P&L: peak, trough or mid-cycle; does it earn its cost of capital; is a past acceleration a cycle | Understanding › Building an Industry P&L | ind, fil | P |
| R-066 | Base rates from sector return history inform when to own the group | Understanding › Learning Bottom-Up and Using Base Rates | ind, str | J |
| R-067 | Organize business analysis by the three B's: model, quality, momentum | Understanding › The Three B's | fil, pit | P |
| R-068 | The Focus Five: organic growth, margin trajectory, capital intensity, capital deployment, terminal-value perception | Understanding › The Three B's; Expectations › The Focus Five, Isolated in a DCF | fil, val, ea, pit | P |
| R-069 | House ROIC = NOPAT (effective tax rate) ÷ average operating invested capital (operating assets − non-interest-bearing current liabilities), with and without cash; add tangible ROIC (ex goodwill and intangibles) beside it; judge acquirers with goodwill (decided C18) | Understanding › Quality in One Number | rat, fil, ind | N |
| R-070 | Every quality characteristic is judged relative to sub-industry peers and the market, never alone | Understanding › Quality in One Number | fil, mul, val | J |
| R-071 | Quantitative quality set: organic growth, ROIC, FCF margin, ROIC over WACC; the ideal is a 20% margin and 60% ROIC | Understanding › Quality in One Number | fil | N |
| R-072 | Prefer ROIC to ROE; read ROE against peers only | Understanding › Quality in One Number; Checklists › Thresholds | rat, fil | P |
| R-073 | Four quality checks: criticality, self-funding, externality, moat | Understanding › Qualitative Quality and the Four Checks | fil, pit | P |
| R-074 | Name the moat (brand, secrets, toll bridge, switching, price, network) and judge its durability: a required field in every quality section | Understanding › Name the Moat and Judge Its Durability | fil, pit | P |
| R-075 | Terminal-value perception: zero terminal value ≈ 5x earnings; eroding moats are very dangerous; stable perceived TV gives a stable multiple | Understanding › Terminal Value Perception | fil, val, sh | N |
| R-076 | Revenue quality: contract terms; unit vs price driven; recurring vs one-time; capital-cycle air pockets | Understanding › Revenue Quality | fil, fc | P |
| R-077 | Gaining share matters more than static dominance | Understanding › Dominance, Share and Competitors | fil, str | J |
| R-078 | Classify each cost line fixed / variable / semi-fixed; more fixed = higher incrementals and decrementals | Understanding › Fixed and Variable Costs | fil, fc | P |
| R-079 | Occupancy rule of thumb (restaurants): ≤ 10% of sales; 15% is a problem | Understanding › Fixed and Variable Costs | fil | N |
| R-080 | Incremental margin = Δ operating profit ÷ Δ revenue; incrementals lead the base margin; test long-term margin targets against historical incrementals | Understanding › Incremental Margin | rat, fil, fc, ea | N |
| R-081 | Unit economics: find the atomic unit; it is a trajectory; ask which levers improve it and whether the industry allows it | Understanding › Unit Economics | fil | P |
| R-082 | Leverage: net debt ÷ EBITDA (worry around 3–4x), coverage, maturities, covenants, and the self-funding test; leverage is a risk-case input, not a disqualifier | Understanding › Balance Sheet and Liquidity | fil, val, sh | N |
| R-083 | Leverage rule of thumb: under 2–3x conservative; 5x-plus is LBO territory; cyclicals carry less | Accounting › Key Ratios; Checklists › Thresholds | fil, sh | N |
| R-084 | Cash generators win about 55% of the time, burners about 40% | Management › Cash Burners and Cash Generators | fil, val, sh | N |
| R-085 | FCF conversion = FCF ÷ net income; 75% is the prior and the Short Check tick line, judged against peers and history (decided C15) | Understanding › Cash Conversion; Checklists › Thresholds | rat, fil, sh | N |
| R-086 | Accounting red flags list (DSO, payables, supplier finance, accruals, inventory, deferred revenue, S&M harvesting, NI vs CFO, capex vs D&A, impairments, SBC, valuation allowances, interest income) | Understanding › Accounting Red Flags | fil, sh | P |
| R-087 | Capex ÷ depreciation: above 1 growth, about 1 maintenance, persistently below 1 under-investment | Understanding › Accounting Red Flags; Accounting › Long-Term Items | rat, fil, sh | N |
| R-088 | Current state is often priced; the opportunity is usually the future state | Understanding › Current State and Future State | fil, val, pit | J |
| R-089 | Pivot from ETIK to about three key drivers: what moves the stock 20%? Find them via value drivers, model sensitivities, narrative | Understanding › From Everything to the Key Drivers | fil, str, fc | P |
| R-090 | Core debate sequence: debate → consensus view embedded in price → tailored analytics → thesis (how the gap closes) | Understanding › The Core Debate; Expectations › Core Debates | fil, str, pit | P |
| R-091 | Pick the five or six tailored analytics that bear on the debate (menu of 43) | Understanding › The Core Debate; Checklists › Reference Lists | fil, str | P |
| R-092 | Outside data must correlate with later-reported results (quarterize, lag); "improving / deteriorating" can be enough | Understanding › External Tools and Ground Truth | str | P |
| R-093 | Alpha comes from differential interpretation, not more information | Understanding › Structure and Creativity | all | J |
| R-094 | Channel diligence (surveys, expert networks, field research) and industry experts are two of the seven ETIK sources; the opportunity comes when Wall Street doesn't see what operators see. Once the debate is clear, the toolbox (expert networks, industry data, surveys, alternative data, field visits) supplies the ground truth that closes it. An expert call is one operator's sample: weigh what they directly observed over what they forecast, know their vantage point and incentives, and look for agreement across independent calls | Understanding › ETIK and the Fourteen-Step Deep Dive; Understanding › Sources; Understanding › External Tools and Ground Truth; Finding Ideas › Sources of the Hunch | str | J |

## 6. Management and capital deployment

| ID | Rule | Book section | Skills | Kind |
|---|---|---|---|---|
| R-100 | Skepticism of "great management": look for the tailwind | Management › The Mirage of Great Management | fil, str | J |
| R-101 | Judge management on what it controls: expenses, capital deployment, operations and culture, long-term strategy | Management › Mandate and Locus of Control | fil, pit | P |
| R-102 | Six dimensions: integrity, intellectual honesty, independence of thought, incentive alignment, vision, execution | Management › Six Dimensions | fil, pit | P |
| R-103 | The right manager for the seat by stage (innovator / adult / capital allocator / executor) | Management › The Right Manager for the Seat | fil, pit | J |
| R-104 | Check a team: established = its record of capital-allocation and cost decisions; new = the prior playbook and the "formers" | Management › How to Check Out a Team | fil | P |
| R-105 | If the moat depends on the person, succession is a key driver | Management › How to Check Out a Team | fil, pit | J |
| R-106 | Baseline management language over the last twelve calls; deviations (super bullish → bullish) are signal | Management › Soft Guides, Breadcrumbs and Baselining | fil, eb, ea, trm | P |
| R-107 | Track soft guides and breadcrumbs intra-quarter | Management › Soft Guides; Owning › The Preview and the EP Plate | eb | P |
| R-108 | Proxy test: pay tied to performance, ownership requirements, clawbacks, independent consultant; no gross-ups, hedging, pledging or repricing | Management › Reading the Proxy | fil, pit | P |
| R-109 | Option strike prices show which stock prices matter to management | Management › Reading the Proxy | fil, pit | J |
| R-110 | SBC is a real cost: model dilution in the share count; valuation FCF = FCF after SBC (its own row; feeds FCF yield, P/FCF, normalized FCF, the Short Check tick); valuation EPS = non-GAAP with SBC kept as a cost, else GAAP; Street comparisons on the Street's basis; equalize peers' SBC treatment (decided C8, C9) | Management › Stock Compensation; Accounting › Taxes and Non-Cash Items | rat, kpi, fc, mul, val, sh, sum, bk | P |
| R-111 | Judge buybacks by the net change in share count after SBC | Management › Stock Compensation | fil, rat | P |
| R-112 | The return on reinvested cash decides value; the best measure of value creation is FCF per share | Management › Five Ways to Deploy Free Cash Flow | fil, val, pit | P |
| R-113 | Buybacks create value only below intrinsic value; compare the 10-K's prices paid with our value | Management › Buybacks as a Source of EPS Growth | fil, pit | P |
| R-114 | A balanced payout: a modest 1–2.5% dividend, most remaining cash to buybacks and smart uses | Management › Dividends Versus Buybacks | fil | N |
| R-115 | Acquisitions are the riskiest use; big-deal napkin math fails seven or eight times in ten; judge acquirers on ROIC including goodwill; a goodwill impairment admits overpaying | Management › Acquisitions | fil, sh | J |
| R-116 | The right use depends on the life cycle (young reinvest; mature pay out / buy back / acquire; declining pay dividends) | Management › Which Use Is Best | fil, fc | J |
| R-117 | Every write-up answers: self-funding? FCF-per-share trajectory? where each FCF dollar goes, at what return, matching the stage? | Management › Which Use Is Best | fil, pit | P |
| R-118 | Meetings: go in with an objective; the key-driver questions first; the one question that must be answered; a one-line takeaway after | Management › Meeting Management | (meetings) | P |

## 7. The model and the forecast

| ID | Rule | Book section | Skills | Kind |
|---|---|---|---|---|
| R-120 | The model forecasts revenue, EBITDA, EPS and FCF (mapping to EV/revenue, EV/EBITDA, P/E, FCF yield) | The Model › The Four Forecast Metrics | fc, val | P |
| R-121 | To forecast a price, forecast NTM EPS in a year and the multiple then | The Model › The Four Forecast Metrics | val | P |
| R-122 | Collect everything into one folder first (ten years of 10-Ks, 10-Qs, every call, event and deck) | The Model › Collect, Set Conventions, Key In | col | P |
| R-123 | Conventions: expenses negative; millions; blue inputs, green links, black formulas; reported vs unreported periods distinguishable | The Model › Collect, Set Conventions, Key In | hist, all | P |
| R-124 | Analysis rows: % yoy, two-year stack (compounded), % 3-year, % qoq vs seasonality, growth breakdown, % of sales, bps yoy, incremental margin | The Model › Step 5: The Analysis Rows | rat | P |
| R-125 | Reporting changes: keep the old, mark where it ends, layer the new below, drive off the new | The Model › Step 6 and the Rest | hist, kpi, rsg | P |
| R-126 | Carry GAAP and non-GAAP, each add-back on its own line | The Model › Step 6 and the Rest | kpi | P |
| R-127 | Summary tab: size and liquidity; the risk / reward; growth and margin trajectory; the EPS algorithm; variance vs Street in the out-years; valuation on every year | The Model › The Summary Tab | sum | P |
| R-128 | First cut ignores consensus | The Model › Orientation | fc, stm | P |
| R-129 | Beware hockey sticks; mean-reversion lens; fast growers probably slow | The Model › Orientation | fc, eb | P |
| R-130 | Dummy forecast baseline: 4–6% organic growth, 25–50 bps annual margin expansion, adjusted by the reading stack | The Model › Orientation | fc | N |
| R-131 | Note every judgment in a cell comment where the number lives | The Model › Orientation | fc | P |
| R-132 | Carry total market revenue in the model so implied share is visible | The Model › Orientation | fc | P |
| R-133 | Revenue is usually the most important line; a 10% shortfall on fixed costs turns a good return into a loss | The Model › The Primacy of Revenue | fc, fil | J |
| R-134 | Company revenue = market × share; price is less durable than volume | The Model › The Primacy of Revenue | fc, fil | P |
| R-135 | Nine revenue frameworks (growth stack, mix accelerator, comp waterfall, box replicator, ramp curve, creative lags, mix extrapolation, mid-cycle, data correlations) | The Model › Nine Frameworks | fil, fc | P |
| R-136 | Check growth in dollars as well as percent | The Model › The Durability of Growth | fc, fil | P |
| R-137 | Only about a fifth of companies sustain 10% growth; restaurants stall near half the TAM | The Model › The Durability of Growth; Checklists › Thresholds | fc, fil, sh | N |
| R-138 | The ceiling check on the five-year forecast and the thirty-year taper (implied share of the industry); Rule of 72; growth in dollars (decided C7: add where needed) | The Model › The Ceiling Check | fc, dcf, fil | P |
| R-139 | Variable costs as % of sales or per unit; fixed costs grow in dollars; semi-fixed by their driver | The Model › Fixed Versus Variable Costs | fc | P |
| R-140 | A point of growth from price is worth more to margin than a point from volume | The Model › Price Versus Volume | fc, fil | J |
| R-141 | Model margins on incremental margins; the forecast shows an incremental-margin row beside five years of history and names the reason for any year above the best historical one; cross-check in bps (decided C6) | The Model › Model Margins on Incrementals | fc, dcf | P |
| R-142 | Model to reality: think like the CFO (a bear case cuts marketing) | The Model › Model Margins on Incrementals | fc, val | J |
| R-143 | Business momentum: shade acceleration and deceleration; big accelerations often have an imminent deceleration | The Model › Key Drivers and Business Momentum | rat, eb | J |
| R-144 | The cash flow statement is the most important single statement; balance sheet = risk | The Model › The Three Statements | fc | J |
| R-145 | Working capital off its drivers (DSO on revenue, DIO / DPO on COGS); interest on the prior period's debt | The Model › The Three Statements; Accounting › Linking | fc | P |
| R-146 | Billings and RPO rows where they exist (compare billings yoy) | The Model › The Three Statements | kpi, fc | P |
| R-147 | Normalized FCF: normal revenue, normal cash margin, no WC swing, maintenance capex (default about 70% of capex) | The Model › Normalized Free Cash Flow | val, fil | N |
| R-148 | Buyback shares = FCF to buybacks ÷ assumed price; when long, grow the assumed price at a mid-teens rate | The Model › Below the Line | fc | N |
| R-149 | Quarterly tax rate bounces 15–25% around 20%; a tax beat never moves a stock like a revenue beat | The Model › Below the Line | fc, eb | N |
| R-150 | Guidance is generally conservative; initial guidance is a guidance-versus-consensus game; build hard guides into a P&L | The Model › Guidance | fil, fc, eb | P |
| R-151 | Long-term guidance: learn the assumptions inside the target and track them | The Model › Guidance | fil, ea | P |
| R-152 | Consensus is the simple average of a wide distribution; sell-side estimates cluster around guidance | The Model › Consensus and Revisions | con, str, stm | J |
| R-153 | Revision hunting: guidance cycle; habitual cushion (often 5–7%); Q1 vs Q3 prints; hockey-stick guides; base-rate moves | The Model › Consensus and Revisions | eb, fil | P |
| R-154 | Variance vs the Street on levels (EPS, revenue, EBITDA, FCF): under about 5% = none (don't force one); 5–20% = the interesting zone; over 20% needs the most backup. No margin band (decided C11) | The Model › The Sell Side's Role and Limits | sum, pit, eb, con, trv, stm | N |
| R-155 | The forecast is built from the deep-dive evidence (the key-driver build: market, share, units, price, customers, cost per unit), not from guidance; guidance is a check. Go outside guidance when the data supports it and say why; the habitual beat record is evidence, not the method; don't force a difference the data doesn't support (decided C5) | The Model › Seven Accuracy Hacks; Orientation | fc, upd, eb, trv | P |
| R-156 | Seven accuracy hacks (update often; granular revenue; profit seasonality; beat vs guide; mean-revert organic growth within a 5-year band; incremental margins; model capital deployment) | The Model › Seven Accuracy Hacks | fc, upd | P |
| R-157 | A model update on a print takes no more than about fifteen minutes | The Model › Make the Model Fast to Update | upd | N |
| R-158 | If it doesn't balance you are wrong; if it balances you might still be wrong | The Model › The Three Statements | fc | P |
| R-159 | NTM preferred, TTM (LTM) the fallback: use point-in-time NTM consensus history whenever it exists (provider export, accumulated house snapshots, consensus-at-print); build DIY NTM history where the data allows; never a hindsight NTM from estimates nobody had; label the basis everywhere (decided D1) | Expectations › Earnings Power and the Reverse P/E; Valuation › Five Tools | px, mul, val, sh, eb, sum, mkt | P |

## 8. Expectations

| ID | Rule | Book section | Skills | Kind |
|---|---|---|---|---|
| R-160 | Six dimensions of what is baked in: guidance, consensus, narrative, price-implied, whisper, positioning | Expectations › Beating Expectations | str, eb, pit | P |
| R-161 | It's the mispriced odds, not the fastest horse; implied probability from odds | Expectations › The Mispriced Odds | eb, val | J |
| R-162 | If it's in the press, it's in the price; the surprise factor pays | Expectations › In the Press, in the Price | eb, ea, str | J |
| R-163 | Sell-side estimates are a proxy for expectations, not the bar; read sell-side research to disagree with it. Facts and industry data are ranked by source tier (the Sellside Research folders): 1 broker research and 2 expert calls lead, split by domain: an expert call wins for what the expert directly observed (their own shop, customers, territory, the products they sold or bought); broker research wins for industry-wide data (market sizes, share surveys, pricing studies); then 3 independent research > 4 independent analysis > 5 news and trade press. One expert call is one sample with incentives; two independent calls agreeing is evidence. Views on direction, value or the stock: no tier wins by default; weigh reasoning, evidence and track record; buy-side letters and short reports are the whisper and the bear case. Street data (6: consensus by line, dispersion, revisions, targets) sits outside the tiers like official data: it is the expectations bar, neither a fact about the business nor a reasoned view; cite it as "the Street expects" (decided C10; tiers 2 and 6 added 2026-12-02) | Expectations › The Sell-Side Mechanism | col, str, con, eb, pit, stm | J |
| R-164 | Stale estimates: a stock down on news is no cheaper once estimates catch up | Expectations › Revisions and Stale Estimates | val, eb, mul | J |
| R-165 | Narrative stages: formation, validation, violation, reversal; know the stage before selling or shorting | Expectations › Numbers and Narrative | str, sh, pit, trm | P |
| R-166 | Narrative follows price; a negative narrative at a trough may be the draw | Expectations › Numbers and Narrative | str, pit | J |
| R-167 | Focus the reverse DCF on three key drivers; hold the rest constant or at consensus | Expectations › Distill to Three Key Drivers | dcf, val | P |
| R-168 | Thirty-year DCF principles: thirty years; taper growth every 3–5 years; incremental margins; grow invested capital with revenue; market-implied WACC adjusted for risk; ex-growth terminal multiple under 25% of NPV; model down to EPS | Expectations › The Reverse DCF | dcf | P |
| R-169 | Reverse DCF: fix to the price, freeze other inputs, titrate the key drivers; test the combination is sensible | Expectations › The Reverse DCF | dcf, val | P |
| R-170 | Price-implied earnings power = price ÷ historical P/E | Expectations › Earnings Power and the Reverse P/E | mul, val | N |
| R-171 | The three R's: roll-forward (algorithm), revisions, re-rating | Expectations › The Three R's | val, pit, ea | P |
| R-172 | The algorithm accelerates down the P&L (e.g. 5% revenue, 8% profit, 12% EPS) | Expectations › The Three R's | fc, val, pit | J |
| R-173 | Growth-to-P/E pairs: 8–10% → 22–30x; structural 10%+ → 30x+; 4–6% → 14–17x; flat / declining → 8–10x (10x the top) | Expectations › The Focus Five, Isolated in a DCF; Checklists › Thresholds | val, mul, sh, mkt | N |
| R-174 | Model-to-stock linkage: annotate the idio chart; find the drivers that set the trajectory; look back 10–20 years | Expectations › Model-to-Stock Analysis | px, fil | P |
| R-175 | About 75% of a daily move is systematic; strip market and factors before attributing to fundamentals | Expectations › Why Stocks Have Big Moves | px, ea | N |
| R-176 | Eight reasons for big moves (factors, regime, exceptionalism, perception of fundamentals, risk profile, visibility / overhangs, narrative violations, change agent) | Expectations › Why Stocks Have Big Moves | str, ea, pit | J |
| R-177 | Bull moves take 6–36 months (risk: selling early); bear moves gap down in days to weeks | Expectations › The Steep Part of the Return Curve | ea, pit | N |
| R-178 | Crowded trades are usually right but unwind violently; positioning decides who sells on a miss | Expectations › The Paradox of Positioning | eb, sh | J |
| R-179 | Divine the whisper; a beat against consensus can be a whisper miss | Expectations › A Common Whisper Situation | eb, ea | P |
| R-180 | Is the goodness baked in? Date the disclosure, check the idio move since; if the estimate is only 5–10% higher it is likely in | Expectations › Is the Goodness Baked In? | eb | N |
| R-181 | Ideal: stock down 5–10% idiosyncratically ahead of a catalyst expected to be a positive 5–10% outcome | Expectations › Is the Goodness Baked In? | eb | N |
| R-182 | If we believe what the market believes, the idea has struck out | Expectations › The Three Vectors, Again | pit, val | P |
| R-183 | The three critical thesis questions: up to speed; where are we different and why; path to getting paid | Expectations › The Three Critical Thesis Questions | pit | P |

## 9. Valuation

| ID | Rule | Book section | Skills | Kind |
|---|---|---|---|---|
| R-190 | Adaptive value: cheap against intrinsic value, peers, history and the algorithm; no fixed discount | Valuation › The Many Faces of Mispricing | val, mul | J |
| R-191 | Choosing a WACC is choosing a multiple; never pitch on WACC or terminal growth | Valuation › The DCF: Right Concept, Blunt Tool | dcf, val, pit | P |
| R-192 | Market multiple about 16x (8% implied WACC; 14–22x normal); market grows revenue about 5% and EPS 6–8%. Valuation house inputs: mkt_rev 5%, mkt_oi 6%, mkt_eps 7% (decided C1) | Valuation › The Market's Multiple; Checklists › Thresholds | val, mul, mkt | N |
| R-193 | Judge every stock as superior or inferior to the market | Valuation › The Market's Multiple | val, mul, mkt | J |
| R-194 | High starting valuations lead to disappointing returns | Valuation › The Market's Multiple | val, mkt | J |
| R-195 | No terminal value ≈ 5–6x cash flow | Valuation › Why Multiples Work as Shorthand; Checklists › Thresholds | val, sh | N |
| R-196 | 10x means the metric doesn't grow but persists 25–35 years; 15x means about 5% growth | Valuation › The Core Formula | val | N |
| R-197 | The market's commonest mistake is capitalizing a temporary condition; the E often matters more than the P/E | Valuation › The Core Formula | val, sh | J |
| R-198 | Pick a P/E on three dimensions: own history (absolute and market-relative), peers, absolute implication | Valuation › The P/E Roll-Forward | val, mul | P |
| R-199 | Five tools: NTM P/E chart, comp sheet, peer-relative "looks like" (P/E vs organic growth), market-relative characteristics, key-driver signal | Valuation › Five Tools | mul, val | P |
| R-200 | Levered metrics with equity value, unlevered with EV | Valuation › Six Common Multiples | val, mul | P |
| R-201 | P/E primary; FCF yield the favorite and tiebreaker; EV/revenue when no earnings; EV/GP when opex temporarily elevated; EV/EBITDA secondary | Valuation › Six Common Multiples | val | P |
| R-202 | FCF yield above 10% is cheap in absolute terms | Valuation › Six Common Multiples; Checklists › Thresholds | val, mul, sum, bk | N |
| R-203 | Above 6x mature revenue is a strong claim about margins | Valuation › Six Common Multiples | val, sh | N |
| R-204 | What drives multiples: market multiple, growth, normalized profitability, capital intensity, duration / quality / TV visibility | Valuation › What Drives Multiples | val, mul | J |
| R-205 | Use normalized earnings when earnings are temporarily depressed or inflated; look 3–5 (to 7) years out | Valuation › Earnings Power | val | P |
| R-206 | A high margin at an abnormal ROIC is a peak; at a normal ROIC it is recoverable | Valuation › A Simple Normalization | val, fc | J |
| R-207 | Normalized-earnings multiple: 15–25x default; wary above 25x | Valuation › A Simple Normalization; Checklists › Thresholds | val | N |
| R-208 | Hurdle 20%; floor 15%; discount a future-state price back at the 15% opportunity cost, not a debt-adjusted WACC (decided C4) | Valuation › A Simple Normalization; Prospective IRR | val | N |
| R-209 | Normalize four things: mid-cycle revenue, margin, capital structure, capital intensity | Valuation › Future-State Earnings | val | P |
| R-210 | Cross-checks: Payback Time (8 years or fewer), Ten Cap (10 × owner earnings), Equity Bond, bond comparison; cheap on every method = recheck inputs (roster: valuation upgrade) | Valuation › The Cross-Checks | val | P |
| R-211 | Owner earnings ≥ 75% of EPS over ten years | Valuation › The Ten Cap; Checklists › Thresholds | val | N |
| R-212 | Backtest the valuation lenses on the company's own past events; use the one that worked best | Thesis › The Backtest and the Growth Stage | val, pit | P |
| R-213 | IRR = (3-year target ÷ price)^(1/3) − 1; hurdle 20%, floor 15% | Valuation › Prospective IRR; Checklists › Thresholds | val, sum, pit, bk | N |
| R-214 | Buy price = target ÷ (1 + hurdle)³; log it and set an alert; never stretch estimates or multiples | Valuation › Prospective IRR | val, pit, sum, trm | N |
| R-215 | No-brainer price = 3-year target ÷ 1.3³ (30% IRR) on SUM and the pitch; the ladder's 3:1 rung shown beside it as the tactical no-brainer (decided C3) | Valuation › Prospective IRR; Owning › Tactical and Adaptive Risk/Reward | pit, sum, val, trm | N |
| R-216 | Three-year double = 26% IRR; both EPS growth and modest re-rating is the sweet spot | Valuation › The Three-Year Double | val, pit | N |
| R-217 | Twelve-month reward = target P/E × NTM+1 EPS; risk = weak / trough P/E × below-base EPS relative to NTM | Valuation › Reward, Risk and the Ratio | val, bk | P |
| R-218 | R/R: 2:1 to buy, 3:1 to pound the table | Valuation › Reward, Risk and the Ratio; Checklists › Thresholds | val, sum, pit, eb, bk | N |
| R-219 | Risk case is a real 50/50; three ways down: estimates, multiple, dilution; anchored to troughs and management's reaction | Valuation › Developing the Risk Case | val, sh, pit | P |
| R-220 | One-sigma check: the risk case should be at least a one-standard-deviation move | Valuation › Developing the Risk Case | val, pit | N |
| R-221 | Reward-to-vol: demand proportionately more reward from more volatile names | Valuation › Developing the Risk Case | val | N |
| R-222 | Guilty until proven innocent; the first miss is rarely the last | Valuation › Developing the Risk Case | ea, val | J |
| R-223 | FCF yield is often the best tangible floor; 10–15% yield with a clean balance sheet rarely falls 50% | Valuation › Developing the Risk Case | val | N |
| R-224 | Idea stack: three measures on one horizon; under 20% IRR rarely makes the book at size | Valuation › The Idea Stack and the Wedge | val, (book) | N |
| R-225 | Portfolio wedge: long IRR vs short IRR; compressed means alpha captured | Valuation › The Idea Stack and the Wedge | sh, (book), bk | J |
| R-226 | Structural, durable growth is chronically underpriced; a compounder at 20–30x may be undervalued if the runway can be underwritten | Valuation › Three Ways to Get Paid | val, pit | J |
| R-227 | P/E expansion is more ephemeral than durable EPS growth | Valuation › Domino's: Return Disaggregation | val, pit | J |
| R-228 | With stable fundamentals, be contrarian on the P/E cycle: buy the low end, trim the high end | Valuation › The P/E Cycle | val, eb | J |
| R-229 | A low P/E on falling earnings is not cheap; anchoring a decliner to its history is dangerous | Valuation › Value Trap | val, sh | J |
| R-230 | Frame expectations first (bull / bear DCF, scenario tree) before stepping into uncertainty | Valuation › The Valuation Bar | val | P |
| R-231 | Valuation verdict: Buy needs IRR ≥ hurdle and blended R/R ≥ 2:1; otherwise Hold unless a ≥ 12-word reason names the exception (dated catalyst, compounder runway). Agent's call; code checks the reason exists (decided C2) | Valuation › Prospective IRR; Reward, Risk and the Ratio | val, pit | N |

## 10. Thesis and pitch

| ID | Rule | Book section | Skills | Kind |
|---|---|---|---|---|
| R-240 | A pitch is not a book report; it shows the core debate and where the work differs | Thesis › Working Backwards from the Room | pit | P |
| R-241 | Kill your own ideas first; weigh confirming against disconfirming evidence | Thesis › Kill Your Own Ideas | pit, fil, str | P |
| R-242 | Risk checklist: business model, revenue, margin, balance sheet, capital deployment, management, equity market; what takes it down 25% and 50% and how likely | Thesis › Kill Your Own Ideas; Checklists › The Risk Checklist | pit | P |
| R-243 | Inversion protocol on every reason to own; a weak rebuttal means smaller size or no investment | Thesis › The Inversion Protocol | pit | P |
| R-244 | P.E.S.T. risks with rebuttals; no rebuttal weakens the thesis | Thesis › Finding the Risks | pit | P |
| R-245 | Pre-mortem written before the position: "if this doesn't work, why?" | Thesis › The Pre-Mortem | pit, trv, pm | P |
| R-246 | Growth stage placement and the ceiling check before trusting the valuation | Thesis › The Backtest and the Growth Stage | pit, val | P |
| R-247 | Six elements: 30-second summary, company overview, situation, three thesis points, two risks with mitigants, estimates vs Street and the asymmetry | Thesis › The Goals and the Six Elements | pit | P |
| R-248 | Fifteen-page deck order; the first eight or nine pages are the core | Thesis › The Goals and the Six Elements | pit | P |
| R-249 | Thesis content list (11): price-embedded drivers; base view and why; why mispriced; when / who closes it; ways to win; estimates vs Street; base return; risk return; asymmetry and entry triggers; six-month catalyst calendar with R/R per catalyst; baseline 3-year IRR | Thesis › Depth and Distillation | pit | P |
| R-250 | Valuation is a thesis point only when essential | Thesis › A Sample Pitch Deck | pit | P |
| R-251 | Name the obvious objection first | Thesis › Weaknesses and Mitigants | pit | P |
| R-252 | Story and math; spoon-feed the payoff (right is +x%, wrong is −y%) | Thesis › Story and Math; How to Pitch Well | pit | P |
| R-253 | Pound the table only when highly confident and highly asymmetric | Thesis › How to Pitch Well | pit | J |
| R-254 | The 15-question stock-selection checklist | Thesis › A Sample Pitch Deck | pit | P |
| R-255 | The thesis document becomes the trading plan; materially off course, sell first | Thesis › The Trading Plan and Thesis Creep | pit, ea, trv, pm | P |
| R-256 | Post-mortem every loss: bad luck or bad process (roster: pre-mortem / post-mortem) | Thesis › The Post-Mortem | pit, pm | P |
| R-257 | "Not good enough" usually means price: record the price that would work | Thesis › In the Room and After | pit, val | P |
| R-258 | The post-mortem pulls the original thesis document off the shelf (the pre-mortem's document becomes the post-mortem) and asks where we were wrong and why: estimates, valuation, quality, management, industry; the lessons go into the process and the alpha-bucket toolkit | Thesis › The Post-Mortem; Thesis › The Pre-Mortem | pm | P |

## 11. Earnings season

| ID | Rule | Book section | Skills | Kind |
|---|---|---|---|---|
| R-260 | Prints are about 2% of days and 20% of idiosyncratic volatility; the window is T−14 to T+14 | Owning › Why Earnings Season Matters; Checklists › Thresholds | eb, ea | N |
| R-261 | Check guidance first on the release | Owning › Why Earnings Season Matters | upd, ea | P |
| R-262 | Three orientations (offense, defense, neither); house default neither / defense: lead with the thesis checkpoint; adding into a print needs the offense case (counter-trend, surprise factor, print R/R ≥ 2:1) (decided C17) | Owning › The Workflow and the Three Orientations | eb, ea | J |
| R-263 | Big moves come from revisions and algorithm shifts, amplified by positioning; not FX or tax beats | Owning › Revisions and Algorithm Shifts | eb, ea | J |
| R-264 | The preview's five questions; spend prep where position × potential move is largest | Owning › Five Questions | eb | P |
| R-265 | Good long / short set-up tables; set-ups are a matter of degree | Owning › The Set-Up | eb | P |
| R-266 | Be extra careful with volatile profitability, unprofitable companies needing capital, extended P/Es | Owning › The Set-Up | eb | P |
| R-267 | One obvious metric usually moves the stock; name it | Owning › The Whisper, Alternative Data and the Key Metric | eb | P |
| R-268 | Blindly following widely distributed alt data is a recipe for a squeeze | Owning › The Whisper, Alternative Data | eb | J |
| R-269 | The preview is due about fourteen days before the print; consistent risk scores let a team sort names | Owning › The Preview and the EP Plate | eb, trm | N |
| R-270 | Don't force a delta when internal is close to consensus | Owning › Working the Variance | eb | P |
| R-271 | The market knows base rates; for a habitual raiser "no raise" can mean off plan | Owning › Base Rates and Embedded Conservatism | eb | J |
| R-272 | Hockey-stick guide = accelerating yoy + accelerating two-year stack + above-normal seasonality | Owning › The Aggressive Guide | eb | N |
| R-273 | Seasonality q/q against history; profit seasonality; the exit rate is extrapolated | Owning › Seasonality, the Stack, Comps and the Exit Rate | eb | P |
| R-274 | Daily σ = annual σ ÷ 15.87; a 10% move in a 25%-vol stock is about 6σ | Owning › Signal or Noise?; Checklists › Thresholds | eb, ea, trm | N |
| R-275 | Print R/R from EPS and P/E up and down cases; look for out-of-consensus outcomes with small downside | Owning › The Print Risk/Reward | eb | N |
| R-276 | Check whether the run-up pre-traded the outcome | Owning › The Run-Up | eb, ea | P |
| R-277 | SFOT on print day; the reaction note (seven items) | Owning › Print Day | ea | P |
| R-278 | Under-reaction: target up more than the stock → consider buying more | Owning › Print Day | ea | J |
| R-279 | Run-rate every long-term target; seek out aggressive guides | Owning › Summaries, Long-Term Guidance | ea | P |
| R-280 | Read-throughs: early reporters set the narrative; a first-order sympathy sell-off can be an entry | Owning › Summaries, Long-Term Guidance and Read-Throughs | ea, eb | J |
| R-281 | IR wrap covers seven items | Owning › The IR Call and the Wrap | ea | P |
| R-282 | Predict, then react; the seven days after the print matter as much as print day; the named reaction patterns | Owning › Predict, Then React | ea | P |
| R-283 | Tell apart what changes the long-term value trajectory from a temporary overreaction | Owning › Predict, Then React | ea | J |

## 12. Sizing, the book and selling

| ID | Rule | Book section | Skills | Kind |
|---|---|---|---|---|
| R-290 | Rank on the three-year IRR as the trade corridor, paired with the size of the risk case | Owning › Ranking Ideas | val, (book) | P |
| R-291 | Tactical ladder: pre-set trim, buy, add and no-brainer levels before any capital goes in | Owning › Tactical and Adaptive Risk/Reward | val, sum, pit, bk | P |
| R-292 | Update the ladder's four inputs after catalysts; a lower price is not a cheaper stock | Owning › Tactical and Adaptive Risk/Reward | ea, val, trv | P |
| R-293 | Max position = 2% VaR limit ÷ risk case (3% realized); A / B / C sizes | Owning › VaR Position Sizing; Checklists › Thresholds | (book), pit, bk | N |
| R-294 | Never lose more than 2% of the portfolio on one idea | Owning › VaR Position Sizing | (book), pit | N |
| R-295 | Points of maximum risk (eight) | Owning › VaR Position Sizing; Checklists › Reference Lists | eb, sh | P |
| R-296 | Idiosyncratic risk floor about 65% at a factor-neutral fund | Owning › Gross, Net, Factors and Volatility | (book) | N |
| R-297 | Liquidity: position under one day's ADV; trade 1–3% of volume; impact climbs above 3–5% | Owning › Taking Cover, Liquidity; Checklists › Thresholds | sum, (book) | N |
| R-298 | Take cover on three straight days of moves above twice daily VaR | Owning › Taking Cover | (book) | N |
| R-299 | Never double down into a broken thesis; re-underwrite from scratch | Owning › Doubling Down and Changing One's Mind | ea, pit, trv, pm | P |
| R-300 | Three sell signals: thesis invalid; views converged; story over | Owning › When to Sell | ea, pit, trv, pm | P |
| R-301 | Written exit plan: trim at R/R ≤ about 0.5x; exit on convergence; sell first below 1:1 after a key driver turns; exit on second miss / pulled LT guide / changed company / loss of the person the moat depends on; group flip re-underwrite; cut at the 2% loss limit | Owning › When to Sell; Checklists › The Exit | pit, ea, trm, trv, pm | N |
| R-302 | Why is it down 6% today: systematic first, then idiosyncratic, then the model | Owning › Why Is This Stock Down 6% Today? | ea, trv | P |
| R-259 | A −40, −50 or −60% position is almost never one bad decision: look for the compounded ones (water the flowers, pull the weeds); slugging (won when right against lost when wrong) matters as much as batting average | Owning › The 51% Coin, Batting Average and Slugging | pm | J |

## 13. The short side

| ID | Rule | Book section | Skills | Kind |
|---|---|---|---|---|
| R-310 | Only two ways down: EPS falls or the P/E falls | Short Side › Why Stocks Go Down | sh | P |
| R-311 | Never short on fundamentals, expectations or valuation alone; the house pass counts (F ≥ 5/9, E ≥ 2/4, V ≥ 2/4) and the four-verdict rule are house extensions, labelled so (decided X1) | Short Side › The Short Seller's Mentality | sh | P |
| R-312 | A low multiple is not safety | Short Side › The Short Seller's Mentality | sh | J |
| R-313 | Short when the facts look most terrifying; the tell is sequential deceleration, then decline | Short Side › Current State and Future State; Temporary Tailwind | sh, eb | J |
| R-314 | EV/EBITDA = EV/revenue ÷ EBITDA margin | Short Side › Current State and Future State | sh, val | N |
| R-315 | P/FCF = P/E ÷ FCF conversion | Short Side › Dumpster Fires | sh | N |
| R-316 | Short buckets and short types from the house lists | Short Side › Short Idea Generation | sh, pit | P |
| R-317 | Filler shorts: high valuation + subpar algorithm + subpar IRR; the wedge line is the market return (about 8%), labelled "Market return (wedge line)", never the 20% long hurdle (decided C14) | Short Side › Filler Shorts | sh | N |
| R-318 | Tapering roll-outs: short restaurants near half the TAM | Short Side › Filler Shorts, Roll-Ups and Roll-Outs | sh | N |
| R-319 | Careful with pure valuation shorts, open-ended growth with no reverse catalyst, compounders, crowded shorts | Short Side › Where to Be Careful | sh | P |
| R-320 | Crowded short: about 10% of float is the Mendoza line; days to cover = shares short ÷ ADV | Short Side › Where to Be Careful; Checklists › Thresholds | sh, trm | N |
| R-321 | Short risk budget about 50 bps per idea; most shorts 1–2%, high conviction 3–4%, rarely over 5% | Short Side › VaR Position Sizing; Checklists › Thresholds | sh, bk | N |
| R-322 | Shoot it in the back: wait for momentum (and the group) to roll over, or a dated catalyst | Short Side › When It Goes Against You; Catalysts and Earnings | sh | P |
| R-323 | Catalysts matter more for shorts; print move = EPS miss × P/E slip | Short Side › Catalysts and Earnings | sh | N |
| R-324 | Short risk case: the dream case; trough-on-trough check; takeout candidacy (20–60% premiums; size targets small); restructuring; NTM roll-forward | Short Side › The Risk Case on a Short, and Takeouts | sh | P |
| R-325 | Size squeezy alpha shorts down between quarters and up into pre-announcement and earnings season | Short Side › Temporary Tailwind | sh, eb | J |
| R-326 | Alpha-short R/R line 1.4x is a house line, not the book's; labelled so on the tab and in the brief (decided C13) | Short Side › VaR Position Sizing | sh | N |
| R-327 | Borrow: pays the dividend and the borrow rate; a 30% fall with 30% borrow is about break-even | Short Side › Mechanics | sh | N |
| R-328 | Smoke: integrity issues, auditor changes, CFO / CAO changes, changing metric disclosures; fraud only with documents | Short Side › Hedge Packages, the Lazy Book and Fraud | sh, fil | P |
| R-329 | The short mindset on the long side: six lessons | Short Side › The Short Mindset on the Long Side | all longs | J |

## 14. Accounting and definitions

| ID | Rule | Book section | Skills | Kind |
|---|---|---|---|---|
| R-340 | FCF = operating cash flow − capex | Management › Cash Burners; Checklists › Formula Sheet | rat | N |
| R-341 | UFCF = NOPAT + non-cash ± ΔWC − capex; deduct full lease expense; never add back SBC | Accounting › Equity Value, Enterprise Value and UFCF | dcf | N |
| R-342 | EV = equity value + debt + preferred + NCI − cash and investments; match numerators and denominators. House choice (decided G4.3): models use EV = market cap + net debt (debt − cash − short-term securities), which covers most companies; model-dcf warns when the balance sheet carries preferred, NCI or long-term investments, and the full bridge is built when a company needs it | Accounting › Equity Value, Enterprise Value | dcf, mul, val, sum | N |
| R-343 | Leases: compare peers on EBITDAR or FCF less lease principal; keep EV and EBITDA consistent on leases | Accounting › Long-Term Items | mul, val | P |
| R-344 | Strip interest income and investment gains from core business judgments | Accounting › Long-Term Items | fil, val | P |
| R-345 | Valuation-allowance releases are stripped from EPS | Accounting › Taxes and Non-Cash Items | kpi, fil | P |
| R-346 | For a DCF, book taxes understate cash generation where deferred taxes are persistent | Accounting › Taxes and Non-Cash Items | dcf | J |
| R-347 | Working capital: use the company's own operating definition; project as % of Δrevenue or by days; a one-time release does not repeat | Accounting › Working Capital | fc, val | P |
| R-348 | Cash conversion cycle = DIO + DSO − DPO; compare only similar companies | Accounting › Key Ratios | rat | N |
| R-349 | Interest_t = Debt_(t−1) × rate | Accounting › Linking and Projecting | fc | N |
| R-350 | Two-year stack = (1 + g_t)(1 + g_(t−4)) − 1 | The Model › Step 5; Checklists › Formula Sheet | rat, eb | N |
| R-351 | Growth history: net income and FCF growing consistently for at least seven years (a quality screen) | Checklists › Thresholds | fil | N |
| R-352 | Industry growth = real GDP (about 2%) + inflation (about 2%) + share-of-wallet gain | The Model › Nine Frameworks; Checklists › Thresholds | fc, fil | N |

## 15. Working rules for the team (from the repo's house rules, consistent with the book)

| ID | Rule | Source | Skills | Kind |
|---|---|---|---|---|
| R-900 | Never type a number a source doesn't print; anchor every number to a cell, a line or a calc | house rules | all | P |
| R-901 | Decide, keep going, tell the user every judgment call | house rules | all | P |
| R-902 | Read Markdown before PDF; the company's own release is the primary source | house rules | all | P |
| R-903 | The user owns the model: yellow cells are theirs and survive reruns | house rules | all model skills | P |
| R-904 | Use the filings research's key-driver names across the chain; re-weight a driver only with cited evidence, said openly | core.md › How the team works together | all, trv | P |
| R-905 | Say which E (GAAP, non-GAAP and which add-backs, TTM, NTM, normalized) every time | core.md › The house seat | all | P |
| R-906 | Earnings stance thresholds (add at R/R ≥ 2.0 and edge ≥ +10 pts; trim at edge ≤ −10; hedge when downside ≥ 1.5× implied move or ≥ 2 blow-up flags) are house extensions; only 2:1 is the book's (decided X2) | house | eb | N |
| R-907 | Other code defaults kept (decided X3): DCF WACC 8%, terminal 10x, blow-up flags, consensus 90-day stale estimate, crowded line 10%, 50 bps short budget | house | dcf, eb, con, sh | N |
| R-908 | Being informed on a name means every release the company puts out and every sell-side release: the upkeep collects, files and reads all of them; a source class left out (a newswire release, an IR-site post) is said, never assumed covered (user, 2026-11-30) | house | col, trm, trv | P |
| R-909 | Every judgment agent's output reaches the brain: each judgment skill writes its conclusions and the assumptions it made into a note in the ticker's research folder, and the brain records each forecast assumption with the catalyst that tests it. When agents disagree on a fact a file settles (the forecast plan, a filing), read the file and settle it; never leave it "open" (user, 2026-11-30) | house | all, fc, upd, trm, trv | P |
