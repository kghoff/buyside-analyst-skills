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

## N4 folded in instead of a research-management skill, 2026-11-30
- The roster's N4 (management, the new CEO, meetings) was mostly here already, so the user dropped it as a skill. The
  outline now requires, in §04, "The six dimensions and the right manager for the seat" (R-101-R-103, R-105) and
  "Tone over the last twelve calls" (R-106); "What management is paid to hit" names option strikes (R-108, R-109).
  §03's "Cash and capital" must answer R-117 and show buyback prices paid beside the stock's range (R-113); whether
  they were below value is model-valuation's and the pitch's call. A new CEO's previous-company playbook goes to §08 part A
  (other group) with a /collect-documents suggestion. Readers write one dated, quoted tone line per call. §04 target
  2,000 → 2,500 words (total still inside repeat_check's 17,000-23,000).
- Not built: meeting prep (R-118) and Form 4 insider trades (only what the proxies print). `test_framework_lines.py`
  pins the required headings; no script enforces them yet (the checker and the outline carry them).

## SEC correspondence and FCF after SBC, 2026-11-28
- "SEC Correspondence" (the SEC's comment letters, UPLOAD, and the company's responses, CORRESP, that /collect-documents
  now files) is in common.COMPANY, so inventory lists it instead of skipping it as an unknown category, and it gets
  its own reader slice (letters and replies in date order: the dialogue). The framework reads it as an early warning
  of a restatement. filter.py treats it like calls and releases (exact boilerplate repeats only). A letter dated after
  the newest filing moves preflight's as-of date: it is part of the public record on that date. A scanned letter with
  no text layer is read as its PDF.
- drivers.py reports FCF after SBC (FCF − |SBC|) beside FCF in the bridge and the capital table, FCF after SBC per
  diluted share, and normalized FCF on the after-SBC basis (cash margin before working capital and after SBC): R-110,
  valuation FCF is after SBC. The before-SBC figures stay, labelled "SBC added back", because conversion and the
  bridge are about cash. SBC is taken as its absolute value (models sign it either way). Without an `sbc` metric the
  after-SBC cells show n.a. Streaks and the sensitivity's % FCF are still on FCF before SBC (not asked).

## Quarter guides kept off the annual track (2026-11-29)
- `handoff.guide_paths` (Filings Charts' guidance vs actual) and `drivers.guidance_record` (the habitual-beat calc) take
  only full-year guides. A `fiscal_year` naming a quarter or half ("Q4 2026", "4Q26", "H2 2026") was being filed under
  the year by its 4-digit number, which plotted a quarter's guide as a collapse in the annual one. "FY2026" now parses
  in guidance_record too (it crashed `int()` before). Found by the earnings-preview builder (G4.2).
