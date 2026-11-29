// The GICS supplier: dated snapshots, freshness and its answers. A silent stale answer would hide a GICS reshuffle;
// a refresh that half-failed must never replace a good snapshot. No network (a fake Wikipedia serves the fixtures).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { MAX_AGE_DAYS } from '../lib/marketdata/gics.mjs';
import { wiki, REVS, plus, tmp, fakeFetch, supplier } from './gics-helpers.mjs';

test('the first lookup fetches a dated snapshot and answers officially, with codes and the revision cited', async () => {
  const dir = tmp();
  const a = await supplier({ dir }).classification('dxcm');
  assert.equal(a.status, 'official');
  assert.equal(a.index, 'S&P 500');
  assert.deepEqual(a.industry_group, { code: '3510', name: 'Health Care Equipment & Services' });
  assert.equal(a.sub_industry.code, '35101010');
  assert.equal(a.as_of, '2026-11-29');
  assert.equal(a.stale, false);
  assert.equal(a.source_note, `Wikipedia List of S&P 500 companies, rev ${REVS['List of S&P 500 companies']}`);
  assert.deepEqual(fs.readdirSync(dir).sort(), ['2026-11-29']);
  assert.deepEqual(fs.readdirSync(path.join(dir, '2026-11-29')).sort(), ['constituents.json', 'hierarchy.json', 'source.json']);
});

test('off-index tickers are not_classified, never guessed (decided 2026-11-29)', async () => {
  const a = await supplier().classification('ZZZZ');
  assert.equal(a.status, 'not_classified');
  assert.equal(a.reason, 'not in the S&P 500/400/600 as of 2026-11-29');
});

test('members lists a group from the newest snapshot; a bad level or code is a plain error', async () => {
  const g = supplier();
  const m = await g.members('sub_industry', '35101010');
  assert.equal(m.name, 'Health Care Equipment');
  assert.deepEqual(m.members.map((x) => x.ticker).sort(), ['ABT', 'DXCM', 'MDT']);
  assert.ok(m.members.every((x) => x.status === 'official'));
  assert.deepEqual((await g.members('sector', '35')).members.map((x) => x.ticker).sort(), ['ABT', 'DXCM', 'MDT']);
  await assert.rejects(g.members('subindustry', '35101010'), /level must be one of/);
  await assert.rejects(g.members('industry', '3510'), /a industry code has 6 digits/);
  await assert.rejects(g.members('industry_group', '9999'), /not in the GICS hierarchy/);
});

test('a snapshot under 35 days old answers without touching the network', async () => {
  const dir = tmp();
  await supplier({ dir }).classification('DXCM');
  const f = fakeFetch();
  await supplier({ dir, fetchImpl: f, now: plus(MAX_AGE_DAYS - 1) }).classification('DXCM');
  assert.equal(f.calls.length, 0);
});

test('an old snapshot refreshes first; if Wikipedia is down it answers from the old one, flagged stale', async () => {
  const dir = tmp();
  await supplier({ dir }).classification('DXCM');
  const fresh = await supplier({ dir, now: plus(40) }).classification('DXCM');
  assert.equal(fresh.as_of, '2027-01-08');
  const logs = [];
  const stale = await supplier({ dir, fetchImpl: fakeFetch({ fail: true }), now: plus(80), log: (m) => logs.push(m) })
    .classification('DXCM');
  assert.equal(stale.as_of, '2027-01-08');
  assert.equal(stale.stale, true);
  assert.match(stale.stale_reason, /refresh failed: .*ENOTFOUND/);
  assert.ok(logs.some((l) => /answering from the 2027-01-08 snapshot/.test(l)));
});

test('no snapshot and no Wikipedia: a plain error naming the refresh command', async () => {
  await assert.rejects(supplier({ fetchImpl: fakeFetch({ fail: true }) }).classification('DXCM'),
    /no GICS data yet: run `node lib\/marketdata\/gics-cli.mjs refresh`/);
});

test('a refresh the gate rejects is kept as .rejected for inspection and the old snapshot stays current', async () => {
  const dir = tmp();
  await supplier({ dir }).classification('DXCM');
  const headerOnly = `${wiki('sp600').split('\n|-').slice(0, 2).join('\n|-')}\n|}\n`;   // the table, no rows
  const a = await supplier({ dir, fetchImpl: fakeFetch({ pages: { sp600: headerOnly } }), now: plus(40) })
    .classification('DXCM');
  assert.equal(a.as_of, '2026-11-29');
  assert.equal(a.stale, true);
  assert.match(a.stale_reason, /refresh rejected: S&P 600 list has 0 rows/);
  assert.deepEqual(fs.readdirSync(dir).sort(), ['2026-11-29', '2027-01-08.rejected']);
});
