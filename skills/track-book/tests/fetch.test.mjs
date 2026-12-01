// Today's price is the one live input: the last price per ticker (intraday during market hours) through lib/marketdata, its date and who answered.
// A ticker that fails is named with its error and has no price (the workbook leaves it blank), never another day's.
import test from 'node:test';
import assert from 'node:assert/strict';
import { collect } from '../scripts/fetch_prices.mjs';

const bar = (d, c) => ({ date: new Date(`${d}T21:00:00Z`), close: c });

test('last price per ticker, failures named', async () => {
  const md = { bars: async (t) => {
    if (t === 'BAD') throw new Error('no data');
    return { data: { quotes: [bar('2026-11-27', 80), bar('2026-11-30', 82.51), { date: new Date(), close: null }] },
      source: 'yahoo', fallback: null };
  } };
  const got = await collect(md, ['WAT', 'BAD'], '2026-11-20', async () => {});
  assert.deepEqual(got.prices.WAT, { price: 82.51, date: '2026-11-30', source: 'Yahoo Finance chart' });
  assert.equal(got.prices.BAD, undefined);
  assert.match(got.failed.BAD, /no data/);
});

// One price per refresh is cheap to retry once; the standard policy's three waits (about a minute) per dead ticker
// would stall the whole book on one bad name. The prices policy: one retry, then the ticker is named as failed.
test('a failing ticker is retried once, then named', async () => {
  let calls = 0;
  const waits = [];
  const md = { bars: async () => { calls += 1; throw new Error('HTTP 503'); } };
  const got = await collect(md, ['BAD'], '2026-11-20', async (ms) => { waits.push(ms); });
  assert.equal(calls, 2);
  assert.equal(waits.length, 1);
  assert.match(got.failed.BAD, /HTTP 503/);
});
