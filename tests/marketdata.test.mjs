// lib/marketdata: the one market-data layer. These tests pin the behaviour the 8 fetch scripts relied on before the
// move (retries, ticker spelling, the price CSV) and the provider slot's fallback rules.
import test from 'node:test';
import assert from 'node:assert/strict';
import { yahooSymbol, retry, POLICY, toCsv, NOT_FOUND } from '../lib/marketdata/util.mjs';

const instant = async () => {};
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
  assert.equal(await retry(failing(['boom', 'boom']), 'Yahoo X', POLICY.standard, instant), 'ok');
  assert.deepEqual(err.mock.calls.map((c) => c.arguments[0]),
    ['Yahoo X failed (boom); retrying in 5s', 'Yahoo X failed (boom); retrying in 15s']);
});

test('standard policy: not-found gives up at once, label-prefixed', async (t) => {
  t.mock.method(console, 'error', () => {});
  await assert.rejects(retry(failing(['Quote not found for symbol: Q']), 'Yahoo Q', POLICY.standard, instant),
    { message: 'Yahoo Q: Quote not found for symbol: Q' });
});

test('consensus policy: no not-found shortcut, gives up after 3 waits', async (t) => {
  const err = t.mock.method(console, 'error', () => {});
  await assert.rejects(retry(failing(['not found', 'not found', 'not found', 'not found']), 'Yahoo quoteSummary',
    POLICY.consensus, instant), { message: 'Yahoo quoteSummary: not found' });
  assert.equal(err.mock.callCount(), 3);
});

test('prices policy: one retry after 15s; the final error is not prefixed', async (t) => {
  const err = t.mock.method(console, 'error', () => {});
  await assert.rejects(retry(failing(['timeout', 'timeout again']), 'Yahoo X', POLICY.prices, instant),
    { message: 'timeout again' });
  assert.deepEqual(err.mock.calls.map((c) => c.arguments[0]), ['Yahoo X failed (timeout); retrying in 15s']);
});

test('quiet policy logs nothing', async (t) => {
  const err = t.mock.method(console, 'error', () => {});
  assert.equal(await retry(failing(['boom']), 'Yahoo chart X', POLICY.quiet, instant), 'ok');
  assert.equal(err.mock.callCount(), 0);
});

test('NOT_FOUND matches the messages yahoo-finance2 uses', () => {
  for (const m of ['Quote not found for symbol: Q', 'No data found, symbol may be delisted', 'Invalid Search Query']) assert.match(m, NOT_FOUND);
});

test('toCsv: stooq header plus Adj Close, one row per New York date (last wins), ascending', () => {
  const q = (iso, close) => ({ date: new Date(iso), open: 1, high: 2, low: 0.5, close, adjclose: close, volume: 10 });
  const csv = toCsv([q('2025-01-03T14:30:00Z', 11), q('2025-01-02T14:30:00Z', 10), q('2025-01-03T20:00:00Z', 12),
    { date: new Date('2025-01-06T14:30:00Z'), close: null }]);
  assert.equal(csv, 'Date,Open,High,Low,Close,Adj Close,Volume\n2025-01-02,1,2,0.5,10,10,10\n2025-01-03,1,2,0.5,12,12,10\n');
});
