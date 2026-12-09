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
- **The personal scan** reads every exported file except binary ones, README.md and LICENSE, for check-refs.sh's
  fixed terms plus `.refs-blocklist`. Without that file it warns on stderr: the scan then covers machine paths only.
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
