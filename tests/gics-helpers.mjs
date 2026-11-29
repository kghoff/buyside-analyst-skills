// Shared by the GICS tests: fixture pages, a fake Wikipedia, a supplier on a temp folder. Not a test file itself.
// Fixtures: trimmed real wikitext from pinned Wikipedia revisions (fixtures/gics/revisions.json; trim.mjs made them).
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { INDEXES } from '../lib/marketdata/gics-parse.mjs';
import { gicsSupplier, rawUrl, revUrl } from '../lib/marketdata/gics.mjs';

const FIX = new URL('./fixtures/gics/', import.meta.url);
export const wiki = (n) => fs.readFileSync(new URL(`${n}.wiki`, FIX), 'utf8');
export const REVS = JSON.parse(fs.readFileSync(new URL('revisions.json', FIX), 'utf8'));
export const EXPECTED = { 'S&P 500': 8, 'S&P 400': 3, 'S&P 600': 3 };   // rows kept in the trimmed fixtures
export const DAY0 = new Date('2026-11-29T12:00:00Z');
export const plus = (d) => new Date(DAY0.getTime() + d * 86400000);
export const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'gics-'));

// A fetch that serves the fixtures; `fail` makes every call throw (Wikipedia down); `pages` overrides a page's text.
export function fakeFetch({ fail = false, pages = {} } = {}) {
  const calls = [];
  const text = { 'Global Industry Classification Standard': pages.gics ?? wiki('gics'), [INDEXES[0].title]: pages.sp500 ?? wiki('sp500'),
    [INDEXES[1].title]: pages.sp400 ?? wiki('sp400'), [INDEXES[2].title]: pages.sp600 ?? wiki('sp600') };
  const byUrl = {   // each page at its pinned revision (what the supplier asks for) and without one
    ...Object.fromEntries(Object.entries(text).flatMap(([t, v]) => [[rawUrl(t, REVS[t]), v], [rawUrl(t), v]])),
    [revUrl([...INDEXES.map((x) => x.title), 'Global Industry Classification Standard'])]: JSON.stringify({ query: { pages:
      Object.fromEntries(Object.entries(REVS).map(([title, revid], i) => [i, { title, revisions: [{ revid }] }])) } }),
  };
  const f = async (url) => {
    calls.push(url);
    if (fail) throw new Error('getaddrinfo ENOTFOUND en.wikipedia.org');
    if (!(url in byUrl)) return { ok: false, status: 404, text: async () => '' };
    return { ok: true, status: 200, text: async () => byUrl[url] };
  };
  f.calls = calls;
  return f;
}

export const supplier = (o = {}) => gicsSupplier({ dir: o.dir ?? tmp(), fetchImpl: o.fetchImpl ?? fakeFetch(),
  now: () => o.now ?? DAY0, sleep: async () => {}, log: o.log ?? (() => {}), expected: EXPECTED });
