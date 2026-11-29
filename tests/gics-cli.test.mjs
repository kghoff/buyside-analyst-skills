// The GICS command line, which the Python skills call. Its JSON is their whole view of GICS, so a wrong key or a
// missing source label reaches every comp sheet. No network.
import test from 'node:test';
import assert from 'node:assert/strict';
import { marketData } from '../lib/marketdata/index.mjs';
import { main } from '../lib/marketdata/gics-cli.mjs';
import { fakeFetch, supplier, plus, tmp } from './gics-helpers.mjs';

test('the CLI answers lookup, members and override as JSON-ready objects; usage errors are plain', async () => {
  const g = supplier();
  const desk = marketData({ gics: g, provider: null });
  const look = await main(['lookup', 'dxcm', 'ZZZZ'], { gics: g, desk });
  assert.equal(look.DXCM.status, 'official');
  assert.equal(look.DXCM.source, 'wikipedia');
  assert.equal(look.ZZZZ.status, 'not_classified');
  assert.equal((await main(['members', 'industry_group', '3510'], { gics: g, desk })).name, 'Health Care Equipment & Services');
  assert.equal((await main(['override', 'ZZZZ', 'Health Care Equipment', '--source', 'why'], { gics: g, desk })).sub_industry_code, '35101010');
  assert.deepEqual(await main(['override', 'ZZZZ', '--remove'], { gics: g, desk }), { ticker: 'ZZZZ', removed: true });
  await assert.rejects(main(['override', 'ZZZZ', 'Health Care Equipment'], { gics: g, desk }), /needs --source/);
  await assert.rejects(main(['bogus'], { gics: g, desk }), /usage: gics-cli.mjs/);
});

test('refresh with no earlier snapshot and a page that fails to parse is an error, so the CLI exits 1', async () => {
  const empty = supplier({ fetchImpl: fakeFetch({ pages: { sp500: '{| class="wikitable"\n|}' } }) });
  await assert.rejects(main(['refresh'], { gics: empty, desk: marketData({ gics: empty, provider: null }) }),
    /S&P 500 page: no table with Symbol and GICS Sub-Industry/);
});

test('a stale lookup still answers (flagged), and a lookup with no snapshot says plainly there is no GICS data', async () => {
  const dir = tmp();
  await supplier({ dir }).classification('DXCM');
  const down = supplier({ dir, now: plus(60), fetchImpl: fakeFetch({ fail: true }) });
  const r = await main(['lookup', 'DXCM'], { gics: down, desk: marketData({ gics: down, provider: null }) });
  assert.equal(r.DXCM.status, 'official');
  assert.equal(r.DXCM.stale, true);
  const none = supplier({ fetchImpl: fakeFetch({ fail: true }) });
  await assert.rejects(main(['lookup', 'DXCM'], { gics: none, desk: marketData({ gics: none, provider: null }) }), /no GICS data yet/);
});

test('refresh whose fetch fails answers (exit 0) when an earlier snapshot exists, and errors only when none does', async () => {
  const dir = tmp();
  await supplier({ dir }).classification('DXCM');
  const down = supplier({ dir, now: plus(60), fetchImpl: fakeFetch({ fail: true }) });
  const r = await main(['refresh'], { gics: down, desk: marketData({ gics: down, provider: null }) });
  assert.equal(r.refreshed, false);
  assert.match(r.failed, /Wikipedia page ".*" not fetched/);
  assert.equal(r.as_of, '2026-11-29');
  const none = supplier({ fetchImpl: fakeFetch({ fail: true }) });
  await assert.rejects(main(['refresh'], { gics: none, desk: marketData({ gics: none, provider: null }) }), /not fetched/);
});

test('the CLI keeps the fallback note, so a Python caller can see a provider did not answer', async () => {
  const g = supplier();
  const desk = marketData({ gics: g, log: () => {}, provider: { name: 'acme', classification: async () => ({ cannot: 'not_covered' }) } });
  const r = await main(['lookup', 'DXCM'], { gics: g, desk });
  assert.deepEqual(r.DXCM.fallback, { provider: 'acme', reason: 'not_covered' });
});

test('override and the other commands refuse loose arguments with the usage line, so a typo never changes the user\'s calls', async () => {
  const g = supplier();
  const desk = marketData({ gics: g, provider: null });
  await main(['lookup', 'DXCM'], { gics: g, desk });
  const bad = [
    ['override', 'ZZZZ', 'Health Care Equipment', '--remove'],   // a name plus --remove: which did they mean?
    ['override', '--remove', 'ZZZZ'],
    ['override', 'ZZZZ', 'Health Care Equipment', '--source'],     // --source without a value
    ['override', 'ZZZZ', 'Health Care Equipment', '--source', '--force'],
    ['lookup', 'DXCM', '--force'],
    ['members', 'sub_industry', '35101010', '--source'],
    ['hierarchy', 'x'],
    ['refresh', '--include-user'],
  ];
  for (const argv of bad) await assert.rejects(main(argv, { gics: g, desk }), /usage: gics-cli.mjs/, argv.join(' '));
});

test('lookup BRK-B answers the S&P\'s BRK.B (the dash is Yahoo\'s spelling, not another company)', async () => {
  const g = supplier();
  const r = await main(['lookup', 'BRK-B'], { gics: g, desk: marketData({ gics: g, provider: null }) });
  assert.equal(r['BRK-B'].status, 'official');
  assert.equal(r['BRK-B'].ticker, 'BRK.B');
});
