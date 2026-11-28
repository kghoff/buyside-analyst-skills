#!/usr/bin/env node
// One Yahoo snapshot per comp into WORK/comps/<T>.json (price, market cap, 3-month ADV, TTM financialData, earnings
// and revenue estimates for this year and next). Retries like model-consensus/scripts/fetch.mjs. A comp that fails
// is written as {ticker, error} and the run continues; the exit code is 1 only when the subject (first ticker) fails.
// Fetched through lib/marketdata (a provider, when set, answers first; the source string says who answered).
// usage: node fetch_comps.mjs WORK SUBJECT [COMP ...]
import fs from 'node:fs';
import path from 'node:path';
import YF from 'yahoo-finance2';
import { marketData, stampSource } from '../../../lib/marketdata/index.mjs';
import { retry, POLICY } from '../../../lib/marketdata/util.mjs';

const [work, ...tickers] = process.argv.slice(2);
if (!work || !tickers.length) { console.error('usage: node fetch_comps.mjs WORK SUBJECT [COMP ...]'); process.exit(2); }
let md;   // built inside the per-ticker try: a bad provider setting gives every ticker its error file
fs.mkdirSync(path.join(work, 'comps'), { recursive: true });
const asof = new Date().toLocaleDateString('en-CA');
let subjectFailed = false;
for (const [i, t] of tickers.map((x) => x.toUpperCase()).entries()) {
  let out;
  try {
    md ??= marketData({ yahoo: typeof YF === 'function' ? new YF() : YF });
    const res = await retry(() => md.quote(t, ['price', 'summaryDetail', 'financialData', 'earningsTrend']), `Yahoo ${t}`, POLICY.standard);
    const qs = res.data;
    out = {
      ticker: t, asof, source: stampSource('Yahoo Finance quoteSummary (price, summaryDetail, financialData, earningsTrend)', res),
      price: qs.price?.regularMarketPrice ?? null, currency: qs.price?.currency ?? null,
      marketCap: qs.price?.marketCap ?? null, adv3m: qs.price?.averageDailyVolume3Month ?? qs.summaryDetail?.averageVolume ?? null,
      financial: qs.financialData || {}, trend: qs.earningsTrend?.trend || [],
    };
    if (out.price == null || out.marketCap == null) out = { ticker: t, asof, error: 'Yahoo returned no price / market cap' };
  } catch (e) {
    out = { ticker: t, asof, error: e.message };
  }
  if (out.error && i === 0) subjectFailed = true;
  fs.writeFileSync(path.join(work, 'comps', `${t}.json`), JSON.stringify(out, null, 1));
  console.log(`${t}: ${out.error ? 'FAILED ' + out.error : 'ok'}`);
}
process.exit(subjectFailed ? 1 : 0);
