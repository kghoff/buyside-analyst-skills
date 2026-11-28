#!/usr/bin/env node
// Full daily history per ticker from Yahoo into OUT/<ticker>_us_d.csv (stooq's name; columns + Adj Close).
// One try plus at most one retry after 15s (no loops). A failed ticker writes no file; exit 1 if any failed; the
// calling skill decides the fallback. Fetched through lib/marketdata: a provider, when one is set, answers first, and
// a non-free answer leaves <ticker>_us_d.source.json beside the CSV.
// usage: node fetch_prices.mjs OUT TICKER [TICKER ...]
import fs from 'node:fs';
import path from 'node:path';
import YF from 'yahoo-finance2';
import { marketData } from '../../../lib/marketdata/index.mjs';
import { retry, POLICY } from '../../../lib/marketdata/util.mjs';
import { toCsv } from './pricecsv.mjs';

const [out, ...tickers] = process.argv.slice(2);
if (!out || !tickers.length) { console.error('usage: node fetch_prices.mjs OUT TICKER [TICKER ...]'); process.exit(2); }
let md, mdError;
try { md = marketData({ yahoo: typeof YF === 'function' ? new YF() : YF }); } catch (e) { mdError = e; }   // a bad provider setting fails every ticker, after its stale files are removed
fs.mkdirSync(out, { recursive: true });
let failed = false;
for (const t of tickers.map((x) => x.toUpperCase())) {
  const file = path.join(out, `${t.toLowerCase()}_us_d.csv`);
  const side = file.replace(/\.csv$/, '.source.json');
  fs.rmSync(file, { force: true });   // a failed ticker must not leave a stale file from an earlier run
  fs.rmSync(side, { force: true });
  try {
    if (mdError) throw mdError;
    const res = await retry(() => md.dailyPrices(t), `Yahoo ${t}`, POLICY.prices);
    const r = res.data;
    const lines = toCsv(r.quotes || []).trim().split('\n').slice(1);
    if (!lines.length) throw new Error('no daily closes');
    fs.writeFileSync(file + '.tmp', [ 'Date,Open,High,Low,Close,Adj Close,Volume', ...lines ].join('\n') + '\n');
    fs.renameSync(file + '.tmp', file);   // a crash never leaves a truncated CSV
    if (md.provider !== 'free') fs.writeFileSync(side, JSON.stringify({ source: res.source, fallback: res.fallback }, null, 1));
    console.log(JSON.stringify({ ticker: t, file, rows: lines.length, first: lines[0].split(',')[0],
      last: lines.at(-1).split(',')[0], dividends: (r.events?.dividends || []).length }));
  } catch (e) {
    failed = true;
    console.error(`Yahoo ${t}: ${e.message}`);
    console.log(JSON.stringify({ ticker: t, error: e.message }));
  }
}
process.exit(failed ? 1 : 0);
