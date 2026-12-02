// The user's research folder is theirs: the move never overwrites, never deletes what it does not recognise, and does
// nothing at all when it would have to guess. A rerun after success is a no-op.
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { plan, migrate } from '../lib/marketdata/migrate-market-dir.mjs';

function rd(layout) {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'mig-'));
  for (const [p, body] of Object.entries(layout)) {
    fs.mkdirSync(path.dirname(path.join(d, p)), { recursive: true });
    if (body !== null) fs.writeFileSync(path.join(d, p), body);
  }
  return d;
}
const OLD = { '_gics/2026-11-30/a.json': '1', '_universe/2026-11-30/source.json': '2', '_universe/refresh.log': 'log',
  '_momentum/2026-11-30 momentum screen.md': 'n', '_model_work/screen-momentum/out.xlsx': 'x', '_momentum.xlsx': 'wb',
  'DXCM/DXCM_model.xlsx': 'model' };

test('moves every market artifact under _market/ and leaves companies alone', () => {
  const d = rd(OLD);
  const r = migrate(d);
  assert.equal(r.status, 'moved');
  for (const [p, body] of Object.entries({ '_market/gics/2026-11-30/a.json': '1', '_market/universe/2026-11-30/source.json': '2',
    '_market/refresh.log': 'log', '_market/notes/2026-11-30 momentum screen.md': 'n',
    '_market/work/market-momentum/out.xlsx': 'x', '_market.xlsx': 'wb', 'DXCM/DXCM_model.xlsx': 'model' })) {
    assert.equal(fs.readFileSync(path.join(d, p), 'utf8'), body, p);
  }
  for (const p of ['_gics', '_universe', '_momentum', '_model_work', '_momentum.xlsx']) assert.ok(!fs.existsSync(path.join(d, p)), p);
  assert.ok(!fs.existsSync(path.join(d, '_market', 'universe', 'refresh.log')), 'the log moved up beside the universe');
});

test('a rerun after success is a no-op', () => {
  const d = rd(OLD);
  migrate(d);
  assert.equal(migrate(d).status, 'nothing to move');
});

test('stops, changing nothing, when a destination exists', () => {
  const d = rd({ ...OLD, '_market/gics/x': 'already' });
  assert.throws(() => migrate(d), /_market[\\/]gics exists/);
  assert.ok(fs.existsSync(path.join(d, '_gics')));
  assert.ok(fs.existsSync(path.join(d, '_universe')), 'nothing else moved either');
});

test('stops when Excel has the workbook open', () => {
  const d = rd({ ...OLD, '~$_momentum.xlsx': '' });
  assert.throws(() => migrate(d), /Excel has _momentum\.xlsx open/);
  assert.ok(fs.existsSync(path.join(d, '_momentum.xlsx')));
});

test('stops when _model_work holds anything it does not recognise', () => {
  const d = rd({ ...OLD, '_model_work/forecast/plan.json': '{}' });
  assert.throws(() => migrate(d), /_model_work holds forecast/);
  assert.ok(fs.existsSync(path.join(d, '_model_work', 'screen-momentum')));
});

test('a dry run lists the moves and touches nothing', () => {
  const d = rd(OLD);
  const p = plan(d);
  assert.ok(p.moves.some((m) => m.from.endsWith('_momentum.xlsx') && m.to.endsWith('_market.xlsx')));
  assert.equal(migrate(d, { dryRun: true }).status, 'dry run');
  assert.ok(fs.existsSync(path.join(d, '_gics')));
  assert.ok(!fs.existsSync(path.join(d, '_market')));
});

test('a half-finished earlier run: the log left in _market/universe still moves up', () => {
  const d = rd({ '_market/universe/2026-11-30/source.json': '2', '_market/universe/refresh.log': 'log' });
  const r = migrate(d);
  assert.equal(r.status, 'moved');
  assert.equal(fs.readFileSync(path.join(d, '_market', 'refresh.log'), 'utf8'), 'log');
  assert.ok(!fs.existsSync(path.join(d, '_market', 'universe', 'refresh.log')));
  assert.equal(migrate(d).status, 'nothing to move');
});

test('stops, changing nothing, when _market/refresh.log already exists beside an unmoved log', () => {
  for (const log of ['_universe/refresh.log', '_market/universe/refresh.log']) {
    const layout = log.startsWith('_universe') ? { ...OLD } : { '_market/universe/refresh.log': 'log' };
    const d = rd({ ...layout, '_market/refresh.log': 'newer' });
    assert.throws(() => migrate(d), /_market[\\/]refresh\.log exists/, log);
    assert.ok(fs.existsSync(path.join(d, log)), log);
    assert.equal(fs.readFileSync(path.join(d, '_market', 'refresh.log'), 'utf8'), 'newer');
    if (log.startsWith('_universe')) assert.ok(fs.existsSync(path.join(d, '_gics')), 'nothing else moved either');
  }
});

test('a .DS_Store in _model_work does not stop the run, and the emptied folder is removed', () => {
  const d = rd({ ...OLD, '_model_work/.DS_Store': '' });
  assert.equal(migrate(d).status, 'moved');
  assert.ok(!fs.existsSync(path.join(d, '_model_work')));
});

test('a dry run shows the log where it is now, before the move', () => {
  const d = rd(OLD);
  const log = plan(d).moves.find((m) => m.to.endsWith(path.join('_market', 'refresh.log')));
  assert.equal(log.from, path.join(d, '_universe', 'refresh.log'));
  assert.ok(fs.existsSync(log.from));
});

test('the CLI says to reinstall the monthly job after a move', () => {
  const d = rd(OLD);
  const s = path.join(d, 'settings.json');
  fs.writeFileSync(s, JSON.stringify({ research_dir: d }));
  const cli = fileURLToPath(new URL('../lib/marketdata/migrate-market-dir.mjs', import.meta.url));
  const r = spawnSync(process.execPath, [cli], { env: { ...process.env, BUYSIDE_SETTINGS: s }, encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  assert.match(r.stdout, /now reinstall the monthly job: node skills\/model-momentum\/scripts\/schedule\.mjs install/);
  const again = spawnSync(process.execPath, [cli], { env: { ...process.env, BUYSIDE_SETTINGS: s }, encoding: 'utf8' });
  assert.doesNotMatch(again.stdout, /reinstall/, 'nothing moved, nothing to reinstall');
});
