---
name: financial-model
description: Build a company's base financial model in one command - 10 years of quarterly and annual income statement, balance sheet and cash flow in Excel (TICKER_model.xlsx), with growth, margin, return, leverage and free cash flow rows under each line, the company's GAAP to non-GAAP reconciliations and its own operating metrics (subscribers, backlog, same-store sales...), every number taken from an SEC filing or earnings release. Collects only the 10-Ks, 10-Qs and earnings releases it needs from SEC EDGAR; no keys or accounts. US commercial and industrial companies; not banks, insurers or REITs. Use when the user runs /financial-model TICKER or asks for a financial model, a historical model or a quarterly model of a company.
argument-hint: TICKER
---

# /financial-model

Builds `<TICKER>_model.xlsx` from nothing, in four stages: collect the documents, build the statements, add the
analysis rows, add the non-GAAP and operating metrics. The scripts do the mechanical work and the checking. Your job
is the judgment, and telling the user every call you made. Explain everything in plain English: the reader may be new
to Claude Code.

**This skill never stops to ask the user a question about the model.** It stops only when it cannot go on: the
first-run check (Step 0: Python or Node missing, a fix that fails), a model that already exists for the ticker
(Step 0), a ticker the SEC does not know or a foreign filer with no 10-K (Stage 1), a bank, insurer or REIT, no
filing that could be read (Stage 2), and a model file open in Excel.

`$ARGUMENTS` is the ticker; call it `TICKER` (upper case).

## Step 0: Set up and check the machine

```bash
[ -n "$ZSH_VERSION" ] && setopt sh_word_split               # zsh: run a two-word $PY (py -3) as a command, as bash does
BASE="$(cd "<this skill's base directory>" && pwd -P)"      # the base directory is shown when the skill loads
if [ -d "$BASE/steps" ]; then STEPS="$BASE/steps"; else STEPS="$BASE/.."; fi
PY=""; for c in python3 python "py -3"; do $c -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" 2>/dev/null && { PY="$c"; break; }; done
echo "STEPS=$STEPS"; echo "PY=$PY"; command -v node >/dev/null 2>&1 && echo "NODE=ok" || echo "NODE=missing"
```

Shell variables and options do not survive between commands: begin **every** command in this skill with
`export PYTHONUTF8=1; [ -n "$ZSH_VERSION" ] && setopt sh_word_split; BASE=...; STEPS=...; PY=...`, pasting the values
printed above (quote each value: `PY="py -3"`), not the lines that found them. Always write `$PY` without quotes
when running it.

- `PY` empty: Python 3.10 or later is missing. Tell the user to install it (macOS: `brew install python`, or
  python.org; Windows, in PowerShell: `winget install 9PNRBTZXMB4Z -s msstore`), open a new terminal and run the skill
  again. Stop.
- `NODE=missing`: tell the user to install Node (macOS: `brew install node`, or nodejs.org; Windows, in PowerShell:
  `winget install OpenJS.NodeJS.LTS`), open a new terminal and run the skill again. Stop.
- Otherwise run `$PY "$BASE/scripts/preflight.py" --python "$PY"`. For each problem it lists:
  - `openpyxl`, `node packages`: tell the user in one line what is being installed and why, then run the `fix` command.
    npm's "vulnerabilities" or "deprecated" warnings are normal and change nothing; do not run `npm audit fix`.
  - `node`, `settings file`: show the user the `fix` and stop.
  - `sec contact`: ask the user for their name and email in one sentence ("The SEC asks automated tools to say who
    is asking; your name and email go only to sec.gov"), then run
    `$PY "$BASE/scripts/preflight.py" --set-contact "<name> <email>"`.

  Run the check again until it prints `"ok": true`.

  If a `fix` command fails, show the user its error, try it once more, and if it fails again stop; never loop. One
  known case: when the `openpyxl` install answers "externally-managed-environment" (Homebrew's Python refuses a
  plain install), tell the user, then run the same command with `--user --break-system-packages` added. If
  preflight itself exits with a sentence instead of JSON (the skill's folders are incomplete), show it and stop.
- **Then check for an existing model.** This skill only builds a new model and never changes an existing one:

  ```bash
  $PY "$STEPS/model-ratios/scripts/locate_model.py" --ticker TICKER; $PY "$STEPS/../lib/settings.py" research_dir
  ```

  The last line printed is the research folder. If the first answer is `"status": "found"` and its
  `model_dir` is the `TICKER` folder directly inside that research folder, stop. Tell the user in one sentence: a
  model already exists (give the `model` path), this skill only builds a new model and never changes an existing
  one, and moving or renaming that file lets the skill build again. Any other answer (`"build"`, or a model found
  somewhere else): go on.

## How the stages are written

Each stage below follows a stage file: `$STEPS/<stage>/STEPS.md` if it exists, otherwise `$STEPS/<stage>/SKILL.md`.
Read the stage file in full before starting that stage, then follow it with these changes, which always win:

- Where a stage file says `<this skill's base directory>`, `<this skill's folder>` or `<skill>`, use
  `$STEPS/<stage>`; so its `SKILLS` is `$STEPS` and its `SK` is `$STEPS/<stage>/scripts`. A bare relative path in a
  stage file (one that starts `scripts/`, `assets/` or `reference/`) is inside `$STEPS/<stage>/` too.
- The stage files reuse short names (`T`, `M`, `W`, `SRC`, `SK`) with their own meanings: one sets `T` to a folder,
  the others write `<T>` for the ticker. Set them as each stage file says, at the start of that stage, and carry
  none over from the stage before. Where a stage file writes `<TICKER>` or `<T>` for the ticker, it is `TICKER`.
- Where it says `python3`, run `$PY`.
- Never call the Skill tool and never tell the user to run another skill. The stage before has already run.
- **Where it says stop and ask the user, decide and write the decision down instead**, as set out per stage below.
- Never add or change a number to force a tie or pass a check, and never hand-edit the model. The scripts' own
  rounding entries (a difference of up to 3 units at the filing's own precision, put in that block's "Other" row)
  are not yours to make or remove: the scripts log each one and show it in orange.

## When a script fails: fix it on this machine

Filings come in more layouts than the scripts have seen, so a run can hit one they misread. When that happens, fix
the script in this skill's own folder and carry on: the user has no one else to fix it. Tell the user in one line
what broke and that you are fixing it, then fix it without asking.

**What to fix:**
- a script that stops with an error (a Python or Node traceback);
- a filing that still does not tie after its `label_overrides` (Stage 2), when the filing itself adds up and the
  script misread it: a statement heading it did not recognise, a line sent to the wrong row, a column or unit taken
  wrongly, a subtotal counted twice;
- a statement, table or row the script reports as missing, when the filing's Markdown has it;
- a verify failure that is not flagged, and a value a check rejects although it is printed on the cited line;
- a diagnostics suggestion the filings contradict (a stock split that did not happen or a wrong split ratio).

**What not to fix in a script:** a cause in the company's own filings, which the stage's `decisions.json` handles
(for example a 10-K that revised its own year while that year's 10-Qs were not: `recast_from`; a line better placed
in another row: `label_overrides`); a filing that really does not add up (flag it as the stage says); a company out of scope (bank,
insurer, REIT, foreign filer); a network error from sec.gov (wait a minute and run the same command again); a
document the company never filed.

**How:**
1. Find the cause before changing anything: open the filing's Markdown at the failing table and the script that read
   it. Read the stage's `NOTES.md` (`$STEPS/<stage>/NOTES.md`) first: it says why the scripts work as they do.
2. Make the smallest change that reads this layout **for any company**: a pattern, a rule, a guard, in
   `$STEPS/<stage>/scripts/`. Never name the company or ticker in code, never type a number from a filing, never
   loosen a tolerance or a check so that it passes, and never edit the model by hand. Change a check script
   (`verify.py`, `kpi_check.py`, `ng_verify.py`) only when the check itself is provably wrong, and say so in the
   report.
3. Add a test of a few lines that reproduces the layout to `$STEPS/<stage>/tests/test_local_fixes.py`, as the other
   test files in that folder do. Then run the stage's tests:
   `cd "$STEPS/<stage>" && $PY -m pytest tests -q -m "not slow" -p no:cacheprovider`. If pytest is missing, install
   it first (`$PY -m pip install --user pytest`; the same `--break-system-packages` case as Step 0). Every test must
   pass: the other tests are the layouts of earlier companies, and a fix that breaks one is the wrong fix.
4. Rerun the stage for this company from the step that failed (in Stage 2, from extract on). The fix must not lower
   the number of filings that tie, nor raise the number of verify checks that fail where verify has run.
5. At most 3 attempts per problem. If it is still not fixed, undo your changes to that file
   (`git -C "$BASE" checkout -- <file>`), go on as the stage says for an unfixed problem (flag the year, leave the
   section out), and name it in the report.
6. Add to `$BASE/LOCAL_FIXES.md` one entry per run (the date, the company, the stage, filings tied before and after
   all its fixes), with a bullet per fix: the file changed, what the filing printed, what you changed.

When this skill runs inside the full toolkit it came from (`$STEPS` is `$BASE/..`), that repository's own rules for
fixing a script apply instead of steps 3, 5 and 6.

A model this run built may be deleted and built again after a fix or a new decision (it is not the user's yet); a
model that was there before the run never is.

`git -C "$BASE" diff` shows every change made on this machine. If `$BASE` is not a git folder (the skill was copied
rather than cloned), copy a file into `$BASE/.local_backup/` before its first change, so it can be put back.

## Stage 1: Collect

```bash
node "$STEPS/collect-documents/scripts/gather.mjs" TICKER --base
```

Use the maximum timeout (600000 ms). If it times out, run the same command again; it resumes. The first output line is
`TICKER → DIR`: take `DIR` from it. A non-zero exit: show the user the error (an unknown ticker, a foreign filer with no
10-K) and stop. Note the `GAP` lines for the report: a missing earnings release costs nothing unless it is a Q4 one
(the fourth-quarter share count then comes from the next year's release) or the metrics stage needed it. There is no
stage file for this stage.

## Stage 2: The statements (stage file: `model-historicals`)

Follow its workflow, with these changes:

- **Locate:** if it answers `"gather"` after Stage 1, use `best` (a company with under 10 years of filings).
- **Extract** exits 1 when a filing does not tie to its own subtotals. Read `extract_report.md`, write
  `label_overrides` for the lines that explain it, and rerun. **At most 2 rounds** (overrides that only move a line
to a better row, as the stage file asks for every fold and fallback, do not count). A filing that still fails
  because the script misread it (see "When a script fails" above), or a statement reported missing that the
  filing has: fix the script, then rerun. Then go on whatever the result.
  Exit code 3 (a bank, insurer or REIT): tell the user this skill does not cover them, and stop.
- **Segment change** (diagnostics section A): do not stop. Keep every period as originally reported, and say so in
  the report.
- **Plan the build:** `$PY "$BASE/scripts/plan_build.py" --work "$W"`. Build with `--years <years>`. `years` of 0:
  tell the user which filings could not be read (`unread`) and stop; there is nothing to build. Everything it
  prints goes in the report:
  - `unread_recent`: filings newer than the last year built that could not be read. If the newest 10-K is one of
    them, the model ends at FY `last_fy`, a year early; an unread 10-Q there leaves a hole in the current year.
  - `stopped_at`: the filings missing from the first year left out. Those also in `stopped_unread` could not be
    read; the rest were never filed or not collected (a young company).
  - `untied` and `unread`: each period with its reasons.
- **Verify** with `--allow-untied`. Checks in a year with an untied filing come back "flagged": the model carries
  that filing's printed numbers, and the year is listed in the report as not verified. A real failure (not flagged)
  is fixed at its cause as the stage file says.

## Stage 3: The analysis rows (stage file: `model-ratios`)

Follow it, with these changes:

- The analysis sections cannot already exist on a model this run built, so its "exit code 2: stop and ask" does not
  apply. If it happens anyway, something is wrong: show the user the message and stop.
- The free cash flow and invested capital judgments use its defaults unless the filings clearly call for another
  choice; either way, say what was used.

## Stage 4: Non-GAAP and operating metrics (stage file: `model-kpis`)

Follow it, with these changes:

- The sections cannot already exist on a model this run built, so its "stop and ask to rebuild" does not apply.
- The discovery and reader agents read only what Stage 1 collected: 10-Ks, 10-Qs and earnings releases. Take the
  lines about decks, call transcripts and investor events out of the discovery prompt before sending it.
- Segment-level rows: only as the company reports them; where the segments changed, each period as reported.
- If the non-GAAP extract prints `NOT READ` (releases that print adjusted figures in a table the reader could not
  read), or finds no reconciliation although the releases print adjusted figures: carry the adjusted totals the
  releases print (adjusted operating income, adjusted EBITDA, adjusted net income, adjusted EPS) as operating-metric
  rows in the next step, so each value is still checked against its line, and say so in the report. Name the periods
  and measures that are in neither place under "Not verified".

## Step 5: Report

One message, in this order, in plain English:

1. **What was built:** the file's full path; the years and quarters; the sections.
2. **Not verified** (first, if any): each fiscal year with a filing that did not tie, and why; each filing that
   could not be read. If the newest year could not be read (`unread_recent`), say so first: "the FY X 10-K could
   not be read, so the model ends at FY `last_fy`". For the older years left out, say which reason applies: a
   filing could not be read (`stopped_unread`, name it), or the filings do not exist or were not collected.
   Then any `NOT READ` releases from Stage 4: "the company publishes adjusted <measures> in its releases, but in a
   table layout this skill cannot read, so the model has no non-GAAP rows for <periods>".
3. **Check results:** each stage's verify line.
4. **Every judgment call**, with the size of its effect: from `JUDGMENT_CALLS.md` and `ANALYZE_JUDGMENT_CALLS.md`
   in the work folder (`_model_work`, beside the model), and `NONGAAP_JUDGMENT_CALLS.md` in its `nongaap` subfolder.
5. **Metrics found but not tracked**, and why.
6. **Scripts fixed on this machine** (if any): each entry this run added to `LOCAL_FIXES.md`, in one line each, and
   any problem left unfixed. Say that the fixes stay in their copy of the skill, and that the skill's author would
   welcome them (`git -C "<the skill folder>" diff` shows them).
7. **What this run does not read:** investor decks and call transcripts, so a metric the company gives only there is
   not in the model.
8. Open the file in Excel: the formulas calculate there. Blue is a reported number. The statements are tied to each
   filing's own subtotals and their cells carry no note; each non-GAAP and operating-metric number carries a note
   naming its document and line, and the operating-metric values are checked by code against that line. Black is a
   sum, subtotal or ratio; green is a link to another row. Orange is a number no filing prints (a derived Q4 share
   count, which is approximate, or a rounding difference), with a note saying how it was made.
