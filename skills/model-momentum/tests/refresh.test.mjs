// The refresh entry point and the monthly schedule. The desk is faked here (the lib tests cover the layer itself);
// the live test, under `run-tests.sh --full`, checks Yahoo still answers in the shapes the layer reads.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { main } from '../scripts/refresh_universe.mjs';
import { plist, LABEL } from '../scripts/schedule.mjs';
import { universeSupplier } from '../../../lib/marketdata/universe.mjs';
import { marketData } from '../../../lib/marketdata/index.mjs';
import YF from 'yahoo-finance2';

const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'momentum-'));
const NOW = new Date('2026-11-29T17:00:00Z');
const bars = { quotes: [{ date: '2026-11-27T14:30:00Z', close: 10, adjclose: 10 }] };
const trend = { earningsTrend: { trend: [{ period: '0y', endDate: '2026-12-31', epsTrend: { current: 1, '90daysAgo': 0.9 } }] },
  price: { regularMarketPrice: 10, currency: 'USD' } };
const desk = (members) => ({
  hierarchy: async () => ({ data: { as_of: '2026-11-29', rows: [{ sector: { code: '10' } }] } }),
  members: async () => ({ data: { members: members.map((t) => ({ ticker: t, index: 'S&P 500', status: 'official' })) } }),
  bars: async () => ({ data: bars }), quote: async () => ({ data: trend }),
});
const sup = (dir) => universeSupplier({ dir, now: () => NOW, sleep: async () => {}, log: () => {}, gap: 0 });

test('refresh_universe: takes the snapshot, then --scheduled does nothing while it is young', async () => {
  const dir = tmp();
  const r = await main([], { desk: desk(['AAA', 'BBB']), universe: sup(dir) });
  assert.equal(r.refreshed, true);
  const again = await main(['--scheduled'], { desk: desk(['AAA', 'BBB']), universe: sup(dir) });
  assert.equal(again.refreshed, false);
});

test('refresh_universe: --extras fetches tickers outside the universe', async () => {
  const r = await main(['--extras', 'WMK', 'IMKTA'], { desk: desk([]), universe: sup(tmp()) });
  assert.deepEqual(Object.keys(r.rows), ['WMK', 'IMKTA']);
});

test('refresh_universe: a rejected first snapshot is an error (exit 1), not a silent success', async () => {
  const bad = { ...desk(['AAA']), quote: async () => ({ data: {} }) };   // no estimates for anyone
  await assert.rejects(main([], { desk: bad, universe: sup(tmp()) }), /no usable universe snapshot: estimates for 0 of 1/);
});

test('refresh_universe: usage errors', async () => {
  for (const a of [['--extras'], ['--bogus'], ['--extras', '--force']]) {
    await assert.rejects(main(a, { desk: desk([]), universe: sup(tmp()) }), /usage: refresh_universe/);
  }
});

test('schedule: the plist runs the refresh with --scheduled on the 1st at 07:00, logging to the universe folder', () => {
  const p = plist({ node: '/usr/local/bin/node', script: '/x/refresh_universe.mjs', log: '/r/_universe/refresh.log',
    settings: '/s & t.json' });
  assert.match(plist({ settings: 'rel.json', node: 'n', script: 's', log: 'l' }), new RegExp(`<string>${process.cwd()}/rel\\.json</string>`),
    'a relative settings path is made absolute: launchd starts the job in /');
  assert.match(p, new RegExp(`<string>${LABEL.replace(/\./g, '\\.')}</string>`));
  assert.match(p, /<string>\/usr\/local\/bin\/node<\/string><string>\/x\/refresh_universe\.mjs<\/string><string>--scheduled<\/string>/);
  assert.match(p, /<key>Day<\/key><integer>1<\/integer><key>Hour<\/key><integer>7<\/integer>/);
  assert.match(p, /<key>StandardOutPath<\/key><string>\/r\/_universe\/refresh\.log<\/string>/);
  assert.match(p, /<string>\/s &amp; t\.json<\/string>/, 'XML-escaped');
  assert.doesNotMatch(plist({ settings: null, node: 'n', script: 's', log: 'l' }), /EnvironmentVariables/);
});

test('live: Yahoo still answers in the shapes the layer reads (3 tickers + the benchmark)',
  { skip: !process.env.GICS_LIVE && 'set GICS_LIVE=1 to run (run-tests.sh --full does)' }, async () => {
    const yahoo = marketData({ yahoo: new YF({ suppressNotices: ['yahooSurvey'] }) });
    const live = { ...yahoo, ...desk(['DXCM', 'KO', 'BRK.B']), bars: yahoo.bars, quote: yahoo.quote };
    const dir = tmp();
    const r = await sup(dir).refresh(live);
    assert.equal(r.refreshed, true, JSON.stringify(r.problems));
    assert.equal(r.benchmark, '^SP500TR');
    const rows = sup(dir).read({ prices: true }).rows;
    for (const t of ['DXCM', 'KO', 'BRK.B']) {
      assert.ok(rows[t].estimates?.fy1?.end && rows[t].estimates.fy1.d90 !== undefined, `${t} estimates`);
      assert.ok(rows[t].valuation?.price > 0, `${t} price`);
      assert.ok(rows[t].prices.dates.length > 2000, `${t} ten years of bars`);
    }
  });
