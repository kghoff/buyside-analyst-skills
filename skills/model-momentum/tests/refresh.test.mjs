// The refresh entry point and the monthly schedule. The desk is faked here (the lib tests cover the layer itself);
// the live test, under `run-tests.sh --full`, checks Yahoo still answers in the shapes the layer reads.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { main, YF_OPTIONS } from '../scripts/refresh_universe.mjs';
import { plist, taskXml, taskFile, findBash, main as schedule, LABEL, findNode, mainCheckoutProblem } from '../scripts/schedule.mjs';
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
  assert.ok(plist({ settings: 'rel.json', node: 'n', script: 's', log: 'l' }).includes(`<string>${path.resolve('rel.json')}</string>`),
    'a relative settings path is made absolute: launchd starts the job in /');
  assert.match(p, new RegExp(`<string>${LABEL.replace(/\./g, '\\.')}</string>`));
  assert.match(p, /<array><string>\/bin\/sh<\/string><string>\/x\/monthly\.sh<\/string><\/array>/);
  assert.match(p, /<key>Day<\/key><integer>1<\/integer><key>Hour<\/key><integer>7<\/integer>/);
  assert.match(p, /<key>StandardOutPath<\/key><string>\/r\/_market\/refresh\.log<\/string>/);
  assert.ok(p.includes(`<string>${path.resolve('/s & t.json').replace('&', '&amp;')}</string>`), 'XML-escaped');   // C:\s ... on a Windows host
  assert.doesNotMatch(plist({ settings: null, node: 'n', script: 's', log: 'l' }), /BUYSIDE_SETTINGS/);
});

// A fake executable node at dir/node (node.exe on a Windows host: findNode looks for the host's name).
const fakeNode = (dir) => {
  const f = path.join(dir, process.platform === 'win32' ? 'node.exe' : 'node');
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(f, '#!/bin/sh\n', { mode: 0o755 });
  return f;
};
const PATHS = (...dirs) => dirs.join(path.delimiter);   // the host's PATH delimiter (';' on Windows)

test('schedule: node comes from PATH, a stable link before a versioned Cellar one (brew upgrade deletes the Cellar path)', () => {
  const root = tmp();
  const cellar = fakeNode(path.join(root, 'Cellar', 'node', '25.9.0_1', 'bin'));
  const stable = fakeNode(path.join(root, 'bin'));
  fs.mkdirSync(path.join(root, 'empty'));
  assert.equal(findNode(PATHS(path.join(root, 'empty'), path.dirname(cellar), path.dirname(stable))), stable);
  assert.equal(findNode(path.dirname(cellar)), cellar, 'only a Cellar node on PATH: use it rather than nothing');
  assert.equal(findNode(path.join(root, 'empty')), process.execPath, 'no node on PATH: the running one');
});

test('schedule: the default plist uses the PATH node and gives the job a PATH (launchd starts it with almost none)', () => {
  const root = tmp();
  const cellar = fakeNode(path.join(root, 'Cellar', 'node', '25.9.0_1', 'bin'));
  const stable = fakeNode(path.join(root, 'bin'));
  const saved = process.env.PATH;
  try {
    process.env.PATH = PATHS(path.dirname(cellar), path.dirname(stable));
    const p = plist({ script: '/x/monthly.sh', log: '/r/refresh.log', settings: null });
    assert.doesNotMatch(p, /Cellar/);
    assert.ok(p.includes('<key>PATH</key><string>/Library/Frameworks/Python.framework/Versions/Current/bin:'
      + `/usr/local/bin:${path.dirname(stable)}:/usr/bin:/bin`), p);
  } finally {
    process.env.PATH = saved;
  }
});

test('schedule: the first python3 on the job\'s PATH is this Mac\'s, with openpyxl (not one beside node, not /usr/bin\'s)', {
  skip: process.platform === 'win32' && 'checks this Mac\'s own python3 through /bin/sh; the Windows task runs in Git Bash\'s login PATH',
}, () => {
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
  assert.match(plist({ node: 'n', log: 'l', settings: null }), /skills[\\/]market-momentum[\\/]scripts[\\/]monthly\.sh<\/string><\/array>/);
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

// why: on Windows the job is a Task Scheduler task running monthly.sh in Git Bash; the XML must carry the same job as
// the plist (the 1st at 07:00, the log appended, the settings path when set) in the form schtasks /XML accepts, with
// the paths written the way Git Bash reads them inside quotes.
test('schedule (Windows): the task runs monthly.sh in Git Bash on the 1st at 07:00, appends the log, carries the settings path', () => {
  const x = taskXml({ bash: 'C:\\Program Files\\Git\\bin\\bash.exe', script: 'C:\\r\\skills\\market-momentum\\scripts\\monthly.sh',
    log: 'C:\\R\\_market\\refresh.log', settings: 'C:\\s & t.json' });
  assert.match(x, /<DaysOfMonth><Day>1<\/Day><\/DaysOfMonth>/);
  assert.match(x, /<StartBoundary>\d{4}-\d{2}-\d{2}T07:00:00<\/StartBoundary>/);
  assert.match(x, /<StartWhenAvailable>true<\/StartWhenAvailable>/, 'a missed 07:00 runs on wake, as launchd does');
  assert.match(x, /<Command>C:\\Program Files\\Git\\bin\\bash\.exe<\/Command>/);
  assert.match(x, /<Arguments>-l -c "export BUYSIDE_SETTINGS='C:\/s &amp; t\.json'; sh 'C:\/r\/skills\/market-momentum\/scripts\/monthly\.sh' &gt;&gt; 'C:\/R\/_market\/refresh\.log' 2&gt;&amp;1"<\/Arguments>/,
    'Windows paths as Git Bash reads them, XML-escaped');
  assert.doesNotMatch(taskXml({ bash: 'b', script: 's', log: 'l', settings: null }), /BUYSIDE_SETTINGS/);
  assert.match(schedule(['show'], { platform: 'win32' }), /<Task version="1\.2"/);
  assert.match(schedule(['plist'], { platform: 'darwin' }), /<plist version="1\.0">/);
  // why: schtasks /XML refuses a UTF-8 file ("unable to switch the encoding"), so install failed on every Windows machine
  const f = taskFile(x);
  assert.deepEqual([...f.subarray(0, 2)], [0xff, 0xfe], 'UTF-16LE with a BOM');
  assert.equal(f.subarray(2).toString('utf16le'), x);
  assert.match(x, /^<\?xml version="1\.0" encoding="UTF-16"\?>/, 'the declaration matches the bytes');
});

test('schedule (Windows): Git Bash comes from CLAUDE_CODE_GIT_BASH_PATH, then PATH (never System32, which is WSL), then Git\'s folders', () => {
  const root = tmp();
  const mk = (...parts) => { const f = path.join(root, ...parts); fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, '', { mode: 0o755 }); return f; };
  const wsl = mk('Windows', 'System32', 'bash.exe');
  const onPath = mk('tools', 'bash.exe');
  const pf = mk('PF', 'Git', 'bin', 'bash.exe');
  const PATH = [path.dirname(wsl), path.dirname(onPath)].join(path.delimiter);
  assert.equal(findBash({ CLAUDE_CODE_GIT_BASH_PATH: pf, PATH }), pf);
  assert.equal(findBash({ PATH }), onPath, 'System32 skipped');
  assert.equal(findBash({ PATH: path.dirname(wsl), ProgramFiles: path.join(root, 'PF') }), pf);
  assert.equal(findBash({ PATH: path.dirname(wsl) }), null);
});

test('schedule: findNode reads a PATH in the platform\'s delimiter and looks for node.exe on Windows', () => {
  const root = tmp();
  const dir = path.join(root, 'nodejs'); fs.mkdirSync(dir);
  fs.writeFileSync(path.join(dir, 'node.exe'), '', { mode: 0o755 });
  assert.equal(findNode(dir, 'win32'), path.join(dir, 'node.exe'));
});
