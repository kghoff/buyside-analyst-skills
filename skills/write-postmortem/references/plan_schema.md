# postmortem_plan.json: the post-mortem analyst's plan

The contract `scripts/pm_check.py` enforces. One JSON object; every claim anchored. Your brief
(`postmortem_brief.md`) says how to judge each part; this file says how to write it down. `scripts/note.py` renders
the note and the PDF from it; `lib/brain/lessons.py` writes each lesson into `Brain/lessons.md`.

```json
{"ticker": "T", "as_of": "2028-01-25",
 "web_questions_answered": true,
 "thesis_scorecard": [{"version": 1, "point": 1, "head": "...", "outcome": "played out|partly|did not",
                       "evidence": [{"text": "...", "anchor": "..."}]}],
 "key_drivers": [{"name": "...", "base_view": "...", "what_happened": "...",
                  "evidence": [{"text": "...", "anchor": "..."}]}],
 "four_outcomes": {"business": "right|wrong", "stock": "right|wrong", "why": "...", "anchor": "..."},
 "where_wrong": [{"area": "estimates|valuation|quality|management|industry|neighborhood|expectations",
                  "text": "...", "anchor": "..."}],
 "idio_days": [{"date": "2027-01-19", "label": "thesis-driven|against the thesis|unrelated", "why": "...",
                "anchor": "..."}],
 "predicted_vs_actual": [{"item": "...", "predicted": "...", "predicted_anchor": "...", "actual": "...",
                          "actual_anchor": "..."}],
 "premortem": [{"version": 1, "item": "...", "happened": true, "probability": "25%", "first_tell": "2027-03-10",
                "what_we_did": "...", "anchor": "..."}],
 "discipline": [{"fired_id": "trip_key_driver@2027-03-10", "what": "...", "date": "2027-03-10", "followed": true,
                 "anchor": "..."},
                {"what": "...", "date": "...", "followed": false, "anchor": "..."}],
 "decisions": [{"id": "t1", "process": "good|bad", "outcome": "good|bad",
                "cell": "earned|bad luck|dumb luck|deserved", "why": "...",
                "process_evidence": [{"text": "...", "anchor": "...", "date": "2027-01-05"}]}],
 "lessons": [{"kind": "keep|stop|start", "decision": "t1", "rules": ["R-023"], "bucket": "...", "driver": "...",
              "stage": "formation|validation|violation|reversal|unknown", "text": "...", "anchor": "..."}],
 "process_changes": [{"rule": "R-301", "proposal": "...", "why": "...", "anchor": "..."}],
 "verdict": {"line": "...", "overall": "earned|bad luck|dumb luck|deserved", "top_lessons": [1, 2, 3]},
 "challenge_replies": [{"attack": 1, "reply": "conceded|defended|open", "text": "...", "anchor": "..."}],
 "judgment_calls": ["..."]}
```

## Fields
| Field | What |
|---|---|
| `ticker`, `as_of` | The ticker; the post-mortem's date (`YYYY-MM-DD`, the pack's `as_of`) |
| `web_questions_answered` | `true` once you have read the researcher's excerpts (or were told there were none); `false` if you wrote the plan without them, said why in `judgment_calls` |
| `thesis_scorecard` | **One entry per numbered thesis point** of the entry version (the version of the first decision) and of every later version dated in the period, a point repeated word for word judged once: `version`, `point` (the number as that version prints it), `head` (exactly as the pack's `versions[].points[].head`), `outcome` (`played out`, `partly` or `did not`), `evidence` (at least one `{text, anchor}`) |
| `key_drivers` | One per key driver (the filings research's names, R-904): `name`, `base_view` (our view at entry, in words), `what_happened`, `evidence` (at least one `{text, anchor}`) |
| `four_outcomes` | R-006: `business` and `stock`, each `right` or `wrong`; `why`; `anchor` |
| `where_wrong` | Where we were wrong (may be `[]` on an earned win, said why in `judgment_calls`): `area` (`estimates`, `valuation`, `quality`, `management`, `industry`, `neighborhood` or `expectations`), `text`, `anchor` |
| `idio_days` | **One per idiosyncratic day in the pack** (`idio_days[].date`): `date`, `label` (`thesis-driven`, `against the thesis` or `unrelated`), `why` (the cause, or "no source found"), `anchor` (the source of the cause; for a day with none, the monitor note line that lists the day) |
| `predicted_vs_actual` | Our predictions against what happened: `item` (what was predicted: "EPS FY27", "12-month reward price"), `predicted` and `predicted_anchor` (the dated Pitch copy, preview or update note's line), `actual` and `actual_anchor` (the release line or the MOD cell for a reported number; the closing monitor note's line for a price; `evidence:<key>` for a realized figure only the pack holds, rule 8) |
| `premortem` | **One per pre-mortem item** of the entry version and of every later version dated in the period: `version`, `item` (exactly as the pack's `versions[].premortem` string), `happened` (true / false), `probability` (as the version wrote it, or `null` when it gave none), `first_tell` (the date the tell-tale first showed, or `null`), `what_we_did`, `anchor` |
| `discipline` | **Every fire in the pack** (`discipline.fired[]`) judged, by its `fired_id` exactly (`"<id>@<date>"`, one text): `what` (what followed the fire), `date`, `followed` (true when we did what the plan said), `anchor`. A tripwire that fired week after week may be judged once with `fired_ids` (a list of its `fired_id`s) instead. Then any number of entries with neither: thesis creep, doubling down, execution against the levels, the ladder; same fields |
| `decisions` | **One per decision in the pack** (`decisions[].id`: `t1`, `t2`, ... for a position's fills; `w<n>` for a pass's Watch versions): `id`, `process` and `outcome` (`good` or `bad`), `cell` (the table below), `why`, `process_evidence` (at least one `{text, anchor, date}`, rule 4) |
| `lessons` | Keep / stop / start, most important first: `kind`, `decision` (a decision id, or `overall`), `rules` (R-### ids from `rules.md`; `[]` when none), `bucket` (the alpha bucket at entry, R-037, or `none`), `driver` (the key driver, or `none`), `stage` (the narrative stage at entry, R-165: `formation`, `validation`, `violation`, `reversal` or `unknown`), `text` (does not repeat the kind: the note prints it), `anchor` (rule 7) |
| `process_changes` | Proposals for the user when a house rule misled us (may be `[]`): `rule` (its id), `proposal`, `why`, `anchor`. The skill never edits `manual/` |
| `verdict` | `line` (one sentence in words: the cell, the main reason, the lesson; no digits and no placeholders, rule ids aside, rule 6), `overall` (one of the four cells), `top_lessons` (up to three lesson numbers, counted from 1 in `lessons`) |
| `challenge_replies` | After the challenge, **one per attack** in `challenge.md`: `attack` (its number), `reply` (`conceded`, `defended` or `open`), `text` (what you changed, or why you hold), `anchor` (required when `defended`) |
| `judgment_calls` | Every call the user must hear: the yardstick you used for an outcome, where you differ from an earlier agent and why, what you could not anchor, the pack's caveats that bear on your reading |

**Required keys.** Each key below must be present and not empty in every item of its section (`happened` and
`followed` are `true` or `false`); a section may be `[]` where the table above allows it. Every other key is optional.

| Section | Required in each item |
|---|---|
| `thesis_scorecard` | `version`, `point`, `head`, `outcome`, `evidence` |
| `key_drivers` | `name`, `base_view`, `what_happened`, `evidence` |
| `decisions` | `id`, `process`, `outcome`, `cell`, `why`, `process_evidence` |
| `premortem` | `version`, `item`, `happened`, `anchor` |
| `discipline` | `what`, `anchor` |
| `lessons` | `kind`, `decision`, `stage`, `text`, `anchor` |
| `predicted_vs_actual` | `item`, `predicted`, `predicted_anchor`, `actual`, `actual_anchor` |
| `process_changes` | `rule`, `proposal`, `why`, `anchor` |
| `challenge_replies` | `attack`, `reply`, `text` |
| `idio_days` | `date`, `label`, `why`, `anchor` |
| `where_wrong` | `area`, `text`, `anchor` |
| `four_outcomes` (one object) | `business`, `stock`, `why`, `anchor` |
| `verdict` (one object) | `line`, `overall` |

The cells: process and outcome decide the cell, never the other way round.

| process | outcome | cell |
|---|---|---|
| good | good | `earned` |
| good | bad | `bad luck` |
| bad | good | `dumb luck` |
| bad | bad | `deserved` |

## Rules (code checks each)
1. **Anchors.** Every `anchor` (and `predicted_anchor`, `actual_anchor`, each evidence item's `anchor`) is one of:
   - `<path>:<line>` or `<path>:<first>-<last>`: the path relative to the ticker folder, a Markdown file that exists,
     with those lines in it. A raw source: never into `Brain/` (the brain cites; follow its anchor to the raw line),
     never a work file (a folder starting with `_` other than `_md` and `_web`, or a file starting with `_`). The web
     excerpts in `Post-mortems/_web/<date>/` are raw sources;
   - `<Tab>!<Cell>` (for example `MOD!CB344`), a sheet that exists in the model;
   - `thesis v<n>`: a thesis version in the pack, as it stood on its date;
   - `calc: <expression>`: numbers and `+ - * / ( )` only, over numbers you anchor elsewhere in the plan;
   - `evidence:<key>`: a figure only the evidence pack holds (its path, dotted, as in a placeholder:
     `evidence:trip.mwr`), which must exist in the pack. Allowed wherever an anchor is required **except** process
     evidence (rule 4) and a lesson's anchor (rule 7). The note lists it as "evidence pack: <key>".
   Several anchors in one field are separated by `; `, each one valid.
2. **No new call.** No field named `call`, `action`, `buy` or `target`, anywhere in the plan, at any depth. The
   post-mortem judges the past. (`verdict` is allowed: it is the post-mortem's verdict on the past.)
3. **Coverage.** Every thesis point (by `version` and `point`, or its exact head), every decision id, every pre-mortem
   item (its exact text), every idiosyncratic day (its date) and every fire (its `fired_id`) in the pack is judged; a
   decision id or `fired_id` the pack does not hold is refused.
4. **The hindsight rule**, on every `process_evidence` item:
   - `date` is the evidence's publication date (`YYYY-MM-DD`): the date in the source's file name, a web excerpt's
     `Published:` line, the fiscal quarter's release date for a filing named by quarter, a version's own date. It is
     on or before the decision's date, and never earlier than the source's own date (no back-dating);
   - the anchor is `thesis v<n>` (a version dated on or before the decision) or a raw source dated on or before the
     decision: at least one of these in every item (a calc alongside is allowed, never alone);
   - **never a model cell** (the model is today's, not the decision day's) and **never `evidence:<key>`** (the pack
     is measured after the fact).
   Later evidence may go in `why` to explain the outcome; it never goes in `process_evidence`.
5. **Fixed lists.** `outcome`, `area`, `label`, `kind`, `stage`, `reply`, `business` / `stock`, `process` /
   `outcome` and the cells take only the values above; `cell` follows the table; `verdict.overall` is one of the four
   cells and `verdict.line` is not empty; `verdict.top_lessons` are lesson numbers that exist; a lesson's `decision`
   is a decision id or `overall`.
6. **Numbers.** Never retype a number the evidence pack holds. Write it as a placeholder, `{<key>.<key>}`: its path in
   the pack, lower-case keys joined by dots (no list positions). Code refuses a placeholder the pack does not hold
   (or holds empty) and any of code's figures typed by hand (the attribution in percent and in dollars, `trip.pnl`,
`trip.mwr`, the three R's changes and P/Es), and the note fills each placeholder in. The common ones:
   `{attribution.time.total}`, `{attribution.time.market}`, `{attribution.time.group}`, `{attribution.time.idio}`;
   for a position also `{attribution.exposure.total}` (and `.market`, `.group`, `.idio`: our dollars), `{trip.mwr}`,
   `{trip.pnl}`, `{trip.pnl_per_share}`, `{trip.avg_cost}`, `{trip.avg_exit}`,
   `{discipline.ladder_vs_first_fill.difference}`; when the pack has them, `{three_rs.price_change}`,
   `{three_rs.eps_change}`, `{three_rs.pe_change}`, `{three_rs.start.pe}`, `{three_rs.end.pe}`, `{path.high}`,
   `{path.low}`, `{path.drawdown_from_first_fill}`. A pass has no `trip`, no `exposure` and no ladder. Every other
   number is on its anchored line or is a calc's result. `verdict.line` holds no digit and no placeholder (a rule id
   such as R-023 is fine): it is also written to the plate's `## Closed` section, which nothing anchors.
7. **Lessons reach the brain.** Each lesson becomes a line in `Brain/lessons.md`, and its text is copied as written
   (placeholders are not filled there). `pm_check` writes each lesson as that line and runs `lib/brain/check.py`'s
   own entry check on it before anything is rendered. So a lesson's `anchor` is **one** raw-source line or **one**
   model cell (not `thesis v<n>`, not a calc, not `evidence:<key>`, not several), its `text` holds no placeholder,
   every number in it is on that line, and a quote is verbatim at it. Tags (`bucket`, `driver`) are a few words each,
   and they count as the lesson's text for that check: a number in a tag ("driver: 25% gross margin") must be on the
   cited line too (the rule ids written out do not count).
8. **Realized returns.** The realized figures that live only in the evidence pack (the money-weighted return, the
   P&L, the drawdown) are written as placeholders and anchored as `evidence:<key>`: for example
   `{"actual": "{trip.mwr}", "actual_anchor": "evidence:trip.mwr"}`. Code prints them on page one already.
9. **Rule ids** in `lessons[].rules` and `process_changes[].rule` exist in `manual/rules.md`. Code writes every rule
   id out in full wherever the user reads it (PM-9); cite the id, never paraphrase the rule.
10. **The challenge.** Every `## Attack <n>` in `challenge.md` has a `challenge_replies` entry; `defended` carries a
    valid anchor; `open` is only for what the evidence cannot settle (a fact a file settles is never left open,
    R-909).
