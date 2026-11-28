// LIVE. Runs each case's current script against real Yahoo / Nasdaq and saves its tape plus what it produced
// (live.json, a sanity check for expect.mjs). Run once, before any fetch script changes.
// Hand-made cases ("handmade": true) are skipped: craft-retries.mjs builds them from the recorded tapes, so rerun it
// after recording.
// usage: node tests/marketdata/record.mjs [caseId ...]     (no ids = every case; consensus-bad waits ~65 s)
import fs from 'node:fs';
import path from 'node:path';
import { runCase, summarize, FIX, CASES } from './run-case.mjs';

const only = process.argv.slice(2);
for (const c of CASES.filter((x) => !x.handmade && (!only.length || only.includes(x.id)))) {
  const dir = path.join(FIX, c.id);
  fs.mkdirSync(dir, { recursive: true });
  const r = summarize(runCase(c, { mode: 'record', tape: path.join(dir, 'tape.json') }));
  fs.writeFileSync(path.join(dir, 'live.json'), JSON.stringify(r, null, 1));
  console.log(`${c.id}: exit ${r.status}, files ${Object.keys(r.files).join(' ') || '-'}`);
}
