# model-industry: notes

Not read at runtime. Read before changing the scripts.

## Pieces

| Script | Job |
|---|---|
| `lines.py` | the 25 condensed lines, MOD label patterns, XBRL field map, sign convention |
| `fiscal.py` | fiscal → calendar year (most months; end − 15 days for 52/53-week years); undoes the XBRL tool's Jan/Feb relabel (tag + 1) so every year lands on its true period end; guessed ends snap to the 10-K filed within 10 days |
| (upstream) | edgar-xbrl-financials fixed 2026-11-26 (uncommitted there): Jan/Feb years labelled by end-date year per year (fiscalProfile / annualByLabel), double-tagged 10-Ks kept as their own years, Kroger's cost / FIFO-less-LIFO inventory / payables tags, retail inventory tags (GO, NGVC). fiscal.py follows those labels; gapfill.py stays as the safety net for older tool output |
| `gapfill.py` | from SEC companyfacts (cached by fetch.py): a year the tool dropped (the SEC tags two 10-Ks alike: Kroger, Albertsons) rebuilt by period end with the tool's own tags; a field its map misses (Kroger's merchandise costs ex-D&A, FIFO less LIFO inventory, payables) from a short alternate-tag list. Every fill is named in the cell note and in assemble's warnings |
| `sec_fetch.mjs`, `fetch.py` | filing lists, XBRL engine runs, peer 10-K Markdown (cached in `Industry P&L/peers/`) |
| `sources.py` | MOD-style models by label |
| `segments.py` | segment-note snippets for the reader; printed-on-the-line check |
| `assemble.py` | everything → `industry.json` (link / typed / est per cell, with notes) |
| `compute.py` | Python prototype of every number (rules table in the plan) |
| `charts.py` | house-style chart XML (the FCF chart look) |
| `build.py` | the two tabs, formulas, charts (raw XML) |
| `verify.py` | LibreOffice recalc vs prototype, errors, byte identity, PNG |
| `xlsx.py`, `lo.py` | copies of model-price-history's (xlsx adds merged cells) |

## Decisions (house defaults)

Division players: option A (disclosed + parent × revenue share). Annual, 10 years, history only. Peer files inside
the subject's folder. Pause to confirm peers. Read only the industry / competition sections of the filings research and the street research.
Two peer sets side by side: `--label` suffixes the tab names (build.set_label; verify reads build.TABS), each set in
its own work folder; the cross-reference check matches this run's exact names, so the other pair's own links don't
trip it. `revenue_only` segment peers (SFM run: Whole Foods via Amazon's "Physical stores" line) get no estimates:
the parent is all of Amazon, so parent x share would put AWS's margin on a grocer.
Charts 1–6 (asset growth, working-capital days and FCF-margin charts cut for now). How-to-read notes on charts 3
and 6 only. Chart style = Idio Chart.

## Known limitations

- No acquisitions line (the XBRL engine has no field).
- Segment operating profit is before corporate costs, so segment margins run high; the block header says so.
- Estimated taxes / net income use the parent's revenue share, not the segment's profit share.
- XBRL values are the engine's (latest-filed comparatives), not each year's as originally reported.
- ROIC is the condensed approximation: cash + receivables + inventory + PP&E + G&I − payables & accrued.
  Since 2026-11-28 two rows follow it on every company and the industry (R-069): "ROIC ex cash" (cash & short-term
  securities out) and "ROIC tangible, ex goodwill & intangibles" (G&I out), each on the averaged capital like ROIC.
  The condensed lines allow both: cash and G&I are their own lines. Formulas take the line out of the invested-capital
  row inline (no extra IC rows). The ROIC chart and the peer table still show the house ROIC only.
  `compute.py` carries `ic_xc` / `ic_t` (no rows) and `roic_xc` / `roic_t`; tests in test_compute / test_build. The
  slow LibreOffice recalc-vs-prototype tests were not run in that build round (shared LibreOffice); run
  `bash run-tests.sh --full` before merging.
- Industry gross / EBITDA / FCF margins divide by total industry revenue; a company missing COGS (or D&A, CFO) adds revenue but no profit, which understates the margin.
- Charts use twoCellAnchor (9 columns x 20 rows each): LibreOffice draws empty rows shorter than 16 pt, so fixed-size anchors overlapped the notes.

## SFM run (2026-11-26): two peer sets

Broad: SFM (MOD), KR, ACI, NGVC, GO, COST (XBRL whole), WMT Walmart U.S. (segment, 152 estimated cells), AMZN
Physical stores (revenue_only). Regionals (`--label Regionals`): SFM, NGVC, GO, WMK, IMKTA, VLGEA, BJ. Found: the
tool relabels Jan/Feb year-ends (fiscal.py); the SEC double-tags some 10-Ks so the tool drops a year (KR 2024, ACI
2021; gapfill.py); the tool's map misses Kroger's cost / inventory / payables tags (gapfill ALT); companies without
SEC fiscal tags (IMKTA, VLGEA) need the 10-K-date snap or every year looks like a gap. Verify PASS: 3,368 + 2,907
cells. 2025: broad industry revenue 1,026,411, SFM share 0.9%; regionals 48,895, SFM 18.0%.

## DXCM baseline (2026-11-09, on a copy in /tmp/ipnl_dxcm)

Peers: DXCM (MOD), ABT Diabetes Care (XBRL parent; revenue only, a product line inside Medical Devices), MDT Diabetes
(MDT_model.xlsx parent; segment revenue, operating profit (EBITA to FY2019), depreciation, assets, and FY2023-25
expense lines), SENS (XBRL). Excluded: Roche, Chinese makers. Times: fetch 12 s (10 ABT 10-Ks), segment reader ~90 s,
assemble + build + verify ~7 s. Segment check: ABT 9, MDT 52 accepted, 0 rejected, 2 MDT recast conflicts (newest
wins). Estimated cells: ABT 189, MDT 174. verify PASS, 2,366 cells, 0 failed. 2025: industry revenue 15,807; DXCM
share 29.5%, ABT 50.6%, MDT 19.7%, SENS 0.2%.
Found: the XBRL engine returns a component revenue tag for SENS 2019-2022 (us-gaap:Revenues is right) -> overrides.
ABT Diabetes Care revenue is only printed from FY2017, so 2016 is DXCM + MDT + SENS (share chart steps in 2017).
MDT's FY2026 10-K drops Diabetes as a segment (MiniMed IPO, March 2026); FY2026 revenue comes from the sales table.

## Formatting (house style, from hand edits to the DXCM tabs)

Industry P&L: 22 pt title row; navy header row (A:last year, white bold); the industry block's Income statement /
Balance sheet / Cash flow rows are blue bands (0070C0, white bold) across the row, company blocks stay plain;
INDUSTRY ANALYSIS is a navy band; year columns 13 wide; notes in rows 2-3 on one line (no wrap); each company's
header note wrapped in column B, 16 pt per ~50 characters. Industry Comparison: zoom 117, column A 9 and B:T 13
(the charts span cells, so they grew), 22 pt title row, 34 pt peer-table header. Two calls beyond those edits: column
C (the first year) is 13 too (it was left at 11), and the Senseonics header row gets the same height rule.
