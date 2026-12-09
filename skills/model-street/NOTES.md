# model-street: notes

Read before changing the scripts. Why things are the way they are (2026-12-02, with the user).

## Why a separate tab
- SUM compares our EPS and revenue (and whatever "<Metric> mean" columns the Consensus tab carries) with the Street
  by year. That is the PM's one line. This tab is the analyst's table: every driver line we forecast against each
  vendor model that carries the same line, quarter by quarter, with the vendor named in the column. Putting it on
  SUM would bury the one-page view; putting it on Consensus would mix Yahoo's broad snapshot with two or three
  vendor files that come and go.
- Two blocks share the lines on purpose: the forecast block is a variant-perception table (R-154 bands), the actuals
  audit is a typo and definition check (a different tolerance, amber only, no sign). Same mapping, so a line that
  ties out on the actuals and differs on the forecast is a real difference of view, not a different definition.

## Why vendor numbers are typed, not linked
- The vendor workbook is not part of the model and never will be (licence, and it is a 1.5 MB export that changes
  each quarter). A link to an external workbook would break the moment the file moved. So each vendor number is a
  blue typed value with a note naming the vendor, the file and the cell: a reader can check it, the house rule for
  typed numbers.
- "Ours" is always a green link to MOD, never a copy, so the model stays the single source and a changed forecast
  shows on the tab without a rebuild.
- Δ is a black formula on the two cells, so verify.py can recompute it from the recalculated values.

## Why the overrides live on the tab
- The mapping is by label synonyms and token overlap (compare.py); it will be wrong sometimes, and the user is the
  one looking at both files. A yellow "Override (<vendor id>)" cell per line and vendor on the mapping block is
  where they say so. build.py reads those cells back by header and line id (so a layout change never loses them),
  passes `{line id: {vendor id: label}}` to compare(), and records what it wrote in inputs_written.json
  (resolve_values, as SUM does) so a value that differs from the last build's is the user's and survives.
- The four thresholds (band 5%, flag 20% from R-154; audit 0.5% / 0.1 point, a house choice) are yellow for the same
  reason. The shading rules point at those cells, so changing one re-shades the tab without a rebuild.

## Placement
- Right after Consensus (the Street tabs sit together), else after Multiples, else last. The sheet is appended and
  moved; local names and the workbook views are shifted so the open tab and print areas stay put (place_after).

## Kinds of vendor
- Canalyst-style model exports are an analyst team's own estimate (the file marks them "Estimate"), anchored to
  guidance; Visible Alpha-style exports are the consensus mean with a high and low. The tab says which in the
  header and in every note, and the report must say it every time: a gap to Canalyst is a gap to one house, a gap
  to consensus is a gap to the Street.
- A % line (growth, margin) compares as a difference in points shown as a % (bps until 2026-12-02: the user asked for one unit across the table) and is never shaded on the forecast block (R-154 has no margin band;
  decided C11). The unit column is what the shading rule tests, so a % line stays unshaded wherever it sits.

## Revenue plural and the capex sign (2026-12-09)
- `^revenue$` missed Visible Alpha's plain "Revenues" (ServiceNow line-item monitor), so total revenue went
  unmapped; the synonym is now `^revenues?$`.
- MOD carries capex as a negative outflow (the cash flow statement's sign); vendors print "Purchases of property and
  equipment" positive, so the Δ read about -180% on similar spend. For lines in `compare.SIGN_CONVENTION` (capex
  only) the vendor's figures take MOD's sign when MOD's typed actuals all have one sign and the vendor's all the
  other; high and low swap with the sign, the cell note says so, and compare.json marks `sign_flipped`. Only capex:
  FCF, EPS and income can truly change sign, so a flip there would hide a real difference. MOD's sign is read from
  typed actuals, never cached formula values, which an openpyxl-written copy may not have.
