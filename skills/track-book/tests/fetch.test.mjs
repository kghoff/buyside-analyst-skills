// Today's price is the one live input: the last close per ticker through lib/marketdata, its date and who answered.
// A ticker that fails is named with its error and has no price (the workbook leaves it blank), never another day's.
import test from 'node:test';
import assert from 'node:assert/strict';
import { collect } from '../scripts/fetch_prices.mjs';

const bar = (d, c) => ({ date: new Date(`${d}T21:00:00Z`), close: c });

test('last close per ticker, failures named', async () => {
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
