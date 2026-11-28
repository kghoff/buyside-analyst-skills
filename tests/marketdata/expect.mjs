// Replays each case's tape through the CURRENT script and saves the result as expected.json. Run it once, right after
// record.mjs and before any fetch script changes: expected.json is then "what the old script does with these answers".
// Warns where the replay differs from the live run (live.json): investigate any warning before going on.
// usage: node tests/marketdata/expect.mjs [caseId ...]
import fs from 'node:fs';
import path from 'node:path';
import { isDeepStrictEqual } from 'node:util';
import { runCase, summarize, FIX, CASES } from './run-case.mjs';

const only = process.argv.slice(2);
let warn = 0;
for (const c of CASES.filter((x) => !only.length || only.includes(x.id))) {
  const dir = path.join(FIX, c.id);
  const got = summarize(runCase(c, { mode: 'replay', tape: path.join(dir, 'tape.json') }));
  fs.writeFileSync(path.join(dir, 'expected.json'), JSON.stringify(got, null, 1));
  const liveFile = path.join(dir, 'live.json');
  if (fs.existsSync(liveFile) && !isDeepStrictEqual(JSON.parse(fs.readFileSync(liveFile, 'utf8')), got)) {
    warn++;
    console.log(`WARN ${c.id}: replay differs from the live run`);
  }
  console.log(`${c.id}: exit ${got.status}`);
}
process.exit(warn ? 1 : 0);
