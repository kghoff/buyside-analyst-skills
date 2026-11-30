# model-momentum: notes

Spec: `docs/superpowers/specs/2026-11-29-universe-and-model-momentum-design.md` (approved 2026-11-29). Book: Finding
Ideas › The Neighborhood Screen; Understanding › The Neighborhood Check; Owning › The Group Overlay. Rules R-050 to
R-056.

## Why mechanical
Every number and every verdict is a rule the code can apply: the three measures, the quadrant, the overlay. The one
judgment the book asks for, "what decouples this stock from its group, and when" (R-053 / R-054), is three yellow
boxes the user or the later agents (model-short, write-pitch) fill. No agent, no doctrine reading.

## House extensions (the user approved them 2026-11-29; they are not the book's numbers)
- **The 1% revision band:** a name is revised up when NTM EPS now is over 1% above 90 days ago, down when under -1%,
  else unchanged. The book says "revised up / down"; a band keeps rounding noise out of the count.
- **The quadrant mapping:** the 3-month relative return sets the tape (up or down); the 12-1 only labels it (in favor,
  turning, rolling over, out of favor). Numbers improving = more names up than down AND the group's NTM earnings up;
  both the reverse = deteriorating; a split is "revisions mixed", placed by the group NTM sign.
- **3+ members besides the stock:** fewer and the group is noise. Thin sub-industry → its S&P 1500 members as extras
  → still thin, the industry, then the industry group; the level and why are always said.
- **104 weeks** of weekly returns for beta and R² (enough points, recent enough); a rolling 52-week R² over 5 years.
- **Same-weight NTM:** NTM = w·FY1 + (1-w)·FY2 with w = days left in FY1 / 365, and the 90-day-ago NTM uses today's w,
  so the change is the analysts' revision, not the roll into next year.
- **The overlay mapping:** long full = confirmed (not revisions-mixed); wait or pair = off menu with the 12-1 also down
  (all against); half otherwise. Short: off menu = rolling over, confirmed = confirmed, the rest mixed.
- **Equal-weighted baskets:** a group's return is the mean of its members' returns, so one giant does not stand in
  for the group.
- **Survivorship:** the universe is today's members, so the 10-year charts flatter the group (the losers left). Said
  on the tab, in the note and in the report.

## The short-side cells are an interface
`layout.SHORT_CELLS` (B6 quadrant, B7 label, B8 level, B10 short overlay, B11 group rolling over, B12 as-of) are what
model-short links to for R-056. Never move them without changing model-short's context.py; `lay_out` asserts them.

## The tab (decided while building, 2026-11-29)
- Every visible number on bands 2-5 is a formula on the hidden data block (Z:AA, blue typed values with the snapshot
  as their source note), neighbors included. The verdict cells (quadrant, label, overlay long and short, rolling over,
  the stock if the group falls 15%) are formulas of the measures, so the rule shows and verify.py proves the formula
  lands on the Python value. History rows are typed records of earlier runs.
- A missing value is the text n/a in the data block; every formula tests ISNUMBER first (text > 0 is TRUE in Excel).
- **Hidden columns:** xlsx.Sheet writes widths only, and LibreOffice draws a width-0 column. build.py sets Z:AR (the
  data block and the chart series) to width 0 and adds `hidden="1"` to those `<col>` tags in the sheet XML
  (`hide_columns`). Columns AB:AL are empty.
- Charts: three, stacked from column J (build_parts.write_parts takes col0 / row0 / across; the copy says so). The
  chart series are weekly (10 years: about 520 points), not daily.
- The decoupling boxes are found by their column-A label on a rerun; any non-empty value is kept (the build never
  writes a default there, so no record of what it wrote is needed).
- History: build writes W/history.json.next; copyover promotes it after the copy. With no model nothing is copied,
  so it is promoted at once. A same-day rerun replaces that day's row (compute.py).
- The universe is the snapshot's non-extra rows (an earlier run's extras are in the read too). A stock outside the
  universe is fetched as an extra with its group's extras.
- The note carries its own contents list after the cover and is rendered with `--no-toc`, so the Markdown alone
  meets the house rule when the PDF cannot be made; every h2 is `.nobreak` so a short note is not one page per section.

## Left for later
- Spec 4.4's "a catalyst and date in the research reports shown beside the decoupling box (by file and line)" is not
  built: the plan's tasks do not cover it.
- The group ranks (compute.py) measure every group at the level, the stock's own group included with the stock in
  its basket (as every other group is measured); the group's own measures exclude the stock.
