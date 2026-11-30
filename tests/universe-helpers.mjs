// Shared by the universe tests: a fake front desk serving real recorded Yahoo answers (fixtures/universe/recorded.json,
// DXCM and KO on 2026-11-29) and a supplier on a temp folder. Not a test file itself.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { universeSupplier } from '../lib/marketdata/universe.mjs';

export const REC = JSON.parse(fs.readFileSync(new URL('./fixtures/universe/recorded.json', import.meta.url), 'utf8'));
export const DAY0 = new Date('2026-11-29T17:00:00Z');
export const plus = (d) => new Date(DAY0.getTime() + d * 86400000);
export const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'universe-'));

// GICS: two sectors; members across the S&P 500 and the 400 (only the 500's are the universe).
const HIER = { as_of: '2026-11-29', stale: false, rows: [
  { sector: { code: '35' }, sub_industry: { code: '35101010' } },
  { sector: { code: '30' }, sub_industry: { code: '30201030' } },
] };
const MEMBERS = {
  35: [{ ticker: 'DXCM', index: 'S&P 500', status: 'official' }, { ticker: 'ABT', index: 'S&P 500', status: 'official' },
    { ticker: 'XRAY', index: 'S&P 400', status: 'official' }],
  30: [{ ticker: 'KO', index: 'S&P 500', status: 'official' }, { ticker: 'BRK.B', index: 'S&P 500', status: 'official' }],
};

// fail: {TICKER: n} fails that ticker's calls n times ('all' = always); noTrend: tickers whose quote has no EPS trend;
// noBench: benchmarks that answer with no bars. calls: every call made, for the resume test.
export function fakeDesk({ fail = {}, noTrend = [], noBench = [] } = {}) {
  const calls = [];
  const left = { ...fail };
  const maybeFail = (t) => {
    if (left[t] === 'all' || left[t] > 0) {
      if (left[t] !== 'all') left[t] -= 1;
      throw new Error('Too Many Requests');
    }
  };
  const quoteOf = (t) => {
    const q = structuredClone(t === 'KO' || t === 'BRK.B' ? REC.KO : REC.DXCM);
    if (noTrend.includes(t)) q.earningsTrend = { trend: [] };
    return q;
  };
  return {
    calls,
    hierarchy: async () => ({ data: HIER, source: 'wikipedia' }),
    members: async (level, code) => ({ data: { members: MEMBERS[code] }, source: 'wikipedia' }),
    bars: async (t, from) => {
      calls.push(['bars', t, from]);
      maybeFail(t);
      if (noBench.includes(t)) return { data: { quotes: [] }, source: 'yahoo' };
      return { data: REC.chartKO, source: 'yahoo' };
    },
    quote: async (t, modules) => {
      calls.push(['quote', t, modules]);
      maybeFail(t);
      return { data: quoteOf(t), source: 'yahoo' };
    },
  };
}

export const supplier = (o = {}) => universeSupplier({ dir: o.dir ?? tmp(), now: () => o.now ?? DAY0, sleep: async () => {},
  log: o.log ?? (() => {}), gap: 0, ...(o.limits ? { limits: o.limits } : {}) });
