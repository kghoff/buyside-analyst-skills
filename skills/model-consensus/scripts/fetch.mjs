#!/usr/bin/env node
// Pull every free analyst data point for one ticker into WORK/snapshots/<asof>.json (one file per day; a rerun on
// the same day replaces it). Yahoo through the yahoo-finance2 library (its raw crumb endpoint rate-limits), with
// retries; Nasdaq (Zacks data) is optional. No tab is ever built from a partial Yahoo fetch: on failure nothing is
// written and the exit code is 1. Fetched through lib/marketdata: with a provider set, the snapshot gains a `source`
// key saying who answered each part.
// usage: node fetch.mjs TICKER WORKDIR [--asof YYYY-MM-DD]
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import YF from 'yahoo-finance2';
import { marketData } from '../../../lib/marketdata/index.mjs';
import { retry, POLICY, yahooSymbol } from '../../../lib/marketdata/util.mjs';

// Share-class tickers: Yahoo wants BRK-B (BRK.B returns an empty object, no error); Nasdaq wants BRK.B. Foreign
// exchange suffixes (SAP.DE, 7203.T) stay as they are. (The one copy is in lib/marketdata/util.mjs.)
export { yahooSymbol };

// Yahoo knows nothing about the ticker: no price, no rating history and no estimates.
export const yahooEmpty = (snap) =>
  snap.price?.value == null && !snap.yahoo?.history?.length && !snap.yahoo?.trend?.length;

const describe = (r) => (r.fallback ? `${r.source} (provider fallback: ${r.fallback.reason})` : r.source);

export async function fetchAll(t, asof, md = marketData({ yahoo: typeof YF === 'function' ? new YF() : YF })) {
  const qsRes = await retry(() => md.quote(t,
    ['price', 'upgradeDowngradeHistory', 'earningsTrend', 'recommendationTrend', 'financialData']),
  'Yahoo quoteSummary', POLICY.consensus);
  const qs = qsRes.data;
  const start = new Date(`${asof}T00:00:00Z`);
  start.setUTCFullYear(start.getUTCFullYear() - 6);
  const chRes = await retry(() => md.splits(t, start.toISOString().slice(0, 10)), 'Yahoo split history', POLICY.consensus);
  const ch = chRes.data;
  const splits = (ch.events?.splits || []).map((s) => ({
    date: new Date(s.date).toISOString().slice(0, 10), ratio: s.numerator / s.denominator,
  }));
  const out = {
    ticker: t, asof, fetched_at: new Date().toISOString(),
    price: { value: qs.price?.regularMarketPrice ?? null, time: qs.price?.regularMarketTime ?? null,
             currency: qs.price?.currency ?? null },
    yahoo: { history: qs.upgradeDowngradeHistory?.history || [], trend: qs.earningsTrend?.trend || [],
             recommendation: qs.recommendationTrend?.trend || [], financial: qs.financialData || {} },
    splits,
    nasdaq: { forecast: null, ratings: null, errors: [] },
  };
  const nasdaqSource = {};
  for (const [k, what] of [['forecast', 'earnings-forecast'], ['ratings', 'ratings']]) {
    try {
      const r = await md.nasdaqAnalyst(t, what);
      out.nasdaq[k] = r.data;
      nasdaqSource[k] = describe(r);
    } catch (e) { out.nasdaq.errors.push(`${what}: ${e.message}`); }
  }
  if (md.provider !== 'free') out.source = { quote: describe(qsRes), splits: describe(chRes), nasdaq: nasdaqSource };
  return out;
}

async function main() {
  const [tick, work, ...rest] = process.argv.slice(2);
  if (!tick || !work) {
    console.error('usage: node fetch.mjs TICKER WORKDIR [--asof YYYY-MM-DD]');
    process.exit(2);
  }
  const k = rest.indexOf('--asof');
  const asof = k >= 0 ? rest[k + 1] : new Date().toLocaleDateString('en-CA');
  const T = tick.toUpperCase();
  let snap;
  try {
    snap = await fetchAll(T, asof);
  } catch (e) {
    console.error(`FAILED: ${e.message}. Nothing written.`);
    process.exit(1);
  }
  if (yahooEmpty(snap)) {
    console.error(`Yahoo returned no data for ${T} (no price, no rating history, no estimates) — check the ticker. `
      + 'Nothing written.');
    process.exit(1);
  }
  const dir = path.join(work, 'snapshots');
  fs.mkdirSync(dir, { recursive: true });
  const file = path.join(dir, `${asof}.json`);
  fs.writeFileSync(`${file}.tmp`, JSON.stringify(snap, null, 1));
  fs.renameSync(`${file}.tmp`, file);
  const warn = [];
  if (!snap.yahoo.history.length) warn.push('no rating history on Yahoo');
  if (!snap.yahoo.trend.length) warn.push('no consensus estimates on Yahoo');
  if (snap.price.value == null) warn.push('no price on Yahoo');
  console.log(JSON.stringify({ file, actions: snap.yahoo.history.length, periods: snap.yahoo.trend.map((x) => x.period),
    price: snap.price.value, splits: snap.splits, nasdaq_errors: snap.nasdaq.errors, warnings: warn }, null, 1));
}

if (process.argv[1] && import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href) await main();
