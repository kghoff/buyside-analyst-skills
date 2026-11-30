// The universe store in <research_dir>/_market/universe/ (spec: docs/superpowers/specs/2026-11-29-universe-and-model-momentum-design.md):
//   prices/<TICKER>.json   the latest 10-year daily series per ticker, replaced on every fetch
//   YYYY-MM-DD/            one accepted snapshot: estimates.json, valuation.json, source.json, tickers.json (per
//                          ticker: its index, the last price date this run fetched, or null, and its problem lines;
//                          snapshots before 2026-11-30 have no index); kept
//                          forever, because consensus estimates cannot be fetched for a past date
//   YYYY-MM-DD.rejected/   a snapshot the sanity gate turned down; kept for inspection, never read as data
//   .partial-YYYY-MM-DD/   a run in progress, one file per ticker tried, so a rerun the same day resumes; kept after a
//                          rejection or a stopped run, so a --force rerun refetches only the failed tickers
//   extras/YYYY-MM-DD/     tickers outside the S&P 1500 fetched on demand (a thin group's neighbours)
import fs from 'node:fs';
import path from 'node:path';
import { nyDate } from './util.mjs';

const DAY = /^\d{4}-\d{2}-\d{2}$/;
export const FILES = ['estimates', 'valuation', 'source', 'tickers'];

// New York dates, as in the GICS store: the age is whole days between them, so "over 35 days" means day 36.
export const ageDays = (asOf, now) => (Date.parse(nyDate(now)) - Date.parse(asOf)) / 86400000;

// Temp file and rename: a reader never sees half a file.
function writeJson(p, v) {
  fs.mkdirSync(path.dirname(p), { recursive: true });
  const tmp = `${p}.tmp-${process.pid}`;
  try {
    fs.writeFileSync(tmp, `${JSON.stringify(v)}\n`);
    fs.renameSync(tmp, p);
  } finally {
    fs.rmSync(tmp, { force: true });
  }
}
const readJson = (p) => JSON.parse(fs.readFileSync(p, 'utf8'));

// File names keep the dot spelling (BRK.B.json); '^' (the benchmark ^SP500TR) is safe on macOS and Linux.
export const priceFile = (dir, t) => path.join(dir, 'prices', `${t}.json`);
export const writePrices = (dir, t, series) => writeJson(priceFile(dir, t), series);
export const readPrices = (dir, t) => (fs.existsSync(priceFile(dir, t)) ? readJson(priceFile(dir, t)) : null);

// Accepted snapshot days, oldest first.
export function days(dir) {
  if (!fs.existsSync(dir)) return [];
  return fs.readdirSync(dir).filter((n) => DAY.test(n)).sort();
}
export const rejectedDays = (dir) => (fs.existsSync(dir)
  ? fs.readdirSync(dir).filter((n) => /^\d{4}-\d{2}-\d{2}\.rejected$/.test(n)).map((n) => n.slice(0, 10)).sort() : []);

// Why a rejected day was turned down (its source.json's gate lines).
export const rejectedReasons = (dir, day) => readJson(path.join(dir, `${day}.rejected`, 'source.json')).rejected ?? [];

export function readSnapshot(dir, day) {
  const snap = { as_of: day };
  for (const f of FILES) snap[f] = readJson(path.join(dir, day, `${f}.json`));
  return snap;
}

// The newest accepted snapshot on or before asOf (default: the newest), or null.
export function newestOnOrBefore(dir, asOf = null) {
  const hit = days(dir).filter((d) => asOf === null || d <= asOf).pop();
  return hit ? readSnapshot(dir, hit) : null;
}

// A run in progress. Only today's partial is resumed: estimates from different days would mix in one snapshot.
export const partialDir = (dir, day) => path.join(dir, `.partial-${day}`);
export function clearOldPartials(dir, day) {
  if (!fs.existsSync(dir)) return;
  for (const n of fs.readdirSync(dir)) {
    if (n.startsWith('.partial-') && n !== `.partial-${day}`) fs.rmSync(path.join(dir, n), { recursive: true, force: true });
  }
}
export function partialRows(dir, day) {
  const p = partialDir(dir, day);
  if (!fs.existsSync(p)) return {};
  const out = {};
  for (const n of fs.readdirSync(p).filter((x) => x.endsWith('.json'))) out[n.slice(0, -5)] = readJson(path.join(p, n));
  return out;
}
export const writePartialRow = (dir, day, t, row) => writeJson(path.join(partialDir(dir, day), `${t}.json`), row);

// The finished snapshot, written to a temp folder and renamed into place; a same-day rerun (--force) replaces the
// day's folder. The partial is removed once an accepted snapshot is written; a rejected one keeps it (see above).
export function finish(dir, day, snap, { rejected = false } = {}) {
  fs.mkdirSync(dir, { recursive: true });
  const tmp = fs.mkdtempSync(path.join(dir, '.tmp-'));
  const final = path.join(dir, rejected ? `${day}.rejected` : day);
  try {
    for (const f of FILES) fs.writeFileSync(path.join(tmp, `${f}.json`), `${JSON.stringify(snap[f], null, 1)}\n`);
    fs.rmSync(final, { recursive: true, force: true });
    fs.renameSync(tmp, final);
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
  if (!rejected) fs.rmSync(partialDir(dir, day), { recursive: true, force: true });
  return final;
}

// Extras: {ticker: row} per day, merged with what that day already holds.
const extrasFile = (dir, day) => path.join(dir, 'extras', day, 'rows.json');
export function writeExtras(dir, day, rows) {
  const cur = fs.existsSync(extrasFile(dir, day)) ? readJson(extrasFile(dir, day)) : {};
  writeJson(extrasFile(dir, day), { ...cur, ...rows });
}
// The newest extras row for each ticker on or before asOf: {ticker: {as_of, row}}.
export function readExtras(dir, asOf = null) {
  const root = path.join(dir, 'extras');
  if (!fs.existsSync(root)) return {};
  const out = {};
  for (const d of fs.readdirSync(root).filter((n) => DAY.test(n) && (asOf === null || n <= asOf)).sort()) {
    for (const [t, row] of Object.entries(readJson(extrasFile(dir, d)))) out[t] = { as_of: d, row };
  }
  return out;
}
