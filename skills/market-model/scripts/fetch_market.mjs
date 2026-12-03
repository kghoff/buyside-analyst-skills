#!/usr/bin/env node
// ^GSPC (the S&P 500 price index) and ^TNX (the 10-year US Treasury yield, in percent as Yahoo quotes it) daily closes
// for market-model, through lib/marketdata (a provider, when set, answers first; each source says who answered).
// Prints {from, gspc: {dates, close, source}, tnx: {dates, close, source}} on stdout; on failure {error} and exit 1.
// usage: node fetch_market.mjs --from YYYY-MM-DD
import { pathToFileURL } from 'node:url';
import { realpathSync } from 'node:fs';
import YF from 'yahoo-finance2';
import { marketData, stampSource } from '../../../lib/marketdata/index.mjs';
import { retry, POLICY, nyDate } from '../../../lib/marketdata/util.mjs';

export function closes(chart) {
  const by = new Map();
  for (const q of chart?.quotes ?? []) {
    if (q.close == null || !Number.isFinite(Number(q.close))) continue;
    by.set(nyDate(q.date), Number(q.close));
  }
  const dates = [...by.keys()].sort();
  return { dates, close: dates.map((d) => by.get(d)) };
}

export async function collect(md, from, sleep) {
  const g = await retry(() => md.bars('^GSPC', from), 'Yahoo ^GSPC', POLICY.standard, sleep);
  const t = await retry(() => md.treasury10y('US10Y', from), 'Yahoo ^TNX', POLICY.standard, sleep);
  const gspc = closes(g.data);
  const tnx = closes(t.data);
  if (!gspc.dates.length) throw new Error(`no ^GSPC closes since ${from}`);
  if (!tnx.dates.length) throw new Error(`no ^TNX closes since ${from}`);
  return { from, gspc: { ...gspc, source: stampSource('Yahoo Finance chart (^GSPC, S&P 500 price index)', g) },
    tnx: { ...tnx, source: stampSource('Yahoo Finance chart (^TNX, 10-year US Treasury yield, percent)', t) } };
}

if (process.argv[1] && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href) {
  const i = process.argv.indexOf('--from');
  const from = process.argv[i + 1];
  if (i < 0 || !/^\d{4}-\d{2}-\d{2}$/.test(from ?? '')) {
    console.error('usage: node fetch_market.mjs --from YYYY-MM-DD');
    process.exit(2);
  }
  try {
    const md = marketData({ yahoo: typeof YF === 'function' ? new YF() : YF });
    process.stdout.write(`${JSON.stringify(await collect(md, from))}\n`);
  } catch (e) {
    process.stdout.write(`${JSON.stringify({ error: e.message })}\n`);
    process.exit(1);
  }
}
