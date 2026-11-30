// The user's research folder is theirs: the move never overwrites, never deletes what it does not recognise, and does
// nothing at all when it would have to guess. A rerun after success is a no-op.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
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
