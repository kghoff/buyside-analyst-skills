# review_plan.json: the thesis reviewer's plan

The contract `scripts/review_check.py` enforces. One JSON object; every claim anchored. Your brief
(`review_brief.md`) says how to judge each part; this file says how to write it down.

```json
{
  "ticker": "DXCM", "as_of": "2027-01-05", "since_version": 1, "since_date": "2026-11-19",
  "what_changed": [{"text": "...", "anchor": "Press Releases/_md/2027 Q4 DXCM release 2027-02-12.md:14"}],
  "thesis_points": [{"point": 1, "head": "Volume runway", "status": "intact",
                     "evidence": [{"text": "...", "anchor": "Earnings Calls/_md/2026 Q4 DXCM call.md:120"}],
                     "would_change_it": "..."}],
  "key_drivers": [{"name": "gross margin", "base_view_holds": true, "turning": false,
                   "evidence": [{"text": "...", "anchor": "MOD!CB344"}]}],
  "sell_signals": {"thesis_invalid": {"fires": false, "why": "...", "anchor": "..."},
                   "views_converged": {"fires": false, "ours_vs_street_now": 0.039, "at_last_version": 0.071,
                                       "why": "...", "anchor": "SUM!K15"},
                   "story_over": {"fires": false, "why": "...", "anchor": "..."}},
  "premortem": [{"item": "Medicare step", "started": false, "evidence": "...", "anchor": "..."}],
  "exit_plan": [{"trigger": "second miss", "hit": false, "why": "...", "anchor": "..."}],
  "roll": [{"assumption": "<forecast plan key>", "was": "...", "proposed": "...", "anchor": "...", "reason": "..."}],
  "judgment_calls": ["..."]
}
```

## Fields
| Field | What |
|---|---|
| `ticker`, `as_of` | The ticker; today's date (`YYYY-MM-DD`) |
| `since_version`, `since_date` | The latest thesis version you reviewed against: its number and date, as `thesis.md` prints them |
| `what_changed` | The material changes since that version, most important first: `{text, anchor}` |
| `thesis_points` | **One entry per numbered thesis point of the latest version**, in its order: `point` (its number), `head` (its head as the version prints it), `status` (`intact`, `weakened` or `broken`), `evidence` (at least one `{text, anchor}`), `would_change_it` (the observable development that would move the status) |
| `key_drivers` | One per key driver (the filings research's names): `name`, `base_view_holds` (true / false), `turning` (true / false), `evidence` (at least one `{text, anchor}`) |
| `sell_signals` | The three signals (R-300), each `{fires, why, anchor}`; `views_converged` also has `ours_vs_street_now` and `at_last_version`: our estimate against consensus as a fraction (0.039 = ours 3.9% above the Street; negative when below), on the same metric and year, now and at the last version (`null` when it cannot be found, said in `judgment_calls`) |
| `premortem` | One per pre-mortem item of the latest version: `item`, `started` (true / false), `evidence` (text), `anchor` |
| `exit_plan` | One per row of the written exit plan (R-301; the brief's table): `trigger`, `hit` (true / false), `why`, and `anchor` when a source or cell shows it |
| `roll` | Forecast-roll proposals (may be `[]`): `assumption` (the forecast plan's key), `was`, `proposed`, `anchor`, `reason` |
| `judgment_calls` | Every call the user must hear: where you differ from an earlier agent and why, what you could not anchor, a re-weighted driver, a missing last-version gap |

## Rules (code checks each)
1. **Anchors.** Every `anchor` is one of:
   - `<path>:<line>` or `<path>:<first>-<last>`, the path relative to the ticker folder, a Markdown file that exists,
     with those lines in it; a raw source (never into `Brain/`; the brain cites, it is not the source);
   - `<Tab>!<Cell>` (for example `SUM!K15`, `Short Check!B6`), a sheet that exists in the model;
   - `calc: <expression>` over numbers you anchor elsewhere in the plan.
   Several anchors in one field are separated by `; `, each one valid.
2. **No call.** No field named `call`, `verdict`, `action` or `buy`, anywhere in the plan, at any depth. You judge the
   evidence; the pitch analyst makes the call.
3. **Coverage.** `thesis_points` has exactly the latest version's numbered points, each once, numbered as that
   version numbers them and with `head` exactly as it writes it (the text before any ` — <status>`): /write-pitch
   keys its `thesis_status` to these numbers and heads and checks its `review_status` against your `status`.
4. **Statuses.** `status` is `intact`, `weakened` or `broken`; `fires`, `base_view_holds`, `turning`, `started` and
   `hit` are true or false.
5. **The roll is anchored.** Every `roll` entry has `assumption`, `was`, `proposed`, `anchor` and `reason`, and its
   anchor is valid.
