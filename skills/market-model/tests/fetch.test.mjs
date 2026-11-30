// The S&P 500 level and the 10-year yield come through lib/marketdata (the provider slot), one close per New York
// date, and a missing series fails loudly: every Market row needs both.
import test from 'node:test';
import assert from 'node:assert/strict';
import { closes, collect } from '../scripts/fetch_market.mjs';

const bar = (d, c) => ({ date: new Date(`${d}T21:00:00Z`), close: c });
const desk = (g, t) => ({
  provider: 'free',
  bars: async (sym) => { assert.equal(sym, '^GSPC'); return { data: { quotes: g }, source: 'yahoo', fallback: null }; },
  treasury10y: async () => ({ data: { quotes: t }, source: 'yahoo', fallback: null }),
});

test('closes: one per date, sorted, nulls dropped', () => {
  const s = closes({ quotes: [bar('2026-11-28', 6900), bar('2026-11-27', 6850), { date: new Date('2026-11-26T21:00:00Z'), close: null }] });
  assert.deepEqual(s, { dates: ['2026-11-27', '2026-11-28'], close: [6850, 6900] });
});

test('collect returns both series with their sources', async () => {
  const r = await collect(desk([bar('2026-11-28', 6900)], [bar('2026-11-28', 4.1)]), '2026-11-01', async () => {});
  assert.deepEqual(r.gspc.close, [6900]);
  assert.deepEqual(r.tnx.close, [4.1]);
  assert.match(r.gspc.source, /\^GSPC/);
  assert.match(r.tnx.source, /\^TNX/);
});

test('an empty series stops the fetch', async () => {
  await assert.rejects(collect(desk([], [bar('2026-11-28', 4.1)]), '2026-11-01', async () => {}), /no \^GSPC closes/);
});
