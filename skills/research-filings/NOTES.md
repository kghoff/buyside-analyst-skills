# research-filings: why things are the way they are

## numcheck: a bare label is a citation, 2026-11-18
- numcheck used to keep only bracket texts with a comma (`[DXCM 2025 10-K, Item 7]`). A transcript has no pages, so
  research-street agents cite peer calls bare (`[2026 Q3 DXCM call]`); every quote in such a sentence was reported
  "cites nothing". A comma-free bracket now counts when it is exactly a known source label; editorial brackets
  (`move[s]`) still don't.

## render.py `--outside-labels`, 2026-11-18
- Footnote colour comes from the label's shape. A peer's own call has a company-document shape, so the caller
  (research-street) lists such labels and they print purple, as outside views.

## drivers_math: the framework's numbers as Calc, 2026-11-28
- The writers and the driver analyst do no arithmetic, so anything framework.md asks for that drivers_math lacked
  (incremental margins and the best of five, growth in dollars, FCF per share, capex ÷ D&A, net share change, normalized
  FCF, consecutive growth years, the beat record by metric) could only be cited as a guess. drivers.py now computes them.
- Best-of-five incremental counts only years where revenue grew: a falling year gives a decremental (often large and
  positive when both fall), which is not a bar a forecast should be measured against. It still shows by year.
- Diluted shares are averaged across quarters when there is no FY figure: summing four quarterly share counts (what
  `fy()` does for flows) would quadruple the count.
- Normalized FCF uses last year's capex × 70% as maintenance (the book's default when the company doesn't split it) and
  says "an estimate" in its label: it is a Calc on an assumption, not a reported number.
- Guidance record hit rate = at or above the first guide's low. For a cost or tax-rate guide that reads backwards; the
  table says so rather than guessing the direction from the metric name.
- `diluted_shares` is an optional config key; without it FCF per share and the share change show n.a.

## Outline and framework, 2026-11-28
- Section 02 has a required "Quality: the four checks and the moat" heading (R-074: the moat is a required field). Not
  yet enforced by a script; the outline and the checker carry it.
- Peer-relative quality (R-070) is the street research's job: this skill reads only company documents. Framework lines
  added for occupancy (R-079), leverage (R-083) and dividend payout (R-114).
