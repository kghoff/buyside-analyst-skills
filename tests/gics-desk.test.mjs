// GICS through the front desk: the user's overrides and the provider slot. An override counted as official would
// skew a group ranking; an override a provider's answer could hide would silently undo the user's call. No network.
import test from 'node:test';
import assert from 'node:assert/strict';
import { marketData } from '../lib/marketdata/index.mjs';
import { supplier } from './gics-helpers.mjs';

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
