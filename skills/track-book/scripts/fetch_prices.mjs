#!/usr/bin/env node
// Today's last price per ticker for /track-book, through lib/marketdata (a provider, when set, answers first).
// The last bar Yahoo has: during market hours that is an intraday price, not a close, so it is called the last price.
// Prints {prices: {T: {price, date, source}}, failed: {T: error}} on stdout; exit 1 only when every ticker failed.
// usage: node fetch_prices.mjs --from YYYY-MM-DD T [T ...]
import { pathToFileURL } from 'node:url';
import { realpathSync } from 'node:fs';
import YF from 'yahoo-finance2';
import { marketData, stampSource } from '../../../lib/marketdata/index.mjs';
import { retry, POLICY, nyDate } from '../../../lib/marketdata/util.mjs';

export async function collect(md, tickers, from, sleep) {
  const prices = {}; const failed = {};
  for (const t of tickers) {
    try {
      const r = await retry(() => md.bars(t, from), `Yahoo ${t}`, POLICY.prices, sleep);
      const q = (r.data?.quotes ?? []).filter((x) => x.close != null && Number.isFinite(Number(x.close)));
      if (!q.length) throw new Error(`no closes since ${from}`);
      const last = q[q.length - 1];
      prices[t] = { price: Number(last.close), date: nyDate(last.date), source: stampSource('Yahoo Finance chart', r) };
    } catch (e) {
      failed[t] = e.message;
    }
  }
  return { prices, failed };
}

if (process.argv[1] && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href) {
  const a = process.argv.slice(2);
  const i = a.indexOf('--from');
  const from = a[i + 1];
  const tickers = a.filter((x, k) => k !== i && k !== i + 1);
  if (i < 0 || !/^\d{4}-\d{2}-\d{2}$/.test(from ?? '') || !tickers.length) {
    console.error('usage: node fetch_prices.mjs --from YYYY-MM-DD T [T ...]');
    process.exit(2);
  }
  const md = marketData({ yahoo: typeof YF === 'function' ? new YF() : YF });
  const out = await collect(md, tickers, from);
  process.stdout.write(`${JSON.stringify(out)}\n`);
  process.exit(Object.keys(out.prices).length ? 0 : 1);
}
