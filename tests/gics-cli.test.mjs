// The GICS command line, which the Python skills call. Its JSON is their whole view of GICS, so a wrong key or a
// missing source label reaches every comp sheet. No network.
import test from 'node:test';
import assert from 'node:assert/strict';
import { marketData } from '../lib/marketdata/index.mjs';
import { main } from '../lib/marketdata/gics-cli.mjs';
import { fakeFetch, supplier } from './gics-helpers.mjs';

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
