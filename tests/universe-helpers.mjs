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

// GICS: two sectors; members across the S&P 500, 400 and 600 (all three are the S&P 1500 universe), one name that is
// not official (a user override: never a member), and CORT listed twice (in the 400 and 600 lists, as Wikipedia had it
// during an index migration on 2026-11-29): it must be one member, not two.
const HIER = { as_of: '2026-11-29', stale: false, rows: [
  { sector: { code: '35' }, sub_industry: { code: '35101010' } },
  { sector: { code: '30' }, sub_industry: { code: '30201030' } },
] };
const MEMBERS = {
  35: [{ ticker: 'DXCM', index: 'S&P 500', status: 'official' }, { ticker: 'ABT', index: 'S&P 500', status: 'official' },
    { ticker: 'XRAY', index: 'S&P 400', status: 'official' }, { ticker: 'CORT', index: 'S&P 400', status: 'official' },
    { ticker: 'USER1', index: null, status: 'user' }],
  30: [{ ticker: 'KO', index: 'S&P 500', status: 'official' }, { ticker: 'BRK.B', index: 'S&P 500', status: 'official' },
    { ticker: 'WDFC', index: 'S&P 600', status: 'official' }, { ticker: 'CORT', index: 'S&P 600', status: 'official' }],
};
export const MEMBERS_500 = ['ABT', 'BRK.B', 'DXCM', 'KO'];
export const MEMBERS_1500 = ['ABT', 'BRK.B', 'CORT', 'DXCM', 'KO', 'WDFC', 'XRAY'];

// fail: {TICKER: n} fails that ticker's calls n times ('all' = always); failPrices: the same for its price calls only;
// noTrend: tickers whose quote has no EPS trend; noBench: benchmarks that answer with no bars; members: replaces the
// GICS member list (one sector, all S&P 500). calls: every call made, for the resume test.
export function fakeDesk({ fail = {}, failPrices = {}, noTrend = [], noBench = [], members = null } = {}) {
  const calls = [];
  const left = { ...fail };
  const leftPrices = { ...failPrices };
  const maybeFail = (t, l = left) => {
    if (l[t] === 'all' || l[t] > 0) {
      if (l[t] !== 'all') l[t] -= 1;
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
    hierarchy: async () => ({ data: members ? { ...HIER, rows: HIER.rows.slice(0, 1) } : HIER, source: 'wikipedia' }),
    members: async (level, code) => ({ data: { members: members
      ? members.map((t) => ({ ticker: t, index: 'S&P 500', status: 'official' })) : MEMBERS[code] }, source: 'wikipedia' }),
    bars: async (t, from) => {
      calls.push(['bars', t, from]);
      maybeFail(t);
      maybeFail(t, leftPrices);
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
