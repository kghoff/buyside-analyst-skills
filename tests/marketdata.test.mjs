// lib/marketdata: the one market-data layer. These tests pin the behaviour the 8 fetch scripts relied on before the
// move (retries, ticker spelling, the price CSV) and the provider slot's fallback rules.
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import { yahooSymbol, retry, POLICY, toCsv, NOT_FOUND } from '../lib/marketdata/util.mjs';

const waitsOf = () => { const w = []; const sleep = async (ms) => { w.push(ms); }; sleep.waits = w; return sleep; };
const failing = (msgs, value = 'ok') => { let n = 0; return async () => { if (n < msgs.length) throw new Error(msgs[n++]); return value; }; };

test('yahooSymbol dashes share classes only (Yahoo answers BRK.B with an empty object)', () => {
  assert.equal(yahooSymbol('BRK.B'), 'BRK-B');
  assert.equal(yahooSymbol('BF.A'), 'BF-A');
  assert.equal(yahooSymbol('SAP.DE'), 'SAP.DE');
  assert.equal(yahooSymbol('7203.T'), '7203.T');
  assert.equal(yahooSymbol('DXCM'), 'DXCM');
});

test('standard policy: logs each retry, then succeeds', async (t) => {
  const err = t.mock.method(console, 'error', () => {});
  const sl = waitsOf();
  assert.equal(await retry(failing(['boom', 'boom']), 'Yahoo X', POLICY.standard, sl), 'ok');
  assert.deepEqual(sl.waits, [5000, 15000]);
  assert.deepEqual(err.mock.calls.map((c) => c.arguments[0]),
    ['Yahoo X failed (boom); retrying in 5s', 'Yahoo X failed (boom); retrying in 15s']);
});

test('standard policy: not-found gives up at once, label-prefixed', async (t) => {
  t.mock.method(console, 'error', () => {});
  const sl = waitsOf();
  await assert.rejects(retry(failing(['Quote not found for symbol: Q']), 'Yahoo Q', POLICY.standard, sl),
    { message: 'Yahoo Q: Quote not found for symbol: Q' });
  assert.deepEqual(sl.waits, []);
});

test('consensus policy: no not-found shortcut, gives up after 3 waits', async (t) => {
  const err = t.mock.method(console, 'error', () => {});
  const sl = waitsOf();
  await assert.rejects(retry(failing(['not found', 'not found', 'not found', 'not found']), 'Yahoo quoteSummary',
    POLICY.consensus, sl), { message: 'Yahoo quoteSummary: not found' });
  assert.deepEqual(sl.waits, [5000, 15000, 45000]);
  assert.equal(err.mock.callCount(), 3);
});

test('prices policy: one retry after 15s; the final error is not prefixed', async (t) => {
  const err = t.mock.method(console, 'error', () => {});
  const sl = waitsOf();
  await assert.rejects(retry(failing(['timeout', 'timeout again']), 'Yahoo X', POLICY.prices, sl),
    { message: 'timeout again' });
  assert.deepEqual(sl.waits, [15000]);
  assert.deepEqual(err.mock.calls.map((c) => c.arguments[0]), ['Yahoo X failed (timeout); retrying in 15s']);
});

test('quiet policy logs nothing', async (t) => {
  const err = t.mock.method(console, 'error', () => {});
  const sl = waitsOf();
  assert.equal(await retry(failing(['boom']), 'Yahoo chart X', POLICY.quiet, sl), 'ok');
  assert.equal(err.mock.callCount(), 0);
  assert.deepEqual(sl.waits, [5000]);
});

test('prices policy: a not-found error gives up at once, unprefixed, with no log line', async (t) => {
  const err = t.mock.method(console, 'error', () => {});
  const sl = waitsOf();
  await assert.rejects(retry(failing(['Quote not found for symbol: Q']), 'Yahoo Q', POLICY.prices, sl),
    { message: 'Quote not found for symbol: Q' });
  assert.equal(err.mock.callCount(), 0);
  assert.deepEqual(sl.waits, []);
});

test('NOT_FOUND matches the messages yahoo-finance2 uses', () => {
  for (const m of ['Quote not found for symbol: Q', 'No data found, symbol may be delisted', 'Invalid Search Query']) assert.match(m, NOT_FOUND);
  assert.doesNotMatch('fetch failed: ETIMEDOUT', NOT_FOUND);
});

test('toCsv: stooq header plus Adj Close, one row per New York date (last wins), ascending', () => {
  const q = (iso, close) => ({ date: new Date(iso), open: 1, high: 2, low: 0.5, close, adjclose: close, volume: 10 });
  const csv = toCsv([q('2025-01-03T14:30:00Z', 11), q('2025-01-02T14:30:00Z', 10), q('2025-01-03T20:00:00Z', 12),
    { date: new Date('2025-01-06T14:30:00Z'), close: null }]);
  assert.equal(csv, 'Date,Open,High,Low,Close,Adj Close,Volume\n2025-01-02,1,2,0.5,10,10,10\n2025-01-03,1,2,0.5,12,12,10\n');
});
import fs from 'node:fs';
import os from 'node:os';
import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { marketData, stampSource } from '../lib/marketdata/index.mjs';
import { loadProvider } from '../lib/marketdata/provider.mjs';

function fakeYahoo() {
  const calls = [];
  const rec = (m) => async (...a) => { calls.push([m, ...a]); return { from: 'yahoo', m }; };
  return { calls, quoteSummary: rec('quoteSummary'), chart: rec('chart'), options: rec('options') };
}
const MODS = ['price', 'summaryDetail'];

test('free: each question goes to Yahoo with the same arguments the scripts used', async () => {
  const y = fakeYahoo();
  const md = marketData({ yahoo: y, provider: null });
  assert.equal(md.provider, 'free');
  assert.deepEqual(await md.quote('BRK.B', MODS), { data: { from: 'yahoo', m: 'quoteSummary' }, source: 'yahoo', fallback: null });
  const from = new Date('2026-11-10T00:00:00Z');
  await md.dailyPrices('DXCM'); await md.bars('DXCM', from); await md.splits('DXCM', '2020-11-12');
  await md.optionExpiries('DXCM'); await md.optionChain('DXCM', from);
  assert.deepEqual(y.calls, [
    ['quoteSummary', 'BRK-B', { modules: MODS }],
    ['chart', 'DXCM', { period1: '1970-01-01', interval: '1d', events: 'div|split' }],
    ['chart', 'DXCM', { period1: from, interval: '1d' }],
    ['chart', 'DXCM', { period1: '2020-11-12', interval: '1mo', events: 'split' }],
    ['options', 'DXCM'],
    ['options', 'DXCM', { date: from }],
  ]);
  y.calls.length = 0;
  for (const fn of ['dailyPrices', 'bars', 'splits', 'optionExpiries', 'optionChain']) await md[fn]('BRK.B', from);
  assert.deepEqual(y.calls.map((c) => c[1]), Array(5).fill('BRK-B'));
});

// WHY: model-valuation's bond comparison (R-210) reads the earnings yield against the 10-year Treasury. The series is
// named neutrally ('US10Y') at the front desk so a provider adapter can answer it in its own terms; the free path asks
// Yahoo for ^TNX's daily closes, which yahooSymbol must not rewrite.
test('treasury10y: the free path asks Yahoo for ^TNX daily closes from the given date', async () => {
  const y = fakeYahoo();
  const md = marketData({ yahoo: y, provider: null });
  const from = new Date('2026-11-15T00:00:00Z');
  assert.deepEqual(await md.treasury10y('US10Y', from), { data: { from: 'yahoo', m: 'chart' }, source: 'yahoo', fallback: null });
  assert.deepEqual(y.calls, [['chart', '^TNX', { period1: from, interval: '1d' }]]);
});

// WHY: the weekly monitor's web researcher starts from the period's headlines. The front desk asks Yahoo search for
// news only (no quote matches), spells the ticker Yahoo's way, and hands the list back unchanged (title, link,
// publisher, date); the article itself is fetched by an agent, never here.
test('news asks Yahoo search for the ticker and returns its news list unchanged', async () => {
  const calls = [];
  const yahoo = { ...fakeYahoo(), search: async (q, o) => { calls.push([q, o]); return { news: [{ title: 'T', link: 'L', publisher: 'P', providerPublishTime: '2026-12-01T00:00:00Z' }] }; } };
  const md = marketData({ yahoo, provider: null });
  const r = await md.news('BRK.B', 25);
  assert.deepEqual(calls, [['BRK-B', { newsCount: 25, quotesCount: 0 }]]);
  assert.equal(r.source, 'yahoo');
  assert.equal(r.data.news[0].title, 'T');
});

test('nasdaq: same URL and errors as model-consensus had; keeps BRK.B dotted', async () => {
  const urls = [];
  const ok = async (u) => { urls.push(u); return { ok: true, json: async () => ({ data: { x: 1 } }) }; };
  const md = marketData({ yahoo: fakeYahoo(), fetchImpl: ok, provider: null });
  assert.deepEqual(await md.nasdaqAnalyst('BRK.B', 'ratings'), { data: { x: 1 }, source: 'nasdaq', fallback: null });
  assert.deepEqual(urls, ['https://api.nasdaq.com/api/analyst/BRK.B/ratings']);
  const bad = marketData({ yahoo: fakeYahoo(), fetchImpl: async () => ({ ok: false, status: 500 }), provider: null });
  await assert.rejects(bad.nasdaqAnalyst('X', 'ratings'), { message: 'HTTP 500' });
  const empty = marketData({ yahoo: fakeYahoo(), fetchImpl: async () => ({ ok: true, json: async () => ({ status: { code: 'x' } }) }), provider: null });
  await assert.rejects(empty.nasdaqAnalyst('X', 'ratings'), { message: '{"code":"x"}' });
});

test('provider: a complete answer is used and Yahoo is never asked', async () => {
  const y = fakeYahoo();
  const md = marketData({ yahoo: y, provider: { name: 'acme', quote: async () => ({ data: { price: 1, summaryDetail: 2 } }) } });
  assert.equal(md.provider, 'acme');
  assert.deepEqual(await md.quote('DXCM', MODS), { data: { price: 1, summaryDetail: 2 }, source: 'acme', fallback: null });
  assert.equal(y.calls.length, 0);
});

for (const reason of ['unsupported', 'not_covered', 'unavailable']) {
  test(`provider says ${reason}: falls back to Yahoo, stamped, with a FALLBACK line`, async () => {
    const lines = [];
    const md = marketData({ yahoo: fakeYahoo(), log: (m) => lines.push(m),
      provider: { name: 'acme', quote: async () => ({ cannot: reason, detail: 'd' }) } });
    const r = await md.quote('DXCM', MODS);
    assert.deepEqual([r.source, r.fallback], ['yahoo', { provider: 'acme', reason }]);
    assert.deepEqual(lines, [`FALLBACK DXCM quote: acme ${reason} (d); used yahoo`]);
  });
}

test('provider without the method = unsupported; a throw = unavailable; a quote missing a module = unavailable', async () => {
  const lines = [];
  const mk = (p) => marketData({ yahoo: fakeYahoo(), log: (m) => lines.push(m), provider: { name: 'acme', ...p } });
  assert.equal((await mk({}).dailyPrices('DXCM')).fallback.reason, 'unsupported');
  assert.equal((await mk({ quote: async () => { throw new Error('503'); } }).quote('DXCM', MODS)).fallback.reason, 'unavailable');
  assert.equal((await mk({ quote: async () => ({ data: { price: 1 } }) }).quote('DXCM', MODS)).fallback.reason, 'unavailable');
  assert.deepEqual(lines, ['FALLBACK DXCM dailyPrices: acme unsupported (no dailyPrices); used yahoo',
    'FALLBACK DXCM quote: acme unavailable (503); used yahoo',
    'FALLBACK DXCM quote: acme unavailable (missing modules: summaryDetail); used yahoo']);
});

test('stampSource: free leaves the text alone; a provider answer renames it; a fallback is suffixed', () => {
  const T = 'Yahoo Finance quoteSummary (price)';
  assert.equal(stampSource(T, { source: 'yahoo', fallback: null }), T);
  assert.equal(stampSource(T, { source: 'acme', fallback: null }), 'acme quoteSummary (price)');
  assert.equal(stampSource(T, { source: 'yahoo', fallback: { provider: 'acme', reason: 'not_covered' } }),
    `${T} (provider fallback: not_covered)`);
  const fb = { source: 'yahoo', fallback: { provider: 'acme', reason: 'not_covered' } };
  assert.equal(stampSource(T, fb, fb), `${T} (provider fallback: not_covered)`);   // said once, not once per call
});

// WHY: the skills carry on after a fetch exits 1 and read whatever file is in the work folder. A bad provider
// setting must therefore still clear or overwrite the previous run's output, never leave it to be read as fresh.
test('a bad market_data_provider setting leaves no stale output (short.json, price CSV)', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'md-bad-'));
  const settings = path.join(dir, 's.json');
  fs.writeFileSync(settings, JSON.stringify({ market_data_provider: 'factset' }));
  const env = { ...process.env, BUYSIDE_SETTINGS: settings };
  const root = fileURLToPath(new URL('..', import.meta.url));
  const work = path.join(dir, 'work');
  fs.mkdirSync(work);
  fs.writeFileSync(path.join(work, 'short.json'), '{"ticker":"DXCM","price":1}');
  const a = spawnSync('node', [path.join(root, 'skills/model-short/scripts/fetch_short.mjs'), work, 'DXCM'], { env, encoding: 'utf8' });
  assert.equal(a.status, 1, a.stderr);
  assert.match(JSON.parse(fs.readFileSync(path.join(work, 'short.json'), 'utf8')).error, /not a known provider/);
  const px = path.join(dir, 'px');
  fs.mkdirSync(px);
  fs.writeFileSync(path.join(px, 'dxcm_us_d.csv'), 'stale\n');
  fs.writeFileSync(path.join(px, 'dxcm_us_d.source.json'), '{}');
  const b = spawnSync('node', [path.join(root, 'skills/model-price-history/scripts/fetch_prices.mjs'), px, 'DXCM'], { env, encoding: 'utf8' });
  assert.equal(b.status, 1, b.stderr);
  assert.ok(!fs.existsSync(path.join(px, 'dxcm_us_d.csv')) && !fs.existsSync(path.join(px, 'dxcm_us_d.source.json')));
  assert.match(b.stdout, /not a known provider/);
});

test('the market_data_provider setting: free by default; an unknown name stops with the known list', () => {
  assert.equal(loadProvider('free'), null);
  assert.throws(() => loadProvider('factset', {}), { message: 'market_data_provider "factset" is not a known provider (known: free)' });
  assert.equal(loadProvider('acme', { acme: () => ({ name: 'acme' }) }).name, 'acme');
  const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'md-')), 's.json');
  fs.writeFileSync(f, JSON.stringify({ market_data_provider: 'factset' }));
  const old = process.env.BUYSIDE_SETTINGS;
  process.env.BUYSIDE_SETTINGS = f;
  try { assert.throws(() => marketData({ yahoo: fakeYahoo() }), /not a known provider/); } finally { process.env.BUYSIDE_SETTINGS = old; }
});

// A fetch that skips lib/marketdata also skips the provider slot: that skill would quietly stay on Yahoo after a
// provider is set up. Only the 13 known scripts may load yahoo-finance2, and they may only construct the client.
test('skill scripts reach Yahoo and Nasdaq only through lib/marketdata', () => {
  const root = new URL('..', import.meta.url);
  const ALLOWED = new Set(['model-price-history/scripts/fetch_prices.mjs', 'model-multiples/scripts/fetch_prices.mjs',
    'model-summary/scripts/fetch_prices.mjs', 'model-multiples/scripts/fetch_comps.mjs', 'model-short/scripts/fetch_short.mjs',
    'model-earnings-before/scripts/fetch_earnings.mjs', 'model-earnings-after/scripts/fetch_after.mjs',
    'model-consensus/scripts/fetch.mjs', 'model-valuation/scripts/fetch_treasury.mjs',
    'model-momentum/scripts/refresh_universe.mjs', 'market-model/scripts/fetch_market.mjs',
    'track-monitor/scripts/fetch_week.mjs', 'track-book/scripts/fetch_prices.mjs']);
  const files = fs.globSync('skills/*/scripts/*.mjs', { cwd: fileURLToPath(root) });
  assert.ok(files.length > 20, `found only ${files.length} scripts: wrong folder?`);
  const bad = [];
  for (const f of files) {
    const src = fs.readFileSync(new URL(f, root), 'utf8');
    const rel = f.split(path.sep).join('/').replace(/^skills\//, '');   // globSync gives '\' on Windows
    if (/from 'yahoo-finance2'/.test(src) && !ALLOWED.has(rel)) bad.push(`${rel} imports yahoo-finance2`);
    if (/\b(yf|YF)\.(quoteSummary|chart|options)\(/.test(src)) bad.push(`${rel} calls Yahoo directly`);
    if (/api\.nasdaq\.com/.test(src)) bad.push(`${rel} calls Nasdaq directly`);
  }
  assert.deepEqual(bad, []);
});
