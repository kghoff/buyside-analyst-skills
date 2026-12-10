# financial-model: why things are the way they are

- **Two users.** The owner runs it here; strangers get it as a public repo built by `scripts/export.py`. Judge every
  change by the stranger's install and first run. Never add a dependency, a key or a stop without asking the owner.
- **One SKILL.md for both.** It finds the four skills under `steps/` (the giveaway) or beside it in `skills/` (this
  repo). The export copies it unchanged; it must not name a path that exists in only one of the two.
- **The name** breaks the repo's prefix rule on purpose: a stranger understands `/financial-model` at once.
- **Never stops** except a bank, insurer or REIT (a house extension the owner approved 2026-12-09). The four skills
  keep their own stops; only this orchestrator turns them into "decide and flag".
- **Untied filings.** `extract.py` records them in `periods.json`; `verify.py --allow-untied` flags the whole fiscal
  year (Q4 is FY less the quarters, so one filing moves its year's checks). The cap of 2 fix rounds is a guess made
  before the first ticker sweep.
- **`gather.mjs --base`** saves Markdown only and marks each item `mdOnly`, so a later full `/collect-documents`
  fetches it again and adds the PDF.
- **The export is staged, then swapped.** `export.py` builds and checks everything in a temporary folder (every
  source present, the personal scan) and only then replaces `--out`, so a failed export leaves the public repo's
  folder exactly as it was. A rerun keeps `.git` and a top-level `examples/` folder (the owner's hand-added example
  models and screenshots) and replaces everything else; anything added by hand outside `examples/` is removed.
  `examples/` is not scanned for personal terms: check what goes in it by hand.
- **The personal scan** reads every exported file except README.md, LICENSE and binary ones (an `.xlsx` is read
  part by part), for check-refs.sh's
  fixed terms plus `.refs-blocklist`. Without that file it warns on stderr: the scan then covers machine paths only.
- **Fixing a script on the user's machine** (the owner's decision, 2026-12-10, after about 30 tickers): parsing will
  still meet layouts no run has seen, and every user has Claude Code, so SKILL.md's "When a script fails" has their
  Claude fix the script in its own copy rather than flag and move on. The guard rails: a general rule only (no ticker,
  no typed number, no loosened check), a test in `tests/test_local_fixes.py`, every shipped test passing, no fewer
  filings tied, at most 3 attempts then undo with git, and a line in `LOCAL_FIXES.md` that the report repeats. That
  is why the export now ships each Python stage's `tests/`, `pytest.ini` and `NOTES.md` (pytest is installed only
  when a fix is made); the collector's tests need vitest and stay behind. A fix a user sends back is a test plus a
  diff, ready to bring into this repo under the usual rules. Inside this repo the repo's own rules apply instead.
- **The shipped tests do not catch everything.** The first stranger-style run (ROL, 2026-12-10, a fresh agent with
  only the export) fixed 7 layouts on its own, all tests passing, but one rule also took GPC's 2016-17 10-Qs and lost
  their operating income: no test held that layout. On a user's machine that only risks their own later runs; a fix
  sent back must pass the re-read of every research folder (old against new, decisions frozen) before it lands here.
- **The export's README** is `giveaway/README.md`. It names the install folder, which `check-refs.sh` would flag in
  any file not called README.md.
- **Not checked on Windows:** long paths. The base model's longest path is about 110 characters.
- **`alpha_vantage_keys`** appears in the exported `lib/settings.*` as an empty default. That is not a leak; the
  export leaves the transcript code out by allow-list and scans for personal terms.
- **Known limit, not fixed: an untied filing's failure can spill into the next year.** `--allow-untied` flags only
  the checks of the untied filing's own fiscal year. A failure it causes in the following year (e.g. next Q1's cash
  check, which starts from that year's ending cash) is not flagged and counts as a real failure. Watch for it in
  the ticker sweep.
- **A `--base` folder is not a research folder.** It holds only 10-Ks, 10-Qs and earnings releases, and nothing
  downstream (e.g. /research-filings) warns that the calls, decks, proxies and news are absent. Run the full
  /collect-documents before any research.
