// The universe layer (lib/marketdata/universe.mjs): what model-momentum's group measures are built from. Each test
// says why the behaviour matters to the numbers on the Momentum tab.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { universeSupplier, estimatesFrom, valuationFrom, seriesFrom, gate, SURVIVORSHIP } from '../lib/marketdata/universe.mjs';
import { REC, DAY0, plus, tmp, fakeDesk, supplier } from './universe-helpers.mjs';

test('estimatesFrom keeps both fiscal years with their end dates (the NTM blend weights them by days left)', () => {
  const e = estimatesFrom(REC.DXCM);
  assert.deepEqual(Object.keys(e), ['fy1', 'fy2']);
  assert.equal(e.fy1.end, '2026-12-31');
  assert.equal(e.fy2.end, '2027-12-31');
  assert.equal(e.fy1.now, 2.70066);
  assert.equal(e.fy1.d90, 2.66466);
  assert.equal(e.fy2.d7, 3.13483);
  assert.equal(e.fy1.up30, 20);
  assert.equal(e.fy1.down7, 0, 'Yahoo spells it downLast7Days; a missed spelling would read as null');
  assert.equal(e.fy1.analysts, 25);
});

test('estimatesFrom: no EPS trend is null, never zeros (a zero would count as a revision)', () => {
  assert.equal(estimatesFrom({ earningsTrend: { trend: [] } }), null);
  assert.equal(estimatesFrom({}), null);
  const half = estimatesFrom({ earningsTrend: { trend: [{ period: '0y', endDate: '2026-12-31', epsTrend: { current: 1 } }] } });
  assert.equal(half.fy2, null);
  assert.equal(half.fy1.d90, null);
});

test('valuationFrom: price, shares, EPS and P/E as Yahoo gives them; no price is null', () => {
  const v = valuationFrom(REC.DXCM);
  assert.equal(v.price, REC.DXCM.price.regularMarketPrice);
  assert.equal(v.shares, REC.DXCM.defaultKeyStatistics.sharesOutstanding);
  assert.equal(v.forward_pe, REC.DXCM.summaryDetail.forwardPE);
  assert.equal(valuationFrom({ price: {} }), null);
});

test('seriesFrom: one bar per New York date, ascending, close and adjusted close kept apart', () => {
  const s = seriesFrom({ quotes: [
    { date: '2026-11-25T14:30:00Z', close: 10, adjclose: 9.5 },
    { date: '2026-11-24T14:30:00Z', close: 9, adjclose: 8.6 },
    { date: '2026-11-25T20:00:00Z', close: 10.2, adjclose: 9.7 },   // a repeat of the 25th: the last wins
    { date: '2026-11-26T14:30:00Z', close: null },
  ] });
  assert.deepEqual(s, { dates: ['2026-11-24', '2026-11-25'], close: [9, 10.2], adjclose: [8.6, 9.7] });
});

test('gate: rejects a snapshot short of prices or estimates, saying which and by how much', () => {
  assert.deepEqual(gate({ prices: 100, estimates: 90 }, 100), []);
  const r = gate({ prices: 94, estimates: 84 }, 100);
  assert.equal(r.length, 2);
  assert.match(r[0], /prices for 94 of 100/);
  assert.match(r[1], /estimates for 84 of 100 .*85%/);
  assert.deepEqual(gate({ prices: 0, estimates: 0 }, 0), ['the index has no members in the GICS snapshot']);
});

test('refresh: only the S&P 500 members, the benchmark first, a dated snapshot with counts', async () => {
  const u = supplier();
  const desk = fakeDesk();
  const r = await u.refresh(desk);
  assert.equal(r.refreshed, true);
  assert.equal(r.as_of, '2026-11-29');
  assert.equal(r.members, 4, 'XRAY is S&P 400: not in the S&P 500 universe');
  assert.equal(r.benchmark, '^SP500TR');
  assert.equal(desk.calls[0][1], '^SP500TR');
  assert.equal(desk.calls[0][2], '2016-11-29', 'ten years of daily prices');
  const snap = u.read({ prices: false });
  assert.deepEqual(Object.keys(snap.rows).sort(), ['ABT', 'BRK.B', 'DXCM', 'KO']);
  assert.equal(snap.rows.DXCM.estimates.fy1.now, 2.70066);
  assert.equal(snap.survivorship, SURVIVORSHIP);
});

test('refresh: a ticker that fails after the retries is a problem line, the rest of the run carries on', async () => {
  const u = supplier();
  const r = await u.refresh(fakeDesk({ fail: { ABT: 'all' } }), { force: true });
  assert.equal(r.refreshed, false, '3 of 4 with prices is under the 95% gate');
  assert.match(r.rejected[0], /prices for 3 of 4/);
  assert.ok(r.problems.some((p) => /ABT: prices not fetched \(ABT prices: Too Many Requests\)/.test(p)));
  assert.ok(fs.existsSync(path.join(u.dir(), '2026-11-29.rejected')));
  assert.throws(() => u.read(), /no universe snapshot yet/, 'a rejected snapshot is never read');
});

test('refresh: a throttled ticker that recovers within the retries counts as fetched', async () => {
  const r = await supplier().refresh(fakeDesk({ fail: { KO: 2 } }));
  assert.equal(r.refreshed, true);
  assert.equal(r.counts.prices, 4);
});

test('refresh: a name with no estimates is null with a reason, counted against the gate, never filled', async () => {
  const u = supplier({ limits: { prices: 0.95, estimates: 0.7 } });
  const r = await u.refresh(fakeDesk({ noTrend: ['BRK.B'] }));
  assert.equal(r.refreshed, true);
  assert.equal(r.counts.estimates, 3);
  assert.equal(u.read({ prices: false }).rows['BRK.B'].estimates, null);
  assert.ok(r.problems.includes('BRK.B: no EPS trend (no analyst estimates on Yahoo)'));
});

test('refresh: SPY stands in when ^SP500TR has no bars, and the snapshot says so', async () => {
  const r = await supplier().refresh(fakeDesk({ noBench: ['^SP500TR'] }));
  assert.equal(r.benchmark, 'SPY');
  assert.ok(r.problems.includes('benchmark ^SP500TR: no bars'));
});

test('refresh: no benchmark at all writes nothing (relative returns would be meaningless)', async () => {
  const u = supplier();
  await assert.rejects(u.refresh(fakeDesk({ noBench: ['^SP500TR', 'SPY'] })), /no S&P 500 benchmark series/);
  assert.equal(u.status().as_of, null);
});

test('refresh: a crashed run resumes the same day without refetching finished tickers', async () => {
  const dir = tmp();
  let n = 0;
  const dies = universeSupplier({ dir, now: () => DAY0, log: () => {}, gap: 0,
    sleep: async () => { if (++n === 2) throw new Error('killed'); } });   // the process dies after the 2nd ticker
  await assert.rejects(dies.refresh(fakeDesk()), /killed/);
  assert.ok(fs.existsSync(path.join(dir, '.partial-2026-11-29')));
  const again = fakeDesk();
  const r = await supplier({ dir }).refresh(again);
  assert.equal(r.refreshed, true);
  assert.equal(r.members, 4);
  const quoted = again.calls.filter((c) => c[0] === 'quote').map((c) => c[1]);
  assert.deepEqual(quoted, ['DXCM', 'KO'], 'ABT and BRK.B were done before the crash');
  assert.ok(!fs.existsSync(path.join(dir, '.partial-2026-11-29')), 'the partial is removed once the snapshot is written');
});

test('refresh: a partial from an earlier day is discarded, not mixed into today', async () => {
  const dir = tmp();
  let n = 0;
  const dies = universeSupplier({ dir, now: () => DAY0, log: () => {}, gap: 0,
    sleep: async () => { if (++n === 2) throw new Error('killed'); } });
  await assert.rejects(dies.refresh(fakeDesk()), /killed/);
  const next = fakeDesk();
  await supplier({ dir, now: plus(1) }).refresh(next);
  assert.equal(next.calls.filter((c) => c[0] === 'quote').length, 4);
  assert.ok(!fs.existsSync(path.join(dir, '.partial-2026-11-29')));
});

test('refresh: skips a young snapshot (35 days for a run, 25 for the scheduled job) unless forced', async () => {
  const dir = tmp();
  await supplier({ dir }).refresh(fakeDesk());
  assert.equal((await supplier({ dir, now: plus(35) }).refresh(fakeDesk())).refreshed, false);
  assert.equal((await supplier({ dir, now: plus(24) }).refresh(fakeDesk(), { scheduled: true })).refreshed, false);
  assert.equal((await supplier({ dir, now: plus(25) }).refresh(fakeDesk(), { scheduled: true })).refreshed, true);
  assert.equal((await supplier({ dir, now: plus(26) }).refresh(fakeDesk(), { force: true })).refreshed, true);
});

test('refresh: a day already rejected is not retried that day without --force', async () => {
  const dir = tmp();
  await supplier({ dir }).refresh(fakeDesk({ fail: { ABT: 'all' } }));
  const desk = fakeDesk();
  const r = await supplier({ dir }).refresh(desk);
  assert.equal(r.refreshed, false);
  assert.match(r.rejected[0], /rerun with --force/);
  assert.equal(desk.calls.length, 0);
});

test('read: the snapshot on or before as_of; stale after 35 days; prices trimmed to the snapshot date', async () => {
  const dir = tmp();
  await supplier({ dir }).refresh(fakeDesk());
  await supplier({ dir, now: plus(40) }).refresh(fakeDesk());
  const later = supplier({ dir, now: plus(80) });
  assert.equal(later.read({ prices: false }).as_of, '2027-01-08');
  const old = later.read({ as_of: '2026-12-31', since: '2026-11-01' });
  assert.equal(old.as_of, '2026-11-29');
  assert.equal(old.stale, true, 'the snapshot read is 80 days old');
  assert.ok(old.rows.KO.prices.dates.every((d) => d >= '2026-11-01' && d <= '2026-11-29'));
  assert.equal(old.benchmark_prices.dates.at(-1) <= '2026-11-29', true);
});

test('read: a non-member comes from extras, labelled with its own date; an unknown ticker is null', async () => {
  const u = supplier();
  await u.refresh(fakeDesk());
  await u.fetchExtras(fakeDesk(), ['WMK']);
  const r = u.read({ tickers: ['DXCM', 'wmk', 'ZZZZ'], prices: false });
  assert.equal(r.rows.DXCM.extra, false);
  assert.equal(r.rows.WMK.extra, true);
  assert.equal(r.rows.WMK.as_of, '2026-11-29');
  assert.equal(r.rows.ZZZZ, null);
});

test('status: newest date, age, counts and rejected days; none says how to make one', async () => {
  const u = supplier();
  assert.match(u.status().reason, /refresh_universe\.mjs/);
  await u.refresh(fakeDesk());
  const s = u.status();
  assert.equal(s.as_of, '2026-11-29');
  assert.equal(s.age_days, 0);
  assert.equal(s.counts.prices, 4);
});

test('the supplier resolves its folder from the research_dir setting, under _universe', () => {
  const u = universeSupplier();
  assert.match(u.dir(), /_universe$/);
});
