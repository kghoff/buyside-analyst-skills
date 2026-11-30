// The weekly fetch shapes Yahoo's answers into week.json. These tests pin the shape the Python math reads, and that a
// failed member fetch is recorded, not fatal (one bad neighbour must not cost the week), while a failed stock or
// benchmark is fatal (no week can be measured without them).
import test from 'node:test';
import assert from 'node:assert/strict';
import { gather } from '../scripts/fetch_week.mjs';

const bars = (closes) => ({ quotes: closes.map((c, i) => ({ date: new Date(Date.UTC(2026, 0, 2 + i, 14, 30)), close: c, adjclose: c })) });
const desk = (over = {}) => ({
  bars: async (t) => { if (t === 'BAD') throw new Error('No data'); return { data: bars([10, 11, 12]), source: 'yahoo' }; },
  quote: async () => ({ data: {
    earningsTrend: { trend: [{ period: '0y', endDate: '2026-12-31', epsTrend: { current: 2.7, '7daysAgo': 2.7, '30daysAgo': 2.6, '90daysAgo': 2.5 }, epsRevisions: { upLast7days: 1, upLast30days: 3, downLast7Days: 0, downLast30days: 1 } },
      { period: '-1q', endDate: '2026-09-30', epsTrend: {}, epsRevisions: {} }] },
    upgradeDowngradeHistory: { history: [{ epochGradeDate: '2026-12-03T00:00:00Z', firm: 'F', toGrade: 'Buy', fromGrade: 'Hold', action: 'up' },
      { epochGradeDate: '2026-10-03T00:00:00Z', firm: 'G', toGrade: 'Sell', fromGrade: 'Hold', action: 'down' }] },
    defaultKeyStatistics: { sharesShort: 5e6, shortPercentOfFloat: 0.04, shortRatio: 2.1, sharesShortPriorMonth: 4e6, dateShortInterest: '2026-11-14T00:00:00Z' },
    calendarEvents: { earnings: { earningsDate: ['2027-02-11T00:00:00Z'] } },
    financialData: { targetMeanPrice: 95, numberOfAnalystOpinions: 25 }, price: { regularMarketPrice: 80.19 } }, source: 'yahoo' }),
  news: async () => ({ data: { news: [{ title: 'h', link: 'u', publisher: 'p', providerPublishTime: '2026-12-02T00:00:00Z' },
    { title: 'old', link: 'u2', publisher: 'p', providerPublishTime: '2026-11-02T00:00:00Z' }] }, source: 'yahoo' }),
  ...over,
});

test('gather shapes the stock, benchmark, members, Street and news', async () => {
  const w = await gather(desk(), { ticker: 'DXCM', members: ['ABT', 'BAD'], from: '2025-01-01', since: '2026-12-01' });
  assert.deepEqual(w.prices.DXCM.close, [10, 11, 12]);
  assert.deepEqual(w.prices.DXCM.dates, ['2026-01-02', '2026-01-03', '2026-01-04']);
  assert.equal(w.benchmark, '^SP500TR');
  assert.ok(w.prices['^SP500TR'] && w.prices.ABT);
  assert.equal(w.prices.BAD, undefined);
  assert.equal(w.member_problems.BAD, 'No data');
  assert.deepEqual(w.street.trend.map((t) => t.period), ['0y']);          // only the four periods the note reads
  assert.equal(w.street.changes.length, 1);                              // only changes since the last run
  assert.equal(w.street.short.days_to_cover, 2.1);
  assert.equal(w.street.short.date, '2026-11-14');
  assert.equal(w.street.next_earnings, '2027-02-11');
  assert.deepEqual(w.news.map((n) => n.title), ['h']);                   // only headlines since the last run
});

test('the S&P 500 falls back to SPY when Yahoo has no total-return index', async () => {
  const d = desk();
  const w = await gather({ ...d, bars: async (t, f) => { if (t === '^SP500TR') throw new Error('No data'); return d.bars(t, f); } },
    { ticker: 'DXCM', members: [], from: '2025-01-01', since: '2026-12-01' });
  assert.equal(w.benchmark, 'SPY');
  assert.equal(w.prices['^SP500TR'], undefined);
});

test('the stock failing, or no benchmark at all, is fatal', async () => {
  const d = desk();
  await assert.rejects(gather({ ...d, bars: async () => { throw new Error('No data'); } },
    { ticker: 'DXCM', members: [], from: '2025-01-01', since: '2026-12-01' }), /No data/);
  await assert.rejects(gather({ ...d, bars: async (t, f) => { if (t !== 'DXCM') throw new Error('No data'); return d.bars(t, f); } },
    { ticker: 'DXCM', members: [], from: '2025-01-01', since: '2026-12-01' }), /no S&P 500 benchmark/);
});

test('a news failure is recorded, not fatal', async () => {
  const w = await gather(desk({ news: async () => { throw new Error('search down'); } }),
    { ticker: 'DXCM', members: [], from: '2025-01-01', since: '2026-12-01' });
  assert.deepEqual(w.news, []);
  assert.equal(w.news_problem, 'search down');
});

test('a Street (quote) failure is recorded with empty fields, not fatal: the price measures still stand', async () => {
  const w = await gather(desk({ quote: async () => { throw new Error('quote down'); } }),
    { ticker: 'DXCM', members: [], from: '2025-01-01', since: '2026-12-01' });
  assert.equal(w.street_problem, 'quote down');
  assert.deepEqual(w.street.trend, []);
  assert.equal(w.street.next_earnings, null);
  assert.deepEqual(w.prices.DXCM.close, [10, 11, 12]);
});
