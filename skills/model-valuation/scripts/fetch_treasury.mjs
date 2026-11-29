#!/usr/bin/env node
// The 10-year US Treasury yield for the Valuation tab's bond comparison (R-210) into WORK/treasury.json: the last
// daily close of the last two weeks, its date, the yield as a decimal (Yahoo's ^TNX is in percent: 4.1 = 4.1%) and
// the source. On failure writes {asof, error} and exits 1; the skill carries on and the tab says the yield is missing.
// Fetched through lib/marketdata (a provider, when set, answers first; the source string says who answered).
// usage: node fetch_treasury.mjs WORK
import fs from 'node:fs';
import path from 'node:path';
import YF from 'yahoo-finance2';
import { marketData, stampSource } from '../../../lib/marketdata/index.mjs';
import { retry, POLICY, nyDate } from '../../../lib/marketdata/util.mjs';

const [work] = process.argv.slice(2);
if (!work) { console.error('usage: node fetch_treasury.mjs WORK'); process.exit(2); }
const asof = new Date().toLocaleDateString('en-CA');
let out;
try {
  const md = marketData({ yahoo: typeof YF === 'function' ? new YF() : YF });   // inside the try: a bad provider setting writes the error file
  const from = new Date(Date.now() - 14 * 86400000).toISOString().slice(0, 10);
  const res = await retry(() => md.treasury10y('US10Y', from), 'Yahoo ^TNX', POLICY.standard);
  const last = (res.data?.quotes || []).filter((q) => Number.isFinite(Number(q.close)) && q.close != null).at(-1);
  out = last
    ? { asof, date: nyDate(last.date), close: last.close, yield: Number(last.close) / 100,
        source: stampSource('Yahoo Finance chart (^TNX, 10-year US Treasury yield)', res) }
    : { asof, error: 'Yahoo returned no ^TNX close in the last two weeks' };
} catch (e) {
  out = { asof, error: e.message };
}
fs.mkdirSync(work, { recursive: true });
fs.writeFileSync(path.join(work, 'treasury.json'), JSON.stringify(out, null, 1));
console.log(out.error ? `FAILED ${out.error}` : `ok: 10-year Treasury ${out.close}% on ${out.date}`);
process.exit(out.error ? 1 : 0);
