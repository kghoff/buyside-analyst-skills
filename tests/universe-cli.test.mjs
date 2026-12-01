// The CLI the Python skills call (model-momentum). Its exit code is how a Python script tells "no data" from "stale".
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { main } from '../lib/marketdata/universe-cli.mjs';
import { fakeDesk, supplier, tmp, MEMBERS_1500 } from './universe-helpers.mjs';

const CLI = fileURLToPath(new URL('../lib/marketdata/universe-cli.mjs', import.meta.url));

test('cli: status and read answer as JSON; read without tickers gives every member', async () => {
  const u = supplier();
  await u.refresh(fakeDesk());
  const s = await main(['status'], { universe: u });
  assert.equal(s.as_of, '2026-11-29');
  const all = await main(['read', '--no-prices'], { universe: u });
  assert.equal(Object.keys(all.rows).length, MEMBERS_1500.length);
  assert.equal(all.rows.XRAY.index, 'S&P 400', 'the Python skills read each row\'s index from here');
  assert.equal(all.rows.KO.prices, null, '--no-prices leaves the series out');
  const two = await main(['read', '--since', '2026-11-20', 'KO', 'DXCM'], { universe: u });
  assert.deepEqual(Object.keys(two.rows), ['KO', 'DXCM']);
  assert.ok(two.rows.KO.prices.dates[0] >= '2026-11-20');
});

test('cli: usage errors throw the usage line', async () => {
  const u = supplier();
  for (const a of [[], ['refresh'], ['read', '--as-of', 'yesterday'], ['read', '--bogus'], ['status', 'x']]) {
    await assert.rejects(main(a, { universe: u }), /usage: universe-cli\.mjs/, a.join(' '));
  }
});

test('cli as a process: exit 1 with no snapshot, exit 0 with one', async () => {
  const research = tmp();
  const settings = path.join(research, 'settings.json');
  fs.writeFileSync(settings, JSON.stringify({ research_dir: research }));
  const env = { ...process.env, BUYSIDE_SETTINGS: settings };
  const none = spawnSync(process.execPath, [CLI, 'status'], { env, encoding: 'utf8' });
  assert.equal(none.status, 1);
  assert.match(none.stderr, /no universe snapshot yet/);
  await supplier({ dir: path.join(research, '_market', 'universe') }).refresh(fakeDesk());
  const early = spawnSync(process.execPath, [CLI, 'read', '--as-of', '2026-01-01'], { env, encoding: 'utf8' });
  assert.equal(early.status, 1, 'before the first snapshot there is nothing to answer');
  assert.match(early.stderr, /no snapshot on or before 2026-01-01; the first is 2026-11-29/);
  const out = JSON.parse(execFileSync(process.execPath, [CLI, 'read', '--no-prices', 'KO'], { env, encoding: 'utf8' }));
  assert.equal(out.rows.KO.valuation.currency, 'USD');
});
