// A skill that reads <research_dir>/_universe/ itself skips the staleness flag, the rejected-snapshot rule and the
// survivorship note: its group measures would quietly differ from every other skill's. It goes through
// lib/marketdata/universe-cli.mjs (or universe.mjs for Node).
// Since 2026-11-30 the store is <research_dir>/_market/universe; the new path is forbidden the same way.
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

test('skill scripts reach the universe store only through lib/marketdata', () => {
  const root = fileURLToPath(new URL('..', import.meta.url));
  const files = fs.globSync('skills/*/scripts/*.{mjs,js,py}', { cwd: root });
  assert.ok(files.length > 50, `found only ${files.length} scripts: wrong folder?`);
  const bad = files.filter((f) => /(^|[^A-Za-z0-9])_universe\b|_market[\\/'", ]+universe\b/.test(fs.readFileSync(path.join(root, f), 'utf8')));
  assert.deepEqual(bad, []);
});
