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
| `predicted_vs_actual` | Our predictions against what happened: `item` (what was predicted: "EPS FY27", "12-month reward price"), `predicted` and `predicted_anchor` (the dated Pitch copy, preview or update note's line), `actual` and `actual_anchor` (the release line or the MOD cell for a reported number; the closing monitor note's line for a price). See rule 8 for the realized returns |
| `premortem` | **One per pre-mortem item** of the entry version and of every later version dated in the period: `version`, `item` (exactly as the pack's `versions[].premortem` string), `happened` (true / false), `probability` (as the version wrote it, or `null` when it gave none), `first_tell` (the date the tell-tale first showed, or `null`), `what_we_did`, `anchor` |
| `discipline` | **One per fire in the pack** (`discipline.fired[]`), carrying its `fired_id` exactly: `what` (what followed the fire), `date`, `followed` (true when we did what the plan said), `anchor`. Then any number of entries without `fired_id`: thesis creep, doubling down, execution against the levels, the ladder; same fields |
| `decisions` | **One per decision in the pack** (`decisions[].id`: `t1`, `t2`, ... for a position's fills; `w<n>` for a pass's Watch versions): `id`, `process` and `outcome` (`good` or `bad`), `cell` (the table below), `why`, `process_evidence` (at least one `{text, anchor, date}`, rule 4) |
| `lessons` | Keep / stop / start, most important first: `kind`, `decision` (a decision id, or `overall`), `rules` (R-### ids from `rules.md`; `[]` when none), `bucket` (the alpha bucket at entry, R-037, or `none`), `driver` (the key driver, or `none`), `stage` (the narrative stage at entry, R-165: `formation`, `validation`, `violation`, `reversal` or `unknown`), `text`, `anchor` (rule 7) |
| `process_changes` | Proposals for the user when a house rule misled us (may be `[]`): `rule` (its id), `proposal`, `why`, `anchor`. The skill never edits `manual/` |
| `verdict` | `line` (one sentence in words: the cell, the main reason, the lesson; no numbers, rule 6), `overall` (one of the four cells), `top_lessons` (up to three lesson numbers, counted from 1 in `lessons`) |
| `challenge_replies` | After the challenge, **one per attack** in `challenge.md`: `attack` (its number), `reply` (`conceded`, `defended` or `open`), `text` (what you changed, or why you hold), `anchor` (required when `defended`) |
| `judgment_calls` | Every call the user must hear: the yardstick you used for an outcome, where you differ from an earlier agent and why, what you could not anchor, the pack's caveats that bear on your reading |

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
   - `calc: <expression>`: numbers and `+ - * / ( )` only, over numbers you anchor elsewhere in the plan.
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
     decision;
   - **never a model cell**: the model is today's, not the decision day's.
   Later evidence may go in `why` to explain the outcome; it never goes in `process_evidence`.
5. **Fixed lists.** `outcome`, `area`, `label`, `kind`, `stage`, `reply`, `business` / `stock`, `process` /
   `outcome` and the cells take only the values above; `cell` follows the table; `verdict.overall` is one of the four
   cells and `verdict.line` is not empty; `verdict.top_lessons` are lesson numbers that exist; a lesson's `decision`
   is a decision id or `overall`.
6. **Numbers.** Never retype a number the evidence pack holds. Write it as a placeholder, `{<key>.<key>}`: its path in
   the pack, lower-case keys joined by dots (no list positions). Code refuses a placeholder the pack does not hold
   (or holds empty) and an attribution figure typed by hand, and the note fills each placeholder in. The common ones:
   `{attribution.time.total}`, `{attribution.time.market}`, `{attribution.time.group}`, `{attribution.time.idio}`;
   for a position also `{attribution.exposure.total}` (and `.market`, `.group`, `.idio`: our dollars), `{trip.mwr}`,
   `{trip.pnl}`, `{trip.pnl_per_share}`, `{trip.avg_cost}`, `{trip.avg_exit}`,
   `{discipline.ladder_vs_first_fill.difference}`; when the pack has them, `{three_rs.price_change}`,
   `{three_rs.eps_change}`, `{three_rs.pe_change}`, `{three_rs.start.pe}`, `{three_rs.end.pe}`, `{path.high}`,
   `{path.low}`, `{path.drawdown_from_first_fill}`. A pass has no `trip`, no `exposure` and no ladder. Every other
   number is on its anchored line or is a calc's result. `verdict.line` holds no number and no placeholder: it is
   also written to the plate's `## Closed` section.
7. **Lessons reach the brain.** Each lesson becomes a line in `Brain/lessons.md`, checked by `lib/brain/check.py`
   like any brain entry, and its text is copied as written (placeholders are not filled there). So a lesson's
   `anchor` is **one** raw-source line or **one** model cell (not `thesis v<n>`, not a calc, not several), its `text`
   holds no placeholder, every number in it is on that line, and a quote is verbatim at it. Tags (`bucket`, `driver`)
   are a few words each.
8. **Realized returns.** The realized figures that live only in the evidence pack (the money-weighted return, the
   P&L, the drawdown) have no anchor form a check can resolve, and code prints them on page one already. Compare
   them with the prediction in words and placeholders (`verdict`, `four_outcomes.why`, a decision's `why`), and keep
   `predicted_vs_actual` to rows whose actual is on a source line or in a cell.
9. **Rule ids** in `lessons[].rules` and `process_changes[].rule` exist in `manual/rules.md`. Code writes every rule
   id out in full wherever the user reads it (PM-9); cite the id, never paraphrase the rule.
10. **The challenge.** Every `## Attack <n>` in `challenge.md` has a `challenge_replies` entry; `defended` carries a
    valid anchor; `open` is only for what the evidence cannot settle (a fact a file settles is never left open,
    R-909).
