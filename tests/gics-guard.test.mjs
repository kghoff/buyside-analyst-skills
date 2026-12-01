// A skill that reads Wikipedia or the _gics folder itself skips the provider slot, the staleness check and the
// user's overrides: its comp list would quietly differ from every other skill's. GICS goes through lib/marketdata.
// Since 2026-11-30 the store is <research_dir>/_market/gics; the new path is forbidden the same way.
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

test('skill scripts reach GICS only through lib/marketdata', () => {
  const root = fileURLToPath(new URL('..', import.meta.url));
  const files = fs.globSync('skills/*/scripts/*.{mjs,js,py}', { cwd: root });
  assert.ok(files.length > 50, `found only ${files.length} scripts: wrong folder?`);
  const bad = files.filter((f) => /wikipedia\.org|_gics\b|_market[\\/'", ]+gics\b/.test(fs.readFileSync(path.join(root, f), 'utf8')));
  assert.deepEqual(bad, []);
});
