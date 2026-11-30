// The GICS supplier: dated snapshots, freshness and its answers. A silent stale answer would hide a GICS reshuffle;
// a refresh that half-failed must never replace a good snapshot. No network (a fake Wikipedia serves the fixtures).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { MAX_AGE_DAYS, gicsSupplier } from '../lib/marketdata/gics.mjs';
import { LIMITS } from '../lib/marketdata/gics-parse.mjs';
import { wiki, REVS, EXPECTED, DAY0, plus, tmp, fakeFetch, supplier } from './gics-helpers.mjs';

test('the first lookup fetches a dated snapshot and answers officially, with codes and the revision cited', async () => {
  const dir = tmp();
  const a = await supplier({ dir }).classification('dxcm');
  assert.equal(a.status, 'official');
  assert.equal(a.index, 'S&P 500');
  assert.deepEqual(a.industry_group, { code: '3510', name: 'Health Care Equipment & Services' });
  assert.equal(a.sub_industry.code, '35101010');
  assert.equal(a.as_of, '2026-11-29');
  assert.equal(a.stale, false);
  assert.equal(a.source_note, `Wikipedia List of S&P 500 companies, rev ${REVS['List of S&P 500 companies']}`);
  // model-momentum folds share classes (GOOG / GOOGL) by the issuer in this name, as members already carry it
  assert.equal(typeof a.security, 'string');
  assert.ok(a.security.length > 0);
  assert.deepEqual(fs.readdirSync(dir).sort(), ['2026-11-29']);
  assert.deepEqual(fs.readdirSync(path.join(dir, '2026-11-29')).sort(), ['constituents.json', 'hierarchy.json', 'source.json']);
});

test('off-index tickers are not_classified, never guessed (decided 2026-11-29)', async () => {
  const a = await supplier().classification('ZZZZ');
  assert.equal(a.status, 'not_classified');
  assert.equal(a.reason, 'not in the S&P 500/400/600 as of 2026-11-29');
});

test('members lists a group from the newest snapshot; a bad level or code is a plain error', async () => {
  const g = supplier();
  const m = await g.members('sub_industry', '35101010');
  assert.equal(m.name, 'Health Care Equipment');
  assert.deepEqual(m.members.map((x) => x.ticker).sort(), ['ABT', 'DXCM', 'MDT']);
  assert.ok(m.members.every((x) => x.status === 'official'));
  assert.deepEqual((await g.members('sector', '35')).members.map((x) => x.ticker).sort(), ['ABT', 'DXCM', 'MDT']);
  await assert.rejects(g.members('subindustry', '35101010'), /level must be one of/);
  await assert.rejects(g.members('industry', '3510'), /a industry code has 6 digits/);
  await assert.rejects(g.members('industry_group', '9999'), /not in the GICS hierarchy/);
});

test('a snapshot under 35 days old answers without touching the network', async () => {
  const dir = tmp();
  await supplier({ dir }).classification('DXCM');
  const f = fakeFetch();
  await supplier({ dir, fetchImpl: f, now: plus(MAX_AGE_DAYS - 1) }).classification('DXCM');
  assert.equal(f.calls.length, 0);
});

test('an old snapshot refreshes first; if Wikipedia is down it answers from the old one, flagged stale', async () => {
  const dir = tmp();
  await supplier({ dir }).classification('DXCM');
  const fresh = await supplier({ dir, now: plus(40) }).classification('DXCM');
  assert.equal(fresh.as_of, '2027-01-08');
  const logs = [];
  const stale = await supplier({ dir, fetchImpl: fakeFetch({ fail: true }), now: plus(80), log: (m) => logs.push(m) })
    .classification('DXCM');
  assert.equal(stale.as_of, '2027-01-08');
  assert.equal(stale.stale, true);
  assert.match(stale.stale_reason, /refresh failed: .*ENOTFOUND/);
  assert.ok(logs.some((l) => /answering from the 2027-01-08 snapshot/.test(l)));
});

test('no snapshot and no Wikipedia: a plain error naming the refresh command', async () => {
  await assert.rejects(supplier({ fetchImpl: fakeFetch({ fail: true }) }).classification('DXCM'),
    /no GICS data yet: run `node lib\/marketdata\/gics-cli.mjs refresh`/);
});

test('a refresh the gate rejects is kept as .rejected for inspection and the old snapshot stays current', async () => {
  const dir = tmp();
  await supplier({ dir }).classification('DXCM');
  const headerOnly = `${wiki('sp600').split('\n|-').slice(0, 2).join('\n|-')}\n|}\n`;   // the table, no rows
  const a = await supplier({ dir, fetchImpl: fakeFetch({ pages: { sp600: headerOnly } }), now: plus(40) })
    .classification('DXCM');
  assert.equal(a.as_of, '2026-11-29');
  assert.equal(a.stale, true);
  assert.match(a.stale_reason, /refresh rejected: S&P 600 list has 0 rows/);
  assert.deepEqual(fs.readdirSync(dir).sort(), ['2026-11-29', '2027-01-08.rejected']);
});

// One refresh's worth of fetches for a fake Wikipedia (the revision ids plus four pages, retries included).
async function oneRefresh(o) {
  const f = fakeFetch(o);
  await supplier({ fetchImpl: f, now: DAY0 }).classification('DXCM').catch(() => {});
  return f.calls.length;
}
const oldDir = async () => { const dir = tmp(); await supplier({ dir }).classification('DXCM'); return dir; };

test('parallel lookups on an old snapshot share one refresh, not one each (a comp sheet asks for many tickers)', async () => {
  const dir = await oldDir();
  const f = fakeFetch();
  const g = supplier({ dir, fetchImpl: f, now: plus(40) });
  const all = await Promise.all(['DXCM', 'ABT', 'MDT', 'MMM', 'AOS', 'AA'].map((t) => g.classification(t)));
  assert.ok(all.every((a) => a.as_of === '2027-01-08' && !a.stale));
  assert.equal(f.calls.length, await oneRefresh());
  await g.members('sector', '35');
  assert.equal(f.calls.length, await oneRefresh(), 'a later lookup does not refetch either');
});

test('Wikipedia down: one attempt per run, every answer stale (not ~2 minutes of retries per ticker)', async () => {
  const dir = await oldDir();
  const f = fakeFetch({ fail: true });
  const logs = [];
  const g = supplier({ dir, fetchImpl: f, now: plus(40), log: (m) => logs.push(m) });
  const all = await Promise.all(['DXCM', 'ABT', 'MDT'].map((t) => g.classification(t)));
  assert.ok(all.every((a) => a.stale && a.as_of === '2026-11-29'));
  await g.hierarchy();
  assert.equal(f.calls.length, await oneRefresh({ fail: true }));
  assert.equal(logs.filter((l) => /answering from/.test(l)).length, 1, 'one stderr warning, not one per ticker');
});

test('the stale reason names the page that failed, even for a network error with no page in it', async () => {
  const dir = await oldDir();
  const logs = [];
  const a = await supplier({ dir, fetchImpl: fakeFetch({ fail: true }), now: plus(40), log: (m) => logs.push(m) })
    .classification('DXCM');
  assert.match(a.stale_reason, /Global Industry Classification Standard.*ENOTFOUND/);
  assert.ok(logs.some((l) => /answering from the 2026-11-29 snapshot.*Global Industry Classification Standard/.test(l)));
});

test('a refresh rejected today is not retried by later lookups or runs today; an explicit --force still fetches', async () => {
  const dir = await oldDir();
  const headerOnly = `${wiki('sp600').split('\n|-').slice(0, 2).join('\n|-')}\n|}\n`;
  const f = fakeFetch({ pages: { sp600: headerOnly } });
  const g = supplier({ dir, fetchImpl: f, now: plus(40) });
  await g.classification('DXCM');
  await g.classification('ABT');
  assert.equal(f.calls.length, await oneRefresh());
  const f2 = fakeFetch();
  const g2 = supplier({ dir, fetchImpl: f2, now: plus(40) });
  const a = await g2.classification('DXCM');
  assert.equal(f2.calls.length, 0, 'a new run the same day does not refetch either');
  assert.equal(a.stale, true);
  assert.match(a.stale_reason, /today's refresh was rejected.*2027-01-08\.rejected/);
  assert.match(a.stale_reason, /S&P 600 list has 0 rows/, 'the original reasons, without opening the folder');
  const r = await g2.refresh({ force: true });
  assert.equal(r.refreshed, true);
  assert.equal((await g2.classification('DXCM')).as_of, '2027-01-08', 'the forced snapshot is answered from at once');
});

test('the window is "more than 35 days": day 35 answers from the snapshot, day 36 refreshes', async () => {
  const dir = await oldDir();
  const f35 = fakeFetch();
  await supplier({ dir, fetchImpl: f35, now: plus(MAX_AGE_DAYS) }).classification('DXCM');
  assert.equal(f35.calls.length, 0);
  const f36 = fakeFetch();
  await supplier({ dir, fetchImpl: f36, now: plus(MAX_AGE_DAYS + 1) }).classification('DXCM');
  assert.ok(f36.calls.length > 0);
});

test('dates are New York dates, like the rest of the layer: a Pacific evening is still today', async () => {
  const dir = tmp();
  const evening = new Date('2026-11-30T03:00:00Z');   // 7 pm Pacific / 10 pm New York on Nov 29
  const a = await supplier({ dir, now: evening }).classification('DXCM');
  assert.equal(a.as_of, '2026-11-29');
});

test('each page is read at the revision the snapshot cites (oldid), so the source note is the page parsed', async () => {
  const dir = tmp();
  const f = fakeFetch();
  await supplier({ dir, fetchImpl: f }).classification('DXCM');
  const src = JSON.parse(fs.readFileSync(path.join(dir, '2026-11-29', 'source.json'), 'utf8'));
  for (const p of src.pages) {
    assert.match(p.url, new RegExp(`&oldid=${REVS[p.title]}&`), p.title);
    assert.ok(f.calls.includes(p.url), `${p.title} was fetched at its cited revision`);
  }
});

test('an unreadable list row is named in source.json problems, not dropped silently', async () => {
  const dir = tmp();
  const sp400 = wiki('sp400').replace(/\n\|-\n/, '\n|-\n| ZZZ || only two cells\n|-\n');
  await supplier({ dir, fetchImpl: fakeFetch({ pages: { sp400 } }) }).refresh({ force: true });
  const src = JSON.parse(fs.readFileSync(path.join(dir, '2026-11-29.rejected', 'source.json'), 'utf8'));
  assert.ok(src.problems.some((p) => /^S&P 400 list: row \d+ has 2 cells/.test(p)), JSON.stringify(src.problems));
});

test('a row whose sub-industry does not join answers official with a null code and a problem line, never a guess', async () => {
  const sp500 = wiki('sp500').replace(/(DXCM[\s\S]*?)Health Care Equipment/, '$1Health Care Gadgets');
  const g = gicsSupplier({ dir: tmp(), fetchImpl: fakeFetch({ pages: { sp500 } }), now: () => DAY0, sleep: async () => {},
    log: () => {}, expected: EXPECTED, limits: { ...LIMITS, maxUnmatched: 1 } });
  const a = await g.classification('DXCM');
  assert.equal(a.status, 'official');
  assert.deepEqual(a.sub_industry, { code: null, name: 'Health Care Gadgets' });
  assert.equal(a.sector, null);
  assert.equal(a.industry_group, null);
  assert.equal(a.industry, null);
  assert.equal(a.problem, 'sub-industry "Health Care Gadgets" is not in the GICS hierarchy of 2026-11-29');
});

test('a malformed overrides.json is an error naming the file, not a silent loss of the user\'s calls', async () => {
  const dir = tmp();
  const g = supplier({ dir });
  await g.classification('DXCM');
  fs.writeFileSync(path.join(dir, 'overrides.json'), '{"DXCM": ');
  assert.throws(() => g.setOverride('ABT', '35101010', 'x'), new RegExp(`${path.join(dir, 'overrides.json').replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`));
  fs.rmSync(path.join(dir, 'overrides.json'));
  g.setOverride('ABT', '35101010', 'x');
  assert.deepEqual(fs.readdirSync(dir).filter((n) => !/^\d{4}-\d{2}-\d{2}$/.test(n) && n !== 'overrides.json'), [], 'no temp file left behind');
});

test('Wikipedia down: each retry prints a line, so the ~2-minute wait before the stale answer is not silent', async (t) => {
  const err = t.mock.method(console, 'error', () => {});
  const dir = tmp();
  await supplier({ dir }).classification('DXCM');
  await supplier({ dir, fetchImpl: fakeFetch({ fail: true }), now: plus(40) }).classification('DXCM');
  const lines = err.mock.calls.map((c) => c.arguments[0]);
  assert.ok(lines.some((l) => /^Wikipedia failed \(.*ENOTFOUND.*\); retrying in 5s$/.test(l)), lines.join('\n'));
});

test('the supplier resolves its folder from the research_dir setting, under _market/gics', () => {
  assert.match(gicsSupplier().dir(), /_market[\\/]gics$/);
});
