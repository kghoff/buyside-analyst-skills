# model-resegment notes

Why things are the way they are. Read before changing scripts.

## Origin
- Roster N9 (2026-11-30). The book, The Model › Step 6 and the Rest (R-125): keep the old reporting, mark where it
  ends, layer the new below, drive the model off the new. Spec `docs/superpowers/specs/2026-11-30-model-resegment-design.md`,
  plan `docs/superpowers/plans/2026-11-30-model-resegment.md` (local).
- Decisions (user): a standalone skill, not a model-kpis mode or a model-historicals extension (historicals keeps
  revenue as one row and owns no segment rows); mechanical, with the forecast re-plan handed to /model-forecast.

## Where segments live, and why the build inserts instead of rebuilding
- Segment rows are model-kpis rows (KEY OPERATING METRICS). model-forecast's plan often moves them into REVENUE BUILD
  (`move_rows`), extends them with formulas (`{pyq:<key>}*(1+growth)`) and sums them in `revenue_identity`.
- `kpi_build.py --replace` deletes and rebuilds KEY OPERATING METRICS: on a finished model it would wipe forecast
  cells and every outside link into those rows. So layer.py inserts rows at the XML level with model-forecast's
  `xledit.insert_rows` (every reference on every tab, chart and name follows) and never rewrites existing cells
  except the old rows' labels.
- layer.py imports model-forecast's `build` module from its folder for its row, note and style helpers
  (`_remap`, `_part`, `_cell_attr`, `_section_end`, `_add_notes`, `_ensure_r_ns`), as model-forecast's `move_rows.py`
  does. A change to those helpers' signatures breaks this skill: its tests run them.
- The script is `layer.py`, not `build.py`, so it never shadows model-forecast's `build` on `sys.path`.

## The old rows
- Kept with history and forecast; only the label gains " (old)" and a note ("Re-segment: reported through <last> ...").
  Their forecast still drives revenue until /model-forecast re-plans, so the model balances in between.
- Renaming a label renames its row key, so `sync.py stage` renames the key everywhere the forecast plan names it
  (exact strings and `{<key>}` / `{x:<key>}` template references, as model-forecast's methods.TOKEN reads them; a
  longer key that starts the same is another row). Without it,
  the next /model-update roll or /model-forecast run fails on a missing key.
- model-kpis' `kpi_plan.json` gets the old labels marked and the new metrics appended (with their values), so a
  later model-kpis rerun keeps the rows.

## The new rows
- No splicing (decided): the new rows carry what the recast and later documents print; earlier periods stay blank.
  MDT's FY21 change was handled the same way by model-kpis at build time.
- Values go through model-kpis' own snippet / reader / check path, called from its folder: the same number-on-line
  gate as every KPI. `prefer_restated: true` on every new metric: for a re-segment the newest basis is the point,
  and a segment name that existed before with another scope (MDT's Specialty Therapies) must not take its old figure.
- **The old-basis gate (review, 2026-11-30).** `prefer_restated` alone was not enough: model-kpis' `choose()` ranked a
  document with no period in its name (a recast, "2026-12-01 X segment recast") BELOW every dated one, so in a
  conflict the quarter's own old-basis release would win. Fixed in model-kpis the same day (`newness`: a date-named
  document is placed on the release calendar). layer.py's `old_basis` stays as the second gate: it refuses any
  accepted value whose document (`_docper`) reports a period before `effective`, which still catches a period where
  the ONLY figure a reader found is old-basis; the skill removes those periods and reruns kpi_check.
- `kpi_check.py --built` is not used: it looks only inside KEY OPERATING METRICS, and the new rows may sit in REVENUE
  BUILD. verify.py's `typed` does the after-build check wherever the rows are.
- An old key with a duplicate number ("Label #2") is refused by plan_check: renaming it would hand the other row the
  plain key, and the forecast plan's references would point at the wrong row.
- With no old rows, the plan must name an existing section (a missing one is an error, never a silent switch); the
  new rows take their look from the section's last ordinary line and the growth rows get a % format.
- R-143 growth shading: when the model carries model-ratios' shading, layer.py re-applies it (`cf.plan` / `cf.fix`
  by row label, model-ratios' own rules only) in a subprocess, since model-ratios' `xlsx` is not model-forecast's.
- Growth rows copy the old block's pattern (the growth labels under its first row); with no old block, all three.
  Formulas only where both periods hold something (model-kpis' HasData rule).

## Verify
- Values unmoved: model-forecast's `xlverify.compare` on LibreOffice recalculations, with the insert and the written
  cells. The tie: segment revenue rows (+ reconciling rows the plan names) = MOD's Revenue in every reported period
  where every term holds a number, within half a printed unit per term plus one for Revenue (four times the terms for
  a full year). Only revenue must tie; profit rows have corporate and eliminations no plan can promise.

## A profit-only change (decided by the user 2026-11-30, found on the MDT trial)
- MDT FY26: Diabetes stopped being a reportable segment from Q4 FY26, but releases still print its revenue; only
  segment profit moved (into "Other operating segments"). No new revenue row exists, so the tie has nothing to prove.
- The plan then cites the line showing revenue reporting is unchanged (`revenue_unchanged`); plan_check checks the
  quote is on it and refuses it beside new segment revenue rows; verify skips the tie and says why (`tie`). Everything
  else (the "(old)" row, checked new rows, values unmoved, plan sync) is unchanged.
- Not covered: a business that keeps its row name but changes scope (MDT Q1 FY27's product-line move between
  Surgical & Endoscopy and Neuromodulation, prior periods recast). That is a recast of existing rows, a model-kpis
  rerun with prefer_restated, not new rows.

## track-review
- `handled.json` (`_model_work/resegment/`) lists the stems of every file in Segment Recasts/ at the run (the reader
  was shown them all; an uncited second copy must not stop every later review) plus those the plan cites, and the
  quarters whose /model-update stop led here; track-review's `resegment.py` skips them, so a re-segment carried
  into the model no longer ends every later review. A new recast file still stops it.
