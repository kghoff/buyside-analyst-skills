import { describe, it, expect } from 'vitest';
import { mkdtempSync, mkdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { parseOnly, parseQuarters, filterSelection, localStatus, requestedIds, baseSelection, doneFor, mdOnlyOk, indexDoneFor, releaseGapReason } from '../scripts/only.mjs';

// A selection as selectFilings returns it: newest first, fiscal labels on every filing.
const q = (fy, fq) => ({ fy, fq });
const sel = {
  tenKs: [{ fy: 2025, fq: 4, reportDate: '2025-12-31' }, { fy: 2024, fq: 4, reportDate: '2024-12-31' }],
  tenQs: [{ fy: 2026, fq: 3, reportDate: '2026-09-30' }, { fy: 2026, fq: 2, reportDate: '2026-06-30' },
    { fy: 2026, fq: 1, reportDate: '2026-03-31' }],
  proxies: [{ tenK: {}, proxy: {} }],
  releases: [{ fy: 2026, fq: 3, accn: 'a3' }, { fy: 2026, fq: 2, accn: 'a2' }],
  regFd: [{ accn: 'r1' }],
  news: [{ fy: 2026, fq: 3, accn: 'n3' }, { fy: 2026, fq: 1, accn: 'n1' }],
  window: [q(2026, 3), q(2026, 2), q(2026, 1), q(2025, 4)],
  releaseWindow: [q(2026, 3), q(2026, 2), q(2026, 1), q(2025, 4)],
  skipped: [{ accn: 's1' }],
  correspondence: [{ accn: 'c1', form: 'UPLOAD' }],
};

// A targeted run fetches only what another skill asked for; SEC letters are never part of one.
describe('filterSelection and SEC correspondence', () => {
  it('drops the SEC letters from a targeted run', () => {
    expect(filterSelection(sel, parseOnly('10-K'), ['2025Q4']).correspondence).toEqual([]);
  });
});

describe('parseOnly', () => {
  it('reads a comma list of kinds', () => {
    expect(parseOnly('calls,10-Q')).toEqual(new Set(['calls', '10-Q']));
  });
  it('rejects an unknown kind, naming the allowed ones (a typo must not silently fetch nothing)', () => {
    expect(() => parseOnly('calls,transcripts')).toThrow(/calls, 10-Q, 10-K, releases/);
  });
});

describe('parseQuarters', () => {
  it('takes explicit fiscal quarters as the manifest keys them (agents write these by hand)', () => {
    expect(parseQuarters('2026Q3,2026Q2', sel)).toEqual(['2026Q3', '2026Q2']);
  });
  it('counts lastN back from the peer\'s own window, and defaults to last2', () => {
    expect(parseQuarters('last3', sel)).toEqual(['2026Q3', '2026Q2', '2026Q1']);
    expect(parseQuarters(undefined, sel)).toEqual(['2026Q3', '2026Q2']);
  });
  it('rejects a malformed quarter', () => {
    expect(() => parseQuarters('Q3 2026', sel)).toThrow(/2026Q3/);
  });
});

describe('filterSelection', () => {
  // A targeted fetch must never pollute the peer folder with half a full run.
  it('calls only: keeps the asked window quarters and nothing else', () => {
    const out = filterSelection(sel, new Set(['calls']), ['2026Q3']);
    expect(out.window).toEqual([q(2026, 3)]);
    for (const k of ['tenKs', 'tenQs', 'proxies', 'releases', 'regFd', 'skipped', 'releaseWindow']) expect(out[k]).toEqual([]);
  });
  it('10-K for a quarter keeps the 10-K of that fiscal year only', () => {
    const out = filterSelection(sel, new Set(['10-K']), ['2025Q2']);
    expect(out.tenKs.map((f) => f.fy)).toEqual([2025]);
    expect(out.tenQs).toEqual([]);
  });
  it('10-Q and releases keep only the asked quarters, and the release window shrinks to them', () => {
    const out = filterSelection(sel, new Set(['10-Q', 'releases']), ['2026Q2']);
    expect(out.tenQs.map((f) => f.reportDate)).toEqual(['2026-06-30']);
    expect(out.releases.map((f) => f.accn)).toEqual(['a2']);
    expect(out.releaseWindow).toEqual([q(2026, 2)]);
    expect(out.window).toEqual([]);
  });
  it('releases also takes the company\'s other news of the asked quarters (the weekly monitor asks for last2)', () => {
    const out = filterSelection(sel, new Set(['releases']), ['2026Q3']);
    expect(out.news.map((f) => f.accn)).toEqual(['n3']);
    expect(filterSelection(sel, new Set(['calls']), ['2026Q3']).news).toEqual([]);
  });
});

describe('requestedIds and the news', () => {
  it('names each news 8-K by its own index id, apart from the earnings 8-Ks', () => {
    expect(requestedIds(filterSelection(sel, new Set(['releases']), ['2026Q3']))).toEqual(['8k:a3', 'news:n3']);
  });
});

describe('localStatus', () => {
  // Local first: a document already on disk is returned, not fetched again.
  it('marks found items with their files on disk as local, everything else todo', () => {
    const dir = mkdtempSync(join(tmpdir(), 'only-'));
    mkdirSync(join(dir, 'Earnings Calls', '_md'), { recursive: true });
    writeFileSync(join(dir, 'Earnings Calls', '_md', 'c.md'), 'x');
    const manifest = { items: {
      'call:2026Q3': { status: 'found', files: ['Earnings Calls/_md/c.md'] },
      'call:2026Q2': { status: 'found', files: ['Earnings Calls/_md/gone.md'] },
      'call:2026Q1': { status: 'missing', files: [] },
    } };
    expect(localStatus(manifest, dir, ['call:2026Q3', 'call:2026Q2', 'call:2026Q1', 'call:2025Q4'])).toEqual({
      'call:2026Q3': 'local', 'call:2026Q2': 'todo', 'call:2026Q1': 'todo', 'call:2025Q4': 'todo',
    });
  });
});

describe('requestedIds', () => {
  it('names the manifest ids a filtered selection will write, so the run can report on exactly those', () => {
    const out = filterSelection(sel, new Set(['calls', '10-Q', '10-K']), ['2026Q3', '2025Q4']);
    expect(requestedIds(out)).toEqual(['10-K:2025-12-31', '10-Q:2026-09-30', 'call:2026Q3', 'call:2025Q4']);
  });
});

// The base model (/financial-model) is built from 10-Ks, 10-Qs and earnings releases. Anything else a base run
// fetches is time a first-time user waits for nothing; a transcript request would also need an Alpha Vantage key.
describe('baseSelection', () => {
  const b = baseSelection(sel);
  it('keeps every 10-K, 10-Q and earnings release of the full window', () => {
    expect(b.tenKs).toEqual(sel.tenKs);
    expect(b.tenQs).toEqual(sel.tenQs);
    expect(b.releases).toEqual(sel.releases);
    expect(b.releaseWindow).toEqual(sel.releaseWindow);   // a quarter with no release is still reported as a gap
  });
  it('asks for no calls, decks, news, proxies or SEC letters', () => {
    expect(b.window).toEqual([]);   // window drives the transcripts and the deck gaps
    expect(b.news).toEqual([]);
    expect(b.regFd).toEqual([]);
    expect(b.proxies).toEqual([]);
    expect(b.correspondence).toEqual([]);
  });
  it('still lists the amendments it skipped', () => {
    expect(b.skipped).toEqual(sel.skipped);
  });
});

// A base run saves Markdown only. A later full /collect-documents must add the PDF, so a Markdown-only item is
// done for a base run and not done for a full one.
describe('doneFor', () => {
  const onDisk = () => true;
  it('a Markdown-only item is done for a base run', () => {
    expect(doneFor(true, onDisk)({ status: 'found', mdOnly: true })).toBe(true);
  });
  it('a Markdown-only item is fetched again by a full run', () => {
    expect(doneFor(false, onDisk)({ status: 'found', mdOnly: true })).toBe(false);
  });
  it('a full item is done for both', () => {
    expect(doneFor(true, onDisk)({ status: 'found' })).toBe(true);
    expect(doneFor(false, onDisk)({ status: 'found' })).toBe(true);
  });
  it('an item whose files are gone is never done', () => {
    expect(doneFor(true, () => false)({ status: 'found', mdOnly: true })).toBe(false);
  });
});

// A targeted run (--only) fetches a peer's document for an agent that reads the Markdown. On a folder a base run
// collected, refetching to add a PDF wastes the fetch and, on a machine without Chrome, would overwrite a good
// Markdown-only entry as missing. Only a full run insists on the PDF.
describe('mdOnlyOk', () => {
  it('a base run and a targeted run both take a Markdown-only item as done', () => {
    expect(mdOnlyOk({ baseRun: true, targeted: false })).toBe(true);
    expect(mdOnlyOk({ baseRun: false, targeted: true })).toBe(true);
  });
  it('a full run does not', () => {
    expect(mdOnlyOk({ baseRun: false, targeted: false })).toBe(false);
  });
  it('so a targeted run leaves a base-collected filing alone, as the "local" line it prints says', () => {
    const done = doneFor(mdOnlyOk({ baseRun: false, targeted: true }), () => true);
    expect(done({ status: 'found', mdOnly: true })).toBe(true);
  });
});

// An 8-K index entry lists its exhibits and is skipped once all of them are done. A base run leaves the decks
// (PDFs) out, so its index is not the whole 8-K: if a full run trusted it, the deck would never be collected and
// the folder would say "no deck filed with the SEC" about a deck that is on EDGAR.
describe('indexDoneFor', () => {
  const done = (e) => e?.status === 'found';
  const items = { r: { status: 'found' }, bad: { status: 'missing' } };
  it('a full run redoes an 8-K whose only exhibits were PDFs a base run left out (no children at all)', () => {
    const baseIndex = { status: 'found', children: [], mdOnly: true };
    expect(indexDoneFor(false, done, items)(baseIndex)).toBe(false);
    expect(indexDoneFor(true, done, items)(baseIndex)).toBe(true);    // the base run itself is finished with it
  });
  it('a full run redoes a base run\'s index even when every exhibit it lists is done', () => {
    expect(indexDoneFor(false, done, items)({ status: 'found', children: ['r'], mdOnly: true })).toBe(false);
  });
  it('an index a full run wrote is done for every kind of run', () => {
    const full = { status: 'found', children: ['r'] };
    expect(indexDoneFor(false, done, items)(full)).toBe(true);
    expect(indexDoneFor(true, done, items)(full)).toBe(true);
  });
  it('an index is never done while an exhibit is not, or before it was read', () => {
    expect(indexDoneFor(true, done, items)({ status: 'found', children: ['r', 'bad'] })).toBe(false);
    expect(indexDoneFor(true, done, items)({ status: 'found', children: ['gone'] })).toBe(false);
    expect(indexDoneFor(true, done, items)({ status: 'missing', children: [] })).toBe(false);
    expect(indexDoneFor(true, done, items)({ status: 'found' })).toBe(false);
    expect(indexDoneFor(true, done, items)(undefined)).toBe(false);
  });
});

// The gap list is what the user reads to learn why a quarter has no release. "No 8-K on EDGAR" sends them to the
// IR site; when the 8-K is there and a base run only left its PDF out, the answer is to run the full collection.
describe('releaseGapReason', () => {
  it('says the 8-K is missing when the quarter has none', () => {
    expect(releaseGapReason([])).toMatch(/no Item 2\.02 8-K on EDGAR/);
  });
  it('says a base run left a PDF out when the 8-K exists and nothing of it was saved', () => {
    const r = releaseGapReason([{ status: 'found', children: [], mdOnly: true, leftOut: 1 }]);
    expect(r).not.toMatch(/no Item 2\.02 8-K/);
    expect(r).toMatch(/--base/);
    expect(r).toMatch(/full \/collect-documents/);
  });
  it('keeps the 8-K-missing wording when the 8-K had no exhibit to leave out, or its index was never read', () => {
    expect(releaseGapReason([{ status: 'found', children: [], mdOnly: true, leftOut: 0 }])).toMatch(/no Item 2\.02 8-K/);
    expect(releaseGapReason([undefined, { status: 'missing' }])).toMatch(/no Item 2\.02 8-K/);
  });
});
