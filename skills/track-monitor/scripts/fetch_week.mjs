#!/usr/bin/env node
// The week's market data for one ticker into WORK/week.json: daily bars (about 2.2 years, for beta and the 12-1 window)
// for the stock, the S&P 500 total return (SPY if Yahoo lacks it) and the group members; the Street (EPS trend and
// revisions, rating / target changes since SINCE, short interest, next earnings date, mean target); news headlines
// since SINCE. Through lib/marketdata only. A member that fails is recorded in member_problems and left out; a Street
// or news failure is recorded (street_problem, news_problem) with empty fields; the stock or the benchmark failing
// exits 1 with {error}.
// usage: node fetch_week.mjs WORK TICKER --members A,B,C --from YYYY-MM-DD --since YYYY-MM-DD
import fs from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { pathToFileURL } from 'node:url';
import YF from 'yahoo-finance2';
import { marketData } from '../../../lib/marketdata/index.mjs';
import { retry, POLICY } from '../../../lib/marketdata/util.mjs';

const day = (d) => (d ? new Date(d).toISOString().slice(0, 10) : null);
const series = (chart) => {
  const q = (chart.quotes || []).filter((x) => x.close != null);
  return { dates: q.map((x) => day(x.date)), close: q.map((x) => x.close), adjclose: q.map((x) => x.adjclose ?? x.close) };
};
const PERIODS = ['0q', '+1q', '0y', '+1y'];
const MODULES = ['earningsTrend', 'upgradeDowngradeHistory', 'defaultKeyStatistics', 'calendarEvents', 'financialData', 'price'];

function street(q, since) {
  const k = q.defaultKeyStatistics || {};
  return {
    trend: (q.earningsTrend?.trend || []).filter((t) => PERIODS.includes(t.period)).map((t) => ({
      period: t.period, end: day(t.endDate), eps: t.epsTrend || {}, revisions: t.epsRevisions || {} })),
    changes: (q.upgradeDowngradeHistory?.history || []).filter((h) => day(h.epochGradeDate) >= since)
      .map((h) => ({ ...h, date: day(h.epochGradeDate) })),
    short: { shares_short: k.sharesShort ?? null, prior_month: k.sharesShortPriorMonth ?? null,
      pct_float: k.shortPercentOfFloat ?? null, days_to_cover: k.shortRatio ?? null, date: day(k.dateShortInterest) },
    next_earnings: day(q.calendarEvents?.earnings?.earningsDate?.[0]),
    target_mean: q.financialData?.targetMeanPrice ?? null, analysts: q.financialData?.numberOfAnalystOpinions ?? null,
    price: q.price?.regularMarketPrice ?? null,
  };
}

export async function gather(desk, { ticker, members, from, since }) {
  const out = { ticker, as_of: new Date().toLocaleDateString('en-CA'), since, prices: {}, member_problems: {} };
  out.prices[ticker] = series((await desk.bars(ticker, from)).data);
  for (const b of ['^SP500TR', 'SPY']) {
    try { out.prices[b] = series((await desk.bars(b, from)).data); out.benchmark = b; break; } catch { /* next */ }
  }
  if (!out.benchmark) throw new Error('no S&P 500 benchmark from Yahoo (^SP500TR or SPY)');
  for (const m of members) {
    try { out.prices[m] = series((await desk.bars(m, from)).data); } catch (e) { out.member_problems[m] = e.message; }
  }
  try {
    out.street = street((await desk.quote(ticker, MODULES)).data, since);
  } catch (e) {
    out.street = street({}, since);
    out.street_problem = e.message;
  }
  try {
    out.news = ((await desk.news(ticker, 25)).data.news || []).map((n) => ({ title: n.title, link: n.link,
      publisher: n.publisher, date: day(n.providerPublishTime) })).filter((n) => !n.date || n.date >= since);
  } catch (e) { out.news = []; out.news_problem = e.message; }
  return out;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const { positionals: [work, t0], values } = parseArgs({ allowPositionals: true,
    options: { members: { type: 'string', default: '' }, from: { type: 'string' }, since: { type: 'string' } } });
  if (!work || !t0 || !values.from || !values.since) {
    console.error('usage: node fetch_week.mjs WORK TICKER --members A,B --from D --since D'); process.exit(2);
  }
  let out;
  try {
    const md = marketData({ yahoo: typeof YF === 'function' ? new YF() : YF });   // inside the try: a bad provider setting writes the error file
    const desk = Object.fromEntries(['bars', 'quote', 'news'].map((f) => [f,
      (...a) => retry(() => md[f](...a), `Yahoo ${f} ${a[0]}`, POLICY.standard)]));
    out = await gather(desk, { ticker: t0.toUpperCase(), members: values.members.split(',').filter(Boolean),
      from: values.from, since: values.since });
  } catch (e) { out = { ticker: t0.toUpperCase(), error: e.message }; }
  fs.mkdirSync(work, { recursive: true });
  fs.writeFileSync(path.join(work, 'week.json'), JSON.stringify(out));
  console.log(out.error ? `FAILED ${out.error}`
    : `ok: ${out.ticker}, ${Object.keys(out.prices).length} series, ${out.news.length} headlines`
      + `${Object.keys(out.member_problems).length ? `, ${Object.keys(out.member_problems).length} member(s) failed` : ''}`
      + `${out.street_problem ? `, Street failed (${out.street_problem})` : ''}`);
  process.exit(out.error ? 1 : 0);
}
