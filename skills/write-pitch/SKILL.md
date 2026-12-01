---
name: write-pitch
description: Write the stock pitch for a company from everything the earlier skills produced - a long PowerPoint pitch deck, a core deck (slides 1-10), a 2-page pitch sheet, a Markdown copy, and SUM's write-pitch boxes. An agent (pitch-analyst) reads the filings and street research, the earlier agents' reasoning, the valuation / short / earnings notes, a digest of every tab of the model and pictures of its charts; keeps a plate file; makes the call (Long / Short / Watch) from Valuation's and Short Check's verdicts against the Valuation tab's hurdles (a Long must clear both the IRR hurdle and the buy R/R), overriding only with cited evidence; and writes the pitch plan with every number anchored to a cell, a research line or a calc. A second agent plays the PM and attacks the draft; the analyst concedes or defends with evidence. Code checks the structure, the call against the hurdles and every number and quote, builds the decks, the sheet and the PDFs, and writes only the empty (or still its own) SUM boxes: thesis summary, trading plan, valuation thoughts, buy and no-brainer prices, management contact. Each run also writes the plate as the brain's front page (Brain/plate.md) and adds a thesis version to Brain/thesis.md; the decks are rebuilt only when the call changed, the buy price moved more than 10% or the user asks (--deck). Takes a /track-review note (--review-note). Works for any listed company. Run after /model-summary; rerun each print. Use when the user runs /write-pitch TICKER or asks for a pitch, a pitch deck or an elevator pitch.
---

# /write-pitch

Writes the pitch: what we think, why the Street is wrong, what it's worth and how we get paid. **Any company**:
nothing here is specific to one stock. Explain everything in plain English, and tell the user every judgment call
(yours, the analyst's and the PM's).

```bash
SK="<this skill's base directory>/scripts"      # the base directory is shown when the skill loads
SKILL="<this skill's base directory>"           # absolute: it fills {SKILL} in the assignments
MANUAL="$(cd "<this skill's base directory>" && pwd -P)/../../manual"   # the house manual: core.md, rules.md (resolves a symlinked install)
LIBB="$(cd "<this skill's base directory>" && pwd -P)/../../lib/brain"  # the brain's code (shared: manual/brain.md)
```
Usage: `/write-pitch TICKER [--deck] [--review-note PATH] [--review-plan PATH]`. `RN` = the `--review-note` path and
`RP` = the `--review-plan` path (the thesis reviewer's `review_plan.json`), each made absolute
(`RN="$(cd "$(dirname "<path>")" && pwd -P)/$(basename "<path>")"`; the agent and the scripts run elsewhere), or
empty. /track-review passes both, so the pitch that ends a re-underwrite is made with the review in hand. `--deck`
builds the decks even when nothing material changed (Step 8's deck rule).
Skills and agents are named here without a prefix. Installed as a plugin, Claude Code lists them as `buyside:<name>`.

There is **no approval pause**: the analyst decides, a PM agent attacks it, code checks every number, and the report
tells the user every call. The only change to the model is SUM's write-pitch boxes, and only the ones that are empty
or still hold what the last run wrote; anything the user typed stays.

**Keep no model copies.** From Step 4 on, the run holds copies of the model (`$MW/values`, later `$MW/out.xlsx`, and
`$W/build` with the decks drawn from them). On every stop or abort after Step 4, for any reason (a failed check, a
verify problem, a changed checksum, the user calling it off, a look-step fault you can't fix), first run
`rm -rf "$MW/values" "$MW/out.xlsx" "$W/build"`, then tell the user.

## Requirements
- Python 3 with openpyxl, python-pptx, python-docx, PyMuPDF and Pillow, installed for the system `python3` (every
  script runs with `python3 -I`, which ignores `pip install --user` packages); pytest to run the tests.
- LibreOffice (see the README's setup for your platform) for the recalculation, the tab pictures and the PDFs.
- The model needs MOD with a forecast, DCF, Multiples, Valuation and SUM; the research folder needs the filings and
  street research reports. Short Check (needed for a short call), Earnings, Consensus, the industry tabs, Filings
  Charts, Idio Chart and the valuation / short / preview / after-print notes are used when present.

## Step 1: Preflight
`python3 -I "$SK/preflight.py" --ticker <T>` (add `--model <path>` if the user names a model, `--research <dir>` if
the research folder is not `research_dir/<T>` from the settings file). It prints JSON. Set
`M` = `model`, `MD` = the model's folder, `R` = `research`, `P` = `pitch_dir`, `W` = `work`, `MODE` = `mode`
(`first`, or `rerun` when an earlier plate exists), `PLATE` = `plate` (always `$R/Brain/plate.md`: the plate is the
brain's front page), `OLD_PLATE` = `old_plate` (`$R/Brain/plate.md` once a pitch wrote it, else the old
`$W/plate.md`, else null) and keep `optional_missing` and `warnings`.
`MW="$MD/_model_work/write-pitch"` (the model copies and the SUM record go here, per the house rule; the research
artefacts stay in `$W`). `mkdir -p "$W" "$MW"`.
- `status` = `stop`: tell the user, in plain English, each `missing` item and its `fix` (the skill to run, or the
  `python3 -m pip install ...` line for a Python package that does not import under `-I`), and the
  `stale` quarter and its `fix` if set: either Px Events shows a quarter already reported that MOD still forecasts
  (run /model-update, then /model-valuation and /model-summary), or MOD's newest quarter was reported after the last
  valuation note or the last finished SUM build (rerun /model-valuation, then /model-summary). Stop.
- Tell the user every `warnings` line (e.g. freshness could not be checked) and the `optional_missing` list.

## Step 2: Lock and checksum
1. If `~$<model file name>` exists next to `M`, ask the user to close Excel and wait.
2. `SHA=$(shasum -a 256 "$M" | cut -d' ' -f1)`: keep it for Step 10. Never write to `M` before then; keep no backup
   copies.

## Step 3: Ask the user
One AskUserQuestion: "Any notes, views or primary research for this pitch (expert calls, channel checks, management
conversations, an angle to test)?" Write what they say, as they said it, to `$W/user_notes.md`. If they have none,
`rm -f "$W/user_notes.md"` (an old run's notes must not pass as new) and use `none`.

## Step 4: Digest and tab pictures
Clear what an earlier run left: `rm -rf "$MW/values" "$MW/out.xlsx" "$W/look" "$W/build" "$W/unverified.json" "$W/anchor_problems.json"`.
```bash
V=$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import lo; print(lo.recalc(sys.argv[2], sys.argv[3]))' "$SK" "$M" "$MW/values")
python3 -I "$SK/digest.py" --values "$V" --out "$W/digest.md"
python3 -I "$SK/render_tabs.py" --values "$V" --out "$W/tabs"
```
`lo.recalc` makes a recalculated copy of the model in `$MW/values/` (a minute or two; the model is only read).
`digest.py` writes every tab's text, notes and numbers with their cells; `render_tabs.py` writes PNG tiles of every tab
and `$W/tabs/index.md`. `$V` stays until Step 10 (the checks read it); then it is deleted.

## Step 5: The analyst
0. The brain:
   1. `python3 "$LIBB/pages.py" ensure --ticker-dir "$R" --ticker <T>` (creates `$R/Brain/` and its skeleton the
      first time; never touches a page that exists).
   2. The old plate moves in: if `python3 "$LIBB/pages.py" plate-written --file "$PLATE"` prints
      `{"written": false}` (still the skeleton's seed) and `$W/plate.md` exists, `cp -p "$W/plate.md" "$PLATE"`
      (`-p` keeps its date for 5.1). From here on a rerun's `OLD_PLATE` is `$PLATE`.
   3. `python3 "$LIBB/pages.py" snapshot --brain "$R/Brain" --out "$W/brain_snap"` (the brain as it was before the
      analyst ran; Step 9b checks against it).
1. Reading list: `python3 -I "$SK/reading_list.py" --research "$R" --model-dir "$MD" --work "$W"`; on `rerun` add
   `--since <SINCE> --plate "$OLD_PLATE"` (the old plate is listed first, then only what changed since it). `SINCE`
   is the date of the newest thesis version (the first `date` that `python3 "$LIBB/pages.py" versions --brain
   "$R/Brain"` prints: the last decision, whatever touched the plate since); only when there is no version, the old
   plate's file date, `date -r "$OLD_PLATE" +%F`. With a review note add `--review-note "$RN"` (listed right after
   the plate). It prints the numbered list in the spec's reading order and a "Missing (optional)" section. Tell the
   user what is missing.
2. Fill `$SKILL/references/assignment.md` into `$W/analyst.assignment.md`. Replace every `{KEY}`:

   | Key | Value |
   |---|---|
   | `{TICKER}` | the ticker |
   | `{COMPANY}` | `company` in `$R/_manifest.json` if present, else the ticker |
   | `{AS_OF}` | today, YYYY-MM-DD |
   | `{MODE}` | `MODE` |
   | `{SKILL}` | `$SKILL`, the absolute skill folder (the agent runs elsewhere; a relative path points nowhere) |
   | `{MANUAL}` | `$MANUAL`, the house manual folder (absolute; the agent reads its `core.md` first) |
   | `{WORK}`, `{RESEARCH}` | `$W`, `$R` (absolute) |
   | `{DIGEST}`, `{TAB_INDEX}` | `$W/digest.md`, `$W/tabs/index.md` |
   | `{READING_LIST}` | reading_list.py's whole output |
   | `{OPTIONAL_MISSING}` | preflight's `optional_missing`, comma-separated, or `none` |
   | `{PLATE}` | `$PLATE`, the plate the analyst writes (the brain's front page) |
   | `{OLD_PLATE_OR_NONE}` | `` `$OLD_PLATE` `` on `rerun` (after 5.0 always `$PLATE` itself), else `none` |
   | `{REVIEW_NOTE_OR_NONE}` | `` `$RN` `` (the /track-review note), else `none` |
   | `{USER_NOTES_OR_NONE}` | the text of `$W/user_notes.md`, or `none` |

   Then `grep -o '{[A-Z_]*}' "$W/analyst.assignment.md"` must print nothing.
3. Dispatch the `pitch-analyst` agent (model opus) with: "Read `$W/analyst.assignment.md` and follow it exactly."
   (the absolute path). Keep its id: it gets the PM review and the check problems later. Wait for `PLAN WRITTEN`.
   Relay its five lines to the user briefly (the call, the most important thing, base / risk and R/R with the
   3-year IRR, buy and no-brainer prices, the weakest part).

## Step 6: The PM
1. Fill `$SKILL/references/pm_assignment.md` the same way into `$W/pm.assignment.md` (it uses `{TICKER}`, `{WORK}`,
   `{RESEARCH}`, `{DIGEST}`, `{SKILL}`, `{MANUAL}`, `{PLATE}`); the grep must print nothing.
2. Dispatch a second, separate `pitch-analyst` agent (model opus) with: "Read `$W/pm.assignment.md` and follow it
   exactly." Wait for `REVIEW WRITTEN`; tell the user the verdict line.
3. SendMessage the analyst (by its id): "The PM review is in `$W/pm_review.md`; follow 'When you get the PM review'
   in your assignment." Wait for `PLAN REVISED`; tell the user the call now and the challenges left standing.

## Step 7: Checks (at most 2 rounds back to the analyst)
1. The verdicts and hurdles: `python3 -I "$SK/labels.py" --values "$V"`. It reads, by their labels in column A
   (values in B), Valuation's "Overall verdict (the agent's call: Buy / Hold / Sell)" (empty = Hold), Short Check's
   "Verdict (agent's call)" (else "Verdict (the rule)"; no tab = none), and Valuation's "IRR hurdle", "Buy at R/R"
   and "Table-pound at R/R", and its "IRR: years" (the IRR horizon). It prints JSON whose keys are plan.py's flags;
   pass each non-null one. Keep its `notes` for the report (each is a fallback the user must hear).
2. Run both, anchors.py first:
   ```bash
   python3 -I "$SK/anchors.py" --plan "$W/pitch_plan.json" --values "$V" --research "$R" --json "$W/anchor_problems.json"
   python3 -I "$SK/plan.py" --plan "$W/pitch_plan.json" --valuation-verdict "<valuation_verdict>" \
       --short-verdict "<short_verdict>" --irr-hurdle <irr_hurdle> --buy-rr <buy_rr> --pound-rr <pound_rr> \
       --irr-years <irr_years> --anchor-problems "$W/anchor_problems.json"
       # with a review: add --review-note "$RN" --brain "$R/Brain", and --review-plan "$RP" if set
   ```
   Each prints one problem per line (or `anchors OK` / `plan OK`) and exits 1 on any. anchors.py rewrites
   `$W/anchor_problems.json` on every run (`[]` when it finds none; Step 4 cleared the last run's), so plan.py always
   reads this round's. anchors.py also checks that each catalyst-calendar `source` prints its event's date ([A6])
   and that each ways-to-win `evidence` points at a real line or cell ([A7]). plan.py checks the thesis-content
   fields' shape: the six-month catalyst calendar on slide 10 ([R25]: at least two events within six months of
   `as_of`, up above 0 and down below 0 with a twelve-word reason, a dating source), the ways to win ([R26], 1-3)
   and the stress test, the pre-mortem ([R27], 3-5). plan.py checks the call against the hurdles: a Long must clear both the IRR hurdle and the buy
   R/R, and it reports [R20] when that check rests on a number anchors.py could not prove. The plan's
   `hurdle_override` (a reason and evidence) waives the hurdle check; it is separate from `override`, which permits a
   call that differs from the Valuation verdict.
3. Problems → SendMessage the analyst: "Code found these problems; follow 'When you get check problems' in your
   assignment." and paste every line of both. Wait for `PLAN REVISED`; run both again. At most 2 rounds.
4. After round 2:
   - plan.py problems stop the run: tell the user each one in plain English and build nothing. The model is
     untouched. Delete the model copies: `rm -rf "$MW/values" "$MW/out.xlsx" "$W/build"`.
   - anchors.py problems: `cp "$W/anchor_problems.json" "$W/unverified.json"`. build_deck.py names each one as
     UNVERIFIED in the speaker notes of the slides that use it (nowhere on the slide face; a calendar date on slide
     10, a ways-to-win evidence on slide 4), and the report lists every one. With none, make sure no old file is left:
     `rm -f "$W/unverified.json" "$W/anchor_problems.json"`.

## Step 8: Build
0. The deck rule (U-12): `python3 -I "$SK/deck_rule.py" --brain "$R/Brain" --plan "$W/pitch_plan.json" > "$W/deck_rule.json"`
   (add `--deck` if the user passed it). It compares the plan with the last thesis version: decks are built on the
   first pitch, when the call changed, when the buy price moved more than 10%, or on `--deck`. `build` false: run
   only 8.1 and the `build_md.py` line of 8.2 (the Markdown copy, into `$B`), skip the decks, the sheet, the PDFs and
   Step 9.1-9.2, and move the Markdown copy into `$P` as in Step 9.3. The SUM boxes (Step 10) and the thesis version
   (Step 10b) always run.
1. Names: `python3 -I "$SK/names.py" --pitch-dir "$P" --ticker <T>` prints `long`, `core`, `sheet`, `md` as bare
   file names (no folder): `<date> <T> Pitch.pptx`, `<date> <T> Pitch (core).pptx`, `<date> <T> Pitch Sheet.docx`,
   `<date> <T> Pitch.md`. If any file of that set exists in `$P` it adds ` (2)`, ` (3)`… to every name: never
   overwrite an earlier pitch. Build into `$B` under those file names; Step 9 moves them into `$P`.
2. Build:
   ```bash
   B="$W/build"; mkdir -p "$B"
   python3 -I "$SK/build_deck.py" --plan "$W/pitch_plan.json" --template "$SKILL/assets/pitch_template.pptx" \
       --values "$V" --research "$R" --tabs "$W/tabs" --out-long "$B/<long name>" --out-core "$B/<core name>" \
       --sum-record "$MD/_model_work/write-pitch/sum_written.json"     # add --unverified "$W/unverified.json" if it exists
   python3 -I "$SK/build_sheet.py" --plan "$W/pitch_plan.json" --out "$B/<sheet name>"
   python3 -I "$SK/build_md.py" --plan "$W/pitch_plan.json" --pm-review "$W/pm_review.md" --out "$B/<md name>"
   python3 -I "$SK/export_pdf.py" "$B/<long name>" --out-dir "$B"      # and the same for the core deck and the sheet
   ```
   Each PDF lands next to its source with the same name. Code adds, from the plan: the ways to win under slide 4's
   thesis points; the catalyst calendar table on slide 10 (date, event, up, down, R/R = up ÷ |down|, up and down
   labelled "our estimate"); and, in the long deck only, a last slide "Pre-mortem: what kills it" from
   `stress_test`. The core deck stays slides 1-10. The pitch sheet's page 2 and the Markdown copy carry all three. Slide 2's buy and no-brainer prices are always the plan's
   (SUM's boxes still hold last run's until Step 10); if SUM holds a number the user typed instead, the slide's
   speaker notes say so ("SUM's Buy price box holds ... (typed by you); the pitch uses ...").

## Step 9: Look
1. `python3 -I "$SK/export_pdf.py" --pngs "$B/<long name>.pdf" --out-dir "$W/look/deck"` and the same for the
   sheet's PDF into `$W/look/sheet`. Read every PNG. Check the core deck's PDF has 10 pages (slides 1-10).
2. Look for text running out of its box, tables cut off, empty or unreadable charts, a picture in the wrong place, a
   sheet longer than 2 pages. Fix the cause: text too long goes back to the analyst (SendMessage the slide and what
   to shorten; then Step 7 again on the changed plan, but at most one more check round: Step 7's two-round limit does
   not restart, so after that round apply Step 7.4 and rebuild); a layout fault is the builder's to fix. Rebuild (Step 8.2)
   and look again. Never hand-edit an output. If you cannot make it right, stop: delete the model copies
   (`rm -rf "$MW/values" "$MW/out.xlsx" "$W/build"`) and tell the user what is wrong and on which slide.
3. When it looks right, `mkdir -p "$P"` and `mv -n` each file of `$B` (decks, sheet, Markdown, PDFs) into `$P`; then
   check `$B` is empty. `-n` never overwrites: a file left behind means one of that name appeared since names.py ran,
   so rerun names.py and move it under the new name.

## Step 9b: The brain check (before the model changes)
1. `python3 "$LIBB/check.py" --ticker-dir "$R" --before "$W/brain_snap" --writer pitch`. It must print `brain OK`:
   the analyst changed only `plate.md` (outside its `## Links` section, the librarian's), wrote no thesis version and
   edited no earlier one (code adds this run's in Step 10b, so `Brain/thesis.md` still holds exactly the versions
   `$W/brain_snap` holds), and left the position block (the user's) as it was.
2. Problems: code puts the brain back, no agent round: `python3 "$LIBB/pages.py" restore --brain "$R/Brain"
   --snapshot "$W/brain_snap"` restores every file but the plate's conclusions (the librarian's pages, `thesis.md`,
   the plate's Links) and prints what it restored. Run the check again. Tell the user in the report every problem
   and every file restored.
3. Still failing after the restore: stop before the model changes. Delete the model copies
   (`rm -rf "$MW/values" "$MW/out.xlsx" "$W/build"`) and tell the user every line; the files already moved into `$P`
   stand.

## Step 10: SUM boxes
```bash
python3 -I "$SK/sum_boxes.py" --model "$M" --plan "$W/pitch_plan.json" \
    --record "$MW/sum_written.json" --out "$MW/out.xlsx" > "$W/sum_boxes.json"
python3 -I "$SK/verify.py" --before "$M" --after "$MW/out.xlsx" --expect "$W/sum_boxes.json"
```
sum_boxes.py edits the XML of a copy (never openpyxl's save): a box is written only if empty or still equal to what
the last run wrote; anything else is the user's and stays. verify.py must print `verify OK` and exit 0: it proves
every other part of the workbook is byte-identical. Any problem: stop, do not copy, delete the model copies
(`rm -rf "$MW/values" "$MW/out.xlsx" "$W/build"`) and tell the user the problems in plain English.
1. If `written` is empty, the model needs no change: skip to 4.
2. If `~$<model file name>` exists next to `M`, ask the user to close Excel and wait until it is gone. Then
   `shasum -a 256 "$M"`: if it differs from `SHA`, the user saved meanwhile (perhaps while closing Excel): stop,
   delete the copies (`rm -rf "$MW/values" "$MW/out.xlsx" "$W/build"`) and tell the user to rerun /write-pitch.
3. Straight after the checksum, with nothing in between: `cp "$MW/out.xlsx" "$M"`.
4. `mv "$MW/sum_written.next.json" "$MW/sum_written.json"` (the record of what this run wrote, so the next run can
   tell the user's changes from its own).
5. Delete every copy of the model the run made (keep none): `rm -rf "$MW/values" "$MW/out.xlsx" "$W/look" "$W/build"`.
   Keep the plan, the PM review, the digest, the tab pictures, `unverified.json` and `sum_boxes.json`.

## Step 10b: The thesis version (only after Step 10 succeeded)
1. `python3 "$LIBB/thesis.py" from-plan --brain "$R/Brain" --plan "$W/pitch_plan.json" --kind <review when RN is
   set, else pitch> --pitch-md "<md name>"` (add `--review-note "$RN"` and `--review-plan "$RP"` when set). It prints
   `{"version": n, "notes": [...]}` (relay the `notes` to the user in Step 11: a pre-mortem or catalysts taken from an
   older plan's slides, or none in the plan): code renders the version from the plan (the call, the action, the price, the buy / no-brainer /
   trim levels, the thesis points, `thesis_status` against the previous version's points, the key drivers as the
   reviewer judged them, the risks and tripwires, the pre-mortem, the catalysts, links to the review and the pitch)
   and inserts it above the earlier ones, which it never edits. The same plan applied twice adds nothing, so a
   resumed run may repeat this step.
2. `rm -rf "$W/brain_snap"`.

## Step 11: Report
Tell the user, in plain English:
- The call and the action, and any override of the Valuation or Short Check verdict with its reason and evidence
  (`override` in the plan); labels.py's `notes` (an empty verdict read as Hold, a rule verdict used, a house hurdle).
- Whether the hurdle check was waived: if the plan has a `hurdle_override`, say so plainly (a Long normally must clear
  both the IRR hurdle and the buy R/R) with its reason and evidence.
- The most important thing, the three thesis points, the two risks, the 12-month base / risk and R/R, the 3-year IRR,
  the buy and no-brainer prices.
- The catalyst calendar (each date, event, our up / down and the R/R; say if one catalyst's R/R carries the pitch),
  the ways to win, and the pre-mortem's items with their probabilities: up, down and the probabilities are the
  analyst's estimates, not reported numbers.
- The PM's verdict (pass to IC / not good enough yet / kill), what the analyst conceded, and every challenge left
  standing (they are on the "PM challenges" slide and the hard questions).
- The deck rule (`$W/deck_rule.json`): decks built and why, or "decks as of <last deck date>; <why>" (the date of the
  newest `* Pitch.pptx` in `$P`) when only the Markdown copy was written.
- The file paths in `$P`: long deck, core deck, pitch sheet, Markdown copy and their PDFs (or the Markdown copy alone); the plate at `$PLATE` (the
  brain's front page), the new thesis version's number (`Brain/thesis.md`), and the brain check's result (every
  problem and every file Step 9b restored).
- On a review (`RN` set): each thesis point's status, ours and the reviewer's, and every point where the analyst
  differs from the reviewer, with its reason.
- The anchors result, and **every UNVERIFIED item** (`unverified.json`: the number, quote, calendar date or
  ways-to-win evidence, and why it failed). The
  run is not done until the user has seen them.
- SUM boxes: written (`written`), kept because the user typed in them (`kept`), left alone (`skipped_null`), not
  found (`missing`: rerun /model-summary), and sum_boxes' `warnings`; or that the model was not changed.
- **Every SUM box that now holds an UNVERIFIED number**: for each box in `written`, take the `{key}`s in the plan's
  `sum_boxes` text for it; any key that is a `key` in `unverified.json` means a box in the user's model holds an
  unchecked number. Name the box, the number (`shown`) and why it failed, so the user can check or clear it.
- Every judgment call: each entry of the plan's `notes`, your own (fixes in the look step, anything shortened).
- Every `WARNING` line build_deck.py (and the other build scripts) printed, e.g. a chart or table left out because
  its data was not found.
- The missing optional inputs (preflight's `optional_missing` and the reading list's "Missing" section) and
  preflight's `warnings`.
- Next steps: rehearse with the pitch sheet (the 20-second pitch, the 3-minute script, the hard questions); rerun
  /write-pitch after the next print (after /model-update, /model-valuation and /model-summary); open the model in
  Excel, where SUM recalculates.
