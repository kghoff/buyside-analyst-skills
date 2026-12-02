---
name: model-street
description: Add the Street Models tab to a company model (TICKER_model.xlsx) - our forecast against the Street's models line by line. Reads the vendor model exports filed in the ticker's Sellside Research/_Street Data folder (a Canalyst-style company model, a Visible Alpha-style tear sheet or line-item monitor), maps each line we forecast (the forecast plan's drivers plus revenue, segments, gross margin, operating income, EPS, FCF) to the vendor's line by label, and lays out, quarter by quarter and year by year, Ours (a green link to MOD) against each vendor (typed blue, the note names the file and cell) with the variance as a formula (levels and per-share lines as a %, growth and margin lines as a difference in points, shown as a %), shaded by the house band (5%) and flag (20%); then the same lines on the reported periods as an actuals audit (a gap is a typo, a restatement or a definition, never a view); a mapping block with a yellow override per line and vendor that a rerun keeps; and the vendor's guidance log. Code only, no agent. Works for any listed company; degrades to our own column when no export is filed. Run after /model-forecast; rerun each print and whenever a new vendor export is filed. Use when the user runs /model-street TICKER or asks to compare the model with the Street's models, Canalyst or Visible Alpha line by line.
---

# /model-street

```bash
SK="<this skill's base directory>/scripts"      # the base directory is shown when the skill loads
SKILLS="<this skill's base directory>/.."
```

Adds one tab, **Street Models**, right after Consensus (else after Multiples, else last). It **sets the table**: our
model against the vendor models the user filed, line by line, with every judgment left to the user. Code only, no
agent, no web.

## What it compares
- **Vendor exports** from `<research_dir>/<T>/Sellside Research/_Street Data/*.xlsx` (filed there by
  /collect-documents as firm Canalyst, Visible Alpha, ...): a Canalyst-style company model (an analyst team's **own
  estimate**, marked "Estimate" in the file, anchored to guidance: one house's view, not the Street's), a Visible
  Alpha-style tear sheet or line-item monitor (the **consensus mean**, with its high and low). Other exports in the
  folder (targets, valuation grids) are skipped and named.
- **Our lines**: the forecast plan's drivers (`_model_work/forecast/forecast_plan.json`) plus the standard lines
  (revenue and its segments, gross margin, operating income and margin, EPS GAAP and non-GAAP, FCF, capex), each a
  MOD row. Matching is by label synonyms, then token overlap; a match it is not sure of is listed as such.

## Step 1: Locate and check
1. `python3 "$SKILLS/model-ratios/scripts/locate_model.py" --ticker <T>` (or the path the user names). Set `M` to it
   and `W=<model dir>/_model_work/model-street`.
2. If `~$<model file name>` exists next to `M`, ask the user to close Excel and wait.
3. `SHA=$(shasum -a 256 "$M" | cut -d' ' -f1)`. Never write to `M` before Step 4; keep no backup copies.
4. The model needs MOD with a forecast (/model-forecast). Without it build.py stops and says so.

## Step 2: Build
`python3 "$SK/build.py" --model "$M" --work "$W" --ticker <T> --out "$W/out.xlsx"` (add vendor files as arguments to
read those instead of the `_Street Data` folder; `--plan` to point at another forecast plan). It prints the report's
facts as JSON and writes `$W/compare.json` (every number read, with its vendor cell). If it stops, tell the user
exactly what it says and stop.

## Step 3: Verify
`python3 "$SK/verify.py" --out "$W/out.xlsx" --work "$W"`. It recalculates a copy in LibreOffice and must exit 0:
every link equals its MOD cell, no error values, every Δ ties to its two cells. On a problem, fix the cause; never
copy a failing build over the model.

## Step 4: Copy over
`python3 "$SK/copyover.py" --model "$M" --built "$W/out.xlsx" --sha "$SHA" --work "$W"`. It refuses if the model
changed since Step 1 or Excel has it open.

## Step 4b: The brain's expectations page
If `<model dir>/Brain/` exists (the model dir is the ticker's research folder; write-pitch creates the brain), record this run so a later review or post-mortem can
see what the Street expected today:
`python3 "$SKILLS/../lib/brain/expectations.py" append --brain "<model dir>/Brain" --compare "$W/compare.json" --model "$M"`
plus `--yahoo <the newest file in <model dir>/_model_work/consensus/snapshots/>` when model-consensus has run (its EPS
consensus goes on the EPS lines). It appends one dated section to `Brain/expectations.md` (a same-day rerun replaces
that day's section; older days are never touched) and logs it. Report the rows appended; with no brain, say the
page starts with the first /write-pitch.

## Step 5: Report (plain English)
- That Street Models is in place (`position`, `after`), and a reminder to open the file in Excel, where it
  recalculates.
- The vendors read (`vendors`: name, kind, file, as-of, last actual) and **what each one is**, every time: a
  Canalyst-style model is its analysts' own estimate, not consensus, so a gap to it is a gap to one house; a Visible
  Alpha-style export is the consensus mean, so a gap to it is a gap to the Street. Skipped files and why
  (`skipped_files`).
- The periods compared (`periods`: the next two forecast quarters and three forecast years; the last eight reported
  quarters and three years for the audit).
- Lines compared per vendor (`lines`, `lines_compared`) and the **unmapped** lines per vendor (`unmapped`): the
  mapping block lists the closest candidates in a note; the user types the vendor's label in the yellow Override
  cell to force a match and reruns. Name every match the mapping block marks as a token match (not a synonym): it is
  the one most likely to be wrong.
- Where the forecast differs: the shaded cells on block 1. Levels and per-share lines: at or beyond the band
  (yellow C3, 5%) green above / red below, beyond the flag (C4, 20%) a dark fill, the gap that needs the most backup
  (R-154: under about 5% there is no variance, don't force one). Growth and margin lines show the difference in percentage points as a %, unshaded (no
  margin band). Say which lines are shaded and against which vendor, in words.
- The actuals audit (block 2): any amber cell (beyond 0.5% on a level, 0.1 point on a % line, yellow C5 / C6) is a
  typo, a restatement (vendor columns marked unrestated) or a definition to check in MOD or in the vendor file,
  never a view. List them.
- Units: vendor levels are read in the model's millions; EPS per share; growth and margin lines as fractions
  (0.062 = 6.2%). If the build warns of a unit it could not tell, say so.
- The guidance log (block 4): how many guides, the newest, and whether our forecast sits inside the latest range.
- Every warning, and which yellow cells were kept (`users_kept`, `overrides`).
- That nothing here is a verdict: the tab shows where we differ from whom; /model-valuation and /write-pitch decide
  what it means.

## Reruns
A rerun rebuilds every link and vendor number from the files now in the folder and keeps the yellow cells (the four
thresholds and every mapping override) by label and line id. A new vendor export: file it with /collect-documents,
then rerun. After each print: rerun /model-update first, then this.
