// The GICS snapshot store. Two skills can refresh on the same day; a reader in between must get a whole snapshot
// (or the one before), never a raw ENOENT, and a failed write must not leave temp folders piling up. No network.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import * as store from '../lib/marketdata/gics-store.mjs';
import { tmp } from './gics-helpers.mjs';

const snap = (tag) => ({ hierarchy: [tag], constituents: [], source: { tag } });

test('a write that throws removes its temp folder', () => {
  const dir = tmp();
  assert.throws(() => store.write(dir, '2026-11-29', { ...snap('a'), source: { n: 1n } }), /BigInt/);
  assert.deepEqual(fs.readdirSync(dir), []);
});

test('a same-day rewrite replaces the folder and leaves no temp or old folders behind', () => {
  const dir = tmp();
  store.write(dir, '2026-11-29', snap('first'));
  store.write(dir, '2026-11-29', snap('second'));
  assert.deepEqual(fs.readdirSync(dir), ['2026-11-29']);
  assert.deepEqual(store.newest(dir).hierarchy, ['second']);
});

test('another process writing the same day between our renames: theirs stays, ours is dropped, no error', (t) => {
  const dir = tmp();
  store.write(dir, '2026-11-29', snap('old'));
  const real = fs.renameSync;
  t.after(() => { fs.renameSync = real; });
  fs.renameSync = (from, to) => {
    if (path.basename(from).startsWith('.tmp-')) {   // the other process lands its folder first
      fs.mkdirSync(to);
      for (const f of ['hierarchy', 'constituents', 'source']) fs.writeFileSync(path.join(to, `${f}.json`), JSON.stringify(f === 'hierarchy' ? ['theirs'] : {}));
    }
    return real(from, to);
  };
  store.write(dir, '2026-11-29', snap('ours'));
  fs.renameSync = real;
  assert.deepEqual(fs.readdirSync(dir), ['2026-11-29']);
  assert.deepEqual(store.newest(dir).hierarchy, ['theirs']);
});

test('a reader whose newest folder vanishes mid-read (a replace in flight) gets the next one, not ENOENT', () => {
  const dir = tmp();
  store.write(dir, '2026-11-29', snap('older'));
  fs.mkdirSync(path.join(dir, '2026-12-01'));   // listed, but its files are gone by the time they are read
  fs.mkdirSync(path.join(dir, '.old-x'));
  assert.deepEqual(store.newest(dir).hierarchy, ['older']);
});
