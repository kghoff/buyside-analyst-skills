// The universe layer (lib/marketdata/universe.mjs): what model-momentum's group measures are built from. Each test
// says why the behaviour matters to the numbers on the Momentum tab.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { FETCH_POLICY, universeSupplier, estimatesFrom, valuationFrom, seriesFrom, gate, SURVIVORSHIP } from '../lib/marketdata/universe.mjs';
import { REC, DAY0, plus, tmp, fakeDesk, supplier, MEMBERS_500, MEMBERS_1500 } from './universe-helpers.mjs';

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

test('valuationFrom keeps the dividend yield: a decimal, 0 for a non-payer, null when Yahoo sends no summaryDetail', () => {
  const q = { price: { regularMarketPrice: 50, currency: 'USD', marketCap: 5e9 }, defaultKeyStatistics: { sharesOutstanding: 1e8 } };
  assert.equal(valuationFrom({ ...q, summaryDetail: { dividendYield: 0.0213 } }).dividend_yield, 0.0213);
  assert.equal(valuationFrom({ ...q, summaryDetail: {} }).dividend_yield, 0);          // a non-payer: Yahoo omits it
  assert.equal(valuationFrom(q).dividend_yield, null);                                  // no module: unknown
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

test('refresh: the S&P 1500 is the 500, 400 and 600 official members, a ticker in two lists once, each with its index', async () => {
  // a thin group needs the mid and small caps in its basket; a name counted twice would weigh double in the group's
  // median and its aggregate NTM EPS; a user override is not an index member
  const u = supplier();
  const desk = fakeDesk();
  const r = await u.refresh(desk);
  assert.equal(r.refreshed, true);
  assert.equal(r.as_of, '2026-11-29');
  assert.equal(r.members, MEMBERS_1500.length);
  assert.equal(r.benchmark, '^SP500TR');
  assert.equal(desk.calls[0][1], '^SP500TR');
  assert.equal(desk.calls[0][2], '2016-11-29', 'ten years of daily prices');
  assert.equal(desk.calls.filter((c) => c[0] === 'quote' && c[1] === 'CORT').length, 1, 'CORT is fetched once');
  const snap = u.read({ prices: false });
  assert.equal(snap.universe, 'S&P 1500');
  assert.deepEqual(Object.keys(snap.rows).sort(), MEMBERS_1500);
  assert.equal(snap.rows.XRAY.index, 'S&P 400');
  assert.equal(snap.rows.WDFC.index, 'S&P 600');
  assert.equal(snap.rows.DXCM.index, 'S&P 500');
  assert.equal(snap.rows.CORT.index, 'S&P 400', 'the first list seen is kept (the GICS layer already keeps the larger)');
  assert.equal(snap.rows.DXCM.estimates.fy1.now, 2.70066);
  assert.equal(snap.survivorship, SURVIVORSHIP);
});

test('refresh: a young snapshot of another universe does not count as young (the switch to the 1500 runs at once)', async () => {
  // the live store holds an S&P 500 snapshot from 2026-11-29; waiting 25 days for the first 1500 would leave thin
  // groups without their mid and small caps for a month
  const dir = tmp();
  await supplier({ dir }).refresh(fakeDesk(), { index: 'S&P 500', force: true, allowOld: true });
  const r = await supplier({ dir, now: plus(1) }).refresh(fakeDesk(), { scheduled: true });
  assert.equal(r.refreshed, true);
  assert.equal(r.members, MEMBERS_1500.length);
  assert.equal(supplier({ dir, now: plus(1) }).read({ prices: false }).universe, 'S&P 1500');
  const again = await supplier({ dir, now: plus(2) }).refresh(fakeDesk(), { scheduled: true });
  assert.equal(again.refreshed, false, 'once the 1500 is in, the age rule is back');
});

test('read: an older S&P 500 snapshot still reads and says its universe; rows written before index existed say null', async () => {
  // the 2026-11-29 snapshot has no index in tickers.json: a reader must not break on it, nor invent an index
  const dir = tmp();
  await supplier({ dir }).refresh(fakeDesk(), { index: 'S&P 500', force: true, allowOld: true });
  const u = supplier({ dir });
  const r = u.read({ prices: false });
  assert.equal(r.universe, 'S&P 500');
  assert.deepEqual(Object.keys(r.rows).sort(), MEMBERS_500);
  assert.equal(r.rows.DXCM.index, 'S&P 500');
  const f = path.join(dir, '2026-11-29', 'tickers.json');
  const t = JSON.parse(fs.readFileSync(f, 'utf8'));
  for (const k of Object.keys(t)) delete t[k].index;
  fs.writeFileSync(f, JSON.stringify(t));
  const legacy = u.read({ prices: false });
  assert.equal(legacy.universe, 'S&P 500');
  assert.equal(legacy.rows.DXCM.index, null);
  assert.ok(legacy.rows.DXCM.estimates);
  assert.equal(u.status().universe, 'S&P 500');
});

test('refresh: a ticker that fails after the retries is a problem line, the rest of the run carries on', async () => {
  const u = supplier();
  const r = await u.refresh(fakeDesk({ fail: { ABT: 'all' } }), { force: true });
  assert.equal(r.refreshed, false, '6 of 7 with prices is under the 95% gate');
  assert.match(r.rejected[0], /prices for 6 of 7/);
  assert.ok(r.problems.some((p) => /ABT: prices not fetched \(ABT prices: Too Many Requests\)/.test(p)));
  assert.ok(fs.existsSync(path.join(u.dir(), '2026-11-29.rejected')));
  assert.throws(() => u.read(), /no universe snapshot yet/, 'a rejected snapshot is never read');
});

test('refresh: a throttled ticker that recovers within the retries counts as fetched', async () => {
  const r = await supplier().refresh(fakeDesk({ fail: { KO: 2 } }));
  assert.equal(r.refreshed, true);
  assert.equal(r.counts.prices, MEMBERS_1500.length);
});

test('refresh: a name with no estimates is null with a reason, counted against the gate, never filled', async () => {
  const u = supplier({ limits: { prices: 0.95, estimates: 0.7 } });
  const r = await u.refresh(fakeDesk({ noTrend: ['BRK.B'] }));
  assert.equal(r.refreshed, true);
  assert.equal(r.counts.estimates, MEMBERS_1500.length - 1);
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
  assert.equal(r.members, MEMBERS_1500.length);
  const quoted = again.calls.filter((c) => c[0] === 'quote').map((c) => c[1]);
  assert.deepEqual(quoted, ['CORT', 'DXCM', 'KO', 'WDFC', 'XRAY'], 'ABT and BRK.B were done before the crash');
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
  assert.equal(next.calls.filter((c) => c[0] === 'quote').length, MEMBERS_1500.length);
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

test('read: the snapshot on or before as_of; prices trimmed to the snapshot date', async () => {
  const dir = tmp();
  await supplier({ dir }).refresh(fakeDesk());
  await supplier({ dir, now: plus(40) }).refresh(fakeDesk());
  const later = supplier({ dir, now: plus(80) });
  assert.equal(later.read({ prices: false }).as_of, '2027-01-08');
  const old = later.read({ as_of: '2026-12-31', since: '2026-11-01' });
  assert.equal(old.as_of, '2026-11-29');
  const ko = old.rows.KO.prices.dates;
  assert.ok(ko.length > 0, 'an empty series would pass the range check below and hide a broken trim');
  assert.ok(ko.every((d) => d >= '2026-11-01' && d <= '2026-11-29'));
  assert.equal(old.benchmark_prices.dates.at(-1) <= '2026-11-29', true);
});

test('read: a historical read is stale by its own date, not today (a backtest at 2026-12-31 had a 32-day-old snapshot)', async () => {
  const dir = tmp();
  await supplier({ dir }).refresh(fakeDesk());
  await supplier({ dir, now: plus(40) }).refresh(fakeDesk());
  const later = supplier({ dir, now: plus(80) });
  const dec = later.read({ as_of: '2026-12-31', prices: false });
  assert.equal(dec.age_days, 32);
  assert.equal(dec.stale, false, 'on 2026-12-31 the 11-29 snapshot was the current one');
  const jan = later.read({ as_of: '2027-01-07', prices: false });
  assert.equal(jan.age_days, 39);
  assert.equal(jan.stale, true, 'by 2027-01-07 the 11-29 snapshot was overdue');
  assert.equal(later.read({ prices: false }).age_days, 40, 'no as_of: measured from today');
});

test('read: as_of before the first snapshot says so and names the first day', async () => {
  const u = supplier();
  await u.refresh(fakeDesk());
  assert.throws(() => u.read({ as_of: '2026-01-01' }), /no snapshot on or before 2026-01-01; the first is 2026-11-29/);
});

test('read: a member whose price fetch failed this run gets null prices and the reason, never last month\'s series', async () => {
  const dir = tmp();
  await supplier({ dir }).refresh(fakeDesk());
  const u = supplier({ dir, now: plus(40), limits: { prices: 0.7, estimates: 0.85 } });
  const r = await u.refresh(fakeDesk({ failPrices: { KO: 'all' } }));
  assert.equal(r.refreshed, true);
  const row = u.read().rows.KO;
  assert.equal(row.prices, null, 'prices/KO.json still holds the 11-29 series; served, it would look current');
  assert.equal(row.last_price, null);
  assert.ok(row.problems.some((p) => /KO: prices not fetched/.test(p)));
  assert.ok(row.estimates, 'the quote did arrive');
  assert.ok(u.read().rows.DXCM.prices.dates.length > 0);
  assert.deepEqual(u.read().rows.DXCM.problems, []);
});

test('read: a member row carries its own problem lines (null with a reason)', async () => {
  const u = supplier({ limits: { prices: 0.95, estimates: 0.7 } });
  await u.refresh(fakeDesk({ noTrend: ['BRK.B'] }));
  assert.deepEqual(u.read({ prices: false }).rows['BRK.B'].problems, ['BRK.B: no EPS trend (no analyst estimates on Yahoo)']);
});

test('read and status: a rejected newer snapshot is named, with its reasons and the --force command', async () => {
  const dir = tmp();
  await supplier({ dir }).refresh(fakeDesk());
  const u = supplier({ dir, now: plus(5) });
  await u.refresh(fakeDesk({ fail: { ABT: 'all' } }), { force: true });
  for (const a of [u.read({ prices: false }), u.status()]) {
    assert.equal(a.as_of, '2026-11-29');
    assert.equal(a.rejected.length, 1);
    assert.equal(a.rejected[0].day, '2026-12-04');
    assert.match(a.rejected[0].reasons[0], /prices for 6 of 7/);
    assert.equal(a.stale, false, 'five days old is not stale');
    assert.match(a.stale_reason, /2026-12-04 snapshot was rejected/);
    assert.match(a.stale_reason, /refresh_universe\.mjs --force/);
  }
  assert.deepEqual(u.read({ as_of: '2026-12-01', prices: false }).rejected, [], 'a rejection after the read date is not news to it');
});

test('read: extras rows carry their own age and stale flag (35 days, as for snapshots)', async () => {
  const u0 = supplier();
  await u0.refresh(fakeDesk());
  await u0.fetchExtras(fakeDesk(), ['WMK']);
  const r = supplier({ dir: u0.dir(), now: plus(40) }).read({ tickers: ['WMK'], prices: false });
  assert.equal(r.rows.WMK.age_days, 40);
  assert.equal(r.rows.WMK.stale, true);
  assert.equal(u0.read({ tickers: ['WMK'], prices: false }).rows.WMK.stale, false);
});

test('refresh: only the S&P 1500 is built; another --index is refused before anything is written', async () => {
  // every read serves the store's newest snapshot as "the universe": a run on another index would quietly become it
  for (const index of ['S&P 500', 'Russell 2000']) {
    const u = supplier();
    const desk = fakeDesk();
    await assert.rejects(u.refresh(desk, { index }), new RegExp(`the universe is the S&P 1500 only; "${index.replace(/[&]/g, '.')}"`));
    assert.equal(desk.calls.length, 0);
    assert.deepEqual(fs.readdirSync(u.dir()), []);
  }
});

test('refresh: a rejected run keeps its good rows, so a --force rerun the same day refetches only the failures', async () => {
  const dir = tmp();
  await supplier({ dir }).refresh(fakeDesk({ fail: { ABT: 'all' } }));
  assert.ok(fs.existsSync(path.join(dir, '.partial-2026-11-29')), 'the partial survives the rejection');
  const again = fakeDesk();
  const r = await supplier({ dir }).refresh(again, { force: true });
  assert.equal(r.refreshed, true);
  assert.deepEqual(again.calls.filter((c) => c[0] === 'quote').map((c) => c[1]), ['ABT']);
  assert.ok(!fs.existsSync(path.join(dir, '.partial-2026-11-29')), 'an accepted snapshot removes the partial');
});

test('refresh: a resumed run retries the rows that failed, not only the ones never tried', async () => {
  const dir = tmp();
  let n = 0;
  const dies = universeSupplier({ dir, now: () => DAY0, log: () => {}, gap: 0,
    sleep: async () => { if (++n === 5) throw new Error('killed'); } });   // ABT's 3 retry waits + 2 gaps: dies after BRK.B
  await assert.rejects(dies.refresh(fakeDesk({ failPrices: { ABT: 'all' } })), /killed/);
  const again = fakeDesk();
  await supplier({ dir }).refresh(again);
  assert.deepEqual(again.calls.filter((c) => c[0] === 'quote').map((c) => c[1]), ['ABT', 'CORT', 'DXCM', 'KO', 'WDFC', 'XRAY'],
    'ABT got its quote but not its prices: it is not done');
});

test('refresh: 15 tickers in a row failing both fetches stops the run (Yahoo is blocking), resumable, no snapshot', async () => {
  const tickers = Array.from({ length: 20 }, (_, i) => `T${String(i).padStart(2, '0')}`);
  const fail = Object.fromEntries(tickers.map((t) => [t, 'all']));
  const u = supplier();
  const desk = fakeDesk({ members: tickers, fail });
  await assert.rejects(u.refresh(desk), /15 tickers in a row.*blocking.*rerun later with `node .*refresh_universe\.mjs --force`.*resume/is);
  assert.equal(desk.calls.filter((c) => c[0] === 'quote').length, 15 * 4, '15 tickers, 4 tries each, then stop');
  assert.ok(fs.existsSync(path.join(u.dir(), '.partial-2026-11-29')));
  assert.equal(u.status().as_of, null);
  assert.deepEqual(u.status().rejected, [], 'stopped, not rejected');
});

test('read: a non-member comes from extras, labelled with its own date; an unknown ticker is null', async () => {
  const u = supplier();
  await u.refresh(fakeDesk());
  await u.fetchExtras(fakeDesk(), ['WMK']);
  const r = u.read({ tickers: ['DXCM', 'wmk', 'ZZZZ'], prices: false });
  assert.equal(r.rows.DXCM.extra, false);
  assert.equal(r.rows.WMK.extra, true);
  assert.equal(r.rows.WMK.index, null, 'an extra is in no index of the universe');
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
  assert.equal(s.counts.prices, MEMBERS_1500.length);
});

test('the supplier resolves its folder from the research_dir setting, under _market/universe', () => {
  const u = universeSupplier();
  assert.match(u.dir(), /_market[\\/]universe$/);
});

test('a passing "Invalid Crumb" is retried; an unknown ticker still fails at once', () => {
  assert.equal(FETCH_POLICY.giveUpOn.test('Invalid Crumb'), false);
  assert.equal(FETCH_POLICY.giveUpOn.test('Invalid Cookie'), false);
  assert.equal(FETCH_POLICY.giveUpOn.test('Quote not found for symbol: ZZZZ'), true);
  assert.equal(FETCH_POLICY.giveUpOn.test('No data found, symbol may be delisted'), true);
});
