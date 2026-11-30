// The refresh entry point and the monthly schedule. The desk is faked here (the lib tests cover the layer itself);
// the live test, under `run-tests.sh --full`, checks Yahoo still answers in the shapes the layer reads.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { main, YF_OPTIONS } from '../scripts/refresh_universe.mjs';
import { plist, LABEL, findNode, mainCheckoutProblem } from '../scripts/schedule.mjs';
import { universeSupplier } from '../../../lib/marketdata/universe.mjs';
import { marketData } from '../../../lib/marketdata/index.mjs';
import YF from 'yahoo-finance2';

const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'momentum-'));
const NOW = new Date('2026-11-29T17:00:00Z');
const bars = { quotes: [{ date: '2026-11-27T14:30:00Z', close: 10, adjclose: 10 }] };
const trend = { earningsTrend: { trend: [{ period: '0y', endDate: '2026-12-31', epsTrend: { current: 1, '90daysAgo': 0.9 } }] },
  price: { regularMarketPrice: 10, currency: 'USD' } };
const desk = (members) => ({
  hierarchy: async () => ({ data: { as_of: '2026-11-29', rows: [{ sector: { code: '10' } }] } }),
  members: async () => ({ data: { members: members.map((t) => ({ ticker: t, index: 'S&P 500', status: 'official' })) } }),
  bars: async () => ({ data: bars }), quote: async () => ({ data: trend }),
});
const sup = (dir) => universeSupplier({ dir, now: () => NOW, sleep: async () => {}, log: () => {}, gap: 0 });

test('refresh_universe: takes the snapshot, then --scheduled does nothing while it is young', async () => {
  const dir = tmp();
  const r = await main([], { desk: desk(['AAA', 'BBB']), universe: sup(dir) });
  assert.equal(r.refreshed, true);
  assert.equal(sup(dir).read({ prices: false }).universe, 'S&P 1500', 'the monthly job builds the S&P 1500 by default');
  const again = await main(['--scheduled'], { desk: desk(['AAA', 'BBB']), universe: sup(dir) });
  assert.equal(again.refreshed, false);
});

test('refresh_universe: --extras fetches tickers outside the universe', async () => {
  const r = await main(['--extras', 'WMK', 'IMKTA'], { desk: desk([]), universe: sup(tmp()) });
  assert.deepEqual(Object.keys(r.rows), ['WMK', 'IMKTA']);
});

test('refresh_universe: a rejected first snapshot is an error (exit 1), not a silent success', async () => {
  const bad = { ...desk(['AAA']), quote: async () => ({ data: {} }) };   // no estimates for anyone
  await assert.rejects(main([], { desk: bad, universe: sup(tmp()) }), /no usable universe snapshot: estimates for 0 of 1/);
});

test('refresh_universe: usage errors', async () => {
  for (const a of [['--extras'], ['--bogus'], ['--extras', '--force']]) {
    await assert.rejects(main(a, { desk: desk([]), universe: sup(tmp()) }), /usage: refresh_universe/);
  }
});

test('schedule: the plist runs monthly.sh (the refresh, then the screen) on the 1st at 07:00, logging to the market folder', () => {
  const p = plist({ node: '/usr/local/bin/node', script: '/x/monthly.sh', log: '/r/_market/refresh.log',
    settings: '/s & t.json' });
  assert.match(plist({ settings: 'rel.json', node: 'n', script: 's', log: 'l' }), new RegExp(`<string>${process.cwd()}/rel\\.json</string>`),
    'a relative settings path is made absolute: launchd starts the job in /');
  assert.match(p, new RegExp(`<string>${LABEL.replace(/\./g, '\\.')}</string>`));
  assert.match(p, /<array><string>\/bin\/sh<\/string><string>\/x\/monthly\.sh<\/string><\/array>/);
  assert.match(p, /<key>Day<\/key><integer>1<\/integer><key>Hour<\/key><integer>7<\/integer>/);
  assert.match(p, /<key>StandardOutPath<\/key><string>\/r\/_market\/refresh\.log<\/string>/);
  assert.match(p, /<string>\/s &amp; t\.json<\/string>/, 'XML-escaped');
  assert.doesNotMatch(plist({ settings: null, node: 'n', script: 's', log: 'l' }), /BUYSIDE_SETTINGS/);
});

// A fake executable node at dir/node.
const fakeNode = (dir) => {
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, 'node'), '#!/bin/sh\n', { mode: 0o755 });
  return path.join(dir, 'node');
};

test('schedule: node comes from PATH, a stable link before a versioned Cellar one (brew upgrade deletes the Cellar path)', () => {
  const root = tmp();
  const cellar = fakeNode(path.join(root, 'Cellar', 'node', '25.9.0_1', 'bin'));
  const stable = fakeNode(path.join(root, 'bin'));
  fs.mkdirSync(path.join(root, 'empty'));
  assert.equal(findNode(`${path.join(root, 'empty')}:${path.dirname(cellar)}:${path.dirname(stable)}`), stable);
  assert.equal(findNode(path.dirname(cellar)), cellar, 'only a Cellar node on PATH: use it rather than nothing');
  assert.equal(findNode(path.join(root, 'empty')), process.execPath, 'no node on PATH: the running one');
});

test('schedule: the default plist uses the PATH node and gives the job a PATH (launchd starts it with almost none)', () => {
  const root = tmp();
  const cellar = fakeNode(path.join(root, 'Cellar', 'node', '25.9.0_1', 'bin'));
  const stable = fakeNode(path.join(root, 'bin'));
  const saved = process.env.PATH;
  try {
    process.env.PATH = `${path.dirname(cellar)}:${path.dirname(stable)}`;
    const p = plist({ script: '/x/monthly.sh', log: '/r/refresh.log', settings: null });
    assert.doesNotMatch(p, /Cellar/);
    assert.match(p, new RegExp('<key>PATH</key><string>/Library/Frameworks/Python\\.framework/Versions/Current/bin:'
      + `/usr/local/bin:${path.dirname(stable)}:/usr/bin:/bin`));
  } finally {
    process.env.PATH = saved;
  }
});

test('schedule: the first python3 on the job\'s PATH is this Mac\'s, with openpyxl (not one beside node, not /usr/bin\'s)', () => {
  // the screen's steps run `python3`: Homebrew's python3 sits beside Homebrew's node and /usr/bin's has no openpyxl,
  // so python.org's framework folder and /usr/local/bin must come before node's folder and /usr/bin
  const root = tmp();
  const node = fakeNode(path.join(root, 'homebrew', 'bin'));
  fs.writeFileSync(path.join(path.dirname(node), 'python3'), '#!/bin/sh\nexit 1\n', { mode: 0o755 });
  const dirs = plist({ node, script: 's', log: 'l', settings: null })
    .match(/<key>PATH<\/key><string>([^<]*)<\/string>/)[1].split(':');
  const first = dirs.map((d) => path.join(d, 'python3')).find((f) => {
    try {
      fs.accessSync(f, fs.constants.X_OK);
      return fs.statSync(f).isFile();
    } catch {
      return false;
    }
  });
  assert.ok(first, `no python3 on the job's PATH: ${dirs.join(':')}`);
  assert.notEqual(path.dirname(first), path.dirname(node), 'the python3 beside node won the PATH');
  assert.ok(dirs.indexOf('/Library/Frameworks/Python.framework/Versions/Current/bin') < dirs.indexOf(path.dirname(node)));
  assert.ok(dirs.indexOf('/usr/local/bin') < dirs.indexOf(path.dirname(node)));
  const which = execFileSync('/bin/sh', ['-c', 'command -v python3 || true']).toString().trim();
  const real = which && fs.realpathSync(which);
  if (real && !real.startsWith('/usr/bin/')) {
    assert.equal(fs.realpathSync(first), real, `the job would run ${first}, not today's python3 (${real})`);
    execFileSync(first, ['-c', 'import openpyxl']);          // throws when the job's python3 lacks openpyxl
  }
});

test('schedule: by default the job logs to <research_dir>/_market/refresh.log, beside the universe folder', () => {
  assert.match(plist({ node: 'n', script: 's', settings: null }), /<key>StandardOutPath<\/key><string>[^<]*[\\/]_market[\\/]refresh\.log<\/string>/);
});

test('schedule: the job script is monthly.sh in market-momentum', () => {
  assert.match(plist({ node: 'n', log: 'l', settings: null }), /skills\/market-momentum\/scripts\/monthly\.sh<\/string><\/array>/);
});

test('schedule: install refuses from a git worktree (the job would run a folder that is deleted after the merge)', () => {
  const main = tmp();
  fs.mkdirSync(path.join(main, '.git'));
  const wt = tmp();
  fs.writeFileSync(path.join(wt, '.git'), 'gitdir: /elsewhere/.git/worktrees/x\n');
  const script = (root) => path.join(root, 'skills', 'model-momentum', 'scripts', 'refresh_universe.mjs');
  assert.equal(mainCheckoutProblem(script(main)), null);
  assert.match(mainCheckoutProblem(script(wt)), /worktree.*install from the main checkout/);
});

test('live: Yahoo still answers in the shapes the layer reads (3 tickers + the benchmark)',
  { skip: !process.env.GICS_LIVE && 'set GICS_LIVE=1 to run (run-tests.sh --full does)' }, async () => {
    const yahoo = marketData({ yahoo: new YF({ suppressNotices: ['yahooSurvey'] }) });
    const live = { ...yahoo, ...desk(['DXCM', 'KO', 'BRK.B']), bars: yahoo.bars, quote: yahoo.quote };
    const dir = tmp();
    const r = await sup(dir).refresh(live);
    assert.equal(r.refreshed, true, JSON.stringify(r.problems));
    assert.equal(r.benchmark, '^SP500TR');
    const rows = sup(dir).read({ prices: true }).rows;
    for (const t of ['DXCM', 'KO', 'BRK.B']) {
      assert.ok(rows[t].estimates?.fy1?.end && rows[t].estimates.fy1.d90 !== undefined, `${t} estimates`);
      assert.ok(rows[t].valuation?.price > 0, `${t} price`);
      assert.ok(rows[t].prices.dates.length > 2000, `${t} ten years of bars`);
    }
  });

test('refresh_universe: the Yahoo client does not log schema failures to stdout (they buried the JSON answer)', () => {
  assert.equal(YF_OPTIONS.validation.logErrors, false);
  assert.doesNotThrow(() => new YF(YF_OPTIONS));
});
