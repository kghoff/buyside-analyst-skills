// Builds the hand-made fixtures under tests/fixtures/marketdata/ from the recorded tapes: a transient network error
// put in front of a call that then succeeds (one per retry path), and Nasdaq refusing or answering without data. A live
// recording almost never hits these, yet they are exactly where a move could change behaviour (the wait, the message,
// the retry count). The expected outputs still come from the OLD scripts: run expect.mjs for these cases afterwards.
// Rerun after record.mjs (it skips hand-made cases), then: node tests/marketdata/expect.mjs <the ids below>
// usage: node tests/marketdata/craft-retries.mjs
import fs from 'node:fs';
import path from 'node:path';
import { FIX } from './run-case.mjs';

const read = (id) => JSON.parse(fs.readFileSync(path.join(FIX, id, 'tape.json'), 'utf8'));   // $date tags kept as is
const fail = (c) => ({ method: c.method, args: c.args, error: 'fetch failed', errorName: 'TypeError' });
// a copy of the tape with one failed try in front of the first call of `method`
function retryOnce(tape, method) {
  const k = tape.calls.findIndex((c) => c.method === method);
  if (k < 0 || 'error' in tape.calls[k]) throw new Error(`no successful ${method} call to retry`);
  return { ...tape, calls: [...tape.calls.slice(0, k), fail(tape.calls[k]), ...tape.calls.slice(k)] };
}
function write(id, tape, what) {
  const dir = path.join(FIX, id);
  fs.mkdirSync(dir, { recursive: true });
  fs.rmSync(path.join(dir, 'live.json'), { force: true });   // never recorded live
  fs.writeFileSync(path.join(dir, 'tape.json'), JSON.stringify(tape));
  fs.writeFileSync(path.join(dir, 'README.txt'), `Hand-made by tests/marketdata/craft-retries.mjs: ${what}\n`);
  console.log(`built ${id}`);
}

// prices: DXCM only (the 'new' call and DXCM's chart from prices-mix), cut to its last 20 daily bars to keep it small
const pm = read('prices-mix');
const dx = pm.calls.find((c) => c.method === 'chart' && c.args[0] === 'DXCM');
const small = { ...pm, calls: [pm.calls.find((c) => c.method === 'new'),
  { ...dx, result: { ...dx.result, quotes: dx.result.quotes.slice(-20) } }] };
write('prices-retry', retryOnce(small, 'chart'),
  "prices-mix's DXCM answer cut to its last 20 bars, with one 'fetch failed' before it (the 15 s retry).");
write('short-retry', retryOnce(read('short-dxcm'), 'quoteSummary'),
  "short-dxcm's answers with one 'fetch failed' before the quoteSummary (the first retry wait).");
write('after-retry', retryOnce(read('after-dxcm'), 'chart'),
  "after-dxcm's answers with one 'fetch failed' before the chart (fetch_after retries without a message).");
write('earnings-retry', retryOnce(read('earnings-dxcm'), 'quoteSummary'),
  "earnings-dxcm's answers with one 'fetch failed' before the quoteSummary.");
write('comps-retry', retryOnce(read('comps-mix'), 'quoteSummary'),
  "comps-mix's answers with one 'fetch failed' before the subject's quoteSummary.");
write('consensus-retry', retryOnce(read('consensus-brkb'), 'quoteSummary'),
  "consensus-brkb's answers with one 'fetch failed' before the quoteSummary.");
write('treasury-retry', retryOnce(read('treasury'), 'chart'),
  "treasury's answer with one 'fetch failed' before the ^TNX chart (the first retry wait).");
// Yahoo down for every try: fetch_treasury writes {asof, error}, exits 1, and model-valuation's tab says so
const tr = read('treasury');
const trChart = tr.calls.find((c) => c.method === 'chart');
write('treasury-down', { ...tr, calls: [...tr.calls.filter((c) => c.method !== 'chart'), ...Array(4).fill(fail(trChart))] },
  "treasury's tape with every ^TNX chart try failing ('fetch failed' four times): the error file and exit 1.");

// Nasdaq: the forecast call is refused (403, empty body); the ratings call answers 200 without `data`
const cb = read('consensus-brkb');
const nq = cb.calls.filter((c) => c.method === 'fetch');
if (nq.length !== 2) throw new Error(`consensus-brkb: expected 2 Nasdaq calls, found ${nq.length}`);
nq[0].result = { status: 403, body: '' };
nq[1].result = { status: 200, body: JSON.stringify({ data: null, message: null,
  status: { rCode: 400, bCodeMessage: [{ code: 1001, errorMessage: 'No data found' }], developerMessage: null } }) };
write('consensus-nasdaq403', cb,
  "consensus-brkb's answers with Nasdaq's forecast call refused (403, empty body) and its ratings call answering 200 without data.");
