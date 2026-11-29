// GICS through the front desk: the user's overrides and the provider slot. An override counted as official would
// skew a group ranking; an override a provider's answer could hide would silently undo the user's call. No network.
import test from 'node:test';
import assert from 'node:assert/strict';
import { marketData } from '../lib/marketdata/index.mjs';
import fs from 'node:fs';
import path from 'node:path';
import { supplier, tmp } from './gics-helpers.mjs';

test('an override wins, says what it replaced, and stays out of official members unless asked for', async () => {
  const g = supplier();
  const desk = marketData({ gics: g, provider: null });
  await desk.classification('DXCM');
  g.setOverride('dxcm', 'Health Care Supplies', 'my call: sensors are consumables');
  const a = (await desk.classification('DXCM')).data;
  assert.equal(a.status, 'user');
  assert.equal(a.sub_industry.code, '35101020');
  assert.equal(a.note, 'user-supplied 2026-11-29: my call: sensors are consumables');
  assert.equal(a.replaced.sub_industry.code, '35101010');
  const official = (await desk.members('sub_industry', '35101010')).data.members.map((m) => m.ticker);
  assert.ok(official.includes('DXCM'), 'without include_user the official list is untouched');
  const withUser = (await desk.members('sub_industry', '35101010', { include_user: true })).data.members.map((m) => m.ticker);
  assert.ok(!withUser.includes('DXCM'), 'with include_user DXCM leaves its official group');
  const target = (await desk.members('sub_industry', '35101020', { include_user: true })).data.members;
  assert.equal(target.find((m) => m.ticker === 'DXCM').status, 'user');
  assert.deepEqual(g.removeOverride('DXCM'), { ticker: 'DXCM', removed: true });
  assert.equal((await desk.classification('DXCM')).data.status, 'official');
});

test('an override for an off-index ticker classifies it, labelled; an unknown name is refused with the closest', async () => {
  const g = supplier();
  const desk = marketData({ gics: g, provider: null });
  await desk.classification('DXCM');
  g.setOverride('PRIV', '35101010', 'peer of DXCM');
  const a = (await desk.classification('PRIV')).data;
  assert.equal(a.status, 'user');
  assert.equal(a.replaced, null);
  assert.throws(() => g.setOverride('PRIV', 'Health Gadgets', 'x'), /"Health Gadgets" is not a GICS sub-industry; closest: /);
  assert.throws(() => g.setOverride('PRIV', 'Health Care Equipment', ''), /needs --source/);
});

test('a provider answers first; the user override still sits on top; a refusal falls back to Wikipedia, stamped', async () => {
  const g = supplier();
  await g.classification('DXCM');
  g.setOverride('ABT', 'Health Care Supplies', 'test');
  const acme = { name: 'acme', classification: async (t) => (t === 'ABT'
    ? { data: { status: 'official', ticker: 'ABT', sub_industry: { code: '35101010', name: 'Health Care Equipment' } } }
    : { cannot: 'not_covered', detail: 'no row' }) };
  const logs = [];
  const desk = marketData({ gics: g, provider: acme, log: (m) => logs.push(m) });
  const abt = await desk.classification('ABT');
  assert.equal(abt.source, 'acme');
  assert.equal(abt.data.status, 'user');
  assert.equal(abt.data.replaced.sub_industry.code, '35101010');
  const dx = await desk.classification('DXCM');
  assert.equal(dx.source, 'wikipedia');
  assert.deepEqual(dx.fallback, { provider: 'acme', reason: 'not_covered' });
  assert.ok(logs.some((l) => /FALLBACK DXCM classification: acme not_covered/.test(l)));
});

test('an override still applies when the provider writes the ticker differently or leaves it out (it is keyed on the ticker asked for)', async () => {
  const g = supplier();
  await g.classification('DXCM');
  g.setOverride('ABT', 'Health Care Supplies', 'test');
  g.setOverride('BRK-B', 'Health Care Supplies', 'test');   // stored as BRK.B
  const answer = { status: 'official', sub_industry: { code: '35101010', name: 'Health Care Equipment' } };
  for (const [asked, said] of [['abt', 'abt'], ['ABT', undefined], ['BRK-B', 'BRK.B']]) {
    const desk = marketData({ gics: g, provider: { name: 'acme', classification: async () => ({ data: { ...answer, ticker: said } }) } });
    const a = (await desk.classification(asked)).data;
    assert.equal(a.status, 'user', `${asked} (provider said ${said}): a silently skipped override undoes the user's call`);
    assert.equal(a.ticker, asked.replace('-', '.').toUpperCase());
  }
});

test('a provider that throws falls back to Wikipedia, logged and stamped, with the override still on top', async () => {
  const g = supplier();
  await g.classification('DXCM');
  g.setOverride('DXCM', 'Health Care Supplies', 'test');
  const logs = [];
  const desk = marketData({ gics: g, log: (m) => logs.push(m),
    provider: { name: 'acme', classification: async () => { throw new Error('boom'); } } });
  const r = await desk.classification('DXCM');
  assert.equal(r.source, 'wikipedia');
  assert.deepEqual(r.fallback, { provider: 'acme', reason: 'unavailable' });
  assert.equal(r.data.status, 'user');
  assert.ok(logs.some((l) => /FALLBACK DXCM classification: acme unavailable \(boom\)/.test(l)));
});

test('members through a provider: the override row appears only with include_user', async () => {
  const g = supplier();
  await g.classification('DXCM');
  g.setOverride('PRIV', 'Health Care Equipment', 'test');
  const members = { level: 'sub_industry', code: '35101010', name: 'x', as_of: 'd', stale: false, stale_reason: null,
    members: [{ ticker: 'ABT', security: 'Abbott', index: 'S&P 500', status: 'official' }] };
  const desk = marketData({ gics: g, provider: { name: 'acme', members: async () => ({ data: members }) } });
  const plain = await desk.members('sub_industry', '35101010');
  assert.equal(plain.source, 'acme');
  assert.deepEqual(plain.data.members.map((m) => m.ticker), ['ABT']);
  const withUser = await desk.members('sub_industry', '35101010', { include_user: true });
  assert.deepEqual(withUser.data.members.map((m) => m.ticker), ['ABT', 'PRIV']);
});

test('a provider refusing hierarchy falls back to Wikipedia, and the log line has no "undefined"', async () => {
  const g = supplier();
  const logs = [];
  const desk = marketData({ gics: g, log: (m) => logs.push(m),
    provider: { name: 'acme', hierarchy: async () => ({ cannot: 'unsupported', detail: 'no' }) } });
  const r = await desk.hierarchy();
  assert.equal(r.source, 'wikipedia');
  assert.deepEqual(r.fallback, { provider: 'acme', reason: 'unsupported' });
  assert.ok(logs.length === 1 && /^FALLBACK hierarchy: acme unsupported/.test(logs[0]) && !/undefined/.test(logs[0].split('(')[0]), logs[0]);
});

test('building the front desk reads no settings for GICS: a broken settings file only matters when GICS is asked', async () => {
  const f = path.join(tmp(), 'settings.json');
  fs.writeFileSync(f, '{ not json');
  const old = process.env.BUYSIDE_SETTINGS;
  process.env.BUYSIDE_SETTINGS = f;
  try {
    const desk = marketData({ provider: null });   // must not throw
    await assert.rejects(desk.classification('DXCM'), /Unexpected|JSON/);
  } finally { if (old === undefined) delete process.env.BUYSIDE_SETTINGS; else process.env.BUYSIDE_SETTINGS = old; }
});

test('BRK-B and BRK.B are one company: lookup finds it, an override is stored under the dot spelling and moves it once', async () => {
  const g = supplier();
  const desk = marketData({ gics: g, provider: null });
  const official = (await desk.classification('brk-b')).data;
  assert.equal(official.status, 'official', 'the S&P lists BRK.B; a dash spelling must not read as off-index');
  assert.equal(official.ticker, 'BRK.B');
  assert.equal(g.setOverride('BRK-B', 'Health Care Supplies', 'x').ticker, 'BRK.B');
  const a = (await desk.classification('BRK.B')).data;
  assert.equal(a.status, 'user');
  assert.equal(a.replaced.status, 'official');
  const inBoth = ['35101010', (await desk.classification('BRK.B')).data.sub_industry.code];
  const lists = await Promise.all(inBoth.map((c) => desk.members('sub_industry', c, { include_user: true })));
  assert.equal(lists.flatMap((l) => l.data.members).filter((m) => /^BRK/.test(m.ticker)).length, 1, 'listed once, not under both spellings');
  assert.equal(g.removeOverride('brk-b').removed, true);
});

test('removing an override that does not exist leaves overrides.json alone (no file is created)', () => {
  const dir = tmp();
  const g = supplier({ dir });
  assert.deepEqual(g.removeOverride('NOPE'), { ticker: 'NOPE', removed: false });
  assert.equal(fs.existsSync(path.join(dir, 'overrides.json')), false);
});
