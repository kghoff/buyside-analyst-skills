// The pure-move test. Each case's recorded Yahoo / Nasdaq answers are replayed through the fetch script as it is now;
// stdout, stderr, exit code and every file written must equal what the pre-library script produced from the same
// answers (expected.json). If this fails, the move changed behaviour: a skill would build its tab from different data.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { runCase, summarize, FIX, CASES } from './marketdata/run-case.mjs';

for (const c of CASES) {
  for (const script of [c.script, ...(c.also || [])]) {
    test(`${c.id} via ${script}`, () => {
      const exp = path.join(FIX, c.id, 'expected.json');
      assert.ok(fs.existsSync(exp), `${exp} missing: run tests/marketdata/record.mjs then expect.mjs`);
      const got = summarize(runCase(c, { mode: 'replay', tape: path.join(FIX, c.id, 'tape.json'), script }));
      assert.deepEqual(got, JSON.parse(fs.readFileSync(exp, 'utf8')));
    });
  }
}
